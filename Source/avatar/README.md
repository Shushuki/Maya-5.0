# Maya Avatar Output · experimental

The private Avatar Studio page opens a separate local browser window on demand. It defaults to VTube Studio until the new page acknowledges drawing. The bridge carries public mouth level, rest, background, framing, face and gesture cues, gaze, blink and private test indexes. It never carries samples, speech text or viewer names. Audio stays with Maya. Treat all output URLs as private. Close old windows after stopping the bridge. Restart the bridge with Return to VTube Studio, then Open window.

## Open-LLM-VTuber setup on Windows

Use a complete checkout of this branch, with Maya closed. Keep a backup of your installed Maya version. These commands configure the renderer for this checkout only. They do not upgrade an older Maya installation.

1. Have your own authorized Live2D export ready, including its .model3.json, .moc3, PNG textures, expressions, motions and physics. Keep its original folder intact. Obtain the official [Cubism SDK for Web](https://www.live2d.com/en/sdk/download/web/) under the applicable terms. Keep the SDK ZIP or select its Core/live2dcubismcore.min.js. Never use a third-party Core script.
2. Run **Setup Maya Avatar.cmd** from the root. Pick the SDK and model. Setup and rollback prefer `.venv\Scripts\python.exe` and fall back to `py -3.11`. Setup checks all 55 upstream sources against the pinned SHA-256 list and compiles just the WebSDK locally. It uses Node 24+ or retrieves a temporary Windows x64 Node 24 build and checks the archive against the published Node checksum. No npm dependencies, global installs, second Ollama server, or extra voice engine. A network connection is needed for first-time downloads only.
3. Start the branch privately. Open **Avatar Studio**, click **Check WebSDK files**, select **Open-LLM-VTuber** and click **Open window**. Keep VTube Studio available until you verify the mouth, expressions and output in a private preview. Maya passes the WebSDK the envelope of the public Lumi Spark playback using the clock from signals.speech and a read-only 40 ms window from speech_gate.now. No microphone loopback is needed. Models need a LipSync group or ParamMouthOpenY. Idle animations and facial expression support vary by rig.
4. For one platform, select portrait for TikTok Window Capture or landscape for the OBS source. **TikTok + Twitch** opens a 720×1280 window and prepares a separate 1280×720 OBS URL. Each renderer draws a separate copy of your model. For the lowest GPU cost use only one. Mode caps are 30/24/20 FPS with a 20 FPS pressure cap. These are limits, not benchmarks.
5. **Return to VTube Studio** stops both bridges and releases control. Close the browser windows. To undo renderer setup, close Maya and run **Rollback Maya Avatar.cmd**. It restores the last renderer or disables the first install and keeps the displaced files locally. It does not change your original model.

### Custom mapping and offline build

The installer matches expression names and aliases, for example happy or joy. For other rigs, pass an Open-LLM-VTuber model_dict.json with exactly one matching model filename, or a JSON object mapping Maya face names to zero-based expression indexes or exact names. The generated mapping is Data/avatar/openllm/expressions.json. Back up custom edits before setup. External references and parent paths are refused. The importer copies only referenced supported assets and drops motion audio from the copy.

With a local Node 24 and the pinned upstream checkout, use the following at the project root. Omit optional arguments as needed.

```powershell
py -3.11 Source/avatar/setup_openllm.py --sdk-source "C:\Open-LLM-VTuber-Web\src\renderer\WebSDK" --mapping "C:\Models\model_dict.json"
```

The WebSDK comes from [Open-LLM-VTuber-Web at d176e7d](https://github.com/Open-LLM-VTuber/Open-LLM-VTuber-Web/tree/d176e7df2366952e3bacbf12cf9a8b18a4315932/src/renderer/WebSDK). See OPEN-LLM-LICENSE.txt, the Live2D notices in the sources and the SDK terms. No model, compiled third-party runtime or proprietary Core is shipped. The compiler adapts the WAV lip hook and canvas dimensions. Maya drives the SDK update loop on demand. The original full Open-LLM-VTuber app is unnecessary.

## Face fallback and framing

Open-LLM-VTuber applies mapped expression files first. For a face without one, Maya blends available standard mouth-form, eye, brow and gaze channels over 250 ms. Missing parameters are skipped. The fallback leaves mouth opening to playback and multiplies eyelid openness to preserve blinks. These changes affect only the drawing. Rebuild any WebSDK runtime prepared before this update with Setup Maya Avatar.cmd to include the face hook.

In Avatar Studio, adjust the portrait and landscape zoom and height independently. Compact uses portrait. Try 260% zoom for a head-and-shoulders shot, then lower the height if the head is cut off. Zero height centers the original view. Settings stay in Data/state/avatar-framing.json. Reset framing returns both views to 100% zoom and zero height.

## Other renderer options

Use only trusted local assets and runtime scripts you have permission to use. Nothing is downloaded by the plugin. Paths below are relative to Maya's Data/avatar folder.

* PNG mode needs closed.png and open.png of equal size with transparent backgrounds. It switches on volume and supports simple gestures.
* Pixi Live2D mode is a separate experimental adapter. Place an authorized exported Cubism model under model/ with its descriptor named model.model3.json. Preserve the referenced filenames and subdirectories. Only .json, .png and .moc3 assets are served. It expects standard ParamMouthOpenY, ParamEyeLOpen, ParamEyeROpen and ParamAngleX/Y. Custom rigs may need mapping changes.
* Supply compatible browser distributions at runtime/pixi.min.js (PixiJS 6 full build), runtime/live2dcubismcore.min.js (authorized Cubism Core), runtime/cubism4.min.js (pixi-live2d-display 0.4 Cubism 4 bundle). Check the runtime and avatar terms before streaming or distributing. No runtime or model is bundled.
* Optional expressions.json maps Maya names to expression indexes or names, for example `{"happy":0,"smug":1}`. Use your model's own values. Other supported names are laughing, shocked, angry, blush, thinking and sad.

Design references: [Open-LLM-VTuber model and emotion mapping](https://docs.llmvtuber.com/en/docs/user-guide/live2d/) and [Pixi display model updates](https://guansss.github.io/pixi-live2d-display/models/). This is an independent adapter. It does not run Open-LLM-VTuber's server, model or audio player.

## Private check

1. Start with PNG, portrait and green. Capture just Maya Avatar Output in a private preview. Key out the background or choose another color. Confirm the browser stays visible. The canvas size does not guarantee the host window size.
2. Use a simulated public show line with repeated syllables. Check a local recording and add mouth delay only if lips lead the sound. Private speech intentionally leaves the mouth closed. Check emergency stop and mute.
3. Close the output while Maya speaks. Ensure speech continues and the VTube Studio path is selected again. This does not launch VTube Studio or guarantee that it is connected.
4. Compare identical scenes with VTube Studio, no avatar, PNG and then Live2D. Record voice onset, VRAM, game frame times and dropped frames before selecting a default. Do not broadcast during this test.

## Covered-window check on Windows

With Maya closed and no live broadcast, run `py -3.11 Tests/avatar_window_check.py` from the project root in the Maya environment. It opens a synthetic blue/orange output. Keep it visible during the baseline, then cover it completely with your game when prompted. Watch it separately in a private LIVE Studio preview. Check both the printed rates and the captured color changes. A browser can acknowledge JavaScript draw calls even if the captured pixels freeze. Do not minimize the output.

Edge launches with its own profile under Data/avatar-edge and requests reduced background throttling. Other default browsers may ignore window visibility differently. A stalled browser loses the renderer claim after two seconds. The Avatar Studio page also shows a rolling draw acknowledgement rate.

## Reusable OBS source

Each output accepts one client. Dual mode provides a separate window and OBS source. Select renderer and size first. Click Start OBS source and then Copy private OBS URL. Paste into a local OBS Browser Source at the selected dimensions. The address is loopback only on port 21326. Keep it private, including when sharing scene collections or clipboard history. It is stored indirectly via Data/state/avatar-obs.key. Stop the source and remove this key to rotate it. If the port is occupied, stop that source before retrying.

Start the source again after restarting Maya. The client retries a dropped socket with bounded backoff. Refresh the browser source if OBS opened first or retry attempts ran out. The saved address redirects to the active canvas size. Check audio separately. The output sends no audio.

## Private workflow after the January review

Start with a complete development checkout. Rebuild older adapters with the setup command above. Keep the original export outside Maya. Confirm that the model, expressions and Core are authorized for your intended use, including gifts and monetization, before using any output publicly.

1. With output stopped, use **Avatar Import Wizard** to choose the export folder or check the usual VTube Studio locations. For custom Steam libraries select the folder directly. Review missing assets and suggested mappings. Parameter choices come from the export groups and referenced display metadata. Use the next page for large rigs. Import stages a separate copy and retains the previous setup. Only referenced files are copied. Never unpack protected assets.
2. Select Open-LLM-VTuber and open a single private window. The preview reports mouth, eye and movement parameter support from the loaded rig. Use the two-second tests for expressions, mouth, blink and movement. A declared parameter cannot guarantee a visible effect. Adjust lip sensitivity, gate, attack, release, maximum and delay in this session. Check speech pauses, laughter, effects, mute and emergency in a local recording. Delay only postpones mouth motion.
3. For a single render use the same portrait window in two capture scenes and crop or reposition in each host. Use a solid key for window capture. For independent framing use dual output and select Transparent for a browser source that supports alpha. Reusing a window avoids the second SDK instance. Actual capture cost and covered-window behavior still need measurement.
4. In **Gaming Mode**, edit a title and save individual controls. Automatic switching requires a brain choice. Clear brain choices to disable switching. Choose manual Minecraft Java or Other game when executable detection is ambiguous. Return to Follow detection afterwards. The FPS setting is capped by the global mode. Reduced animation removes directed gaze and gestures. Background vision limits never turn off direct questions.
5. In **Brain Benchmark**, detect local completion models and select candidates. **Find My Best Brain** queues a private console worker. Close Maya within five minutes, close OBS and LIVE Studio, and wait for an empty Ollama resident list. Do not start another inference client during the run. Use Ctrl+C to stop an active run. Reopen Studio to compare answers, vote or export. Select unfinished models again to resume. Completed trials are reused by model name. Move the prior studio.json to a private backup before retesting a changed model with the same name. Reports contain synthetic answers and stay private.
6. Use **Hardware Monitor** to export numeric readings to Data/diagnostics/session.json. Playback to mouth ACK measures the interval from the public speech signal to the first acknowledged open mouth, including configured delay. It cannot measure speaker or headset latency. Use **Performance Center** for the isolated simulator. The report is Data/diagnostics/simulation.json. It uses local socket traffic and synthetic inputs, including simulated model loads and renderer acknowledgements.

## Code recovery for a separate development checkout

Source/avatar/recovery.py is a code-only delta for the exact d1d3b72 development baseline. It refuses differing bytes, including changed line endings, extra files at new destinations or an existing backup. This is **not a 7.0 upgrade**. Follow docs/coordination/INSTALL-PLAN.md for the older PC. The recovery utility assumes the default Maya port and an offline target.

Run the following read-only preflight from the newer checkout using the Maya environment.

```powershell
.venv\Scripts\python.exe Source/avatar/recovery.py check "D:\Maya-Review"
```

The same command accepts verify to compare the updated code and diagnose for a synthetic minute in a temporary folder. Only after separate installation approval and with Maya closed, apply backs up the listed files under Backups/avatar-d1d3b72 and verifies the result. Restore uses the same newer checkout and target with the restore action. It refuses later edits. Neither action migrates personal data, installs dependencies or replaces the private SDK build. Keep the review checkout for rollback.
