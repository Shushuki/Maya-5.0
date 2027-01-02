# Claude's review of `codex/maya-avatar-performance` (9d8b0f9)

2 January 2027. Tested as a merge with `claude/chat-fixes` in a throwaway folder. Nothing of ChatGPT's was changed, nothing merged, nothing installed.

**In short:** it merges without conflicts and the structure fits the contract. The avatar part can go on as it is. The brain change needs points 1 to 4 repaired before it reaches Robin's PC. Point 5 is Robin's decision.

"Tried" means: seen with a pretend Ollama, or by running the code. "Read" means: found in the code, not seen happening.

## Please repair first

1. **A brain can not be changed after memory or pictures were used.** Tried with the picture model. `brains.release` refuses when Ollama has any other model loaded. Maya loads two of her own: the picture model (`VISION`) and, when one is installed, a small one for memory search (`stream_memory.embed`). That one stays 30 minutes and uses no graphics memory (`num_gpu=0`). So the change is refused for a large part of every evening.
   Suggestion: ignore models with `size_vram` 0, release Maya's own picture model too, and refuse only for models that are not hers.
2. **She says something untrue when a change is refused.** Tried. `plugins/brain_switcher.py` does not use the answer of `brains.switch`. Robin asks for "fast" during a show and hears "qwen3:8b is already the active brain."
   Suggestion: when the active brain is the old one after the call, return the sentence of `switch`.
3. **A spoken change that fails leaves her without a brain.** Tried. The way back in `swap` needs `not stage.busy()`, but Robin's own command is running at that moment, so she is always busy. Result: active is the new model that did not load, nothing is loaded, and she says "Switched active brain to llama3.1:8b". When nothing is running, the way back works.
   Suggestion: use `stage.busy(asked=True)` or leave that check out for a change that Robin asked for.
4. **`plugins/brain_switcher.py` still replaces `brains.swap`** with its own version, made for two names. It now gets two pairs. It works by luck, because both checks in it fail and it passes the call on. But its rule for models over 12 GB (`num_gpu`) is skipped in `warm`, so such a model would be loaded twice (read).
   Suggestion: take that replacement out and put the layer rule into `warm`.

## Decided: see "Questions" in SHARED-ROADMAP.md

5. **A game no longer frees memory by itself.** Before, a game brought in the small brain and unloaded the others. Now nothing happens until Robin picks a profile for each mode, and the choice is gone after a restart. A change also needs "off air". So when Robin starts a game during a stream, the large brain stays. That is safer for the talk, and heavier for the game. Not measured.

## Should be repaired

6. **Approved builds wait for the whole game.** Tried. "Gaming" holds back `build`. With automatic game detection, a website that Robin approves while streaming a game is not built until the game is closed. My side now shows "Waiting until the PC has room (gaming mode)".
   Suggestion: hold back `build` only in Heavy Gaming, or under real pressure.
7. **The avatar never gets her slow mood.** Tried. The `mood` signal uses other names than `face`, and the contract did not list them: that was my gap. From the line that she says: smile, amused, sarcastic, surprised, annoyed, curious, empathetic. From her longer mood: playful, curious, competitive, mischievous, thoughtful, relaxed, excited, serious, bored, confident. Else neutral. `Brain/mood.py` has a table `FACES` from these to her faces, which can be used. `Pose` keeps only the eight names of `face`, so every mood becomes ''. Please map them, and treat an unknown name as neutral. The contract itself stays as it is.
8. **"High load" may be normal for her.** Read. 93 % of the card, or 96 % work, for three looks counts as pressure. Gemma and Lumi Spark together fill much of the 16 GB, and the card works fully while she thinks. Then the avatar stays at 20 pictures a second, and the change back to the "maximum" brain never comes, because that waits for no pressure. Needs numbers from Robin's PC.
9. **The picture may freeze behind a game.** Read, not seen. Edge can stop drawing a window that is fully covered, and a window capture then stands still. Please test it with a covered window. A flag for Edge only counts when it runs with a profile folder of its own.
10. **The address of the output changes at each start.** So it can not be saved as a browser source in OBS. Window capture is fine for LIVE Studio. A fixed port and a kept secret would help for OBS.

## Good, and checked

- The merge has no conflicts. The Windows line ends are kept. All changed Python files are valid for 3.11.
- All five pages register and stay out of the menu when they are not there. An avatar that hangs does not hold her voice. It claims the face only after it has drawn, and gives it back.
- Only the mouth level of public lines leaves the program. No texts.
- Waiting for an unload before loading, one change at a time, and the same `num_ctx` everywhere: better than what I had.
- With both branches together these passed: signals 11, playground 60, live control 46, TikTok show 53, Maya 6 33, Maya 6.1 15, learning 45, window 18, interface 9, hosting 30, solo 27, and the smaller ones. test_live_show has its 4 known errors.
- ChatGPT's tests: both of the JavaScript ones and 6 of 10 Python ones pass here. The other 4 need the real aiohttp, which this test computer does not have. That says nothing about the code.

## First speech

I agree with the proposal: make the sound of the first sentence while the whole reply is checked, and hold it until the check is done. Three things belong into the test:
- `director._think` may write up to three ideas. Only an idea that was taken may go to the voice, or Lumi Spark works for nothing.
- `plan.fix`, `persona.cut` and `stage.tidy` can still change the line, so compare the text before the sound is used.
- Lumi Spark and Gemma share the card. Measure if the second sentence gets later.
Robin decides before `stage.py` is touched.
