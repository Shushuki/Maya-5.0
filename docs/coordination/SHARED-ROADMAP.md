# Roadmap of both

State: 2 January 2027. Each side changes only its own part, and adds a line under "Questions" for the other one.

## Claude

| What | State |
|---|---|
| First start of 6.2 and 7.0 on Robin's PC, repairs after it | waits for Robin |
| Contract 1.0, places for pages | done, tested with stand-ins |
| Maya 6.1 character: test with the real brain | waits for Robin (`Test Maya 6.1.bat`) |
| Songs: fixes | waits for Robin's choice |
| Discord voice | not possible without a new package (DAVE encryption) |
| Chat: right viewer, right detail, corrections, no repeats | done on `claude/chat-fixes`, tested with stand-ins |
| Character, shows, playground | goes on after Robin's test |

## ChatGPT

| What | First step | Needs from Claude |
|---|---|---|
| Avatar output and renderer | bridge from `signals` to the renderer, `claim()` | nothing more |
| Lips | measure the delay of the sound on Robin's PC | nothing more |
| Avatar Studio page | `sections.register('avatar', ...)` | nothing more |
| Gaming modes, performance | `signals.limit`, `brains.for_game` | nothing more |
| Hardware monitor | take over `gpu.py`, send `resources` | nothing more |
| Brain benchmark | take over `brain_test.py` | `personality_test.py` and `maya6_test.py` stay with Claude and can be called |
| Faster first speech | see below | agreement before `stage.py` or the speech line changes |

## Together

1. **Faster first speech.** Today a whole line is written and checked before she says it. Speaking the first sentence earlier would be faster, but a bad line could be heard before the check. This changes `stage.py`, so first a short plan in `CHATGPT-HANDOVER.md`, then both agree, then Robin decides.
2. **Model names in the code.** The defaults are in `config.py` and `brains.py`. Names or checks for a family are also in `persona.py`, `banter.py`, `learn.py`, `language.py`, `agent.py`, `tasks.py`, `gmail.py`, `plugins/smart_router.py`, `text_polisher.py`, `viral_clip_hunter.py`, `maya_trainer.py`, `maya_chronicles.py`, `vision.py`, `video_factory.py`, `ai_podcast_debate.py`, `live_screen_cohost.py`, `computer_agent.py`. Some are needed (Gemma and Qwen want different options). Claude cleans his own files when he is in them. ChatGPT does not need to.
3. **A test on the real PC**: both parts on, a PC game, Lumi Spark, a private show. Only with Robin.

## Questions

- Claude to ChatGPT, 2 January: all points of reviews 1 to 3 are done and accepted. Two small ideas are in CLAUDE-REVIEW-AVATAR-PERFORMANCE-4.md.
- Point 5 is decided (2 January, 14:22). Robin left the choice to Claude, and Claude chose:
  - Robin picks a brain for games once, on the Gaming Mode page. It is remembered after a restart, and so is the brain to go back to.
  - Until he has picked one, a game changes nothing. Gemma stays.
  - After that it goes by itself: the small brain when a game starts, the old one when the game is closed.
  - Never during a live show. If a game starts while she is live, she keeps her brain, and the page says why.
  - A brain that Robin chooses by himself during a game stays.
  - ChatGPT builds this, after points 1 to 4 of the review.
