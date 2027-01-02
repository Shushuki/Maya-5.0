# Maya 7: Playground, Request Center, Discord and the new window

Made on 2 January 2027. Part 1 is for Robin, part 2 for the next developer.

## Part 1: for Robin

### The way of a wish
1. A viewer writes `!website Make Robin a dating website`, or "Maya, can you make a website about soup?".
2. It waits in the **Request Center**. Maya may joke about it. She builds nothing.
3. You click **Approve**, **Edit and approve**, **Reject** or **Later**.
4. She builds it. You see the code and the page in **Creative Playground, Coding Studio**.
5. It is private. Only when you click **Show on stream** can viewers see it, and only this version.
6. A viewer writes `!change make it pink`: that waits for you too.

Commands for viewers: `!website !game !quiz !meme !research !challenge !idea !change`. While a game or a vote stands on the stream: `!left !right !up !down !jump !vote !guess`. They reach the game and nothing else.

### First time
1. **Practice Lab**, "Send the pretend wishes". Try everything in private.
2. **Creative Playground, Permissions**. Everything that others can see is off at the beginning. Switch "Show on stream" to "After my click".
3. **Presentation**: copy the link once into OBS (source: Browser, 1920 x 1080). For LIVE Studio take the other link. When nothing is shown, the source is empty.
4. "By herself" under Permissions lets her make things on her own during a show, when nobody waits. For Wikipedia by herself, also switch on "When she has an idea of her own" and the show (Twitch, TikTok).

### Discord
The steps stand on the page **Discord**. You make the bot with your own account and paste the token only there. Nobody, also no AI, should ever ask you for it in a chat.
She answers in channels that you choose, and private messages only after /chat. Talks are kept in memory for two hours and never written down.

### Windows on your three monitors
The window button at the top: Request Center, Live desk, Website preview and others get windows of their own. Layouts remember their places.

### Something is wrong
- **Emergency stop** at the top right: silence, building, presentation and Discord end at once. Your stream goes on.
- Old menu: Settings, "The Maya 7 menu" off.
- Back to 6.2: close Maya and copy the files of `Backups\2027-01-02-before-maya7` over the program folder.

## Part 2: for developers

Files in `Source/python`: `playground.py` holds the parts together and is the only one that reads clicks (`panel`). `play_rights.py` what is allowed, asked by each part. `play_requests.py` wishes and grants. `play_maker.py` builds. `play_test.py` opens a page in a closed browser. `play_server.py` the closed box and the presentation (ports 21320 to 21325). `play_store.py` creations and versions (`Data/playground`). `play_memes.py`, `play_find.py`, `play_discord.py`, `play_windows.py`. Voice: `plugins/maya_playground.py`. Window: `interface-src/maya4/pages/{hub,requests,playground,discord,center}.js`, `seven.css`; build with `python Source/interface-src/maya4/build.py`.

Rules that must stay:
- Only `playground.panel()` (the window on this PC) and the voice plugin call `approve()`. A grant counts once, for one wish, one version, one order, 30 minutes, and never after a restart.
- A yes for building is no yes for showing. `present()` needs the fingerprint of the version that Robin saw, and the stream gets a copy of these bytes.
- What the brain writes is never run by Python. It is shown with `sandbox allow-scripts` and a CSP without any connection, on `localhost`, while her window is on `127.0.0.1`: two sites, so two processes.
- Her talk goes first: `stage.asking` stops the writing, and it goes on from the last letter.
- Nothing from Discord goes into memory, learning or a show.
- Texts of viewers, websites and Discord are quoted as JSON in an order, and give no right.

Not built, and why: Discord voice (calls need the DAVE encryption since March 2026, no package for it is installed), posts on Discord by a clock (Discord does not allow programs that only keep a server busy), publishing websites (wanted private), several files in one website (one HTML file is safer and easier for the brain).

A live update can change most of these files while she runs, see LIVE-UPDATE-GUIDE.md. `main.py` was changed for 7.0, so 7.0 itself needs one start.
