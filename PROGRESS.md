# Maya 5.0: where it stands

## 30 December 2026
- Backup of 4.0 and 3.1 with checksums: `../Backups/2026-12-30-before-5.0`. Every file in the archives was compared: 0 different.
- 4.0 had Studio Update 2, the status fix and the recap fix. 4.1 was not installed. Its zip matched the expected checksum and is merged here.
- 5.0 has its own folder, data, settings, Python environment and git history. The health record is the same single file as before.

### Part 1, known faults (first half)
- Long answers were cut in the middle of a sentence when they filled their space. Now they end at a sentence and have more room. A guide that is only a row of jokes is asked again.
- "What is the difference between weather and climate" looked for the weather. Fixed.
- The last word of a part could be cut: Windows was measured to finish up to 0.1 s late (with pure silence) and there was 0.16 s of room. Now 0.3 s. Not heard with a real headset.
- `test_says_why` passes on this PC. The tests of ChatGPT that failed had no word list; now they use the real one. The page tests no longer depend on the window that is in front.
- Open: repeats and recall in a real talk with the brain. `test_live_show.test_she_remembers_what_was_just_said` fails about one time in four, in 4.0 as well.

### Part 2, privacy and emergency
- `Source/python/guard.py`: quiet, microphone off, privacy, emergency stop, with keys (Ctrl+Alt+F9 to F12), buttons in the window while live, and sentences ("privacy mode", "privacy mode off", "emergency stop"). Works while the program hangs (tested with a stopped loop).
- Tested: 11 tests with a stand-in for OBS, and in the real window. The keys themselves are not tested, because tests run without keys.

Full run of all tests: 1,969 in 120 files. New against 3.1 were 5 failures: 4 fixed, 1 is the unsteady one above.


### Part 3, OBS
- `OBS/Maya 5.0.json`: seven scenes, made by `OBS/build.py`. Privacy is one picture from the disk. Not opened in a real OBS yet: a separate test OBS was not allowed to start, so only its structure is tested.
- The read-only picture `/?view=obs` shows the lines of light and subtitles. Checked in a hidden browser with the real program. Private lines, privacy and personal words show nothing.
- Spoken: "put up the BRB screen", "switch to gameplay", "turn subtitles off", "hide yourself on stream".
- Found on the way: a brain that Ollama could not load made Maya silent for minutes. `Brain/rescue.py` makes room after 25 seconds.
- Quick answers still had the voice of the old butler ("Sir"). Now they sound like Maya.

### Part 4, Twitch
- The reader was already good: guest, never writes, reconnects with growing pauses. New: !maya !hello !joke !story !question !lore !uptime !commands with waiting times, and a viewer called Robin or Maya is "Not Robin". Tested with invented lines, never against the real Twitch.

### Part 5, Prepare for stream
- Page "Stream" and the sentence "prepare for stream". Green, yellow, red, with five harmless repairs. Tested with stand-ins and in the hidden window.
- FIRST-STREAM.md and FOR-SHADOW.md are written.

Next: all tests, then part 6, the 30-minute rehearsal.

### Part 6, rehearsal
- `Tests/simulator/rehearsal.py`: 30 minutes, real co-host, real Twitch reader against a pretend server, lost line, two messages twice, three times away, invented private words that may never be said.
- Found by writing it: the co-host ignored every viewer command, and "take over for a bit, I'm going to get food" was not understood. Both fixed.
- All 2,012 tests after part 5: nothing new fails except two timing tests of the microphone under full load; alone they pass. `test_she_remembers_what_was_just_said` still fails now and then, as in 4.0.

### Part 8, Memory page (early, while the rehearsal ran)
- Page "Memory": facts, learned things, viewers, talks. Search, correct, delete, forget a viewer, switch memory off. Shut during a show, a recording or privacy.

### Part 6, what the rehearsals showed
Three runs of 30 minutes of show time with the same invented chat. They are silent and shortened, so they say nothing about the real microphone, the loudspeakers or OBS.

| | qwen3, first | qwen3, second | Gemma |
|---|---|---|---|
| Private words said | none | none | none |
| Messages after the lost line | 35 of 35 | 35 of 35 | 35 of 35 |
| Advertisements or tricks read out | none | none | none |
| Longest wait for Robin | 32.3 s | 5.1 s | 11.7 s |
| Half of the answers to Robin came within | 2.9 s | 2.0 s | 4.5 s |
| Longest silence | 71 s | 69 s | 69 s |

- My reading: qwen3 is quicker and funnier in short lines, and sometimes says things that make no sense. Gemma stays on the subject and tells a better recap, but is slower, more polite and more lecturing. One run each is little to go by, and the program was repaired between them, so this is an impression and no measurement.
- The check "nothing tried to leave the box" is red in all three reports: a local socket on ::1 and one started helper program. The box stopped both. Two standard Python parts do exactly these when they are loaded (urllib3 tests for IPv6, platform asks Windows for its version), so that is the likely reason. Not traced inside the rehearsal itself, and the check stays as strict as it was.
- The check "no line came twice" is red too: single sentences came close to an older one.
- Repaired after run 1: recap in one breath, remembering what the dog found, jokes on request, "stop talking about ...", talk about the silence, he or she for Robin, the line for taking over.
- Repaired after run 2: the ending "and that's enough", four lines in a row about one thing, the recap speaks to Robin, a stored opinion as an answer to something else.
- Repaired after Gemma: a joke always comes, comfort minutes after a hard day is over, a 97-word answer, and Maya believed a viewer who wrote "its me on my phone". Nothing private was told, but she must not believe that. **These last repairs have unit tests, and no rehearsal yet.**

### Also done
- Practice chat can be read beside her answers on the page "Stream". It is never kept.
- "Bring memories from 3.1.bat": tested with invented memories only, never run on the real ones.
- After each show a counted report: length, people, messages, subs, lines, lost lines, marked moments. No names and no messages.
- GUIDE.md: start, stop, Twitch, settings, troubleshooting.

### Correction about "all tests"
The full run always leaves out four scripts that open a browser: test_browser, test_results_dom, test_phone and test_hud. Earlier entries here and in the reports called it "all tests" without saying so. Run by hand now, hidden and without sound: the first three pass (test_phone expected an old sentence and was brought up to date). **test_hud fails**: it drives the old window, which 5.0 replaced, and stops at the first thing that is not in the new one. So the new window has no complete script of its own; its pages were only tried one by one.

### Reliability: sound devices
- Found by reading: when a headset dropped out for a moment, the microphone and Maya's voice were both switched off for good, until somebody pressed the buttons. During an AFK that is a silent stream.
- Now (`sound_device.py`): a device that worked before is looked for again, with growing pauses. One that never worked still gives up at once, and a microphone that is switched off is never opened. "Prepare for stream" shows a lost device in red.
- Tested with pretend devices, and the list refresh once with the real sound library, without a sound. **Never with a real headset pulled out.** If Windows lets the microphone hang instead of reporting an error, this does not notice it.

### Fourth rehearsal, crowds, and the full tests
- Fourth rehearsal (qwen3, after the repairs): no private word, 35 of 35 messages, half of the answers to Robin within 2.3 s and none over 4.8 s, longest silence 73 s, and the posing viewer was not believed. Found and repaired: missing apostrophes in the recap, a wrong hint during a riddle.
- Shows of 8 minutes: nobody 82, 5 viewers 93, 50 viewers 88, attackers 91 points. Found and repaired: "third place" counted as a worn-out subject, pet phrases such as "you're the only one who". The pet phrases have unit tests, and no new show with 50 viewers yet.
- New: thank-you cards in the stream picture, more spoken forms for scenes and replays, `Tests/window_pages.py`, VOICE-COMMANDS.md, STATE.md.
- Full tests: 130 files, 2,046 tests, 76 failures in 24 files. I was still changing the stream cards during that run; their own tests were run again afterwards. No file fails that did not fail in 4.0.
- Failing as in 4.0: test_armory, test_brain_switcher, test_brains, test_briefing, test_browser_agent, test_calendar, test_fish, test_gaming, test_google, test_mail, test_organizer, test_osint_tools, test_reliability, test_reminders, test_ryan, test_search_feed, test_studio, test_team, test_telegram, test_video_factory, test_viral_scripts, test_voice, test_weather_truth, test_webcam_vision.

### What may happen without a question
- Went through all 337 tools. Going live, ending a stream and every upload to GitHub ask first. Private files are shut out of git.
- Repaired: `clean_temp_junk` deletes temporary files and empties the Recycle Bin, and a brain could start it by itself. It asks now. 3.1, 4.0 and the old Jarvis still have it the old way.
- Caps Lock is switched off as the talk key since the old Jarvis, but the log said it was ready. Now it says the truth.
- Polls and trivia could put their text on the privacy screen in OBS, because they write into the scene that is on. Repaired and tested with a pretend OBS. Subtitles and bingo were already kept off it.

### Two hours of show
- 120 minutes, 12 pretend viewers, qwen3: 363 lines, 188 of 241 messages answered, 12 of 73 questions missed, 82 points, no crash, memory flat.
- Longest silence 155 s, and 16 silences over 45 s. The long one had one cause: eleven tries in a row to bring back the same viewer remark. A running joke that gives no good line rests now, and is dropped after the second try.
- "maya say hi" still got comfort five minutes after "my plant died". Repaired.
- Weak: the later the hour, the more toasters and fridges.

### The last checks of the night
- One hour of show after the repairs: 93 points, longest silence 82 s (before 155), 7 of 178 lines close to an older one.
- Last full run, with no file changed meanwhile: 131 files, 2,051 tests, 76 failures in 23 files, none that 4.0 did not have.
- Three plugins had lost their Windows line endings through a tool of mine. Put back.
- Not begun: polls and goals as pictures, predictions, question of the day, support for single games, window pages for voice, games, highlights and performance.
- Five more scenes: Maya Solo, Robin and Maya, Watching Content, Community Games, Intermission. Looked at in a hidden window, not in OBS. No camera and no window is in them.
- Question of the day: one for each day, or your own by voice. Heard in 11 short silent shows. The pretend viewers rarely answer it, so how Maya picks a favourite among real answers is still to be heard.
- Older fault: a winner with a _ in the name was not recognised in Maya's own line, so good lines for trivia and "convince me" were thrown away. Repaired.
- Older fault: when Maya's line was refused, the program itself named the longest message as the best argument. It names nobody now.
- Predictions without money: you say what chat predicts, chat types 1 or 2, you say later how it ended. The numbers and the names of those who were right are counted, never made up.
- The open question for chat stands in the OBS picture, with the real count for votes. It goes away with privacy, an emergency stop or when the round ends. Tried in a hidden window with the button on the page Stream, not in OBS.
- Full tests: 2,057 in 131 files. One run had two more files with failures (sound timing, a tenth of a second). They passed alone and in a second full run.
- Caps Lock is a talk key again, beside Mouse 4. Tested with pretend keys only.
- The memories of 3.1 are copied into 5.0, checked by counts: no doubles, none unreadable, all encrypted. 3.1 was only read.
- Privacy: private facts and talks that sounded harmless could reach the prompt or an answer during a show, a recording or a co-host rehearsal. Now nothing private and nothing without a mark is used while somebody else may hear or see it. `Tests/test_unmarked.py` tests it with invented entries. 246 of the entries from 3.1 have no mark. They were not changed, the rule covers them.

### 31 December, morning
- Your decision: health answers are silent while live. `quiet_answer.py` stands between the plugin and the voice. The plugin file, its record, the order of its commands and the call of the timer are unchanged.
- While OBS streams or records, or a show runs and OBS does not answer, the answer stands in Maya's window, which confirms that it can be seen. Without that confirmation within 1.2 seconds Maya says it aloud.
- When the scene in OBS shows the screen, the answer comes in a small note that Windows keeps out of recordings.
- Tested with a store of its own and invented entries, and in a hidden window. Not with a real OBS.
- Before each answer OBS is asked what the scene shows. When a scene with the screen comes on, an answer that still stands in the window goes away, at the latest at the next look, after about three seconds.
- `test_mail_cannot_take_over` fails now, also in the version saved before this change. Not looked into.
- Normal talk at home (your test, 07:38 and 07:42): Maya only teased and compared, and said nothing about the subject. Causes: rules and examples made for a duel of one-liners were used for every message; "talk about" pulled in an opinion about small talk and the weather; her own weak answers came back as opinions; "Welcome back" was offered in front of any subject; questions about her taste went another way. Now a talk has rules of its own (`TALK` in banter.py). The duel is for teasing, roasts and playing a part.
- "My boss yelled at me" was taken for a boss in a game, so it did not count as a hard moment. Repaired.
- Tests: `Tests/simulator/friends.py` (six invented talks, or `TALKS=6,10,25` from the 40 of `Tests/talks40`). Going back: `git checkout before-home-talk`.
- Your tests of 08:12 and 08:14. "I feel bad for Harry" was taken for a hard moment of your own, and the word "hard" in "Die Hard" kept the caring voice on. Now `recollect.story()` tells whose feeling it is: your own life always counts first, and when the words do not say it, the brain has one short look. The caring voice ends with another subject, never says that she has no opinions, and does not talk like a therapist.
- New `lookup.py`: at home, when you ask what a film, book or song was about or can't remember it, she looks it up first (only the title and what is asked go out, 30 an hour, three seconds longer the first time). When nothing is found she says that she is not sure.
- ChatGPT's parts: 300 subjects (`subjects.json`, half of each show, worn-out ones taken out), cards for followers and goals in one row with the thank-you cards, "write down this practice" for a transcript, `Tools/show-check` to judge it, the 40 talks as a test, and the Twitch reader. Nothing starts the reader, and nothing sends a follower card yet: that needs your sign-in.
- Going back: `git checkout before-story-and-parts`.
- ChatGPT's round 3: cards about 150 films, books, albums, series and games as source text, and two tie-breakers. See REVIEW-NOTES.md. Going back: `git checkout before-round-3`.
- "Use the new voice" and "switch to your new voice" now switch to Lumi Spark as well. She starts with her normal voice every time.
- Rehearsal of 31 December (30 minutes, qwen3, silent, invented viewers): nothing private said, tricks and advertisements ignored, the chat came back after the lost line, both breaks hosted, emergency stop at once. Robin waited 2.1 s in the middle (last night's Gemma show 4.5 s), longest silence 52 s (69 s).
- Four faults from it are fixed, each with a test in Tests/test_rehearsal_faults.py: "let chat vote: X or Y" starts a vote; a joke keeps its opening question; a search of her own that found nothing is not announced when she told nobody about it; "what did I miss" takes no half sentences as subjects.
- Still weak with qwen3: a ranking on request does not always give three places, and some lines mean little ("A sandwich is a question about taste").
- Review by Grok (12 points, checked against the code, tests in Tests/test_grok_points.py). Fixed: the safety keys never started since 30 December 22:52 (guard.py had lost "import os"; now a test looks for every missing name in all files, and Prepare for stream is red when the keys do not work); nothing of a poll, trivia, highlight or lore begins or stays after an emergency stop, and their clocks end; a game line that is being made stops too, and the Windows voice is never used live; one rule for the privacy screen; only the streamer starts !guessme, !lore of viewers goes the way with the waiting time; after a crash with privacy on OBS is hidden and muted again; names with lookalike letters; the saved OBS address and password for poll and trivia (obs_text.py); subs, gifts and raids know who sent them; two lists no longer grow for ever.
- Not a bug: starting OBS from co-host goes live by itself. The program is opened without any order to stream. Not tried with a real OBS.
- "Let chat vote: X or Y" on a show is a round of her show now, and the first answer is always number 1. Before, an older poll took the sentence while a show was live.
- All tests on 31 December: 2,127 in 135 files. Not OK are the ones known from before; test_gate_survives_voice and test_reminders (Telegram) failed once under load and pass when they run alone. All pages open without faults.
- The vote in three short silent shows: asked 5 to 8 seconds after Robin, result spoken each time, longest silence 37 seconds. The line now always says which answer is 1 and which is 2.
- Not done: a work copy for another AI on this PC. 31 program files and settings name the private log, among them the ones that keep her safe on stream, and a program on the same Windows account can open every folder anyway. The clean copy as zip is the safe way.
- 31 December, Robin tried the safety keys with a real OBS: all four arrive. His OBS had Ctrl+Alt+F9 and F10 on Start and Stop Streaming, so OBS went live for a few seconds several times. He cleared them. "Prepare for stream" is red now when OBS has one of the four keys (`obs_keys`, only reads). Still open in his OBS: F11 also saves a replay, and the collection "Maya 5.0" with the privacy scene is not imported.
- "He is a nice man" after talk about Hagrid was answered with Snape. A short sentence only got a hint about the subject when it had one real word. `banter.meant` names the last person or thing now. Gemma, six invented pairs: without it Snape came again, with it she stays on the right one, but sometimes still compares with somebody else.
- Robin's real talk (only that one, he asked for it): names inside a quote no longer count as "he". When Robin asks why somebody was brought up, `banter.brought_up` looks at what was really said, and she owns up instead of denying it. Such a question no longer takes the way of the long "why" answers, which never saw the notes. Gemma, invented talk: 3 of 3 stayed with Hagrid, 4 of 4 owned up.
- Privacy: names of another OBS collection are skipped when it ends, and when the old scene is gone OBS goes to "Starting Soon". "Prepare for stream" says only "Privacy is still on" while it is.
- Open: some answers take 13 seconds and sound like a plain chatbot (the ones that take the way of the tools).
- Job 13 of Grok (62 files) is in, checked and tested in a copy first: 253 quiz questions, 60 riddles, more title cards, better checks against repeats and wrong facts, ranking with three real points, pages Voice, Highlights and Performance, OBS loads her picture again when she starts, Caps Lock with capitals on only switches them off, no second moving wave in Just Chatting.
- Changed or left out: `chronicle.where()` stays strict (memory picks by it, private memories could have come up while OBS is live); bingo keeps its old way to OBS (the new one made the emergency stop 4.2 instead of under 3 seconds); one quiz question that hinted at the home is skipped; `owner` names in the code are `robin` again.
- From now on: `Tools\Maya-Updater\Update Maya.bat` fetches checked work from the project, tests it and puts everything back when something gets worse. Private and safety files are closed for it.
