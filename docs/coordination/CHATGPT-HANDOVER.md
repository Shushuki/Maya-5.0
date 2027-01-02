# Studio and performance review candidate · 2 January 2027

Branch `codex/maya-avatar-performance`, code `38c2730a7d9995f822627006d515445c6fb7b0e6`. Started at 9dd4796. Merged the concurrent d1d3b72 including Claude’s third review, installation plan, runtime faces, independent framing and Windows launchers at 9f64d42. No installation on Robin’s PC, broadcast, main update, model download or voice changes. Keep the installation plan and confirm model authorization for the intended use. See Source/avatar/README.md for controls and rollback.

## Implemented and verified locally

- c92eb2a, 8899692, c18386d, d2f79c6 · transparent background and reconnect, local wizard, mapping, director and post-effects envelope. Rebuild older adapters to enable both mayaRig and mayaFace. Files are copied into staging. No proprietary assets shipped.
- daaddcf, 8f2cff3, 55c1d92 · isolated worker, session metrics and per-game controls. Shared edits in brains.py read timing metadata only, main.py calls the process-name helper in the telemetry beat and Brain/resources.py defers background pictures only. Restart required. No changes to stage.py, speech_gate.py, signals.py, sections.py, the built interface, chat, personality or memory.
- c535666, 48914f1 · isolated synthetic simulator and code recovery. The final manifest compares 18 application files with d1d3b72. Apply, verify and restore passed against a throwaway copy of those files. A later personal edit blocked restore as intended. Never apply this delta directly to 7.0.
- Linux Python 3.12 with aiohttp and Node 24. Python 3.11 syntax checked for changed runtime files. 44 of 45 avatar and performance tests passed, one skipped for Chromium. The five private pages registered and rendered through the contract. Signals 11, brain_test 3 and mocked tiktok_show 53 passed on both the starting code and candidate with matching project dependencies. The TikTok suite emitted file-handle ResourceWarnings on both. No full repository-wide pass claimed.

## Implemented with simulated verification

- All 55 pinned SDK files verified and compiled. Setup, SDK host, custom mouth ID, expression precedence, fallback faces, zoom, rest, context loss and rollback passed with simulated Core, rig and GL. Both renderer mocks and Tests/avatar_faces.mjs passed. Test with MAYA_TEST_WEBSDK pointing at the pinned WebSDK directory.
- Local fake Ollama covered context preservation, timing, filtering, one-model residency and delayed unload. Existing switch safeguards still pass. The Studio comparison uses seven synthetic prompts, four keyword checks and repeated phrases. Blind owner votes are the only subjective ratings. Recommendations are provisional. Keep Test Her Brain.bat for the broader scripted conversation checks.
- A 60-second isolated rehearsal during development measured 1,555 acknowledged frames, a 50.59 ms p95 interval, one reconnection and two simulated switches with no reported failures. The simulation uses the actual Python signal, pose, local WebSocket and performance paths. The browser, audio, game, GPU pressure, chat events and Ollama loads are synthetic. Two short repeated cycles also passed. Longer presets remain unmeasured.

## Awaiting Robin’s PC

Windows dialogs, VTube Studio discovery, licensed Core and rig, visual expression and mapping checks, real Lumi Spark timing, Windows process names, AMD counters and game frame times, real local Ollama measurements, console cancellation, protected-window capture, Edge, OBS and LIVE Studio previews. No stream needed. Check a single window before comparing dual renderers.

## Blocked or incomplete

- The local Chromium launcher lacked its executable and the cloud browser could not reach the test server. No fresh browser or visual result. Shared window capture is the single-render option. Independent layouts still use two instances. Transparency and color key do not remove a painted background from model textures.
- The rig wizard reads declared groups and DisplayInfo, skips unreferenced VTube Studio-only expressions and cannot infer every custom parameter. Lists are capped at 40 exports and 36 preview expressions. No MOC decryption or modification. Private calibration is session-only. No vowel classifier. Playback-to-mouth acknowledgement is distinct from acoustic latency.
- The current game signal has no outcome. Win/loss cues support an explicit result when available. Claude can supply face and gesture events now. The microphone flag is a listening proxy. Minecraft Java needs manual selection. Other games can use the existing GAMES setting or a manual override.
- Synthetic scores cannot establish character quality. The benchmark requires an empty local Ollama, an idle off-air launch and Maya closed. Keep other inference clients closed. Saved results are keyed by model name. The simulator does not exercise a real capture or a real show. The code-only recovery command is separate from the older PC migration.

---

# Third review follow-up

Merged Claude 05593e5 into 9dd4796 at f582031 on codex/maya-avatar-performance. The delayed release polling, retry and interrupted-switch reporting in 9dd4796 were already newer than the reviewed 0cffa54. The half-second fake Ollama now explicitly records whether a GPU model was still loaded before warm-up.

- Open-LLM-VTuber applies fallback parameters at draw time after normal rig updates and before Cubism updates its drawables. Rebuild any older local runtime for the new hook. Mapped expressions take precedence. The eight fallback faces use the review values, including +1 brow angle for angry. Check the direction visually on each rig. No model or Core in Git.
- Avatar Studio saves zoom and vertical offset for each orientation. Compact follows portrait. Portrait and landscape outputs receive separate settings even in dual mode. Setup and rollback use the project virtual environment first.
- Offline verification on Linux with the pinned SDK tree passed 27 avatar/performance tests and 7 setup tests, plus Tests/avatar_faces.mjs and Tests/test_avatar_renderer.cjs. The setup suite exercises Tests/avatar_sdk_check.cjs with actual WebSDK code and simulated rig, Core and GL. No physical Windows, live model, real Ollama, capture or Lumi timing test for these changes. No installation, broadcast, main merge or stage.py edit.
- Keep Claude's INSTALL-PLAN.md checks, including authorization to use the selected model for the intended stream.

---

# ChatGPT handover · Open-LLM-VTuber WebSDK

Branch `codex/maya-avatar-performance`, code b071a32ce44d2a5b2633d6978981149ffd17e158 on 348de4f. The notes below supersede the older renderer descriptions. Nothing installed on Robin's PC. No main or Claude branch changes, live stream, stage.py changes, model changes or voice changes.

- This phase uses actual Open-LLM-VTuber-Web WebSDK sources at d176e7df2366952e3bacbf12cf9a8b18a4315932. Setup verifies and compiles 55 pinned modules. Only Maya runs inference and audio. No second backend. The SDK uses its native model loader, motion, gaze, expression, blink and physics support. A build adaptation replaces WAV-driven lips with Maya's public playback envelope and sets the canvas resolution. The existing signals contract and private sections still apply.
- In a separate complete checkout with Maya closed, Setup Maya Avatar.cmd prepares Data/avatar/openllm. Robin supplies an authorized Cubism SDK for Web ZIP or Core file and his Live2D model export. No SDK Core, personal model or secret goes into Git. See Source/avatar/README.md for the offline build, custom expression mapping, checks, licenses and Rollback Maya Avatar.cmd. This is renderer setup only. Do not run it on the older 7.0 installation as an app updater.
- Single Edge window or OBS browser output remains available. Dual mode uses two independent WebGL renderers (portrait TikTok window and landscape Twitch/OBS). A working output retains the face when the other drops. Dual rendering can consume more GPU and texture memory. Prefer one output when measuring gaming headroom.
- Verification on Linux with Node 24 and Python 3.12: 23 tests in Tests/test_avatar_performance.py, 7 in Tests/test_avatar_setup.py with MAYA_TEST_WEBSDK pointing to the pinned WebSDK tree. The latter ran the actual compiler, module imports, Tests/avatar_sdk_check.cjs, staging and rollback in a temporary checkout with synthetic assets. Both previous mocks in Tests/test_avatar_renderer.cjs passed. All 14 code commit files compared with GitHub successfully.
- Still unverified: Windows file dialogs and temporary Node download, actual licensed Cubism Core, real model and expression names, GPU rendering, Lumi sync, Edge occlusion, OBS and LIVE Studio captures. Check private output with one source first and confirm visible motion in both before considering a live show. No performance improvement measured. No approval for first speech changes.

---

# ChatGPT handover · review follow-up

Branch `codex/maya-avatar-performance`. Merged Claude's adfb884 and then 2d5fb883ae7728fde1421c0905c7831d7f4c21d6 (merge 3cec372) before repairs. No changes to main, Claude branches, stage.py, the signals contract or the installed PC. No stream started. This section supersedes the historical notes below.

## Review results in order

1–4 · `1c8017516f211032b3e9443a72632c0918773c77`. Source/python/brains.py and Source/plugins/brain_switcher.py. Ignore CPU-only residents. Check foreign GPU consumers before unloading the configured picture model and prior brain. Refuse on unknown competing GPU users. The spoken tool reports the actual result and saves a default only on confirmed success. Rollback distinguishes the owner's running command from other work. Removed the obsolete swap replacement. Warm-up uses the same layer rule and stage.CONTEXT as inference.

5 · `ed3a609ffa6b422ddb0470055ca79127d92d8c6a`. Gaming Mode saves named profile choices locally in Data/state/gaming-profiles.json, separately from startup defaults. Until Gaming is chosen, automatic detection does not select a new model. Heavy defaults to the gaming choice. Maximum selects the return brain, defaulting to the previously active model. Manual brain selection while gaming wins. Live and busy checks defer automatic switches. The page explains a live deferral. No model download. The selected mode itself resets to Auto on restart. Persisted profile names refer to the existing configured models. No changes to the separate emergency model fallback. A show starting during a model operation still needs a PC transition test.

6–10 · `1173b900516e882ffefc542695bf019fd3eccced`. Normal gaming allows approved builds. Heavy or sustained pressure defers builds. Pose maps speech moods plus Brain.mood.FACES at connect and on events. Unknown moods return to neutral. Three readings of RAM at 93% or more, or dedicated VRAM at 96% or more together with at least 1 GiB shared GPU memory, trigger pressure. Eight clear readings release it. High GPU utilization or a large model cache alone no longer triggers it. Thresholds are provisional. Edge uses a dedicated profile and background rendering flags. The page reports draw acknowledgements. An optional OBS source uses loopback port 21326 and a private saved key. Window mode remains ephemeral. See Source/avatar/README.md for setup and key rotation.

## Verification and outstanding Windows checks

- `py -3.11 Tests/test_avatar_performance.py -v` is the Windows command. On Linux Python 3.12 all 22 tests passed using stand-ins, real aiohttp loopback requests and a WebSocket. Both renderer mocks passed with `node Tests/test_avatar_renderer.cjs`. Python compilation passed on selected source files. GitHub contents were compared with the tested files. Full application suite not run.
- Run `py -3.11 Tests/avatar_window_check.py` only in a private Windows test with Maya closed. This synthetic display check is unrun. Verify actual changing pixels in a covered LIVE Studio preview, not just acknowledgements. No Windows/Edge, actual OBS capture, authorized rig, real Ollama swap, Lumi playback, GPU pressure or game latency measurements available here.
- For offline tests verify normal Gaming with a build, Heavy suspension and resume, true live-state guard using a stand-in, profile round trip after restart and manual override. Check the branch together with Claude's chat fixes before any approved installation.
- Speech remains a proposal. Claude agrees only to offline evaluation. Wait for Robin before changing stage.py. Use only the selected candidate from director._think. Hold speculative audio until the full checks pass and compare with the final first sentence after plan.fix, persona.cut and stage.tidy. Discard changed, muted, stopped, interrupted or rejected speech. Compare first and second sentence onset, voice continuity and GPU contention. No speculative speech code added.

---

# ChatGPT handover · first integration candidate

Branch `codex/maya-avatar-performance` from `claude/maya-7.1` at eb13b38c33860c79aa2cbb3dac774882129b71bc. Code commit 36f414882f765488750d0719d600a7b8e6bf2190. This document follows that commit. No merge, PC installation or stream.

## Ready for isolated review

* All five private pages register through sections. No generated UI changes. Source/avatar/README.md details the local output, assets and offline checks. VTube Studio stays selected on startup. The browser bridge binds only to loopback and starts on an owner click. It needs a draw acknowledgement within two seconds or releases the claim. The output window must be captured separately. No public text or audio is sent over this socket.
* PNG and experimental Pixi/Cubism adapters, gesture transforms, expression map, public mouth level and adjustable delay from 0 to 250 ms. Inspired by Open-LLM-VTuber's mapping design. No bundled third-party code, model, voice, second conversation engine or installer. Private assets and compatible licensed runtime files are still required. No test with an actual model yet.
* Performance Center selects automatic, maximum, gaming or heavy mode for this session. Auto follows team.gaming and the existing game detection preference. Gaming and heavy defer ideas, builds and learning. Avatar caps are 30/24/20 FPS. Three sustained high readings cap output at 20 until eight lower readings. These thresholds are provisional. Hardware Monitor uses the existing telemetry beat.
* Gaming Mode offers explicit installed profile choices per mode, in memory only. Empty means keep the current brain. Select a return profile under maximum to change back. Maximum does not guess which model is best. A selected profile waits for idle off-air conditions. The old GAMING_BRAIN implicit selection and game-start unload no longer run. No changes to configured Gemma or Lumi defaults.
* Brain Benchmark displays local summary metrics from the existing Test Her Brain.bat. Run that test separately while Maya is closed and Ollama is clear of other workloads. It measures text speed and mistakes. Voice, live FPS and humor quality are separate checks.

## Shared files in the code commit

* main.py only watch_game and the telemetry beat. The automatic model flush was removed. The performance callback is isolated from failures.
* brains.py model selection, for_game, release/swap/warm and fit. Manual changes now wait for loading and decline during a known show. Before warming, release checks Ollama's model list, refuses unrelated models and checks again after unload. Requests use stage.CONTEXT. Automatic changes are opt-in. An idle failed warm-up attempts to restore the prior profile. During warm-up active names the intended route, not proof of residency. A new request outside this switch lock or an independent program can still race. No global exclusion across unrelated Ollama callers. Verify real transitions off air before broadening rollout.
* gaming_mode.py keeps the spoken toggle but no longer flushes models. system_stats.py corrects the old description. brain_test.py adds unload context and stops the comparison on a failed iteration.
* No editing of the contract, window, stage, voice pipeline, creative tools, memory or personal data.

## Evidence and remaining work

Run from repository root with Python 3.11+ and aiohttp installed:
- `py -3.11 Tests/test_avatar_performance.py -v` passed 10 tests on Linux Python 3.12 with simulated stage/Ollama and a real loopback WebSocket. Includes failure, pressure, public/private mouth, pages and release checks.
- `node Tests/test_avatar_renderer.cjs` passed both simulated render paths. JavaScript syntax and Python compilation passed for the inspected sources. No browser binary was available for the visual run. The full 7.1 suite was not run. Repository access here was via selected GitHub files.
- Before installation compare the installed version with Claude's baseline. Only after Robin approves, back up and test in a separate closed-Maya copy. Check 7.1 integration, all five pages, window capture, lip timing, game detection, RAM/VRAM, real model load/unload, recovery, CPU/GPU and first audible speech. No measured speedup yet. Roll back by returning to the untouched prior copy while closed.
- Future work includes automated runtime provisioning subject to licensing, real rig validation, persistent owner preferences, desktop companion and optional Pixel. No coordination changes requested from Claude at this time.

## First speech proposal · awaits Robin and Claude

Keep stage.py unchanged for now. Measure generation, checks, TTS and playback separately. In offline replay, try synthesizing the first complete sentence speculatively while checking the full reply. Hold the audio until the same full approval succeeds. Discard it on edits, mute, stop, interruption or rejected text. Compare time to first sound, pauses, GPU contention and voice continuity against baseline. Proceed only if approved and measured improvement justifies an off-by-default switch. Speaking unchecked words is out of scope.
