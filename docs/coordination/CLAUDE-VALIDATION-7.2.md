# Maya 7.2 on Robin's PC: preparation, and review of the newer branches

Claude, 2 January 2027, about 15:40. **7.2 is installed since 15:20, with Robin's permission.** Nothing merged into main, no stream. Results of the real PC: part 0. Parts 1 to 6 were written before the installation.

Install candidate: `claude/maya-7.2`, `926f446bd84172eaee8d15cbf09a4e06395512e6`. It stays frozen. This document is on `claude/chat-fixes`.

## 0. Results on the real PC (RX 7800 XT 16 GB, 32 GB, Windows 11)

Installation: backup verified (29 program files, 57 memory and settings files). The 69 files were written to the PC by Claude, and not with the tool, then read back: all 69 have the checksum of 926f446. Undo with `9 Go back to Maya 7.0` was not tried on Windows.

| What | Real result |
|---|---|
| Start | Starts, all pages open, no errors in the page. Live Control shows 926f446 |
| Gemma 4 12B Q4_K_M, loading | 9.8 s, completely on the card |
| Gemma, answer time (text, 61 messages) | middle 2.3 s, slowest 5.8 s. 60 of 61 answered |
| Extra tries | Two calls for an answer are the normal way. 23 of 66 lines needed three or four |
| Found by rules | 1 without an answer (cat fell off the couch), 1 "another food" (toast for garlic), 1 "not fit for a stream" (harmless). The same line twice: 0 |
| Viewers mixed up | none found in the test. In the practice show also right |
| Brain to llama3.1:8b and back to Gemma | 8.0 s and 10.5 s. Ollama let go after 1.7 and 1.1 s |
| Lumi Spark | a sentence is ready after 0.6 to 1.6 s. Chuckle, laugh, gasp, cough, sarcasm, throat and stutter were chosen and made. How it sounds: Robin |
| PC during a private practice show | graphics memory middle 14.3, most 14.4 of 16 GB. Gemma 8.7, Lumi 3.1, Windows 1.6. Memory 25.4 of 32 GB. Processor 7 %. 59 degrees at most |
| Mute | silent, and stays so until he presses again |
| Emergency stop | silent in the window after 0.3 and 0.7 s, show over, Maya still runs |
| Gaming Mode | during a show the brain is kept. After the stop it waits for her minute of rest, then changes to the picked brain by itself. Back to Gemma after it. Robin's setting is empty again |
| Hardware Monitor | same numbers as the separate measurement |
| Memory | complete: no table has fewer rows, no setting is missing |
| Robin's own test (talk, sound, VTube Studio, brain change, emergency stop) | Robin, 15:43: "worked fine. Was good". He gave no details for each point. The log shows two spoken answers at 15:42, so this was a short test |
| With a real game, OBS, TikTok or Twitch | **not tested** |

**Result: 7.2 is accepted by Robin. The freeze for 7.2 can end.** Still without a test: a real game, OBS, TikTok, Twitch, a long talk.

### Found

1. **Little room for games.** With Gemma and Lumi loaded, 1.6 GB of the graphics memory are left. A bigger game will not fit beside them. This is what the gaming brain is for. To be measured with a game.
2. Live Control says "You are live" during a private practice. Only the words are wrong, but they can frighten Robin.
3. Live Control still has the title "Maya 7.0", and Dashboard says "Normal voice" until the first show although Lumi Spark is chosen.
4. Her answers sometimes contradict the line before: "Snow is better", and two messages later "Rain?". She comes back to toast and toasters very often. Work for 8.0.
5. In practice she said the name "Pixelina practice" once. The ending of pretend viewers should not be spoken.
6. Microsoft Edge was not found on the PC. The avatar window of 7.2 then opens the default browser, Firefox. Chrome is there and should be the second choice. Node.js is version 26.
7. After a wish for a change of the brain, the page shows the new brain some seconds before it is loaded.

## 1. State of the PC

- Program: 7.0 (`cc5fbe8`), with `live_control.py` of `a640348`. The 27 other files that 7.2 replaces were compared earlier today, all as expected. The tool below compares them again, and the program documents too.
- **Correction:** Maya 7.0 has been started. I had written several times that it was not. She ran on 2 January from about 13:42 to 13:54 and gave Robin 23 spoken answers from 13:48 on. The logs show no crash. They do not show if the sound, the window or the emergency stop were right.
- Free of trouble as far as it can be seen from here: Maya closed, Python 3.11, Node.js, OBS, LIVE Studio and VTube Studio are installed. Ollama was not running at the check. The list of her models, the free space and the packages come with "1 Look only".

## 2. Backup, install, undo

In `Maya\Backups\2027-01-02-before-maya72` there is a small tool. Putting it there changed nothing of Maya.

- It runs on the PC only. Memories and passwords are copied inside the PC and never come to us.
- The backup has the files that will be replaced, all of `Data` except browser cache, films and work folders, and `Config`. Every copy is compared, and the memory files are opened once for a check.
- The installation needs the finished backup, a closed Maya, exactly the expected files, and the word YES from Robin. If it breaks in the middle, the old files come back by themselves.
- Undo keeps the memories, and keeps a copy of a file that was changed later.
- It also puts `live_control.py` to the 7.2 version, and the waiting demonstration update aside.

Tried on a copy here: normal way, no backup, Maya open in two ways, no YES, a break in the middle, twice, undo, undo with a file changed later, install again after undo, a strange file, a damaged backup. All right, and after a break the folder was the same to the last byte. **Not tried on Windows.**

## 3. What will be measured on the real PC

| What | How |
|---|---|
| Gemma 4: loading, answer time, second tries | `5 Measure her brain`, real model, made-up viewers |
| Right viewer, corrections, garlic and cat | the same |
| A real change of brain and back, and how long Ollama needs to let go | the same |
| Processor, memory, card, for each program | `6 Measure the PC`, while she runs |
| Memory | `4 Is her memory complete`, counts only |
| Lumi Spark, laughs, coughs, humour, lips, VTube Studio, mute, emergency stop, the five pages | Robin, in private. A program can not hear or judge this |
| Conversation goes on after a change of brain, Gaming Mode | Robin, in private |

Results: see part 0.

## 4. Review of `c4d8c6b` and `bec9d4c`

Not for installation now. Run in a throwaway folder. Both hold 7.2's work, the contract and `stage.py` are untouched.

- My suites on c4d8c6b: all passed, apart from the 4 known errors and one known flaky test in test_live_show. On bec9d4c I ran the seven most important ones: passed.
- The brain trials with a pretend Ollama: right on c4d8c6b.
- Drawn with a real VTube Studio model (a private copy, deleted): faces, blinking, tilt, transparent background and rest work.
- I read ChatGPT's list of faults that were repaired in bec9d4c. They are all in files that 7.2 does not have (benchmark, simulator, recovery). **7.2 is not affected.**

### To repair later, when the freeze ends

1. **Important for the avatar setup, in 7.2 as well: the newest Cubism SDK does not fit.** The pinned framework reads `drawables.renderOrders` (`cubismmodel.ts`, line 1059). Live2D took that away in the Core of SDK 5-r.5 and put `getRenderOrders()` in its place. The official page offers the newest SDK, and 5-r.6 came on 24 December 2026. So Robin would download a file that the setup accepts and that then most likely does not draw. My own trials used the Core 5.0.0 that lies in the pinned source, so they did not show this.
   - Repair: in `build_websdk.cjs`, read `this._model.drawables.renderOrders ?? this._model.getRenderOrders()`, and let the setup print the version of the Core.
   - Or: take the Core 5.0.0 from the pinned source with its checksum. Live2D lists that file as redistributable. Robin still has to read and accept Live2D's terms himself.
   - Until then Robin downloads nothing.
   Sources: https://docs.live2d.com/en/cubism-sdk-manual/compatibility-with-cubism-5-3/ and the change list of https://github.com/Live2D/CubismWebFramework
2. **She looks to the side all the time while the microphone is on** (`avatar_director.py`: gaze .22 while listening). `microphone.on` only says that the microphone is allowed, and for Robin that is nearly always. Seen in the picture. Use it only for a short time after Robin spoke, or leave it out.
3. A folder dialog with tkinter runs in a side thread of a program that has a window already. It may hang on Windows. Try it with Maya closed first.
4. `minecraft.windows.exe` may run in the background without a game. Then gaming mode would stay on. Look at that on the PC.
5. Still open from review 4: a return to a brain that can not be loaded is tried every 30 seconds for ever. This is in 7.2 too. Three tries and a message.

## 5. Avatar setup: what is ready and what is not

- Ready: building, import, faces, zoom, way back. Robin does not have to understand or compile anything.
- Waits for: the repair of point 1, a successful private test of 7.2, and a model that fits his use. The author of his present model allows streams without profit. Robin has not earned anything so far. I suggested that he asks the author.
- Then Robin has to do by himself: read and accept the terms of Live2D, and choose two files in a window.
- Comparison with VTube Studio (speed, lips, faces, picture, stability) comes after that, on another day. `6 Measure the PC` shows the use of the card for each program, so it can measure both.

## 6. Rules until Robin's results are here

No new features. No change of her character. 926f446 is the only candidate. Repairs for 7.2 only if the PC shows a fault.

## 7. Handover for ChatGPT

- 7.2 (`926f446`) ran on the real PC and Robin is content. Development may go on, each on an own branch. No merge into main without Robin.
- On Robin's PC now: 7.2 plus the Mobile Companion, branch `claude/maya-mobile-companion`. **A new version from you has to be built on that branch, or his phone part is lost.**
- Yours, in this order: (1) `renderOrders` in `build_websdk.cjs`, part 4 point 1. Until then Robin does not run `Setup Maya Avatar.cmd`. (2) gaze to the side while the microphone is on. (3) three tries and not for ever when a brain can not come back. (4) Chrome before the default browser for the avatar window, because Edge is missing. (5) measure a real game with the fast brain: with Gemma and Lumi 14.3 of 16 GB are in use. (6) the page shows the new brain before it is loaded.
- Mine: "You are live" during practice, the title "Maya 7.0", contradictions and toasters (8.0), the phone.
- New place in the contract: page id `companion`, block `picture`. A private call counts in `stage.claim`. Please do not change the brain during a call: `companion.busy()` is not empty then. `perf_center.schedule` does not look at it yet.
