# Maya 5.0: handover, 1 January 2027 (evening)

Base: branch `codex/maya-tiktok-recovery`, commit c727fbd, which was exactly what was installed. This work is on `claude/maya-entertaining`. Nothing was merged into main.

## Done

**She never falls silent any more (the cause was found)**
- `window.Wire.send` waited for the window without a limit. A hidden window reads nothing, its buffer is full after about 270 packets, and then `stage.status`, and with it the whole show, waited for ever. Maya Studio sends two packets a second, so it took about two minutes. Shown with a real socket, and `Tests/test_never_silent.py` runs a whole show against a window that reads nothing. The old code hangs in it.
- Both freezes in the logs of the first live (13:59:30 and 14:20:05) fit: no call to the brain came after them, and the program itself still answered. The log has no stack, so this is the best explanation and no proof. The guard below writes down the place, should it ever happen somewhere else.
- `live_care.guarded`: a turn without any sign of work for 50 seconds is ended, the file and line where it hung go to the page and the activity list, the message goes back into the line once, and the show goes on.
- Work for Robin that runs longer than 90 seconds does not silence a show. Never over Robin, sound, or a question that needs a yes.
- Maya Studio, "Right now": why she is quiet, the last repairs, which brain is on.
- Mute, pause, stop, emergency stop, private talk and an ended live are never overridden.

**TikTok**
- Old messages that TikTok sends again after a new connection are skipped, also after a restart (`Data/state/tiktok_seen.json`, numbers only).
- A viewer may ask for a quiz, battle, word game or boss fight. Only these, one at a time, not when TikTok games are off.
- Bare numbers that nobody asked for get no answer. What she looks up for herself waits behind viewers, and on TikTok she starts no search of her own.

**Her character** (`persona.py`, `director.py`, `show_plan.py`, `banter.py`)
- New WHO and new examples: shorter, concrete, stops after the punchline, celebrates wins, corrects herself. `persona.punch` takes off an empty wise sentence at the end. `persona.MIST` asks for another try.
- Two sets of advice stood in the same prompt. An answer to a viewer gets one now, and a shorter form (no "what next"), so it is faster.
- "Tell me a joke" makes four and takes the best one.
- `BIT`: one situation in five connected steps with a choice for chat, 40 situations. It goes on without viewers and never says that nobody voted.
- "What did I miss": the words of the viewers themselves, the gifts of the break, and who still waits.

**Voice and face**
- The mood changed only her face. Now pace, tone, loudness and a pause before a short punchline follow it, in the same voice (`kokoro_voice.FEEL`).
- VTube Studio: only inputs that the model knows are sent (one unknown name made it drop all of them), also the combined voice inputs that many models use for the mouth. Soft changes of expression, natural blinking, and a connection that hangs is made again.

**Practice**: pretend viewers write like the real ones: short, sudden, Norwegian, wishes, two messages in a row.

## Not done, or not known

- Measured on Robin's PC with `Test Her Brain.bat` (middle answer, wrong or missing of 66): qwen3:8b 1.55 s, 5. qwen3:14b 3.22 s, 3. llama3.1:8b 2.0 s, 3. qwen2.5:14b 2.34 s, 4. After reading the lines: qwen3:14b is the funniest and the most coherent. qwen3:8b told a lonely viewer "I'm not your friend", llama3.1 mixes viewers. Fixed after that test and not measured again: lonely viewers, bad luck, singing, wins, sums. qwen3:14b takes 10 GB of the card.
- Her voice and the avatar were tested with stand-ins. Somebody has to listen and look.
- Orpheus and Lumi were not touched. No stress test over hours. Discord voice is not built.
- `maya_dialogue.py` still has English word lists for wins, food and topics.

## Tests

`Tests/` here needs the folder layout of the program and runs on Windows with the program's Python: `python -m unittest Tests.test_never_silent`. The full set is in `Maya\Tests`.
Known and older: 4 errors in test_live_show on Linux (no Windows calls, no real aiohttp).

## Back to before

`Maya\Backups\2027-01-01-before-entertaining`, "Undo this update.bat". Close Maya first.

## Lumi Spark stays, and a smaller brain (1 January 2027, evening)

- The chosen voice is kept in `Data/state/voice_choice.json`. After a start her brain loads first, then Lumi Spark comes back by itself. No room or a game: the normal voice stays. Saying "switch to your normal voice" ends it.
- `Get The Small Funny Brain.bat` downloads qwen3:14b as Q3_K_M (7.3 instead of 9 GB) and names it `maya-brain:14b`. Not yet tried on the PC: how good it is, and if it fits together with Lumi Spark (3.5 GB free needed).
- qwen3:8b gets a lower temperature (.8) on stage, because it wrote nonsense.

## Laughs and better jokes in the normal chat (1 January 2027, 17:45)

- `maya-brain:14b` and Lumi Spark do fit together on Robin's card (17:38).
- `banter.felt()` gives an answer to Robin a mood, `main._speak_maya_anime_async` puts the sign in for the voice only. Nothing about health, loss or sadness gets a laugh.
- Three of four jokes come from `banter.TOLD` (44), for Robin and for viewers. A joke about something is always made by the brain.

## Gemma 4, songs and glitches (1 January 2027, 18:30)

- Robin tries Gemma 4 with Lumi Spark: cheekier and closer to the subject, about 1.2 s slower than `maya-brain:14b`.
- She is no longer told that practice viewers are invented, and `stage.backstage()` refuses such a line.
- `banter.song()`: a viewer who asks for a song gets a short one of her own at once. `maya_dialogue.GAME`: she never says that she has no games.
- `stage.quirk()`: now and then a stutter, a word three times, or a small scream. Only in the voice, never with a sad mood or a thank you, at most every 35 s. `banter.GLITCHES` on wish ("scream", "do a glitch").

- `lumi_voice.act()` (18:35): coughs, a cleared throat, groans, sniffs and "shh" come by themselves where her own words ask for it (`ACTS`), also in the middle of a sentence. Robin's wish: no viewer can make her do it. Only Robin can type "scream" or "do a glitch", to hear how it sounds.

## After the practice of 18:31

- `banter.SONGS` had been used twice, so private answers after a wish fell back to the slow way ("banter / AttributeError" in the events). Now `HER_SONGS`, and `test_practice_1831` looks for doubled names.
- `points.one_place()`: a ranking tells one place at a time.
- `Logs/maya_pace.log` now says how long the voice took, which mood and which sounds.

## Coughs in the private chat (1 January 2027, 18:55)

- What Robin or a viewer said can be the reason for a cough too (`lumi_voice._CAUGHT`): smoke, drama, "be honest", "did you eat my cake".
- `banter.OPINION`: "what is the biggest tragedy in a kitchen" is a question for her and not for the tools (it took 13 s).
- Answers on the slower ways get the mood `plain`: coughs are possible, chance laughs are not. Facts without "you" or "I" stay as they were.

- `lumi_voice._level()` (19:00): with a cough in the line its peak set the volume, and her words became very soft. Lines with sounds are now levelled by the words.

## Cheeky, no lawyer (1 January 2027, 19:30)

- Robin: she must insult people when it fits and confess silly things a lot. `cheek.py` has the ways (insult, backhand, sorry, confess, drag), the directions, and two segments for when she talks alone: confession and roast.
- `truth.silly()` and `truth._joke()`: an impossible story about her own body or day is a joke and passes. Still refused: that she opened, read, heard, sent or changed something, and anything about what Robin, viewers or files did.
- Unchanged: word list, looks, weight, health, family, money, Robin's private life, kindness for somebody with a hard time. Somebody who writes for the first time gets no harsh insult.

## The personality request (1 January 2027, 19:17 to 20:00)

Done:
- `Brain/personality.py`: 23 traits and six presets (Stream is the usual one, Normal, Chaotic, Savage, Wholesome, Serious). They move how often each way of answering and each thing of her own comes, and the temperature a little. Kept in the prefs. Only Robin: whole sentences to her, or the buttons on the settings page. The voice slider is never moved.
- `cheek.py`: more ways (innocent, scheme, deadpan, beat, absurd, stubborn, drama, comeback), five things she does alone (confession in three steps, roast, plot with a vote, announcement, thought), what a message calls for (roast me, an attack, hurt, a secret), `polite()` against customer service talk, `no_quiz()` against a question behind every line.
- Somebody who says that it hurt gets a plain sorry, and no insults for three hours, or until they ask for a roast.
- `director.perform`: a line in two beats is said in two parts with a pause. When somebody stops her, the second part is dropped.
- Settings for the brain by kind of answer and by model, in `personality.style()`. The size of the context stays 12288.
- `Logs/maya_choices.log`: way, mood, preset, tries and why a try was refused. No word of a viewer and none of hers stands in it.
- `Test Her Personality.bat`: 17 viewer situations, 8 of Robin, all five solo bits and 14 messages with the old answer beside the new one, with the real brain. Add a preset or a brain as an argument.
What was in the way of jokes before: the rule "what you make up, you make up openly", `truth.invented` and `lived` against every confession, plain answers chosen more often than funny ones, and a note that sent every follow-up to a plain answer.
Not done, or not known yet: nothing was judged with the real brain here, because it only runs on Robin's PC. First run the personality test and read it. The numbers in PROFILES and OFTEN are a first guess from that.

## Learning from her own shows (1 January 2027, 19:27 to 22:00)

What it is: a private record of each show, a report with numbers, a second brain that judges lines offline, better answers for weak moments, and a comparison with new messages before anything changes. No model weights are trained.

- `Brain/growth.py`: what she learned, hard limits, versions, the way back. The brain that learns picks names from fixed lists (NOTES, TRICKS, ways). It never writes an instruction, and no words of a viewer reach her prompt.
- `Source/python/experience.py`: the record (`Data/learning/shows/*.bin`, DPAPI, 30 days). Hooks: director (came, said), conversation.robin, stage._free and close_show, tiktok host (ended), emergency, live_care, twitch_chat. Robin's words are never written down. Her lines to Robin only while something is really on air.
- `Source/python/humour_words.py`: signs in chat, and Robin's verdicts ("that was funny", "don't repeat that joke").
- `Source/python/review.py`: everything that is counted without a model.
- `Source/python/learn.py`: a program of its own with a temporary home (`brain_test.setup`). Steps: choose the judge with 12 known pairs, judge up to 30 lines, 4 other answers for up to 10 weak ones, candidate, comparison with 20 messages (pairs judged twice with swapped places). It is taken only when luck would do the same in less than 15 %, and there are not more mistakes or slower answers.
- `Source/plugins/maya_self_learning.py`: when it may run, pause and go on, commands, the page Learning (`learning` messages in main.py), marks, export.
- Ways of answering move only with 12 lines, 2 shows and 4 people (or Robin's marks). Practice never moves them. Traits move only by Robin's marks.
- `stream_memory.used/rested`: a memory rests 20 hours after she used it, and a joke is worn out after 4 times.
- Fixed here: a preset of the personality could not be saved (`activity.save` takes numbers only), so "chaotic mode" ended in an error.

Tested with a stand-in for Ollama: the whole round, a change that is taken, one that is thrown away, a practice night with silence, gifts, interruption and a brain that does not answer. NOT tested: real models on Robin's PC, so how good the judge is and whether her jokes get better is not known. Look at `Data/learning/judges.json`, `Data/learning/reports/` and `Logs/maya_learning.log`.

Limits that are known: while the work runs, nobody can see that another program wants the card, except a game, a show or Robin talking. Counted silence does not know every reason. Laughing after a line is a hint and no proof. Names are replaced as far as the program knows them, so a name that somebody writes about a stranger can stay.

### Training a real model later

Her pairs can be written as `Data/learning/export/sft.jsonl` and `preference.jsonl` (page Learning). For the RX 7800 XT (gfx1101, 16 GB), looked up on 1 January 2027: AMD and Unsloth list RDNA 3 with gfx1101 as supported on Windows, WSL and Linux, with ROCm builds of PyTorch and bitsandbytes, so no CUDA is needed. Unsloth recommends Linux for the broadest support. AMD's own Windows table names the chip gfx1101 but shows the RX 7700 and not the 7800 XT by name, so try it before planning with it. Qwen3 8B with QLoRA should fit into 16 GB, 14B would be tight: both are estimates and were not tried. Ollama documents adapters from safetensors for Llama, Mistral and Gemma, so for Qwen3 merge the adapter, convert the model to GGUF with llama.cpp and make a new Ollama model with another name. Never replace the brain without Robin's yes and a comparison in `Test Her Brain.bat`. A few hundred good pairs, approved by Robin, are needed first.

## Training without viewers (1 January 2027, 21:25 to 22:30)

Built on the learning above. `Source/python/training.py` has the pretend audience (10 characters and new ones), the pretend Robin (only the list ROBIN, nothing private), 17 comedy exercises, 25 scenes in 6 levels, the week, and `Solo`: an empty stream on a clock that runs ahead, 5 minutes to 2 hours. `learn.py` plays them through the code of a real show (`Player`), in rounds of 12 scenes: play, judge, better answers, comparison. After all rounds the whole training has to win one more test with messages that were in none of them, or nothing is taken.

- Brains: Maya's own default brain answers. qwen3:4b plays the audience when it is installed and both fit into the card at once, else her brain plays both. The judge is measured first and is never the brain that wrote the answers. Each round: first all her work, then all of the judge, so there are a few changes of brain and not one for each line.
- `maya_self_learning.py`: wishes (humor, solo, feeling, relations, chaos, live), pause and resume, days and nights (`Data/learning/schedule.json`), daily limit (6 hours), breaks (30 minutes between sessions, 10 minutes after 90 inside one), skills and history (`Data/learning/training.json`), exam: 40 new messages, Maya as she was made against Maya now. When the exam is clearly lost, a way back waits for Robin's yes.
- Practice moves examples and reminders only. Never traits, never how often a way of answering comes, never memories of viewers.
- Silent: no voice, microphone, OBS, VTube Studio, TikTok or internet. Only Ollama on this PC.
- Real time rehearsal measures how long she thinks between lines. The voice itself is not part of it.

Kinds of learning, so that nobody claims too much: practice, examples that are looked up, settings, reminders in the prompt and collected pairs are there. Training of the weights of a model is not.

Tested with a stand-in for Ollama (45 tests in `Tests/test_learning.py`). NOT tested: real models, real time per round, whether qwen3:4b is installed, and whether people find her funnier. Points of the judge are an opinion of a program.

## Maya 6 (2 January 2027)

Branch `claude/maya-6`, made from `claude/maya-entertaining` e97606f. Not merged. Same brain (Gemma 4), same voice, same voice effects. Switch: Learning page, "Use Maya 6", or "Maya, turn off Maya 6". Off means the old orders, the old limits, the old moods and none of the new shows (`Brain/six.py`, `on()`).

What the logs of 1 January showed (132 lines, the real Gemma 4):
- 74 lines were written two or three times. One try is about 2.8 s. So a viewer waited 4.45 s in the middle and 6.1 s in the slow cases, alone 5.7 s and 9.1 s, and 10 of 87 thoughts ended in nothing. The voice came on top: 1.3 s in the middle, 2.2 s in slow cases.
- Most refusals were small: a subject comes back (26), nearly the same (13), a run of the same ordinary words (12).
- The brain read 230 to 340 words of notes with each message, and they fought: insult them, never tease them, apologise.
- "That is not what I asked" was explained to her as the answer to her own question.
- The mood "thoughtful" led for eleven minutes, and silence fed it.
- The training that ended after 2 minutes was stopped by Robin. It was no crash. The page now says why each one ended.

What changed:
- `Brain/six.py`: one shorter description of her (645 words instead of 950), one note for an answer instead of four (`slim`), higher limits before a line is written again (.56 for people, .45 alone on the first try), `stance`/`keep`/`flips` (her opinion of this show stays), sparks: a reaction with a cause that lasts at most 100 seconds or 3 lines.
- `Brain/life.py`: her own little life (8 subjects, Robin can add and remove), Driving School and Tiny Court. Five steps each, to the end, also when nobody writes. Points and cases are counted by the program in `Data/learning/life.json`. No words of viewers are kept there. A practice or a training writes nothing.
- `Brain/mood.py`: moods fade faster. `character.py`: four ordinary words in a row are no reason to write again.
- `maya_dialogue.py`: a correction points to the question that they asked, and says so when it was about something invented. `conversation.py`: no "end with a question" on top of that.
- Marks: too harsh, wrong person, wrong information, excellent comeback, great personality. Too harsh also spares that person for the show.
- The old court vote of `activities.py` rests while Maya 6 is on. One court is enough.

Proof: `Test Maya 6.bat` (`Source/python/maya6_test.py`). 100 turns for the Maya before and the same 100 for Maya 6, with the brain that is on, then ten minutes without viewers. Results in `Data/brain-test/maya6`: report.md with every line and a list where the new one was worse, `blind test.html`, `blind key.txt`, `ten minute show.md`, answers.json. Both sides run without the learned layer, so only the two versions are compared.

Tested with stand-ins: 22 tests in `Tests/test_maya6.py`, and the whole comparison against a pretend Ollama. NOT tested: everything above with the real Gemma 4, the real speed, the voice and the avatar. The goal of 1 to 3 s until the first sound is not proven. With 2.8 s for one try and 1.3 s for the voice it is most likely still about 4 s. The next step for that would be to speak the first sentence while the rest is written, and that touches the voice, so Robin decides.

Known, and older than this: 4 errors in `test_live_show` and those of `test_chronicle`/`test_recollect` on the Linux test machine (no Windows there), the same before this work.

Back to before: the switch. Or, with Maya closed, copy the files from `Backups/2027-01-02-before-maya6` over the new ones.

### First test with the real brain (2 January 2027, 09:33)

Gemma 4, 100 turns each, on Robin's PC. Before against Maya 6: middle time for the line 3.88 s and 1.97 s (viewers and Robin only: 3.81 and 1.94; alone 6.05 and 7.97, so slower), 52 and 24 lines written again, the slowest 5 percent the same (8.08 s). Turns without an answer: 2 and 6. The second brain (llama3.1:8b) preferred the version before 23 times, Maya 6 8 times, no clear answer 62 times. Blind test, Robin chose: before 4, Maya 6 3, the same 3. So it was faster and not better. Tiny Court ran to its verdict in the ten minutes, the Driving School did not get past its first step, and 10 of 27 thoughts came to nothing.

Repaired after it, tested with stand-ins only, not yet with the real brain:
- "No joke, you got really good" was taken for a wish for no jokes, and she answered as if somebody had a hard day. "It really was broken" was taken for a complaint about her.
- "That last joke hurt a bit" got no apology.
- "He lives two hours away" (a brother) became Robin. And Robin stood in 19 of 80 answers, 10 before. Now not again within three lines, unless somebody asks.
- Her own shows and confessions were refused as "that never happened". Now only what sounds real is checked there: Robin, viewers, files, the stream. When one sentence of a line is wrong, the rest is said, and no new idea is needed.
- A sentence about weather in a sketch became "I haven't looked up the weather".
- `maya6_test.py` gives each run its own folder.
- Computer talk: 32 of 89 answers of Maya 6 spoke of data, code, files or the PC without a reason, 8 of 90 before. The higher limit for writing again had let it through. Now her directions say ordinary things, such a line gets one more try, and the "inside a computer" way is only used when somebody speaks of computers. The report counts both this and how often she brings up Robin.

### Second test with the real brain (2 January 2027, 09:44)

Middle time 3.73 s before, 1.97 s Maya 6 (slowest 5 percent 6.25 and 5.72). No answer: 1 and 0. Computer talk 12 and 1, Robin brought up 10 and 5. Driving School ran to its end. Second brain: before 24, Maya 6 17, no clear answer 58. Blind test, Robin chose: before 5, Maya 6 2, the same 3. Both tests together: before 9, Maya 6 5, the same 6. So the version before is still the one he rather hears.

Why, from the lines he chose: Maya 6 was friendly and plain where the other was rude and impossible. The note "rude, funny and shameless, impossible confessions" had been cut down to "straight face", lines that are too nice passed the higher limit, and plain answers came more often. All three are back. Also repaired: "is that really Robin?" got a yes, one subject (a loaf of bread) stayed for six minutes across four parts of the empty show, and the total of the school was read wrongly. Tested with stand-ins only. The blind test has 16 pairs from now on, because ten are few.

## Maya 6.1 (2 January 2027, 10:25)

Branch `claude/maya-6.1`, made from `claude/maya-6` f60d66e. Not merged. Same brain, voice and voice effects. Switch: Learning page "Maya 6.1", or "Maya, turn off Maya 6.1". Off is 6.0. "Turn off Maya 6" is the Maya from before both (`Brain/six.py`: `one()`, `on()`).

What was left after two tests with the real brain: Robin chose the one from before 9 times, 6.0 5 times, the same 6 times. 6.0 had become fast and well behaved. f60d66e gave her the nerve back. And there was a second cause: every answer stood alone. When somebody went on about the same thing, the direction was "build on the detail, give your own take", so a joke never grew.

New, all in `Brain/play.py`, without one more question to the model:
- Playing along: `depth()` counts how often she and this person went back and forth, `move()` gives the step: take it as true and make it bigger, a consequence, it turns around, the end. It takes the place of the old direction and is no addition. Three times in four. Never when it is sad, a correction, a question of facts, a win or a hurt person.
- Two short talks as examples (`TALKS`, written for her), and four old examples went out, so the prompt is as long as before. She may not say them (`copied`).
- A contradiction on purpose passes (`meant`), a forgotten opinion is still caught.
- `Together`: a commercial, a job interview, a product, a holiday, a house rule. Robin says "let's make a commercial". Five steps, each sentence of Robin is one, a viewer may throw something in. "Enough" ends it, something sad ends it, four minutes of silence end it. She may propose one by herself when the two of you are alone. On a show only.
- Her own plans have six parts from the idea to the end, and then a long rest (`ARC`).
- Words for feedback: unexpected, predictable, repetitive, missed opportunity, good reaction. They use the marks that were there.
- `avatar_report` in `maya_vtuber.py`: what this model and VTube Studio can do, also in `Data/state/avatar.json`, when Robin asks for it. It reads only. A suspicious moment tilts her head.

Looked at and not built:
- Speaking while the rest is still being written. Every check (a lie, an insult that goes too far, the same joke again, private things) looks at the whole line, so a first sentence could be out before the line is refused. The voice already begins with the first sentence while it makes the others (`lumi_voice.pieces`). The gain would be about half a second. Robin decides.
- More sliders, a score for each message, more rules: nothing of that.
- The Twitch recordings of the specification could not be watched here, and nothing is claimed about them.

Test: `Test Maya 6.1.bat`. 150 turns for each of the three (20 ordinary, 20 insults, 15 confessions, 15 Robin, 15 feelings, 15 playing along, 10 contradictions, 10 memory, 10 crowd, 10 difficult, 10 alone), in a changing order, 24 blind pairs (12 against each), and `demo.md` with five private shows, 15 minutes alone among them. The second brain as a judge was taken out: in both tests it had no clear answer in six of ten pairs. `Talk To Maya 6.1.bat`: Robin writes, she answers, silent and without a trace. With voice and avatar: practice mode inside Maya, as before.

Tested with stand-ins only: 15 tests in `Tests/test_maya61.py`, 33 in `Tests/test_maya6.py`, the whole comparison and the private talk against a pretend Ollama. NOT tested: the real Gemma 4, whether anybody finds 6.1 funnier, speed, voice, the avatar report with a real VTube Studio. `test_desk` `test_a_busy_stream` fails now and then (also before Maya 6, one of four runs): it counts skipped messages against the clock.

Back: the switch, or with Maya closed the files of `Backups/2027-01-02-before-maya61`.

## Maya 6.2: Live Control Center (2 January 2027)

Branch `claude/maya-6.2`, made from `claude/maya-6.1` ccd01bc, which was installed. Not merged. Her brain, voice, humour and voice effects are not changed. How to make the next update: `LIVE-UPDATE-GUIDE.md`.

New: `live_update.py`, `live_patch.py`, `live_check.py`, `live_parts.py`, `keeper.py`, `plugins/live_control.py`, `interface-src/maya4/live/control.js`, `Source/setup/make_update.py`, `Tests/test_live_control.py`, `Test Live Control Center.bat`.
Changed: `main.py` (the page packet `control`, the start of the two, the same talk after the window loads itself again), `stage.py` (faults are counted per part), `twitch_chat.py` and `tiktok_feed.py` (`again()`), `maya_vtuber.py` (one line of the face is a function of its own; "reload maya" no longer runs a whole file a second time), `Start Maya 5.0.bat` (starts `keeper.py`).

Tested here:
- 46 tests, 100 changes one after the other without more memory, threads or jobs.
- Maya 6.0 loaded in a program and changed to 6.1 while it ran: 10 files, checked in about 1.5 s, switched in 0.07 s, the 15 tests of 6.1 passed afterwards, and the way back worked. That was on Linux, without her brain, voice and window.
- Cost: about 4 MB of memory, 3 ms of work for a look every five seconds, no graphics card.

NOT tested: with the real window, Ollama, Lumi Spark, VTube Studio, OBS, TikTok or Twitch on Robin's PC. Those parts were stand-ins. The thirty minutes test was not run. The button "Start Maya again" was tested with a pretend start only.

Limits: see the guide. A loop that is running ends in its old way. `main.py` and five other files always need a start.

Back: close Maya and copy the files of `Backups/2027-01-02-before-maya62`.

## Maya 7.0: Playground, Request Center, Discord, new window (2 January 2027)

Branch `claude/maya-7`, made from `claude/maya-6.2`. Not merged. It holds the two orders "6.3 Creative Playground" and "7.0 Command Center" in one. How it works and the rules that must stay: `MAYA-7.md`. Brain, voice, voice effects, learning and personality are not changed.

Changed files outside of the new ones: `main.py` (page packet `playground`, CSP for the closed box, popups allowed in her own browser profile), `stage.py` (`asking`), `director.py` (`Lineup.add` asks the playground first), `emergency.py`, `viewers.py` (forget), `live_parts.py` (four new parts), `live_update.py` (version, branch), the window.

Tested: 60 tests in `Tests/test_playground.py`, 8 with the real window and a real browser in `Tests/test_maya7_interface.py` (four sizes, a wish from chat to the stream, a game played by chat, a page that hangs, a window of its own, the old menu). A page that hangs stopped her window for 0.11 s at most.
Stand-ins: Gemma 4, Wikipedia, Wikimedia, Discord, Twitch, TikTok, OBS.
NOT tested: how good the websites of Gemma 4 are and how long one takes, the real Wikipedia answer, the real Discord, OBS with the presentation link, LIVE Studio, windows on three monitors (`play_windows.py` needs Windows), Qwen2.5-Coder.

Back: the files of `Backups/2027-01-02-before-maya7`, or Settings, "The Maya 7 menu" off for the old menu only.

## Maya 7.1 and two developers (2 January 2027, 14:00)

Claude and ChatGPT work side by side now. Read `docs/coordination/` first: CLAUDE-HANDOVER, INTEGRATION-CONTRACT, FILE-OWNERSHIP, SHARED-ROADMAP.
