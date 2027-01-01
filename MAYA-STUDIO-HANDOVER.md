# Maya Studio: handover

For whoever goes on with this. Built on 1 January 2027, on top of what was there. Read STATE.md and TIKTOK.md first.

## What was there already and was only connected

One scheduler for everything she says (`stage.say`, `director.step`, `Brain/events.py`), turn-taking with Robin (`flow.py`, `pace.py`), hosting alone with a factual recap (`hosting.py`), one chat line for Twitch and TikTok with priorities (`director.Lineup`), viewer memory, gifts, practice, OBS, VTube Studio, emergency stop. None of it was replaced.

## New

| File | What |
|---|---|
| `python/desk.py` | Choices, weight of an interruption, private talk, trail of messages, drafts, clock, keys, page data |
| `interface-src/maya4/pages/desk.js`, `pages.css` | The page. Build with `interface-src/maya4/build.py` |
| `Tests/test_desk.py`, `Tests/test_desk_ears.py` | 42 tests. The second one runs the real microphone loop with a pretend microphone |

## Changed

- `voice.py`: words that go into her line are written down beside it (`beside`) and posted as `over`. `desk.patience()` stretches the pauses. With "only the key", the name still opens the ear for the health log and for nothing else.
- `main.py`: `over`, `deskSet`, `heardin`, `drop_waiting()`, and the gate for private talk and for "to viewers" in `receive()`.
- `speech_gate.py`: `soften()` ends a line at the next pause of 70 ms.
- `stage.py`: `say()` asks `desk.look_first()` in manual mode. Changed text is checked again. `busy()` waits while words of Robin are on their way.
- `director.py`: reports to the trail. `flow.py`, `pace.py`: times are multiplied with `desk.calm()`. `maya_host.py`: "I'm back" gets one sentence, unless the recap is switched on.

## Rules that must stay

- The health log, "stop" and the emergency stop pass every new gate. Tests check this.
- Private talk never goes through the show, the journal or the memory. It has its own call to the brain.
- `deskSet` comes only from Robin's own window. No tool and no viewer can reach desk.py.
- A key that OBS uses is never taken.

## Not verified

Everything ran on Linux against stand-ins. Not tried: a real microphone, real Windows keys, real OBS, VTube Studio, TikTok or Twitch, a game running beside it, and his graphics card. The busy stream (1,000 joins, 500 messages, 50 gifts and a streak) ran against the real show loop with pretend answers. A session of hours was not run.

## Not built

| What | Why |
|---|---|
| Discord voice | Calls need the DAVE encryption since March 2026. It needs a library that could not be installed or tried here, a bot token from Robin, and consent of everybody in the channel. Python libraries that can also *receive* voice with DAVE must be checked first |
| Game and Discord sound to Maya | Needs a second recording device or a virtual cable, which Robin has to choose |
| Live sound meters for each OBS source | Needs the event line of OBS (`InputVolumeMeters`). The page shows on or off |
| Telling Robin from a TV or a guest by voice | No speaker recognition is installed. She goes by loudness, name and sense, and rather stays silent |
| Talking into her line with RealtimeSTT | `listen_realtime` does not hear while she speaks. Only the usual ears do. The page says so |
| Sound and scenes of TikTok LIVE Studio | It has no interface for other programs |
| New moods in the normal voice | Kokoro has one tone. Laughs and sighs are spoken words. Lumi Spark has moods already |

## Next

1. Robin's real test with a headset: does talking into her line feel right? Tune `weight()` and `cutin.NEED`.
2. Talk-over for RealtimeSTT, if he uses it.
3. Sound meters.
4. Discord, after the library is checked and Robin has made a bot.
