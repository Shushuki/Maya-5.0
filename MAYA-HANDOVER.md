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
