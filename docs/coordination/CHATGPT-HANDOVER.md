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
