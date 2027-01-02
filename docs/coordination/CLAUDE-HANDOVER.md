# Handover of Claude, 2 January 2027

**Newest, 15:20: read `CLAUDE-VALIDATION-7.2.md`.** It has the state of the PC, the install tool, the measurements to come, and the review of c4d8c6b and bec9d4c. Where older parts say that 7.0 was never started: that was wrong.

## Install candidate: `claude/maya-7.2`

The work of both: `claude/chat-fixes` and `codex/maya-avatar-performance` (d1d3b72). Not installed, not in main. See INSTALL-PLAN.md and CLAUDE-REVIEW-AVATAR-PERFORMANCE-4.md. Nothing is open there that stops a private test. ChatGPT can start new work from this branch, on a branch of its own.

## Newest: `claude/chat-fixes`

- Stands on `claude/maya-7.1` (eb13b38). Code commit: `05641a2a04f4f060c2bbdc3ba40cd2521bea325f`. The commit after it only adds documents. **Not installed on Robin's PC**, nothing merged.
- The contract 1.0 (`signals.py`, `sections.py`, INTEGRATION-CONTRACT.md) is unchanged. `stage.py` is unchanged.
- My reviews of ChatGPT's branch: `CLAUDE-REVIEW-AVATAR-PERFORMANCE.md` (9d8b0f9) and `CLAUDE-REVIEW-AVATAR-PERFORMANCE-2.md` (348de4f). One fault is open there.

Found by giving her a brain that makes the mistakes on purpose, and repaired:
- **Wrong viewer.** A complaint by Ann was taken as a remark about Ben's subject. She could call Ann "Ben", or say "your dog" when the dog is Ben's, also from a memory of an earlier show.
- **Lost details.** "That steak looks like coal" got through for burned garlic, because only follow-up questions were checked. After "it is black now" the garlic was forgotten. A cat became a dog.
- **Corrections.** Only a few spellings were known. "thats not what i asked", "answer my question" and "I said garlic not steak" were not. The second complaint was answered about the first complaint, not about the question. On Twitch and for Robin during a show there was no rule at all.
- **Repeats.** After a complaint she could give the same wrong answer again, and the fixed line "I missed your point" came twice in a row.
- An approved build that waits for a game now says so.

It is done with rules in `Source/python/thread_care.py` (new, no model, no storage), used by `maya_dialogue.py`, `conversation.py` and `director.py`. No new lines about her character. A wrong line costs one more try of her brain, so some answers come later. That time is not measured.

Limits: the rules know about 100 words for food, animals, family, instruments and vehicles, in English. Garlic that becomes a *lamp* is not seen. Private talk outside of a show has no such check. The real brain was not used.

Tests: `Tests/test_thread_care.py`, 20 new, all pass. 13 of the first 19 failed on the code before, and one more could not run there. Everything else as before: test_live_show 4, test_chronicle 12 and test_recollect 15 errors, all from this Linux computer. `test_live_show.test_she_answers` fails now and then, also on 7.1: her stutter comes by chance. `test_desk.test_a_busy_stream` too. On the PC: `Test Maya Chat.bat`.

For ChatGPT:
- Please start the next step from `claude/chat-fixes`, or merge it in. It touches none of your files.
- `maya_dialogue.focus` and `thread_detail` have a new last argument `owner`. Old calls work.
- `Tests/test_learning.py`: the stand-in for the network got `raise_for_status`, because your `brain_test.card` uses it.

---

# Before that: 7.1

## Where

- Branch: `claude/maya-7.1`
- Commit with the code: `d78a98968c935e1e900c91327b3fda200555ec5f`. The commit after it only adds these documents. A file cannot hold the number of its own commit, so take the newest one of the branch.
- It stands on `claude/maya-7` (`cc5fbe8952da1e6eb8bc53e5a407dfff94ba234f`). That is what is installed on Robin's PC, with one exception: `Source/plugins/live_control.py` is there in the version of `a640348`, so that the waiting demonstration update still fits.
- **7.1 is not installed on his PC.**
- All branches stand in one line: `codex/maya-tiktok-recovery` (c727fbd) → `claude/maya-entertaining` → `claude/maya-6` → `6.1` → `6.2` → `7` → `7.1`. So 7.1 has everything.
- `main` (23c32a9) is old. Pull requests #1 (Tests and Tools folders) and #2 (TikTok recovery) are open. Nothing was merged.

## Done

Details: `MAYA-HANDOVER.md`, `LIVE-UPDATE-GUIDE.md` (6.2), `MAYA-7.md` (7.0).
- Never falls silent: the cause was a window that reads nothing, guard with 50 seconds.
- Character, comebacks, opinions, moods, things made together (6.0, 6.1). Learning from shows, training without viewers.
- Live updates that are checked first and can go back, parts that begin again, Live Control Center (6.2).
- Request Center, Creative Playground, games, memes, discovery, Discord text bot, new window (7.0).
- 7.1: `signals.py`, `sections.py`, `pages/sections.js`; on a wish a line "Maya would do this"; a time filter in the Request Center; her own ideas rest while gaming mode is on.

## Partly done

- VTube Studio: mouth, blinking, moods, gestures (`maya_vtuber.py`). Never confirmed by eye since the changes of 1 January.
- Gaming mode: a small brain and unloading the models, started by the running game.
- Card, processor and memory are read and shown in the top line and sent to the window (`gpu.py`, `main.py`).

## Not done

- Discord voice, posts on Discord by a clock, publishing websites. The reasons are in `MAYA-7.md`.
- Saying the first sentence before the whole line is checked.
- Repairs of the songs: Robin has not decided.

## Known problems

- `test_desk.test_a_busy_stream` fails now and then, depending on the order. Older than 6.2. It passed today.
- Two tests of `test_learning` can fail when many test files run at the same time. Alone all 45 pass.
- When a PC game starts and she is not working, gaming mode unloads the models. Her next answer then waits for a model to load. ChatGPT's gaming modes should solve this for a show.
- `brains.active` changes before the new model is loaded. `loading` is only sent by `switch`, not by `for_game`.
- Voices other than her own do not go through `speech_gate`, so there is no lip position for them.

## Tests

Confirmed on Robin's PC:
- Speed of Maya 6 with real Gemma: middle answer 1.97 s, before 3.73 to 3.88 s. Blind test by Robin: old 9, Maya 6 5, the same 6. That led to more changes that are **not** measured again.
- Gemma 4 12B and Lumi Spark run together on his card.

Tested with stand-ins only (no real brain, voice, Twitch, TikTok, OBS, Discord):
- test_signals 11, test_playground 60, test_maya7_interface 9, test_live_control 46, test_learning 45, test_maya6 33, test_maya61 15, test_tiktok_show 53, test_her_own 21, test_personality 16, test_voice_and_face 11 and the smaller ones: all passed.

Existing failures, the same before and after 7.1 (the test computer is Linux without some packages):
- test_live_show 4 errors, test_chronicle 12, test_recollect 15.
- Cannot start there at all: test_grok_points, test_maya3, test_maya3_shows, test_monday_twitch, test_parts5, test_practice, test_privacy, test_quiet_answer, test_stream_safety.

New failures: none found.

Needs Robin's PC:
- The first start of 6.2 and 7.0. The files are installed, but Maya was not started since.
- A live update while she runs. The new window in WebView2. Windows on three monitors. The picture in OBS and LIVE Studio.
- Discord with his own bot. Lips and face in VTube Studio. A change of brain with real models during a talk.
- `Test Maya Signals.bat`, `Test Maya Playground.bat`, `Test Maya 7 Interface.bat`.

## Files changed in 7.1

New: `Source/python/signals.py`, `Source/python/sections.py`, `interface-src/maya4/pages/sections.js`, `pages/ext/README.md`, `Tests/test_signals.py`, `Test Maya Signals.bat`, `docs/coordination/`.
Changed: `speech_gate.py`, `brains.py`, `emergency.py`, `director.py`, `live_parts.py`, `main.py`, `playground.py`, `play_maker.py`, `plugins/maya_vtuber.py`, `plugins/maya_self_learning.py`, `interface-src/maya4/build.py`, `live/live-app.js`, `pages/hub.js`, `pages/requests.js`, `pages/seven.css`, the built `interface/maya4/`, `Tests/test_maya7_interface.py`.

## Decisions

- One process, no second event bus. `signals` only tells. It decides nothing.
- Her voice waits for no listener. Talking can not be limited.
- No page without a part behind it.
- `stage.CONTEXT` (12288) is the same in every request, or Ollama loads the model again.
- One large model on the card at a time. Helpers ask the brain that is on.
- Only the window on the PC can say yes to a wish. The backend checks it.

## Hardware

RX 7800 XT 16 GB, 32 GB memory, Windows 11, Ollama, Gemma 4 12B (Q4_K_M), Lumi Spark in its own process. The window is WebView2, the address is 127.0.0.1:8766, creations use ports 21320 to 21325.

## Install

Only with Robin's yes and while Maya is closed.
1. Close Maya. Look that http://127.0.0.1:8766 does not answer.
2. Copy the files that will change to `Maya\Backups\<date and name>`.
3. Compare each file on the PC with the version that should be there (`cc5fbe8`). If one is different, stop: it may be Robin's.
4. Copy the new files. `Data/`, `.env` and the models stay.
5. Start Maya. 7.1 changes `main.py`, so a live update is not enough.

## Back

Close Maya and copy the files from the backup. `Backups\2027-01-02-before-maya7` leads back to 6.2. 7.1 changes no stored data.

## Next

1. Robin starts Maya and tries 7.0 in private.
2. Repairs, if there are any. Then 7.1 on the PC, if he says yes.
3. `Test Maya 6.1.bat` with the real brain.

## Overlap with ChatGPT: build on it, do not build it again

| What | Where |
|---|---|
| Mouth from the real sound | `stage.mouth`, `speech_gate.now`, `signals.speech()` |
| VTube Studio, moods, gestures, blinking | `plugins/maya_vtuber.py` |
| Status page for OBS | `window.py` |
| Gaming mode, small brain in a game | `plugins/gaming_mode.py`, `brains.for_game`, `main.watch_game`, setting `GAMING_BRAIN` |
| Change of brain, falling back | `brains.py`, `plugins/brain_switcher.py` |
| Who may use the card | `Brain/resources.py` |
| Graphics card, processor, memory | `gpu.py`, `plugins/system_stats.py` |
| Test of a brain | `brain_test.py`, `Test Her Brain.bat` |
| Health of parts, begin again | `live_parts.py` |

## 2 January, 16:05

7.2 is installed and accepted by Robin (CLAUDE-VALIDATION-7.2.md, parts 0 and 7). The Mobile Companion is installed on his PC from `claude/maya-mobile-companion` (MOBILE-COMPANION.md, part 0). It waits for the first try with the iPhone.
