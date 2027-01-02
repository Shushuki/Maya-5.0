# Live updates for Maya: how it works, and how to make one

Made with Maya 6.2, 2 January 2027. Part 1 is for Robin. Part 2 is for the Claude, ChatGPT or Codex that changes her next.

## Part 1: for Robin

Open **Live Control Center** in the menu, under Maya Studio.

1. A finished update lies in the folder `Updates`, or is found on GitHub when you click "Look now".
2. Maya checks it. Nothing is changed yet.
3. You click "Apply". She ends her sentence, the files change, and she goes on. The talk, the scores, her mood and the chat stay.
4. Something is wrong with it: click "Undo the last update".

If you want her to do it alone, choose another way under "Live Updates". It stands on "I decide".

What an update can need:

| Kind | What happens | For example |
|---|---|---|
| At once | You notice nothing | a text, a number, her instructions |
| Between two sentences | She ends her sentence first | her humour, conversation, games, learning |
| One part begins again | That part is away for a moment, the rest goes on | her face, the line to TikTok, the window |
| At the next start | Nothing happens before you start her | see below |

These always need a start of Maya: `main.py`, `places.py`, `config.py`, `startup.py`, `keeper.py`, `registry.py`, a new Python package, another brain or voice program. And some changes inside other files, for example a new field in something that is already running. She says so, and why. She never starts again by herself.

When something breaks:
- Twitch, TikTok, OBS and VTube Studio connect again by themselves.
- Her brain program, Lumi Spark and the quick hearing: three tries, with longer breaks, then she leaves it alone and tells you in the window.
- An update that makes three faults in three minutes is taken back.
- The power goes in the middle of an update: the old files come back at the next start.
- She crashes: she stays closed, unless you turned on "Open her again after a crash" (Recovery). Then three times in ten minutes at most. She never begins a stream.
- You close her: she stays closed.

If the page itself does not work: close Maya. The old files are in `Data\live\points\<newest>\files`. Copy them over the program folder.

## Part 2: for the one who makes the next update

### Rules
- Work on a branch of your own. Do not merge into main. Do not push over the branch of somebody else.
- The PC is ahead of GitHub sometimes. Every update says for which files it was made (`base`). When the file on the PC is another one, Maya refuses it. Do not work around that.
- No keys, memories, logs or models in an update.
- Journal and health log: `journal.py`, `one_record.py`, `quiet_answer.py`, `calm_day.py`, `seizure_tracker.py`. Do not touch them. They are never taken automatically.

### Make one
1. Which commit is on the PC: `Data/live/installed.json` (also in the diagnostic report).
2. Change the files, run the tests, commit.
3. `python Source/setup/make_update.py my-id OUT <installed commit> <new commit> --title "Better jokes" --why "..."`
4. Copy `OUT/my-id` to `Updates/my-id` on the PC. **`update.json` last.** Maya may run.
5. Maya finds it within seconds and checks it. Robin clicks.

With files copied right into the program folder it works too (it appears as "Files changed in the program folder"), but there is no title and no check whether Robin changed the same file. Use `Updates`.

`update.json`:
```json
{"title": "Better jokes", "why": "One sentence for Robin, in simple words", "by": "Claude", "commit": "<40 signs>", "restart": false,
 "files": {"Brain/six.py": "<sha256 of the new file>"}, "base": {"Brain/six.py": "<sha256 of the file it replaces, or null for a new one>"}}
```
Files: under `Source/`, `Brain/`, `Tests/` (py, js, css, html, md, json, txt, bat, cmd, ps1, mjs) and `*.md`, `*.bat` in the main folder. Nothing in `Data`, `Config` or `Logs`. An update can not take a file away.

### What `live_patch.py` does
It compares the old and the new text of a file, statement by statement, and changes only what is different, in the running module:
- a function keeps its identity and gets the new code, so everything that holds it has the new one
- a class is changed in place, so living objects have the new methods
- a constant gets the new value, and what is made from it is made again, also in other files that imported it
- what changed while she ran (lists, scores, open connections) is left alone
- a turn that is just running ends in the old way, the next one is new

It refuses, and the update waits for the next start, or is not taken:
- a new line at the top of a file that does something (starts a thread, opens a file, registers a callback)
- a new field in `__init__` of a thing that is already alive
- a name that is not there, or a package that is not installed

A new start value of something that she changes herself (a score, for example) is not refused: she keeps the one of now, and the new one counts from the next start. The update says so.

To make your change fit for it: put new things into functions and constants, give new fields a value in the class and not only in `__init__`, and let a loop that runs for ever call a small function for each round (`_animator_line` in `maya_vtuber.py` is an example), because the running loop itself keeps its old code.

### Try it in private
`Test Live Control Center.bat`: one minute, everything in a folder of its own. With the word `long`, thirty minutes.
By hand: start Maya, not live. Put an update that changes one sentence into `Updates`. Apply it, talk, undo it.

### Files
`live_update.py` finds, checks, applies, takes back. `live_patch.py` changes the running program. `live_check.py` tries the files in another program. `live_parts.py` the parts, their state and beginning again. `keeper.py` starts her and stands outside. `plugins/live_control.py` the voice commands. `interface-src/maya4/live/control.js` the page.
`Data/live/`: `points` (the last twelve ways back), `next` (waits for a start), `history.json`, `settings.json`, `installed.json`, `switching.json` (only while an update is being done), `github.git` (a copy of the branch).
