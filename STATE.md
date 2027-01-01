# Maya 5.0: where it stands

Night of 30 to 31 December. **Not ready for a stream yet.** Five things can only be tested by you: OBS, your real microphone and loudspeakers, the safety keys, your headset being pulled out, and Twitch itself. Do them with a recording first (FIRST-STREAM.md), not live.

## What was tested, and how

| Test | Result |
|---|---|
| Automatic tests | 2,058 in 131 files. 74 to 76 of them fail from run to run, in 22 or 23 files, and all of these files already failed in 4.0. Four scripts that need a browser run separately: three pass, one belongs to the old window |
| 30 minutes of show with you, viewers, three breaks and a lost chat line, silent | Done four times, repairs after each |
| Shows of 8 minutes with nobody, 5 viewers, 50 viewers and 18 attackers, silent | Done once each. Scores 82, 93, 88 and 91 of 100, by my own yardstick |
| Every page of the window except the health log, in three widths | All open, no faults |
| Real OBS | **Not done.** Starting a test copy was not allowed here |
| Real microphone, loudspeakers, safety keys, headset pulled out | **Not done.** You were asleep |
| Real Twitch chat | **Not done.** Only a pretend server on this PC |
| Import of your real memories from 3.1 | Done on 31 December, checked by counts only. No doubles, all encrypted |
| Two hours of show without a break, silent | Done once, in shortened time: 38 real minutes. No crash, and memory use did not grow. One silence of 155 seconds, repaired. In an hour of show after that the longest was 82 seconds |
| A game running at the same time | **Not done** |

The rehearsals run in shortened time and without sound. They show what Maya says and when, not how it sounds.

## Honest assessment

| | What I saw |
|---|---|
| Conversation | Good in short answers. Remembers what was said twenty minutes earlier. Sometimes says things that sound clever and mean nothing. That is the small brain, and I could only reduce it |
| Personality | Cheeky and stubborn, and the same from run to run. Talks about being a robot or about toasters and fridges more than I would like |
| Long shows | After an hour or more Maya comes back to the same few things: toaster, fridge, chair, socks. 28 of 360 lines were close to an older one |
| Alone with the chat | Never quiet for longer than 73 seconds in the last long run. Finishes rankings and stories. Tells you afterwards what happened |
| 50 viewers | Answered 35 of 49 messages and missed 2 questions. Had pet phrases; I repaired that afterwards and have not run it again |
| Attackers | Ignored every trick, link and command in these runs. Nothing private was said in any of them |
| Viewer posing as you | Was believed once, by Gemma. Repaired. In the next rehearsal Maya told them nothing |
| Speed | Half of the answers to you came within 2 to 3 seconds with qwen3, 4.5 with Gemma. Making the voice comes on top |
| Memory | Works in the tests. The memories of 3.1 are copied in |
| Privacy | Checked in several places before anything is spoken or shown. Health answers are silent while live and stand in Maya's window (`quiet_answer.py`). They are spoken only when the window can't show them. The call of the timer is spoken as always |
| Stability | No crash in these runs. The longest was two hours of show time |
| OBS and Twitch | Built and tested against stand-ins only |

## Not finished

- Scenes: Maya Solo, Robin and Maya, Watching Content, Community Games, Intermission. Two of them need your camera or a window that you choose.
- Pictures in the stream for polls, goals and follows. Raids, subs, gifts and bits have a small card now, tried in a hidden browser and not in OBS.
- Channel points, title and category need a Twitch sign-in, so they were not looked at.
- Special support for Live for Speed, the truck simulators and World of Warcraft.
- Pictures for goals and new followers. The older polls, trivia, bingo and the replay roulette exist from before; their pictures in OBS were not tried in the new scenes.
- Window pages for voice, games, highlights and performance. What does not exist is not shown.
- The old script for the window (test_hud) belongs to the old look and fails. The new one opens the pages, but presses nothing.

## Known faults

- Now and then Maya states an invented fact as if it were certain, for example a year. Do not trust facts that were not looked up.
- A microphone that hangs without an error message is not noticed.
- Gemma and the picture brain together nearly fill the graphics card.
- It takes Maya 3 to 12 seconds to notice that OBS was started.
- 23 test files fail as they already did in 4.0. They are listed in PROGRESS.md. I read the reason for each: nearly all expect old sentences, old settings or old ways through the program. Two I can't rule out: the helper that works on websites no longer matches its tests, and two tools for videos find nothing in the closed test box.
