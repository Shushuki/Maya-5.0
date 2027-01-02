# Claude's third review of `codex/maya-avatar-performance` (0cffa54, Open-LLM-VTuber WebSDK)

2 January 2027. Run in a throwaway folder, merged with `claude/chat-fixes` (c25b757). Nothing changed in ChatGPT's files, nothing merged into main, nothing installed, no stream.

**In short:** the new avatar part is good. It built from the real pinned source, and it drew a real VTube Studio model. Two things are missing for such models: faces and zoom. And the brain fault of the second review is **still open**: this commit does not contain c25b757, and `brains.py` is unchanged.

## 1. Must be repaired before any installation

`brains.release` still looks only once if the old model is gone. Tried again on 0cffa54 with a pretend Ollama that needs 0.05, 0.5 and 2 seconds: every change is refused, and after a game she stays on the small brain. The repair is in `CLAUDE-REVIEW-AVATAR-PERFORMANCE-2.md`. Please merge `claude/chat-fixes`. It has no conflicts.

## 2. What I tried with the real thing

- All 55 source files fit the lock file. The compiler ran with Node 22 here (the script itself asks for 24).
- `import_model` with the Workshop model of Robin's VTube Studio: one 8192 x 8192 texture, 97 or so parameters, physics, a Chinese file name. It is imported without a change to the original.
- Drawn in a hidden browser with a software graphics card, portrait and landscape: it loads, blinks, moves hair and clothes, tilts, and **the mouth opens**. The file has an empty LipSync list, and the SDK falls back to `ParamMouthOpenY`. That works.
- The Cubism Core came from the Open-LLM-VTuber-Web repository, only for this test. It is not in our repository. Robin should use the official one.
- The copy of the model and all pictures were deleted afterwards.

Not tried: speed on Robin's card, the sound of Lumi Spark with the lips, Edge, OBS, LIVE Studio, the Windows dialogs.

## 3. Missing for VTube Studio models

**Faces.** VTube Studio makes faces by moving parameters (smile, brows). Such a model has often no `Expressions` in its `.model3.json`. Robin's has none at all. The importer then maps nothing, and happy, angry and sad look the same. That is a step back from the present VTube Studio connection.
- Suggestion: when a face has no expression, set the standard parameters in `openllm.mjs`, without writing into the model. These values gave eight faces that can be told apart (added to the parameter, `x` means multiplied):

| Face | Values |
|---|---|
| happy | MouthForm 1, EyeLSmile and EyeRSmile .7, BrowLY and BrowRY .4, BrowLForm and BrowRForm .6 |
| laughing | MouthForm 1, EyeSmile both 1, EyeOpen both x .15, BrowY both .7 |
| smug | MouthForm .9, EyeOpen both x .6, BrowLY .5, BrowRY -.3 |
| shocked | MouthForm -.3, EyeOpen both x 1.3, BrowY both 1 |
| angry | MouthForm -1, BrowY both -.8, BrowForm both -1. BrowAngle: my -1 looked sad, so try +1 |
| blush | MouthForm .7, EyeSmile both .4, EyeBallX .5, EyeBallY -.4 |
| thinking | MouthForm -.2, EyeBallX -.5, EyeBallY .6, BrowLY .3, BrowRY -.2 |
| sad | MouthForm -1, EyeOpen both x .65, BrowAngle both 1, EyeBallY -.4 |

  Skip a parameter that the model does not have. Fade over about a quarter of a second. Let the mouth opening stay with the lips.
- Some other models have `.exp3.json` files in their folder that only the `.vtube.json` knows (akari has four). The importer could offer them.

**Zoom and height.** The whole body is always drawn, so she is small, most of all in landscape. Two sliders are enough: `view.scale(z,z)` and `view.translate(0,y)`. Tried with 2.6: head and shoulders, sharp. Keep them for portrait and landscape apart.

## 4. May Robin use his present model?

The technical answer is yes. The rules are another matter. The page of the Workshop item 3792748542 ("YuNavisLux" by Navis), read on 2 January from a stored copy of 19 October 2026:
- streams without profit are allowed, any use for profit is not
- changing the model is not allowed
- credit is required
- Steam showed the item as removed

Robin streams with gifts. So this model should not be used for that without a yes from the author, in VTube Studio as well. VTube Studio's own akari is not for commercial use either, and the other four belong to Live2D Inc. with terms of their own. This is not legal advice. Robin decides.

For us: do not put any model into Git. Face values that we set while drawing do not change the model files, but for this author I would ask first.

## 5. Small

- The two `.cmd` files use `py -3.11`. All our other files use `.venv\Scripts\python.exe`. Please take that one when it is there, and `py -3.11` else.
- `Setup Maya Avatar.cmd` fetches from GitHub and nodejs.org at the first run. Good that it says so and checks the sums.

## 6. Tests with both branches together

- All passed: signals 11, playground 60, thread_care 20, live_control 46, tiktok_show 53, maya6 33, maya61 15, window 18, maya7_interface 9, hosting 30, solo 27, events 19, never_silent 11, personality 16, cheek 7, her_own 21, voice_and_face 11, brain_test 3, tiktok_host 16, songs 9 and the smaller ones.
- test_learning: 2 failures when nine files ran at once, 45 of 45 alone. Known.
- test_live_show: its 4 known errors.
- ChatGPT's own: `test_avatar_setup` 6 of 7 (the seventh needs a setting, I ran the same steps by hand), both JavaScript ones, 10 of 23 in `test_avatar_performance`. The other 13 need the real aiohttp.
- `signals.py`, `sections.py`, `stage.py` and the contract are unchanged. My chat fixes up to 2d5fb88 are in there.
