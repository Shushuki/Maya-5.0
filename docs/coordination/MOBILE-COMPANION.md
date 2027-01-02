# Mobile Companion: a private call with Maya on the iPhone

Claude, 2 January 2027. Branch `claude/maya-mobile-companion`, from `claude/chat-fixes` (7.2 and its documents).

**State, 16:05: steps 1 and half of 2 are written and installed on Robin's PC with his permission ("install it to maya now"). Not tried on a real iPhone. The address in Tailscale is not made yet: Robin has to run `Setup Maya Phone.bat`.** No stream, nothing merged into main. Parts 1 to 6 were written before the code and still describe the design.

## 0. What is there

| Part | State |
|---|---|
| `companion.py`: server on 127.0.0.1:8768, pairing with a yes on the PC, list of phones, the call, never with a stream | Written. 34 tests here. On the real PC: real server, pairing, cookie, line, refusals, 30 checks good |
| `companion_ears.py`: who interrupts her | Written. With the real Silero network: made-up stirring, water, sizzling, cutlery and chopping, 20 s each, in all five profiles: she got quieter 0 times. Made-up voice, also next to loud water: always noticed, first reading after 0.55 to 1.4 s |
| Reading words | Whisper `small.en` as before, but it looks at 8 s and not at 30 s: **0.23 to 0.28 s instead of 1.1 to 1.7 s** on Robin's PC, words as good. 5 s was too short: it stutters. Other parts of Maya could use this too |
| Phone app `interface/companion/` | Written. Tried in Chromium with a pretend microphone and camera against the real call code: pairing, talk, cooking noise while she speaks, Stop, lost line, a show ends the call, camera, switching it, turning the phone |
| Camera | Own picture small or large, front or back. She gets one fresh picture only when Robin's words ask for it or with "Look at this". Pictures are never kept |
| Noise test on the phone | Written, not tried with real noise |
| Page "Mobile Companion" | In `sections.py`, place `companion`. New block there: `picture` (PNG only) |
| Setup and removal in Tailscale | Written, tested with a pretend Tailscale. Looks first, asks for YES, changes one port, never Funnel |
| She looks by herself | Written. The phone compares small pictures each second and sends one only after a change, at most every 4 or 9 s, and only while nobody speaks. Gemma answers with what, how sure, how new, how worth a remark. A word of Robin breaks it off. Real Gemma on Robin's PC, four drawn pictures: 1.5 to 2.4 s each, all judged right (onion: worth 3; the same onion: new 0; flames: worth 7; black: unclear). Real kitchen: not tried |
| She speaks by herself | Written. Five steps from Quiet to Mischievous: a pause of 45 to 240 s between remarks, 9 s of silence before one. Flames and smoke: plain words, no joke. **She is no alarm, and the app says so** |
| Notes of what she saw, with time and "not sure" | Written, words only, gone with the call |
| Avatar on the phone | **Not written** |

Changed files of the program: `stage.py` (claim: no show during a call), `main.py` (two places: start and stop), `sections.py`, `pages/sections.js`, `seven.css`, and the built `app.js` and `style.css`. Nothing of ChatGPT's. Sentences for Robin's health log go the old way through `phone.get_session`, unchanged.

Back: `Backups\2027-01-02-before-phone\Take the phone part out.bat`. First `Remove Maya Phone.bat` for the address. Not tried on Windows.

Not known until the iPhone was there: echo with the real loudspeaker, if the microphone goes on while she speaks, volume, Bluetooth, screen lock, how well "Maya, stop" works in the kitchen, and the time to her first sound.

## 1. Found on the real PC

| Question | Answer |
|---|---|
| Can Gemma 4 see? | **Yes.** Ollama 0.40.26 lists `vision` and `audio` for the installed Gemma 4 12B Q4_K_M. Two drawn pictures (shapes, a word), 640 x 480: both right, 0.73 s and 0.38 s, with the model that was loaded already. No reload, its graphics memory stayed 8.15 GB. **Not tried:** photos, a real kitchen, bad light, a picture while she talks |
| Other models that see | qwen3-vl:4b, qwen3-vl:4b-instruct, qwen3-vl:8b. Not needed if Gemma is good enough. Loading one beside Gemma and Lumi does not fit: 14.3 of 16 GB are in use |
| Tailscale | Installed. Its app was not running at the check. If its service runs, its name and its present Serve settings are unknown: they can not be seen from here |
| Voice activity on the PC | Silero VAD v6 (comes with faster-whisper) and webrtcvad are installed. Both run on the processor |
| Sound from the phone | PyAV is installed. `aiortc` (WebRTC) is probably not: a search that broke off early did not show it, and it is not in the requirements |
| Lumi Spark | A sentence is ready after 0.6 to 1.6 s on this PC |

## 2. What is in Maya already

`phone.py` and `interface/phone/` are an older phone page. It has pairing with a square or a code (8 signs, 5 minutes, one use, 5 tries), a cookie of 90 days, a list of phones that can be removed, an own certificate, text, tap to talk, and a photo with a question. It is off unless Robin switches it on.

To keep: the kind of pairing, the protected file, the checks of address and origin.

Not enough for this wish:
- It mirrors the **whole** talk of the PC page to the phone, and the reverse. The companion has to be a talk of its own.
- Its voice is Kokoro, and not Lumi Spark.
- It makes its own certificate. An iPhone warns about it, and a home-screen app with it is not reliable.
- Pairing needs no yes on the PC. The new one does.
- One recording after the other. No free talk, no interrupting.

It stays as it is. The companion gets new files and a port of its own.

## 3. Design

### Connection
- Wanted: **Tailscale Serve**, only inside Robin's own devices (never Funnel). It gives a fixed name with a real certificate, so no warnings, no numbers to type, and it works after every restart.
- The server of the companion listens on 127.0.0.1 only. Tailscale hands it on. Ollama and Maya's own page are never handed on.
- First look at the present Serve settings. Add one port, change nothing that is there. Undo is the removal of that one port. **Needs Robin's yes.**
- Without Tailscale: the own certificate in the home network, and Robin has to trust it on the phone once. Worse, only the second choice.

### Pairing
- A home-screen app can have a storage apart from Safari. So: open the address, add to the home screen, and pair **inside** the app with a short code.
- Code: short life, one use, few tries. Then the phone waits until Robin presses yes on the PC.
- The phone gets a secret in a cookie that scripts can not read. The PC keeps only its hash, in the protected file. Renewed in use, and removed with one click. Removing also cuts the open line at once.
- Nothing secret in an address. Sound and camera lines check the same cookie and the origin.

### Sound
- Begin with a WebSocket: 16 kHz sound up, her sentences down. Inside one home that is likely quick enough, and it needs no new package. WebRTC only if the measurement shows that it is needed: it means a new package, and Robin has to agree.
- Lumi Spark makes the samples, and they go to the phone **instead of** `speech_gate.play`. So nothing comes out of the PC, and OBS can not hear it. Shared speech files stay as they are.
- The PC's microphone rests while a call runs, so nothing is heard twice.

### When may Robin interrupt her
Loudness alone never decides. In steps:

1. The phone takes away echo and noise, as far as iOS does it.
2. Silero decides for each 32 ms if it is speech. A floor for the noise of the room follows slowly, and does not learn while somebody speaks.
3. Is it her own voice? The PC knows what it sent and when. The same sound, or the same words as in her line, does not count.
4. Speech for some time: her voice goes down to about 35 %. This is the "maybe".
5. The words so far are read. Stop words ("Maya, stop", "wait", "hold on", "Maya, listen", "stop talking", "one second") end her at once. Real words with enough confidence end her too.
6. No words after about a second: her voice comes back up, and she goes on.

Starting values. They are guesses and will be set by the measurement:

| Profile | Speech needed for "maybe" | To interrupt |
|---|---|---|
| Quiet room | 150 ms | 1 word |
| Normal | 250 ms | 2 words |
| Kitchen | 400 ms | 3 words |
| Noisy | 600 ms | 4 words, high confidence |
| Let Maya finish | only stop words and the button | |

Stop words count in every profile. The Stop button on the phone ends the sound **on the phone itself** first and tells the PC afterwards, so it also works with a bad line. The profile is remembered.

Calibration: silence, stirring, tapping, water, and Robin speaking, each while she talks. It counts false stops, missed stops, the time to stop, echo, and words that were heard wrong. Only numbers are kept, no sound.

### Camera
- Off until Robin presses it. The phone compares small pictures itself and sends one only after a change, on "look at this", or for a question about what is seen.
- Always only the newest picture. An old request is thrown away. Each picture has a time, and after some seconds she must not speak of it as now.
- Gemma gets the picture together with the talk. Words before pictures: while she answers or Lumi works, no picture is looked at.
- Eco: only on request. Balanced and Full: also by herself, with less when the PC has much to do.
- What she saw is kept as short notes with time, sure or guess. Pictures are never written to disk. All of it is gone at the end of the call, unless Robin says "remember".
- It is no help for safety: not for food, fire, health or emergencies.

### Apart from the stream
- No call while a show or a stream runs, or when that is not known. Before a show starts, the call must end and the line must be empty.
- No window of hers for the stream, no subtitles, no avatar output, no reports and no learning get anything from a call.
- The call has no tools: nothing on the PC can be opened, written or changed from the phone.

### Files
New: `companion*.py`, `plugins/maya_companion.py`, `interface/companion/`, `pages/companion.js`, `Tests/test_companion.py`. The page in Maya uses `sections.py` if that is enough.

Small changes that are needed in shared files, to agree on first: `main.py` (start and stop), `stage.py` (a call counts as busy, and a show can not start during it). Nothing in ChatGPT's files.

## 4. Order of work
1. Connection, pairing with a yes, home-screen app, talk both ways with Lumi, the steps for interrupting with the Kitchen profile, apart from the stream, ending.
2. Camera, "look at this", notes of the call.
3. She looks by herself, and speaks by herself now and then.
4. Avatar on the phone, more settings.

Interrupting belongs to step 1: without it a talk in the kitchen is no fun.

## 5. Not known yet
- Everything on a real iPhone: microphone and speaker at the same time, echo, how loud she is, if the screen stays on, what happens when the app goes to the background.
- Hearing during noise. Maya's ears use `small.en` now.
- From the end of Robin's sentence to her first sound. Estimate from the parts measured: end of speech 0.5 s, hearing about 0.5 s (a guess), Gemma's first sentence 1 to 2 s, Lumi 0.6 to 1.6 s. **So 1 to 3 seconds may be missed.** Measure first, promise later.

## 6. Way back
New files and a switch that is off. Switch off, remove the one Tailscale port, remove the phones. 7.2 and its backup are not touched.
