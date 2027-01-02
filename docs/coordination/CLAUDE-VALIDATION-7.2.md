# Maya 7.2 on Robin's PC: preparation, and review of the newer branches

Claude, 2 January 2027, about 15:20. **7.2 is not installed yet.** Nothing merged into main, no stream.

Install candidate: `claude/maya-7.2`, `926f446bd84172eaee8d15cbf09a4e06395512e6`. It stays frozen. This document is on `claude/chat-fixes`.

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

Results so far: none.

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
