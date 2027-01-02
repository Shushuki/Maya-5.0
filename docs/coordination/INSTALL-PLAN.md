# One plan for installing 7.1, the chat fixes and the avatar

Written by Claude on 2 January 2027. **Nothing of this is done yet.** Each step that changes the PC needs Robin's yes.

## What is on the PC now

- Maya 7.0 (`cc5fbe8`), with `Source/plugins/live_control.py` from `a640348`. Checked today: 29 files that matter are exactly that.
- She has not been started since 6.2 and 7.0 were installed.

## Gate: not before this is true

1. The brain fault (`brains.release`) is repaired and Claude has tested it.
2. ChatGPT's branch has `claude/chat-fixes` in it, and all suites run on that one commit.
3. Robin has started 7.0 once in private, and it works. Otherwise nobody knows later which version made a fault.
4. Robin says yes.

## Step 1: backup (Maya closed)

Maya must be closed: not in the list of programs, and http://127.0.0.1:8766 does not answer. Nobody forces her to close.

`Maya\Backups\<date>-before-71\` gets:
- `program\`: every file that will be replaced, in its folder
- `data\`: `Data\state`, `Data\live`, `Data\playground`, the memories and `Config\.env`. It stays on the PC and never goes to GitHub.
- `new-files.txt`: the files that are new, so that they can be taken out again
- `Undo this update.bat`: copies `program\` back and moves the new files away. It does not touch memories.

Each copied file is compared with the original before step 2.

## Step 2: the program

- 27 files are replaced and 36 are new (counted against 0cffa54 with the chat fixes, the last commit may differ by a few). `live_control.py` goes to the 7.0 version too.
- `Updates\first-live-update` is moved to the backup. It was made for 6.2 and would put an older file back.
- A file that is not the expected version stops everything: it may be Robin's own change.
- Not touched: `Data`, `.env`, models, voice, OBS, VTube Studio.
- `main.py` changes, so she has to be started again. A live update is not enough.

After this: VTube Studio still shows her face, no brain changes by itself, and the avatar output is off. Everything new is switched on by Robin.

## Step 3: private check, no stream (about 15 minutes)

1. She starts, talks and laughs in her Lumi Spark voice. Emergency stop and mute work.
2. `Test Maya Chat.bat`, `Test Maya Signals.bat`, `Test Maya Playground.bat`, with Maya closed.
3. The five new pages open.
4. In private: "switch to your fast brain", and back to Gemma. She remembers what you talked about.
5. Lips and faces in VTube Studio, as before.

If 1, 4 or 5 is wrong: undo, and send Claude what happened.

## Step 4: games

Choose a brain for games once on the page Gaming Mode. Start a game, wait, close it. Look at the brain after each.

## Step 5: the new avatar, on another day

Not together with step 2. Then a fault has only one possible cause.

Before:
- Faces and zoom from `CLAUDE-REVIEW-AVATAR-PERFORMANCE-3.md` are built.
- A model that Robin may use for streams with gifts.
- The official Cubism SDK for Web from live2d.com. Robin reads and accepts the terms himself.

Then:
1. Maya closed. `Setup Maya Avatar.cmd`, choose the SDK and the model. It only writes into `Data\avatar`. The original model is not changed.
2. Start her, Avatar Studio, one output only, in private.
3. Look at mouth, faces, nod, the size, and a window that is covered by a game.
4. Compare with VTube Studio: which one looks better, and how much of the graphics card each one takes.
5. Only then one private preview in LIVE Studio or OBS.

Back: "Return to VTube Studio", or `Rollback Maya Avatar.cmd` with Maya closed.

## Back to 7.0 at any time

Close Maya, run `Undo this update.bat` in the backup. Two small files may stay in `Data\state` (`gaming-profiles.json`, `avatar-obs.key`). 7.0 does not read them.
