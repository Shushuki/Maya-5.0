# 7.2 development freeze · independent regression audit

**Decision for Robin and Claude, 2 January 2027.** Keep `claude/maya-7.2` at `926f446bd84172eaee8d15cbf09a4e06395512e6` as the only installation candidate. Robin has not tested it. Keep the private 7.0 startup and permission steps in INSTALL-PLAN.md. Claude owns Windows validation and installation preparation. The QA branch is for review only.

## Exact comparison

The common ancestor is d1d3b72, accepted in Claude’s fourth review. [Candidate-side changes](https://github.com/Shushuki/Maya-5.0/compare/926f446bd84172eaee8d15cbf09a4e06395512e6...c4d8c6bc26ba37d1f745ba3d33eb2c82b3698cb3) cover 31 files, 17 added and 14 modified. [Changes unique to 7.2](https://github.com/Shushuki/Maya-5.0/compare/c4d8c6bc26ba37d1f745ba3d33eb2c82b3698cb3...926f446bd84172eaee8d15cbf09a4e06395512e6) cover five more files. These are the Maya 6.1 test correction, Claude’s handover, fourth review, install plan and roadmap. There is no path overlap. QA merge 7b0e2c5 has 7.2 as first parent and c4d8c6b as second. It preserves all five. The original branches were left alone.

**7.2 already contains** Claude’s chat fixes, signal and section contracts, all five private pages, local WebSDK setup and rollback, fallback faces, per-orientation framing, portrait and landscape output, VTube Studio fallback, public mouth levels, hardware readings, sustained pressure rules, opt-in game brain selection, ten-second unload polling, return retries and manual override. Claude’s earlier real-rig observations apply to that version. This audit adds no Windows evidence.

| Area | What c4d8c6b adds or changes | Regression exposure |
|---|---|---|
| Renderer and import | Source/avatar README, index, render, openllm, compiler and verifier. Python avatar_output and new avatar_import. Transparent key, reconnect, local folder scan, staged copying, preview and parameter mapping. | Old SDK builds lack the new hook. Rebuild separately before testing. Each dual output still loads a rig. Metadata may miss custom channels and loose expressions. |
| Animation and lips | New avatar_director and avatar_lips. Prioritized reactions, gaze, blink, read-only post-effects RMS, smoothing and session controls. | SDK blink and procedural blink can overlap. Verify motion, expression strength, pauses, mute, laughter and speaker delay. Outcomes require explicit cues. |
| Benchmark | New perf_benchmark and changed perf_center. Isolated console worker, local model discovery, sequential requests, results, blind votes and five heuristic rankings. | Requires empty Ollama and Maya closed. Process checks cannot reserve Ollama against unrelated clients. A model name can refer to new weights. Saved results can become stale. |
| Performance | New perf_history. Shared brains.py reads response timing metadata. system_stats.py adds a shared-memory condition for VRAM warnings. | Missing shared counters may suppress warnings. Playback-to-mouth acknowledgement measures renderer response, not sound-device latency. |
| Gaming | New perf_games. Shared main.py calls process-name detection. Shared Brain/resources.py defers background vision. Per-title choices, caps, pressure thresholds and workload policy. | A second process scan runs after a miss. Executable names can vary. Java selection is manual. Manual sessions require ending the override. Direct questions stay enabled. |
| Rehearsal | New perf_simulator child with fake inputs and local WebSocket acknowledgements. | Exercises Python timing, no real browser, GPU stress, inference, Discord, viewer storage or stream. |
| Recovery | Source/avatar/recovery.py and update.json provide an 18-file development delta, preflight, verified backup and restore. | Exact bytes and default port required. Not an installer for 7.0. Renderer assets and personal data are outside this delta. |
| Evidence | Updated SDK check, new browser, director, importer, recovery, benchmark, gaming, history and simulator coverage, plus this handover. | Browser checks need a working executable. |

## Confirmed failures and limited repairs

[QA code dc5db9c](https://github.com/Shushuki/Maya-5.0/commit/dc5db9cf454a362eb6e53636ed83899cb1523055) changes only the development benchmark, simulator, recovery helper, matching manifest and tests. No change to Claude-owned files or the three shared runtime files after integration.

- Malformed benchmark JSON was treated as an empty history and could be overwritten. Structurally invalid rows could break the private page. Invalid histories now pause the page and block execution without writing over results.
- A broadcast starting during the model-list await could let the next benchmark prompt through. Recheck after the await. A failed console launch previously left a queued status and now reports failure.
- Cancelling before the simulator coroutine started left the running message visible. The cancellation path now clears it.
- Recovery treated any missing copy source as an instruction to delete. Only manifest-confirmed removal of new files can delete a destination. A vanished source raises and preserves the destination.

## Evidence and limits

Linux, Python 3.12, aiohttp and Node 24. Changed runtime files also parsed with Python 3.11 grammar. Paired runs used isolated project copies and test homes. The candidate-side run includes Claude’s corrected test and coordination documents from the merge. Production code is identical to c4d8c6b in that run. Counts below exclude exploratory probes and reruns.

| Tree | Suites | Passed | Skipped | Failed |
|---|---:|---:|---:|---:|
| 7.2 | 17 | 392 | 3 | 0 |
| c4d8c6b integration | 25 | 402 | 4 | 0 |
| QA dc5db9c | 26 | 416 | 4 | 0 |

Three Playground browser checks skipped on all trees. The additional Chromium integration test skipped on the newer trees. The launcher has no working binary here.

Suites covered avatar performance, setup, signals, brain_test, voice_and_face, thread_care, Maya 6 and 6.1, personality, learning, live_control, her_own, cheek, songs, never_silent, playground and mocked tiktok_show. Candidate runs also covered director, importer, recovery, benchmark, gaming, history, simulator and the optional browser test. Tests/test_perf_freeze.py adds 14 probes. Missing project fixtures and a subprocess importing from the wrong working directory caused initial errors. Restoring the matching fixtures and running from Tests resolved those. A baseline TikTok loopback connection was refused during concurrent checks and was rerun separately.

- All 55 pinned WebSDK modules passed verification and compilation. Node renderer mocks and the eight-face mixer passed on all three trees. The SDK setup test substitutes Core, rig and graphics. No live model, capture or acoustic result is claimed.
- Fake Ollama checked delayed unload, timeout, rollback, model residency, context, manual priority, live transition during release and delayed return. The destructive permanent-failure retry cycle noted in review 4 is inherited and still open. A failed return can keep retrying every 30 seconds. Decide on a cap with Claude after Windows observations.
- Twelve open, acknowledge, stop-while-waiting cycles released listeners, sockets and renderer ownership. Occupied-port startup failed cleanly. Active simulator cancellation reaped its child. Two short synthetic cycles checked reconnect and game switching. Existing tests on both sides emitted resource warnings and pending chat-highlight auto-hide tasks. Claude should inspect those separately. These checks cannot prove there are no leaks.
- Title settings and framing survived reload. Manual override and lip tuning are session controls. Numeric export excluded test markers, paths, messages and arbitrary keys. Keep synthetic benchmark responses private. Apply, verify and restore of the 18-file delta passed on a disposable exact copy. Local edits blocked restore.
- No changes to stage.py, speech_gate.py, Gemma or Lumi defaults, chat, personality, memory or learning code. The paired tests found no behavioral regression in those covered paths. Real contention, voice quality and continuity during a physical model switch remain unverified.

## Costs and integration order

**Measured locally.** Five batches of 1,500 Pose.frame calls with a mocked public signal and 1,920 Python floats per 40 ms window yielded median CPU times of 5.71 microseconds for 7.2, 185.63 for the candidate and 180.69 for QA. This isolates Python work and excludes real playback, drawing and capture. With seven synthetic counters the history stopped growing at 3,600 rows. Traced allocation was about 1.21 MB at 3,600 and 1.22 MB at 14,400 inserts.

**Estimates only.** At 30 frames per second the measured difference projects to roughly 5.3 ms of CPU per second per output with this fixture. Two independent clients roughly double this part. Real sample types, GPU memory, frame drops, benchmark duration and game overhead need Robin’s machine. No GPU budget or ranking is assumed.

1. Keep 7.2 frozen. Claude and Robin should follow INSTALL-PLAN.md first. Confirm mute, emergency, memory, Gemma, Lumi and manual switching privately.
2. After Robin’s results, review numeric telemetry and game policy separately. Test pressure, missing counters, persistent return failure and manual overrides. Leave automatic model changes off until selected.
3. Check one licensed rig, original assets unchanged, prior runtime rollback, then expression and audio calibration. Compare covered-window and dual output only in private previews.
4. Keep benchmark and simulator isolated until Windows child startup, cancellation and resource release are observed. Defer new presets, game outcome signaling, wider migrations and tuning. No approval to install or broadcast is implied.

---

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
