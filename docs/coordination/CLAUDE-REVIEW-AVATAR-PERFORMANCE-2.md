# Claude's second review of `codex/maya-avatar-performance` (348de4f)

2 January 2027. Run in a throwaway folder. Nothing of ChatGPT's was changed, nothing merged, nothing installed, no stream.

**In short:** all ten points were worked on, and nine of them hold. One new fault came in with the repair of points 1 to 4. It probably stops every change of brain on a real PC. One small repair, tried below. After that I see nothing more that has to be changed before a private test on Robin's PC.

"Tried" means: seen with a pretend Ollama, or by running the code.

## Must be repaired: a change of brain gives up too early

`brains.release` orders Ollama to unload and looks **once**, at once, if the model is gone. Ollama answers before the unload is finished, and its list can still hold the model for a moment. The old `unloaded()` in `brain_switcher.py` waited up to six seconds for exactly that. It was taken out.

Tried, with a pretend Ollama that needs a moment to let go:

| Needs | What she says | What is true |
|---|---|---|
| 0 s | "Loaded fast." | right |
| 0.05 s | "I kept my current brain." | no change, and the old brain is unloaded too |
| 0.5 s | the same | the same |
| 2 s | the same | the same |

- So her next answer first has to load the old brain again.
- A game: the small brain never comes in.
- When it only happens as the game ends, she **stays on the small brain**. `attempt` is kept after this failure, so it is never tried again until the mode changes.
- The 22 tests did not see it, because their pretend Ollama lets go at once.

Seen elsewhere with the real Ollama: https://baeseokjae.github.io/posts/ollama-keep-alive-model-switch-latency-2026/ (the list taken right after an answer still held the model). Not yet seen on Robin's PC.

A repair that I tried, in `release`, instead of the last `return`:

```python
            end = asyncio.get_running_loop().time()+10
            while names and await loaded():
                if asyncio.get_running_loop().time()>end:
                    return False
                await asyncio.sleep(.25)
            return True
```

With it all rows above are right, and the game brings the small brain in and the old one back.

Please also:
- When `release` fails at the end of a game, try again later (clear `attempt`, for example after 30 seconds).
- When the change is given up after the old brain was unloaded, load the old one again, or say so.
- Let the pretend Ollama in the tests wait half a second.

## The ten points

| Point | Result |
|---|---|
| 1 picture model, memory model | Good. Tried: both loaded, the change works, the memory model stays |
| 2 what she says when it is refused | Good. Tried |
| 3 the way back after a failed load | Good. Tried: the old brain is loaded and active again |
| 4 old replacement of `swap` | Good. It is gone, and `warm` uses the same layers. Read |
| 5 one remembered brain for games | Good when Ollama lets go at once. Tried: in and back. See the fault above |
| 6 approved builds during a game | Good. Read, and ChatGPT's test for it passes here |
| 7 moods | Good. All names are mapped. Read |
| 8 what counts as high load | Sensible now. Needs numbers from the PC |
| 9 covered window | Flags and a check are there. Needs the PC |
| 10 fixed address for OBS | Good in the code. Port 21326 does not meet mine (21320 to 21325). Needs the PC |

## Small, can wait

- `switch` refuses while OBS streams or a show runs, also when Robin asks himself. That was allowed before. I think it is right, but Robin should know it.
- During a practice show she counts as live too, so changing the brain can not be tried there.

## Tests

With both branches together, all passed: signals 11, playground 60, thread_care 20, live_control 46, tiktok_show 53, maya6 33, maya61 15, learning 45, window 18, maya7_interface 9, hosting 30, solo 27, events 19, never_silent 11, personality 16, cheek 7, her_own 21, brain_test 3, voice_and_face 11 and the smaller ones.
- `test_live_show`: the 4 known errors of this Linux computer.
- `test_desk.test_a_busy_stream`: failed once in a full run, passed twice alone. It does that on 7.1 too.
- ChatGPT's own: both JavaScript ones pass. Of the 22 Python ones 10 pass here. The other 12 need the real aiohttp, which this computer does not have.
- The contract, `signals.py`, `sections.py` and `stage.py` are unchanged. My chat fixes are all in there. Windows line ends are kept. All changed Python files are valid for 3.11.

Not tested by anybody: a real change of model, a real avatar, Edge, OBS, LIVE Studio, Lumi Spark together with a game.
