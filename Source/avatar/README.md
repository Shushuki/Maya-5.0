# Maya Avatar Output · experimental

The private Avatar Studio page opens a separate local browser window on demand. It defaults to VTube Studio until the new page acknowledges drawing. The bridge sends only mouth level for public lines, a rest flag, background key and allowlisted face and gesture names. Audio stays with Maya. Treat all output URLs as private. Close old windows after stopping the bridge. Restart the bridge with Return to VTube Studio, then Open output.

## Assets kept outside Git

Use only trusted local assets and runtime scripts you have permission to use. Nothing is downloaded by the plugin. Paths below are relative to Maya's Data/avatar folder.

* PNG mode needs closed.png and open.png of equal size with transparent backgrounds. It switches on volume and supports simple gestures.
* Live2D mode is an experimental adapter. Place an authorized exported Cubism model under model/ with its descriptor named model.model3.json. Preserve the referenced filenames and subdirectories. Only .json, .png and .moc3 assets are served. It expects standard ParamMouthOpenY, ParamEyeLOpen, ParamEyeROpen and ParamAngleX/Y. Custom rigs may need mapping changes.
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

Choose either window capture or OBS browser output. Only one client drives the avatar. Select renderer and size first. Click Start OBS source and then Copy private OBS URL. Paste into a local OBS Browser Source at the selected dimensions. The address is loopback only on port 21326. Keep it private, including when sharing scene collections or clipboard history. It is stored indirectly via Data/state/avatar-obs.key. Stop the source and remove this key to rotate it. If the port is occupied, stop that source before retrying.

Start the source again after restarting Maya. Refresh the browser source if OBS opened first or the connection dropped. The saved address redirects to the active canvas size. Check audio separately. The output sends no audio.
