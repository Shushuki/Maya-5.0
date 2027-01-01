import asyncio, itertools, json, os, re, threading, time
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
import speech_gate
import places
from registry import jarvis_tool, schema, STRING
try:
    import lumi_voice                # her second voice. Without that file everything is as before
except Exception:
    lumi_voice = None

OUT_DIR = Path.home() / "Music" / "Maya_Voices"
# How she sounds: a mix of Kokoro voices, and how many semitones higher. Before 28 December 2026: af_sky .55 and jf_alpha .45, 3 semitones.
VOICE = (("zf_xiaobei", 0.6), ("jf_alpha", 0.4))
PITCH = 1.5
# The same voice in another mood: (pace, semitones, loudness, seconds of silence before a short last sentence). Before 1 January 2027 the mood changed her face and not one sound
FEEL = dict(
    # mood: pace, semitones, loudness, silence before a short last sentence, and how the melody moves: semitones more at the start and at the end
    happy=(1.05, .35, 1., 0., .2, .5), laughing=(1.1, .7, 1., .12, .6, .3), smug=(.91, -.35, .97, .42, .3, -.9), shocked=(1.14, 1.1, 1., 0., 1.5, .2),
    angry=(1.09, -.3, 1., .12, .5, -.7), blush=(.9, .45, .7, .15, 0., .5), thinking=(.95, -.1, .95, .25, 0., .25), sad=(.83, -.8, .72, .35, 0., -1.))
STRENGTH = 1.                    # what Robin chose by ear in "Hear Her Moods.bat": 0.5 a little, 1 clearly, 1.5 a lot
def _strength():
    """Read again when the file changes, so the choice counts at once."""
    global STRENGTH
    path = places.STATE / "voice_feel.json"
    try:
        at = path.stat().st_mtime
        if at != getattr(_strength, "at", None):
            STRENGTH, _strength.at = min(1.6, max(0., float(json.loads(path.read_text("utf-8"))["strength"]))), at
            _MADE.clear()
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return STRENGTH
def _felt(feel):
    """The numbers of one mood at the chosen strength."""
    pace, lift, loud, pause, first, last = FEEL.get(feel, (1., 0., 1., 0., 0., 0.))
    s = _strength()
    return 1 + (pace - 1) * s, lift * s, 1 + (loud - 1) * s, pause * min(1.2, .4 + .6 * s) if pause else 0., first * s, last * s
_KOKORO = None
_LAST_LAUGH_TS = 0.0
_MAKER = ThreadPoolExecutor(1)      # makes the sentences that still wait, one after another
_MADE = OrderedDict()               # sentences that are ready or being made
_MADE_LOCK = threading.Lock()
_COUNT = itertools.count(1)

def _get_kokoro():
    global _KOKORO
    if _KOKORO is None:
        from kokoro_onnx import Kokoro
        base = Path(__file__).resolve().parent.parent
        for m_path, v_path in [
            (places.VOICES/"kokoro"/"kokoro-v1.0.onnx", places.VOICES/"kokoro"/"voices-v1.0.bin"),
            (base / "models" / "kokoro-v1.0.onnx", base / "models" / "voices-v1.0.bin"),
        ]:
            if m_path.exists() and v_path.exists():
                _KOKORO = Kokoro(str(m_path), str(v_path))
                break
        if _KOKORO is None:
            raise FileNotFoundError("Kokoro ONNX model files not found")
    return _KOKORO

def _pitch_shift(wav, semitones: float = 3.0):
    import numpy as np
    factor = 2.0 ** (semitones / 12.0)
    idx = np.arange(0, len(wav), factor)
    idx = idx[idx < len(wav) - 1]
    return np.interp(idx, np.arange(len(wav)), wav).astype(np.float32)

def _melody(wav, base, first=0., last=0.):
    """Another pitch that moves: first semitones more at the start, last at the end, on top of base. A flat shift sounds like the same mood on another key."""
    import numpy as np
    n = len(wav)
    if n < 100:
        return wav
    at = np.linspace(0., 1., n)
    curve = base + first * np.clip(1 - at / .35, 0, 1) + last * np.clip((at - .55) / .45, 0, 1)
    step = 2. ** (curve / 12.)
    when = np.concatenate([[0.], np.cumsum(1. / step)[:-1]])          # the moment at which each old sample is heard now
    return np.interp(np.arange(0., when[-1]), when, wav).astype(np.float32)

def _trim(wav, least=.02):
    import numpy as np
    loud = np.flatnonzero(np.abs(wav) > least * (float(np.max(np.abs(wav))) or 1.))
    return wav[loud[0]:loud[-1] + 1] if len(loud) else wav

_HA = {}
def _laugh(kokoro, voice_obj, rate=24000):
    """A laugh out of her own voice: one short "ha", several times, each one lower, softer and a little later. "Ha-ha!" read out loud sounded like reading."""
    import random
    import numpy as np
    if "ha" not in _HA:
        raw, rate = kokoro.create("Hah!", voice=voice_obj, speed=1.35, lang="en-us")
        _HA["ha"] = _trim(np.asarray(raw, dtype=np.float32))[:int(rate * .2)]
    ha, count = _HA["ha"], random.choice((4, 5, 5, 6))
    hits = []
    for n in range(count):
        part = _melody(ha, PITCH + 3.2 - n * .75 + random.uniform(-.3, .3)) * (1. - n * .13)
        fade = min(len(part), int(rate * .03))
        part = part.copy()
        part[-fade:] *= np.linspace(1., 0., fade)
        hits += [part, np.zeros(int(rate * (.035 + n * .012)), dtype=np.float32)]
    return np.concatenate(hits).astype(np.float32)

def _may_laugh():
    """At most once in 25 seconds, whichever voice it is."""
    global _LAST_LAUGH_TS
    if time.time() - _LAST_LAUGH_TS < 25.0:
        return False
    _LAST_LAUGH_TS = time.time()
    return True

def _no_brackets(text):
    """Words in square brackets are signs, or something a viewer wrote. Nobody hears them."""
    return re.sub(r"\[[^\[\]]*\]", " ", str(text or ""))

def _prepare_anime_text(text: str) -> str:
    s = re.sub(r"[*_~`#]+", "", str(text or "")).strip()
    if not s:
        return s
    s = re.sub(r"\b(haha+|hehe+|lmao|lol)\b", "<laugh>", s, flags=re.I)


    # Render expressive laughter & reactions in Kokoro's exact unified anime voice!
    if re.search(r"<(?:laugh|giggle|chuckle)>", s, flags=re.I):
        if _may_laugh():
            s = re.sub(r"<(?:laugh|giggle)>", "Ha-ha! ", s, flags=re.I)
            s = re.sub(r"<chuckle>", "Haha, ", s, flags=re.I)
        else:
            s = re.sub(r"<(?:laugh|giggle|chuckle)>\s*", "", s, flags=re.I)
    s = re.sub(r"<sigh>", "Ugh... ", s, flags=re.I)
    s = re.sub(r"<gasp>", "Oh! ", s, flags=re.I)
    s = re.sub(r"<cough>", "Ahem, ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    for short, full in ((r"e\.\s?g\.", "for example"), (r"i\.\s?e\.", "that is"), (r"etc\.(?=\s+[a-z,])", "and so on"), (r"etc\.", "and so on."), (r"vs\.?", "versus")):
        s = re.sub(r"(?<!\w)" + short + r"(?!\w)", full, s, flags=re.I)          # read letter by letter it was "in G"
    return re.sub(r"\s{2,}", " ", s).strip()

_BREAK = re.compile(r"(?<=[,;:]) | (?=(?:and|but|because|so|while|until|where|which|that)\b)", re.I)
def _pieces(text, most=240, first=110):
    """A very long sentence in parts, cut where a speaker would breathe. She begins with the first one while the others are being made. Usually it is just the text."""
    text = str(text or "").strip()
    out = []
    while len(text) > (most if out or len(text) <= most else first):
        size = most if out else first
        cuts = [m.start() for m in _BREAK.finditer(text[:size + 1]) if m.start() > 35] or [m.start() for m in re.finditer(" ", text[:size + 1]) if m.start() > 35]
        if not cuts or len(text) - cuts[-1] < 25:
            break
        out.append(text[:cuts[-1]].strip())
        text = text[cuts[-1]:].strip()
    return out + [text] if text else out

def _parts(text, pause):
    """(the setup, the punchline) when the last sentence is short and deserves a breath before it, else (all of it, '')."""
    parts = re.split(r"(?<=[.!?]) +", text)
    if pause < .05 or len(parts) < 2 or len(parts[-1].split()) > 9 or len(" ".join(parts[:-1]).split()) < 4:
        return text, ""
    return " ".join(parts[:-1]), parts[-1]

def _make(text: str, sfx: str):
    """One sentence as sound, or None when there is nothing to say."""
    import numpy as np
    text = _no_brackets(text)
    sfx, _, feel = (sfx or "").partition("~")
    pace, lift, loud, pause, first, last_ = _felt(feel)
    sfx_prefix = "" if re.search(r"<(?:laugh|chuckle|giggle|sigh|gasp|cough)>", text or "", re.I) else {
        "laugh": "<laugh> ", "sigh": "<sigh> ", "gasp": "<gasp> ", "cough": "<cough> "
    }.get((sfx or "").lower(), "")
    full = sfx_prefix + str(text or "")
    wants = bool(re.search(r"<(?:laugh|giggle|chuckle)>", full, re.I)) and _may_laugh()
    spoken = _prepare_anime_text(re.sub(r"<(?:laugh|giggle|chuckle)>\s*", "", full, flags=re.I))
    if not spoken or not re.search(r"[A-Za-z0-9]", spoken):
        return None

    kokoro = _get_kokoro()
    avail = set(kokoro.get_voices())
    mix = [(n, share) for n, share in VOICE if n in avail] or [(sorted(avail)[0], 1.0)]
    voice_obj = sum(share * kokoro.get_voice_style(n) for n, share in mix) / sum(share for _, share in mix)

    from Brain import studio
    speed = min(1.5, max(.6, studio.speed() * pace))
    setup, end = _parts(spoken, pause)
    wav, sr = kokoro.create(setup, voice=voice_obj, speed=speed, lang="en-us")
    if end:
        last, sr = kokoro.create(end, voice=voice_obj, speed=speed, lang="en-us")
        wav = np.concatenate([wav, np.zeros(int(sr * pause), dtype=np.float32), last])
    wav = _melody(wav, PITCH + lift, first, last_) if feel in FEEL else _pitch_shift(wav, PITCH)
    if wants:                    # after a joke of two sentences or more she laughs about it, else she laughs first
        laugh = _laugh(kokoro, voice_obj, sr)
        laugh = laugh / (float(np.max(np.abs(laugh))) or 1.) * (float(np.max(np.abs(wav))) or 1.) * .85
        gap = np.zeros(int(sr * .1), dtype=np.float32)
        wav = np.concatenate([wav, gap, laugh] if len(re.split(r"(?<=[.!?]) +", spoken)) > 1 else [laugh, gap, wav])

    samples = np.concatenate([wav, np.zeros(int(sr * 0.20), dtype=np.float32)])
    peak = float(np.max(np.abs(samples))) or 1.0
    samples = (samples / peak) * 0.85 * loud
    return samples, sr

class Take(tuple):
    """(samples, rate) of Lumi Spark, with the sound before the finishing step, for when the mood is known a little later."""
    raw, style = None, ""

def _make_lumi(text: str, sfx: str):
    """The same sentence by Lumi Spark, with a real laugh or sigh. When that does not work, her normal voice makes it."""
    global _LAST_LAUGH_TS
    s = re.sub(r"[*_~`#]+", "", _no_brackets(text)).strip()
    s = re.sub(r"\b(haha+|hehe+|lmao|lol)\b", "<laugh>", s, flags=re.I)
    if sfx in ("laugh", "sigh", "gasp", "cough") and not re.search(r"<(?:laugh|chuckle|giggle|sigh|gasp|cough)>", s, re.I):
        s = f"<{sfx}> {s}"
    before = _LAST_LAUGH_TS
    if re.search(r"<(?:laugh|giggle|chuckle)>", s, flags=re.I) and not _may_laugh():
        s = re.sub(r"<(?:laugh|giggle|chuckle)>\s*", "", s, flags=re.I)
    words, style = lumi_voice.tagged(s)
    if not re.search(r"[A-Za-z0-9]", words):
        return None
    try:
        raw = lumi_voice.make(words)
        sounds = bool(re.search(r"\[(?:cough|laugh|chuckle|gasp|sigh|clear throat|groan|sniff|shush)\]", words)) or bool(re.search(r"\bA+h\b|\bNo{3,}", words, re.I))
        take = Take((lumi_voice.finish(raw, style, sounds), lumi_voice.RATE))
    except speech_gate.Dropped:
        _LAST_LAUGH_TS = before
        raise
    except Exception:
        _LAST_LAUGH_TS = before          # nobody heard that laugh
        return _make(text, sfx)
    take.raw, take.style, take.sounds = raw, style, sounds
    return take

def _lumi():
    return lumi_voice is not None and lumi_voice.on()

def _keep(key, job):
    _MADE[key] = time.time(), job
    _MADE.move_to_end(key)
    while len(_MADE) > 24:
        _MADE.popitem(last=False)

def _usable(key):
    """The recording that is ready or being made. Not for ever: said again later, the laugh rule decides anew."""
    from Brain import studio
    if len(key)==2 and getattr(_usable,'pace',None)!=studio.speed():
        for k in list(_MADE):
            if len(k)==2:
                _MADE.pop(k,None)
        _usable.pace = studio.speed()
    since, job = _MADE.get(key, (0, None))
    if job is None or time.time() - since > 60 or job.cancelled():
        return None
    return None if job.done() and (job.exception() or job.result() is None) else job

def _key(text, sfx="", lumi=False):
    return (str(text or "").strip(), (sfx or "").lower()) + (("lumi",) if lumi else ())

def _made(key):
    return _make_lumi(*key[:2]) if len(key) > 2 else _make(*key)

def prepare(text: str, born=None, feel: str = ""):
    """Start making a sentence that is still waiting, so there is no silence before it."""
    if _lumi():
        for part in lumi_voice.pieces(text):
            _prepare(_key(part, lumi=True), born)
    else:
        if feel in FEEL:
            return _prepare(_key(text, "~" + feel), born)        # stage.say asks for the whole line in one piece
        for part in _pieces(text)[:2]:
            _prepare(_key(part), born)

def _prepare(key, born):
    born = speech_gate.epoch if born is None else born
    def ahead():
        if born != speech_gate.epoch:
            raise speech_gate.Dropped()
        return _made(key)
    with _MADE_LOCK:
        if _usable(key) is None:
            _keep(key, _MAKER.submit(ahead))

def sound(text: str, sfx: str = "", feel: str = ""):
    """(samples, rate) of a sentence that is needed now, or None. The PC and the phone share one recording, so a laugh is
    in both. It never waits behind sentences that are only being prepared."""
    global _STYLE
    style, _STYLE = _STYLE, None
    if not _lumi():
        return _sound(_key(text, sfx + ("~" + feel if feel in FEEL else "")))
    import numpy as np
    out = []
    try:
        for n, part in enumerate(lumi_voice.pieces(text)):
            made = _sound(_key(part, sfx if not n else "", True))
            if made and style is not None and isinstance(made, Take) and made.style != style:
                made = lumi_voice.finish(made.raw, style, getattr(made, "sounds", False)), made[1]
            out += [made[0]] if made else []
    except speech_gate.Dropped:
        return np.zeros(2400, dtype=np.float32), lumi_voice.RATE       # stopped: whoever asked looks at the epoch and plays nothing
    return (np.concatenate(out), lumi_voice.RATE) if out else None

_STYLE = None
def deliver(data):
    """How the next line for sound() is meant, from stage.say when Maya 3 is there. Only the tone of Lumi Spark follows it: the words are being made already."""
    global _STYLE
    _STYLE = lumi_voice.MOOD.get(data.get("emotion")) if _lumi() and isinstance(data, dict) else None

def _sound(key):
    since = speech_gate.epoch
    while True:
        with _MADE_LOCK:
            job = _usable(key)
            mine = job is None or job.cancel()       # cancel() works only while nobody has begun with it
            if mine:
                job = Future()
                job.set_running_or_notify_cancel()
                _keep(key, job)
        if mine:
            try:
                job.set_result(_made(key))
            except BaseException as exc:
                job.set_exception(exc)
        try:
            return job.result()
        except speech_gate.Dropped:
            if len(key) > 2 and since != speech_gate.epoch:
                raise
            continue

def _bare(text):
    """Her words without the signs for the voice."""
    return re.sub(r"<\w+>\s*", "", str(text or "")).strip()

def _play_lumi(text, sfx, born):
    """Piece by piece: the next ones are made while she says the first."""
    parts, said = lumi_voice.pieces(text), False
    for n, part in enumerate(parts):
        try:
            made = _sound(_key(part, sfx if not n else "", True)) if born == speech_gate.epoch else None
        except speech_gate.Dropped:
            made = None
        if born != speech_gate.epoch:
            return "Stopped, or the sound is off."
        for later in parts[n + 1:]:
            _prepare(_key(later, lumi=True), born)
        if made is None:
            continue
        speech_gate.about(text=_bare(part))
        if not speech_gate.play(*made, born):
            return "Stopped, or the sound is off."
        said = True
    return "Maya Anime spoke." if said else "Nothing to speak."

def _synth_and_play(text: str, voice: str = "maya_anime", speed: float = 1.0, save_only: bool = False, sfx: str = "", born=None) -> str:
    born = speech_gate.epoch if born is None else born
    if _lumi() and not save_only:
        return _play_lumi(text, sfx, born)
    parts = [text] if save_only else _pieces(text)
    for n, part in enumerate(parts[:-1]):
        for later in parts[n + 1:n + 3]:
            _prepare(_key(later), born)
        made = sound(part, sfx if not n else "")
        speech_gate.about(text=_bare(part))
        if born != speech_gate.epoch or made and not speech_gate.play(made[0][:-int(made[1] * 0.05)], made[1], born):          # a breath, and no full stop
            return "Stopped, or the sound is off."
    text, sfx = parts[-1] if parts else text, sfx if len(parts) < 2 else ""
    ready = sound(text, sfx)
    if ready is None:
        return "Nothing to speak."
    samples, sr = ready

    if not save_only:
        # Straight from memory: what she says is not kept as a file.
        speech_gate.about(text=_bare(text))
        return "Maya Anime spoke." if speech_gate.play(samples, sr, born) else "Stopped, or the sound is off."

    import soundfile as sf
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    wav_out = OUT_DIR / f"maya_anime_{time.strftime('%Y-%m-%d_%H-%M-%S')}_{next(_COUNT):03d}.wav"
    sf.write(str(wav_out), samples, sr)

    return f"Maya Anime spoke -> {wav_out}"

_dec_kv = (lambda *a, **k: (lambda f: f)) if __name__ == "_maya_kv_direct" else jarvis_tool
@_dec_kv("kokoro_speak", "Speak using Maya's instant pitched anime voice with built-in laughter and reactions.", schema(text=STRING, voice=STRING, speed=STRING), "low")
async def kokoro_speak(text: str, voice: str = "maya_anime", speed: str = "1.0") -> str:
    clean = (text or "").strip()
    if not clean:
        return "Tell me what you want Maya to say!"
    import stage
    if not await stage.fit(clean):
        return stage.NOT_NOW
    return await asyncio.to_thread(_synth_and_play, clean, voice, 1.0, False)
