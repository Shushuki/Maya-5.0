# Maya on TikTok

She is the same Maya as on Twitch: the same brain, memory rules and emergency stop. Only the chat comes from TikTok.

## Once: the screen for the phones

1. Start Maya and VTube Studio. In Maya's window open **Stream**, card **TikTok**, and press **Copy link**.
2. In TikTok LIVE Studio choose a **portrait** scene and add these sources, from back to front:
   - your background, or a **Link** source with `http://127.0.0.1:21300/portrait?bg=1#tiktok.studio` for Maya's own
   - **Maya's figure**: a game or window capture of VTube Studio (transparent background on)
   - a **Link** source with the copied link `http://127.0.0.1:21300/portrait#tiktok.studio`: gifts, subtitles, questions, titles
3. Make the Link source 1080 x 1920 and let it fill the scene. Keep her face in the middle. TikTok covers about the lowest third with the chat.
4. Check that LIVE Studio records the sound of the PC, or nobody hears her.

LIVE Studio refuses addresses with 127.0.0.1 ("Enter correct URL"). The ending `#tiktok.studio` helps. If not, use `http://localtest.me:21300/portrait`, a public name for your own PC.

If the Link source stays a tiny red box, that is a known fault of LIVE Studio. Then build the same picture in OBS in 1080 x 1920 with browser sources,
press **Start Virtual Camera** there, and add "OBS Virtual Camera" as a camera in LIVE Studio.

## Every live

1. Start the live in LIVE Studio, and TikFinity if you use it.
2. She comes by herself when LIVE Studio or TikFinity is open and the live has begun. It can take two or three minutes. Or press **Connect TikTok**. TikFinity is used when it runs. Otherwise, or when it is silent, she takes the direct way.
3. At the end: "Disconnect TikTok". When the live ends first, she stops by herself.

## What she does

| On TikTok | Maya |
|---|---|
| Somebody writes | Answers, like on Twitch. Norwegian is understood, the answer is English |
| A gift | A card with the picture, the name and the gift at once. Then she thanks for it, by name |
| A gift from somebody who gave before | She knows what it was and when, and is surprised again |
| A combo | The number on the card grows. One thank-you at the end |
| Many small gifts at once | One thank-you for all, with names |
| New followers, shares | Thanked together, at most once a minute |
| Somebody joins | Nothing |
| Active viewers | Titles: Friendly Face, Regular, Chat Captain, Right Hand, Living Legend. For givers: Kind Soul, Treasure Keeper, Royal Guest |

## The fun

| What | How it works |
|---|---|
| Goal bar | Starts with new followers. Reached: she celebrates, and the next goal comes by itself |
| Big gifts | 100 coins: a golden card. 1,000: the whole screen and a shocked face. 10,000: the full freak-out |
| What a gift makes her do | Finger Heart a compliment, Perfume a little song, Doughnut a joke, Hand Hearts teases Robin. The strip at the top tells viewers now and then |
| Chat battle | Viewers type 1 or 2. One vote each, 75 seconds |
| Quiz, guess the word, boss fight | Typed in chat. In the boss fight every comment is a hit |
| Like meter | The thin pink line. When it is full she does something silly |
| Top gifters | The best three of this live, for some seconds every few minutes |
| Lives in a row, birthdays | "5 lives in a row" on the card. Birthdays are kept as day and month, never a year |
| Break | Say "I'll be right back". The screen says so and she runs the show. Say "I'm back" |
| By herself | She comes when your live begins, and starts a game every 7 to 11 minutes when at least three people write |
| Recap | After each live in `Data/TikTok recaps` and on the page Stream. Names, gifts and numbers, no messages |

## You can say

"Connect TikTok", "TikTok status", "Pause TikTok", "Resume TikTok", "Disconnect TikTok", "Mute TikTok viewer NAME", "Give NAME the title QUEEN OF ROSES",
"Remove the title from NAME", "TikTok titles off", "Put GOAL TONIGHT: THE CASTLE on the TikTok screen", "Clear the TikTok screen", "Open the TikTok simulator",
"Set a goal of 50 followers" (or likes, gifts, comments), "Clear the goal", "Battle cats vs dogs", "Start a quiz", "Start a word game", "Start a boss fight", "Stop the game",
"Show top gifters", "When someone gives a Doughnut, tell a joke" (or sing, roast me, give a compliment, do nothing), "TikTok auto off", "TikTok games off", "TikTok recap".

## The simulator

Start Maya, then **TikTok Simulator.bat** or the button on the page Stream. Pretend viewers chat, give gifts, follow and troll, and Maya really thinks and speaks.
It has viewers of its own: nothing is kept, nothing goes online. It does not run while you are on TikTok or OBS streams.

## Private

- On TikTok she is live now. Before, only OBS, Twitch and YouTube counted, so private memories were open to her while LIVE Studio was streaming.
- Lines about your feelings, love, health or home are stopped before they are spoken. Viewers who ask hear that it is yours to tell. Only you can have such a thing said, with "tell chat ...".
- Viewers can open nothing on this PC. Their words only ever reach her brain as text.
- "!forgetme" deletes a viewer, also from the TikTok list (`Data/state/tiktok_people.json`: names, gifts and counters, no messages).

## For the next one who works on this

`plugins/maya_tiktok_host.py` (the viewers, commands, simulator), `python/tiktok_feed.py` (TikFinity and the direct listener), `python/tiktok_people.py` (who gave what, titles),
`python/tiktok_fun.py` (goal, games, meter, freak-outs, recap), `python/tiktok_screen.py` and `interface/tiktok/` (the pages), `%LOCALAPPDATA%/MayaDirectLive/listener.py` (the direct way). Tests: `Tests/test_tiktok_show.py`.
`interface/maya4` is built from `interface-src/maya4` with build.py. Its source had fallen behind, and is in step again since 1 January 2027.
