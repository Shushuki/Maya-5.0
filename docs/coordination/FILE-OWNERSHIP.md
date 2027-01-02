# Who changes which file

One rule above all: each side works on branches of its own. No force push, no work on the other's branch, no merge into main without Robin.

## Claude

Everything that is not listed below. Most of all:
- Character and talk: `persona.py`, `director.py`, `show_plan.py`, `banter.py`, `stage.py`, `conversation.py`, `hosting.py`, `mood*`, `learn*.py`, `training.py`, `Brain/`
- Shows: Twitch, TikTok, gifts, games, Discord
- Playground: `playground.py`, `play_*.py`, `plugins/maya_playground.py`, `interface/play/`
- Live updates: `live_*.py`, `keeper.py`, `plugins/live_control.py`, `interface/live/`, `setup/make_update.py`
- Window and design: `interface-src/maya4/` (except `pages/ext/`), and the built files in `interface/maya4/`
- Voice and effects: `speech_gate.py`, Lumi Spark, Kokoro
- The contract: `signals.py`, `sections.py`
- `docs/coordination/` except `CHATGPT-HANDOVER.md`

## ChatGPT

New files, best with these beginnings, so nothing collides:
- `Source/python/avatar_*.py`, `Source/plugins/avatar_*.py`, a folder for the renderer (suggestion `Source/avatar/`)
- `Source/python/perf_*.py`, `Source/plugins/perf_*.py`
- `Source/interface-src/maya4/pages/ext/*.js`
- `Tests/test_avatar_*.py`, `Tests/test_perf_*.py`
- `docs/coordination/CHATGPT-HANDOVER.md`

Existing files that ChatGPT takes over:
- `Source/plugins/gaming_mode.py`
- `Source/python/gpu.py`, `Source/plugins/system_stats.py`
- `Source/python/get_brain.py`, `Source/python/brain_test.py`

## Shared: small changes, and a line in the handover

| File | ChatGPT may | Please not |
|---|---|---|
| `plugins/maya_vtuber.py` | the part that moves the face: `_animator_line`, `_VTS`, `MOOD_PRESETS`, gestures | the co-host in the same file (viewers, talk, screen) |
| `brains.py` | `for_game`, `swap`, choosing a model, `fit` | the fallback and the tools in `think` without saying so |
| `plugins/brain_switcher.py` | new modes | the words that Robin already uses |
| `Brain/resources.py` | who may use the card | its `may` rules for the show |
| `main.py` | `watch_game`, the telemetry beat | everything else. A change here needs a restart of Maya |
| `config.py` | new settings with a default | the defaults `MODEL`, `PORT` |
| `speech_gate.py` | nothing. Ask for what is missing | the samples, the lock |

How to change a shared file: the smallest change that works, no reformatting (the lines are long on purpose, and some files have Windows line ends: keep them), keep the names of functions, and write it down in the own handover with the commit.

The built files `interface/maya4/app.js`, `style.css`: never edit by hand. After a merge, build again with `python Source/interface-src/maya4/build.py` instead of solving conflicts in them.

## Never in GitHub

`.env`, tokens, `Data/`, memories, logs, model files, viewer names, recordings. Nobody touches the private journal and the health part.
