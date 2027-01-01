# Maya 5.0: guide

## Start and stop

- **Start:** double-click "Maya 5.0" on the desktop. Only one Maya can run at a time.
- **Stop:** close the black window that belongs to Maya.
- **Go back to 4.0 or 3.1:** close 5.0 and start the other one. Nothing in them was changed. See ROLLBACK.md.
- **Take your newest memories along:** double-click "Bring memories from 3.1.bat" while no Maya is running.

## Twitch

- Maya reads the chat as a guest. No password and no key is needed, and Maya can't write there.
- Viewers can type:

| Command | What Maya does |
|---|---|
| !maya and a question | Answers it |
| !hello, !joke, !story, !question, !lore | Says one of these |
| !uptime, !commands | Tells how long the show runs, or lists the commands |
| !vote 1 | Votes, while a poll runs |
| !forgetme | Deletes what Maya noted about that viewer |

- Each command has a waiting time, so nobody can flood Maya with it.
- Links, advertisements, tricks and insults are skipped without a word.
- A viewer who calls themselves Robin or Maya is "Not Robin" for Maya. Only the badge from Twitch counts.

## Settings I recommend

| Where | What |
|---|---|
| OBS, Video | 1920x1080, 60 pictures a second |
| OBS, Output | AMD H.264, 6000 Kbps, keyframe interval 2 |
| Maya, brain | qwen3 for a stream with a game. Gemma only without one: it needs more of the graphics card |
| Maya, picture | "Save power while gaming" on |
| Before a stream | Close ComfyUI and other programs that use the graphics card |

## When something is wrong

| What you see | What to do |
|---|---|
| "Another Maya is running" | Close the other one first |
| Maya answers slowly | Say "prepare for stream" and look at Graphics card. Close ComfyUI, press "Make room" |
| No answer at all | Is Ollama running? Start it from the start menu |
| Your headset dropped out | Plug it in again and wait up to half a minute. Maya looks for it. If nothing comes back, restart Maya |
| Maya hears nothing | Look at the microphone sign at the top. Say or press "Mic on" |
| Viewers don't hear Maya | "Desktop Audio" in OBS is muted or set to another device |
| Maya's picture is missing in OBS | Maya must be running. Then right-click the source, "Refresh" |
| Maya is silent on a stream | End the privacy mode: "privacy mode off" |
| The chat is not read | The page Stream, "Prepare for stream", row Twitch chat |
| Maya stopped by itself | The reason is in `Logs\last-crash.txt`. Start Maya again. The stream itself is not touched |
