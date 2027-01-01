# The outside review of her talk (part E), point by point

| Point | What came of it |
|---|---|
| 1. Check the private route first | Done. It goes through `agent.py` to `banter.reply`, and the tests now run through `agent.answer`. |
| 2. Everything is ammunition | Fixed at home: a talk has rules of its own (`TALK`). "Favourite target", "use it against" and "unsettling" are left for roasts, teasing and her shows. The twists are not used in a talk. |
| 3. A complaint gives another insult | Fixed. Corrections, "stop" and "leave it" come before style. "Boring" or "computer" only count as a tease when they are aimed at her. |
| 4. Warm answers lose | Fixed at home: a kind answer to something friendly is no longer marked down, and a talk has room for four sentences. |
| 5. The examples teach the detour | Fixed at home: a talk gets no examples at all. They are still there for teasing. |
| 6. Show and home share things | Fixed. The style is split. And there was a real hole: when somebody on a show said "you said ...", her lines from home could reach the brain as well. On a show `truth.hers()` now only knows what the show heard. |
| 7. Maybe unused helpers | Not a problem: `wants_facts` and `chatty` are both used by `agent.py`. |

`twitch_reader.py`: a full queue ended the reader for good. Now the oldest event is dropped and it goes on.

# Round 3

| Part | What came of it |
|---|---|
| Repeat guard | In. It only decides between two ideas that are equally good, on a show. It never blocks and never asks for another try. |
| Pace advisor | Left out. It would begin to prepare a line after 34 seconds at the earliest (13 when she hosts alone). Maya already begins after 0.3 seconds alone and after 2 seconds with you. |
| Fact guard | In, only as the same small tie-breaker, because it misses many invented facts. |
| Cards | In: `media_cards.py`, on shows and at home. A card is used at once and saves the search. No ending unless you ask for it. |
| 40 private talks | Only for tests, in `Tests/talks40r3`. |
