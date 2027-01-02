# Integration contract, version 1.0

The code is `Source/python/signals.py` and `Source/python/sections.py`. Each promise here that can be tested without hardware is tested in `Tests/test_signals.py`.

Everything runs inside Maya's own Python process. There is no second event bus, no new port and no new package. A renderer in another process gets its data through a small bridge that **ChatGPT** builds (`listen` + `state`, sent as JSON over his own WebSocket on 127.0.0.1). All payloads are plain JSON types.

## 1. Hearing what happens

```python
import signals
ear = signals.listen(fn)                                  # everything
ear = signals.listen(fn, ('speech.start','speech.end'))   # only these
ear.close()
now = signals.state()                                     # how everything is at this moment
```

`fn(row)` gets:

```json
{"v":"1.0","n":17,"name":"speech.start","at":1234.5,"time":1767361200.1,"data":{}}
```

`n` counts up for the whole program. `at` is `time.monotonic()`, for timing inside the process. `time` is the clock, for another process. `lost` is there when the listener was too slow: so many signals before this one are gone.

| Name | data | Sent by | When |
|---|---|---|---|
| `speech.start` | `line, text, public, seconds, rate` | speech_gate | The moment before Windows gets the sound of one sentence. `text` is empty when the line is private |
| `speech.end` | `line, whole, stopped` | speech_gate | The sound ended. `stopped` true: it was interrupted |
| `mood` | `name, strength` | watcher | On change, within a second |
| `face` | `name, strength, seconds` | maya_vtuber | Maya wants this face. Names: happy, laughing, smug, shocked, angry, blush, thinking, sad. `strength` is always 0.7 today |
| `gesture` | `name, seconds` | maya_vtuber | nod, shake, bounce, tilt, gasp, zoom_in |
| `viewer` | `kind, who, amount, practice` | director | A message, follow and so on. Never the words of the viewer |
| `gift` | `kind, who, amount, practice` | director | gift, bits, sub, raid |
| `show` | `name, hosting, quiet` | watcher | `name` '' = no show. `hosting`: 'alone' or 'with Robin' |
| `game` | `running, pc, gaming` | watcher | `running`: a game of hers with viewers. `pc`: the PC game that runs. `gaming`: gaming mode |
| `stream` | `live, obs, recording` | watcher | |
| `microphone` | `on` | watcher | |
| `mute` | `on` | watcher | Her voice is off |
| `emergency` | `on` (always true) | emergency | The red button. It is a moment, not a state. Stop all motion and go to rest |
| `brain` | `model, profile, state` | brains | `state`: loading, online, offline. `loading` and then `online` with a new model = a switch |
| `health` | `part, state` | watcher | green, blue, yellow, red, off, see `live_parts.py` |
| `limits` | `ideas, build, learning` | signals | What is allowed now |
| `performance` | `name, why, by` | **ChatGPT**, through `limit(..., name=...)` | Performance mode |
| `avatar` | `renderer, available, why` | watcher, from VTube Studio or from `signals.face()` | |
| `resources` | free, suggestion: `cpu, ram_free, gpu, vram_used, vram_total, temp` | **ChatGPT**, `signals.send('resources', ...)` | At most once a second. The last one stands in `state()` |

"Watcher" looks once a second at values that the program already knows. It asks no device, no model and no network.

An "avatar reaction" is a `face` followed by a `gesture`. There is no extra name for it.

## 2. Lips

`signals.speech()` gives None when she is silent, else `line, text, public, seconds, rate, position, level`.

- `position` is measured from the moment the sound was given to Windows (`PlaySound`). The real delay of the sound device is **not measured**. Please measure it on Robin's PC and keep one setting for it.
- `level` is 0 to 1, the loudness of the 40 ms that are heard now (`stage.mouth`).
- For vowels: `speech_gate.now` is `(samples, rate, since)`, the real samples of Lumi Spark with all effects already in. Read it, never change it. It is None when nothing is heard.
- Voices that do not go through `speech_gate` (Piper and the other spare voices) give no signals and no position. That was so before.

## 3. Who shows her face

```python
signals.claim('maya avatar')       # the line to VTube Studio rests, yours begins
signals.face(False, 'no model')    # your renderer does not work at the moment
signals.claim()                    # back to VTube Studio
```

Claim only when your renderer really draws. Give it back when it stops: that is the fallback. VTube Studio is the usual one after every start.

`set_avatar_reaction()` and `trigger_gesture()` stay the way in for all parts of Maya and for the brain's tools. They do not know who draws.

## 4. What has to rest

```python
signals.limit('performance', dict(build=False, learning=False), 'heavy gaming', 'World of Warcraft')
signals.limit('performance')       # taken back
```

- `ideas`: what she begins by herself in the playground. `build`: writing websites and games (it waits and goes on later, it is not lost). `learning`: training without viewers.
- **Talking is not in the list, on purpose.** No mode can switch off her answers, safety, mute or emergency stop.
- Several parts can limit at once. One "no" is enough.
- If nobody limits anything, only the old `team.gaming` holds back `ideas`, and the old rules of the learning stay as they were.

## 5. Another brain

Use `brains.switch(name)` or `brains.for_game(on)`. They send the `brain` signal. Do not set `brains.active` from outside.

What stays during a switch, because none of it lives in the model: the talk (`conversation`), her character (`persona`), memory, the show and its director, viewers who wait (`stage`), wishes and grants, mute, pause, emergency stop. Tested with a stand-in: talk, show, a waiting wish, permissions and a build in progress. **Not tested with two real models on Robin's card.**

Rules:
- Every request uses `num_ctx = stage.CONTEXT` (12288). Another number makes Ollama load the model again. `brains.swap` still has the number written out.
- Ask `stage.model()` or `brains.model()` for the name. Never write a model name into new code.
- Two large models do not fit on the card together with Lumi Spark.
- Changing the usual brain or the voice needs Robin's yes. An automatic switch has to be something he turned on himself.

## 6. Pages in her window

```python
import sections
sections.register('performance', page, act, look, again)
sections.refresh()                 # something changed
sections.unregister('performance')
```

The ids are fixed: `avatar`, `performance`, `gaming`, `benchmark`, `hardware`. A page that is not registered is not in the menu. So there are no fake buttons.

- `page()` returns `{"sub": "...", "cards": [card]}`. It may be async. Four seconds, then the page says that the part does not answer.
- `act(name, value)` is a click by Robin. It returns a sentence for him, or ''. 60 seconds. Check every value.
- `look()` returns `('green', 'a sentence')` and puts the part into the Live Control Center. `again()` returns `(True, 'a sentence')` and begins it again.

A card: `title, sub, text, lamp {color,text}, facts [[name,value]], bars [{name,value,of,text}], rows [{title,text,control}], buttons [button], log [lines]`.
A control: `{kind:'switch',act,on}`, `{kind:'choice',act,value,choices:[[id,text]]}`, `{kind:'slider',act,value,low,high,step,unit}`, `{kind:'button',...}`, `{kind:'lamp',color,text}`.
A button: `text, act, value, main, danger, off, sure` (`sure` = a question before it happens).
Everything else is thrown away. Text is shown as text, never as HTML.

For a live picture or a canvas, put a file into `Source/interface-src/maya4/pages/ext/`, see the README there.

Register from a plugin of your own (`Source/plugins/<name>.py`), at the end of the file. Then nothing of mine has to change.

## 7. Errors, and connecting again

- Each listener has its own thread and a line of 400. Slow or hanging: the oldest signals are lost, her voice waits for nobody. An exception is noted (type only) and the next signal comes anyway.
- Your `fn` runs in a thread. Use `loop.call_soon_threadsafe` to reach asyncio.
- Hardware has to be read in a thread of your own. Never in `page()`, `look()` or the program's loop if it can take long.
- After a new connection: first `listen`, then `state()`, then throw away rows with `n` not larger than `state()['n']`.
- An outside renderer that lost the connection goes to a resting face. It must not freeze with an open mouth.

## 8. Private things

Signals hold no private words, no messages of viewers, no memory, no tokens and no paths. `text` of `speech.start` is only there when viewers hear the line too. Do not write it into a log. Nothing that comes in from a renderer or a page may become an order to Maya.

## 9. Changes

New names or new fields: 1.1, 1.2 and so on, old listeners keep working. So read only what you know and ignore the rest. Taking something away or giving it another meaning is 2.0, and both handovers have to say so before it is built.
