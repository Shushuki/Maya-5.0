# The window of Maya 4.0 and how the program talks to it

`index.html`, `style.css` and `app.js` are the whole window. No library, nothing inline, no outside address, so the page rules of 3.1 (CSP) can stay. The address is taken from the page itself, never a fixed port. They are built from `Interface-Preview/src` with `python tools/build_live.py`; do not edit them by hand.

Agreed with the 4.0 work on 30 December 2026. A working agreement, not final: the design report for Shadow comes first.

## The line
`/ws`: one WebSocket, every message is `{"kind": ..., "data": ...}` as in 3.1. If it breaks, the window says so and tries again (1, 2, 4, then every 8 seconds).
`/ws/stream`: read-only, for the OBS picture (`index.html?view=obs`). Send only `state`, `mood` and `level` there. It must work without the first page being open. The page shows no text in this view, whatever arrives.

## From the program to the window
| kind | data | what happens |
|---|---|---|
| hello | version, user, state, mood, mode, modes, mic, sound, pages | first message. Only what is in it is shown. `modes`: the modes that really work. `pages` is kept for later pages |
| state | idle, listening, thinking, speaking, researching, executing, error, interrupted, sleeping | error and interrupted pass by themselves |
| mood | name, strength 0 to 1 | an unknown name counts as neutral |
| level | 0 to 1, about 30 a second | her voice while speaking, the microphone while listening. After half a second without one the lines rest |
| sentence | id, on, text, private, cut | subtitle |
| user, start, token, reminder | text, or `{text, private}`; start also `{private}` | conversation |
| tool | name, text, icon | a result card |
| done | | a short friendly movement |
| approval | `{id, name, args}` or null | asks "May I do this?"; null takes it back |
| mode | name, streaming, gaming | streaming shows "You are live", gaming saves graphics power |
| mic | true/false or `{on}` | |
| output | true/false | her voice on or off |
| log, partial | text | one quiet line above the bar |
| clear | | empties the conversation |

The words of 3.1 also work: state as free text (Thinking, Working, Looking, Standing by), `playing`, `record`.

## From the window to the program
As in 3.1: `question`, `push`, `interrupt`, `micSet`, `outputSet`, `decision {id, allow}`. New: `modeSet` with a mode name. The window changes a switch only after the program has confirmed it. Closing an approval with X or Esc means no.

## Private things
Everything with `private: true` is masked until a click. While `streaming` is true it is masked again, cannot be opened and is not found by the search. The window cannot know what is private: **the program must set the mark**, above all for the health log.
Every text is shown as plain text, never as HTML.

## Not in it yet
Studio, Personality, Memory, Vision and Tools exist only in the preview with sample data. Each gets its place when the program has the real function, so nothing is shown that does nothing.

## Tests
`tools/test_live.py` (stand-in program, silent, hidden) and `tools/flash.py` (at most 2 flashes a second in any spot, also with a wildly jumping voice level).

Maya 7: the window sends `playground` ({do, ...}, see playground.panel). It gets `played` {said}, `play` (the playground), `wishes` (the Request Center), `doing` (the line at the top), `note`, `source`, `pictures` and `blank`.
