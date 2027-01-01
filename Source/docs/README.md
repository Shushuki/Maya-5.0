# J.A.R.V.I.S. | Windows local assistant

## Small talk in quiet moments

- When nothing happens and nobody writes in the Twitch chat, Maya says something by herself: the next part of one of her running stories, something from earlier in the same stream, a short question to you, or only a hum or a sigh.
- Live: after two to six quiet minutes. Not live, with you at the PC: after eight to twenty. Not live and nobody at the PC, or a game while you are not live: nothing.
- "Small talk off", "small talk on", "small talk now". Off also counts for her own Twitch show, so then she only answers the chat there.
- She stops when somebody writes in chat, when you give her a command, or, with the microphone on, when you start talking. After Stop she leaves it for ten minutes.
- Twitch only gives the number of viewers to registered programs. So she does not know it, and she never says that somebody or nobody is watching.
- Health, messages, saved memories, logins and names are never used. What people wrote in chat is forgotten when the stream ends.

## Pictures and videos by voice

- "Draw a wolf in the snow", "Create a tall picture of a lighthouse", "Create a video of a car in the rain": Maya answers at once and you can go on talking. A card shows how far it is, and she tells you when the picture is on the screen or the video plays on a loop.
- "Animate the last image", "Animate the last image so that the wolf howls", "Turn that picture into a video". With a picture open: "make another one", "close the picture".
- "Cancel the video", "Show the last video", "Show the last picture". When another card is open, her work shows as a small line at the bottom instead.
- Everything is made on this PC by ComfyUI and saved in the folder outputs, next to Start.cmd. Videos have no sound. On the RX 7800 XT a picture takes one to two minutes, and a video of 5 seconds (960 x 544) about three.
- It needs the whole graphics card and a lot of memory. She stops for a game, and she does not start when Windows has too little memory left. The largest open program is then named.
- When the timer of the seizure log starts, a picture or video that is being made stops at once.
- "Make a video about octopuses" is something else: a short video with a script, a voice and captions.

## Short videos from a few words

- "Give me 10 viral video ideas for space": a large numbered list on the screen. Then "build number 3 with ComfyUI", or click an idea. The list stays until you pick one or close it. "Show the ideas again" brings it back, "make it full screen" makes it bigger, and "give me 10 more video ideas" gives new ones.
- "Make a video about octopuses", "Make me a 30 second TikTok about black holes with ComfyUI": she writes the script and builds the video, without a question in between.
- "Write a video script about octopuses" gives only the script, to read first. "Build the video" makes it.
- Every script opens with a shocking line, changes the picture about every three seconds, turns around halfway and stops on the payoff. A script that breaks a rule is written again, up to three times, and what is still wrong then is cut out.
- Each scene has a sound effect. The first time, three files of each sound come from Freesound into C:\Jarvis\Assets\SFX. You can put your own files in those folders. Without them the video has no such sound.
- The ideas and the facts come from Wikipedia. When it has no article about your topic, the facts come from the local model, and she says so. Watch the video before you post it: the model can still get something wrong. With Web Search switched off in the Tool armory, nothing is looked up.

## Maya Chronicles, a daily YouTube Short

- "Make today's episode": Maya looks at what was built today, writes the story in her own words, films a preview of her Star map, paints pictures of herself, speaks, and cuts a standing video of about 50 seconds with captions. It takes about five minutes, longer when somebody uses the big brain, and you can go on using her.
- You get the video on Telegram with three buttons. **Publish Now** puts it on YouTube. **Regenerate** makes another one. **Skip** throws it away, and what was built today comes into the next episode. Nothing goes online without that button, unless you start it with `--auto-publish`.
- "How is the episode going?" and "Stop the episode" do what they say. "Make the episode again" makes a new one while another still waits.
- Every episode answers the last sentence of the one before. The day goes up only when an episode is really online, and there is never more than one a day.
- On a day without anything new she tells one AI news story or answers a question about herself, in turns, so the series goes on.
- Health, messages, saved memories, logins and names never get into an episode. They are taken out before the language model sees anything, and the finished text is looked at once more before it is sent. Put more words that must never be said in MAYA_PRIVATE_WORDS in .env.
- The small language model can still make something up. Watch the video before you publish it.
- The demo is a preview page with nothing of yours on it. With OBS open, Maya makes the scene `Maya_Demo_Capture` herself and records only that. If anything else is in that scene she does not record. Without OBS a hidden browser films the same page.
- A game, another video or the health timer goes first. The health timer stops everything within half a second, and the episode starts again later.
- Every video is measured for flashes. One that changes its brightness too quickly is not kept.
- She looks like the picture in `outputs/maya_chronicles/avatar/maya.png`. Put another picture there, with the same name, to change her. All episodes are in `outputs/maya_chronicles` and stay on this PC.
- Ava is the voice. A cloned voice is used only when you name a recording in MAYA_VOICE_SAMPLE, because the only recording in C:\Jarvis\Voice_Samples is your own voice.

YouTube, once:

1. Open https://console.cloud.google.com and create a project.
2. Search for **YouTube Data API v3** and choose **Enable**.
3. Open **Google Auth Platform**, fill in the app name and your address, and choose **External**.
4. Under **Audience**, choose **Publish app**, so that it says In production. With Testing, Google ends the login after 7 days. Google only allows this when the Branding page has the address of a home page and of a privacy policy. Both pages are in the public repo `upload-tool`. After publishing, log in once more, because an older login still ends after 7 days.
5. Under **Clients**, create a client of the type **Desktop app** and download its JSON file.
6. Save that file as `setup\client_secrets.json`.
7. Run `.venv\Scripts\python.exe plugins\youtube_uploader.py --login` and sign in on Google's page. Google says that it has not checked the app. It is your own, so choose **Advanced** and go on.

The login can only upload. It is encrypted for your Windows account, and both files stay out of GitHub. Every upload tells YouTube that the video is made with AI. For a first try, put `YOUTUBE_PRIVACY=private` in .env.

Every evening by itself: `schtasks /Create /TN "Maya Chronicles" /SC DAILY /ST 20:00 /TR "<folder>\.venv\Scripts\pythonw.exe <folder>\plugins\maya_chronicles.py --run"`. When Maya runs, she makes the episode herself. Otherwise the task does it, and the buttons work as soon as she is there again. `--render-only` makes a video and sends nothing.

## Brains by name

- "List my brains": every model that Ollama has on this PC, and which one is thinking now.
- "Switch brain to devstral", "Switch brain to dolphin-mistral:24b": the old model leaves the graphics memory first, then the new one loads. It stays until you close Maya. Add "and make it my default" to start with it next time too. That changes DEFAULT_BRAIN and OLLAMA_MODEL in .env.
- "Reset my brain" goes back to the model on the line MODEL in .env, qwen3:8b.
- If a model is not on this PC, she looks for it in the Ollama library, says how big it is, and downloads it only after your yes. "Stop the brain download" stops it.
- Models of 24B do not fit on the card next to Firefox and ComfyUI. They get 26 of their layers on it, which made them about twice as fast here (6 tokens a second instead of 3). Beast Mode uses this too. BIG_BRAIN_LAYERS=0 in .env turns it off, and another number changes it. Smaller models, such as qwen3:8b, are left as they are.

## The seizure log

- "Maya, she has a seizure" starts a timer at once, without the AI model, the graphics card or the internet. Use a whole sentence: the bare word "seizure" is often misheard.
- While it runs: "Attack still ongoing", "Note, her left arm is shaking", "How long has it been?", "I called 113". To end it: "Attack is finished, she fell asleep". Without a note she asks what happened and listens.
- After 5 minutes she tells you out loud that the usual advice is to call 113, and again every 2 minutes. "Set the seizure reminder to 4 minutes" changes that. She never calls anyone herself.
- "It started 2 minutes ago", "It lasted 3 minutes", "False alarm", "Delete the last attack", "Bring it back", "She had a seizure yesterday at 14:30 for 2 minutes".
- "How many attacks this week?", "Show the seizure log", or the Health log button: counts for each day, week and month, every entry with its notes, and a PDF for the doctor. A week starts on Monday.
- The log is encrypted in learned_data/seizures.dpapi, and only your Windows account on this PC can open it. It is not in the logs, the memory, the AI models, Telegram or the internet. The PDF is not encrypted.
- The timer works only while Maya runs, and she must be able to hear you. Do not wait for her before you call 113.

## Desk check and themes

- "Watch my desk", "Pause my music when I leave": the webcam looks every 3 seconds if somebody is there. After 20 seconds without anybody the music pauses, and it plays again when you are back. "Stop watching my desk" ends it. It is off until you ask, also after a restart.
- While it is on you see CAM ON, with HERE or AWAY. No picture is saved or sent. The microphone and the sound of the PC are never switched off, so the seizure log can still hear you and be heard. During a seizure timer or a game the desk check does nothing.
- "Set the theme to cyberpunk rain", or any idea of yours: new colours, softer or brighter sounds, and a background that ComfyUI paints on this PC. "Paint a new background", "go back to the previous theme", "standard theme". The error sound never changes, and during a seizure timer the alert has its standard sound.

## Clicking and guiding on your screen

- "Click Downloads", "Click the settings button in Notepad": she finds it in the window in front, shows a yellow frame, moves the mouse there and clicks. On a website this also works without the Firefox helper.
- Before sending, submitting, downloading, installing, deleting or allowing something she shows the button and asks. Logging in, passwords, buying and paying stay yours. Terminals, password managers, banks and Windows security are left alone.
- To stop her: Esc, the mouse in a corner of the screen, "stop", or Stop on the page. If you move the mouse yourself, she clicks nothing.
- "Guide me through turning on dark mode": one short step at a time, with the place marked. You click, and then say "next", or in your own words "I clicked it, now what?" or "It didn't work". "I can't find it" makes her look again, "stop the guide" ends it. A step usually takes about 5 seconds and sometimes half a minute, and she can be wrong. When she cannot see whether a click worked, she asks you to look instead of having you click again.
- For the guide she also reads which switches are on, which tabs are picked and whether a field is filled in. What you typed in a field is not read for this.
- While a guide is open she starts no picture, video, 3D model or theme unless your sentence asks for one.
- She finds things by the names that Windows knows, then by the text on the screen (read by Windows), then with the picture model. Pictures stay in memory on this PC.
- Switch off find_and_click under Permissions and chatbots, and she asks before every click again.
- Doing whole tasks by herself is not in here. In tests on a made-up shop the quick way got about half of them right. A slower way got 7 of 8, with 5 to 19 seconds for each step.

## Drafts for Instagram and Messenger

- "Open my Instagram DMs", "open Messenger": the inbox in a new Firefox tab. messenger.com closed in April 2026, so Messenger opens on facebook.com/messages.
- Open a conversation and say "draft a reply to this DM", or with your own answer: "draft a reply to this DM saying I am free on Friday". The draft comes on the page. When they ask something that Maya does not know, she leaves an open spot between brackets.
- Without the helper, or with another page in front, she uses the message that you copied.
- "Copy that reply": it goes to the clipboard, and she asks if it should go in the reply box too. "Send it": you see the name and the text, and only Allow sends it. A draft counts for 15 minutes.
- Your style and the answers to questions that people often ask are at the top of plugins/dm_assistant.py. Only what stands there is used as a fact about you.
- The model on this PC writes the draft, without tools. Names, messages and drafts are only shown on the page. They are not spoken, not in Logs, not in notes and not in the backup.
- Needs Firefox helper 2.13. Load firefox-helper/manifest.json again in about:debugging, and allow Instagram and Facebook once with the Maya Tab Control button. Tested on a practice page, not on the real sites. When Instagram changes its page, copying the message still works.

## Clipboard, dropzone and documents

- Copy a picture, then "remove the background from my clipboard" or "process my clipboard". A small one also becomes four times larger. When Maya says so, paste it as a transparent PNG. If you copied something else in the meantime, she leaves that alone and saves the picture in dropzone\done.
- "Open the dropzone", put pictures in it, and say "clean the dropzone". The results go to dropzone\done and the originals stay as they were. "Stop the cutout" ends it.
- "Read the newest PDF", "read my latest download", "read the file called power bill": she names the file and waits for your yes before she opens it. You get a summary on the page, and you can ask "when is the invoice due?" for half an hour. "Close the document" forgets it at once.
- Everything happens on this PC, with ComfyUI and Ollama. What is in a document is always spoken by the voice on this PC. The report of the seizure log is never read.
- During a seizure timer, a game or gaming mode she does none of this.

## The weather card

- "What's the weather in Oslo?", "Show me the weather in Tokyo", "What's the humidity in Bergen?", "Weather report for London tomorrow": Maya answers, and a card opens with a moving sky, the temperature, humidity and wind. Without a city it is your home town (CITY in .env).
- "Tell me a quick brief of the weather" also works, for your home town. When she asks which city you mean, the name alone is enough: "Bergen", within two minutes.
- Small typing mistakes are fine ("quick brief of the weathe"). "Do I need an umbrella?" is answered with the real weather too. Maya never makes the weather up: when it was not looked up, or that went wrong, she says so. This also counts for what she tells viewers.
- The next city changes the same card. With the card open: "update the weather", "what about tomorrow", "make it small", "close the weather".
- Weather data by [Open-Meteo](https://open-meteo.com/), without a key. Only the name and the position of the city go there. The morning briefing and your phone get the words, without a card.

## 12.2 | Editing in DaVinci Resolve

Open DaVinci Resolve Studio with your project, and talk. It needs Preferences, System, General, External scripting using: Local.
- "Cut dead air", "remove silence": the pauses on audio track 1 go and the gaps close. The old timeline is kept in the media pool folder Jarvis backups. "Undo the cut" opens it. Cut first, and add effects, captions and music after that: clips with Fusion effects are left alone, and volume changes on a clip that is cut do not come along.
- "Make subtitles for this": Resolve's own subtitles on ST1, plus large captions on the track Captions where the spoken word lights up. ST1 is switched off, so the words are not there twice. For an animated style of Resolve itself: switch ST1 on, and drag a title from Titles, Animated onto the name of that track.
- "Mask out the car", "cut him out": put the playhead where it is easy to see. Maya finds it, and Magic Mask follows it through the clip with a transparent background. The old grade stays as its own version.
- "Zoom in on his face", "zoom in on the car from 0:05 to 0:09", "zoom in at 5, 12 and 20 seconds", "zoom in on the marked part" (I and O), "zoom in here for 3 seconds", "slowly zoom in on him", "zoom in 50 percent at 0:03", "zoom in on her eyes and stay". Times count from the start of the timeline. The keyframes are in Fusion, on the node Zoom, and can be moved by hand.
- "Zoom when he says money", "blinking effect when the car leaves the picture", "zoom when he opens his mouth", "shake at 12 seconds", "shake on the beat", "speed ramp here", "remove the effects".
- "Find the beats": markers on the beats of the music. "Make a car edit": open the media pool folder with the clips and one song, or select them. You get a new timeline, cut on the beat, with speed ramps, optical flow and Speed Warp.
- "Add the vine boom sound", "add the bruh meme": from the folder RESOLVE_MEMES_DIR in .env, normally C:\Jarvis\Assets\Memes.
- "Download 20 explosion sound effects", "download some lofi music", "get me 10 stock videos of a city at night": saved in C:\Jarvis\Assets and C:\Jarvis\Music. Needs the free keys in .env. credits.txt in each folder says which makers to name.
- "Render C:\clips\car.mp4 with the bruh meme at second 5", or ask for a Resolve timeline of it: a finished MP4 in C:\Jarvis\Video_Output, or a file for File, Import, Timeline.

## 12.1 | Watch Maya build in Blender

- "Make a dragon in Blender", "build a castle live in Blender": Blender opens by itself, with soft lights and a camera, and the model appears part by part while Maya is still writing the rest. Each new model gets a scene of its own, so nothing of yours is wiped.
- Then keep talking: "make it metallic red" (at once), "make the wheels wider", "add a hat", "make the key light warmer", "undo that".
- "Render it with Cycles on my GPU": a picture in full HD. "Show it rendered". "Export it as red car": .glb, .stl and .blend in docs/workspace/Exports_3D.
- Without a window, as before: "make a chair in Blender in the background".
- A mistake no longer stops everything: that one part is repaired or left out, and she tells you.
- For a Blender that you opened yourself, install the add-on once with setup/Blender-Setup.cmd. Then press N, open the Jarvis tab and press Start Jarvis Live Bridge. It replaces the add-on of 12.0.

## 12.0 | Real cars, and Blender

- "Make a 3D model of a Supra", "a Skyline", "a pickup": cars now come from a real car builder with ten body types (sports, coupe, supercar, muscle, classic, sedan, hatch, wagon, suv, pickup). The model on your PC chooses the body, lights, wing, wheels and colors that fit, and adds details. It is the same kind of car, not an exact copy.
- "Make a dragon in Blender", "create a red sports car with Blender": Maya writes a program for Blender, Blender builds it without a window, and the model opens in the 3D Studio. The .glb, .stl, .blend and the program are saved in docs/workspace/Exports_3D.
- "Open it in Blender", "make it blue in Blender", "add a hat to the Blender model", "undo the change in Blender".
- Blender is free. Run setup/Blender-Setup.cmd once: it finds or installs Blender and tests it. Maya looks in Program Files, Steam and PATH. For another place, set BLENDER_PATH in .env.
- Each program is read before Blender runs it. It may only build: no files, internet, other programs or settings, and in an open window it may not delete anything.

## 11.9.1 | Updating with a folder open

- Update.cmd no longer stops when a window still has a folder of Maya open, such as workspace. It moves what is in it, and says which empty folder is left.

## 11.9 | Sculpting anything in 3D

- "Make a 3D model of a sitting fox", "a knight", "a sports car", "a castle": every sort of thing has its own way of building and its own example for the model. Bodies flow together without seams, arms, tails and horns taper, eyes have an iris and a light spot, cars get wheel arches and whole wheels.
- Every model stands on the floor in the middle, and has Width, Height, Length and Color, also when the model forgot them. The main color never starts black, and eyes, tires, glass, skin and clothes keep their own color.
- Better light: a room around it, a soft main light with shadows, and light from the side and behind, so nothing looks black.
- Save STL works for all of them. Weapons are solid display props; parts of real firearms are not made.

## 11.8 | Six folders, a teachable Maya, and tidying any folder

- Everything is in six folders: setup, python, plugins, interface, docs and sounds, with only Start.cmd and the settings beside them. The setup files, such as Google-Setup.cmd, are in setup. What she learns and stores is in python/learned_data, her notes and other work for you in docs/workspace. Update.cmd makes a full backup next to the jarvis folder first, with Restore.cmd to go back.
- "Open your main folder and create separate folders for what's inside", "organize my Downloads folder into separate folders", "sort everything inside D:\MyFolder and open it": done at once, opened in the File Explorer, and told in a sentence. Folders: Images, Videos, Audio, Documents, 3D_Models, Archives, Code_Scripts, Installers and Misc. A second file with the same name becomes "file (1)". "Undo the tidying" puts it back.
- Teach her where files go: "actually put .stl files in 3D_Prints instead", "put files with invoice in the name in Bills", "always put pictures in the Photos folder".
- Teach her a sentence of your own: "learn that when I say work mode, open Spotify, play rock music and set a timer for 50 minutes". After that "work mode" does all of it. What asks first, still asks, and the rest waits for your answer.
- Corrections are kept: "next time make 3D models sleeker", "stop saying sir", "always answer in one sentence". Wishes about 3D models go to the model that builds them.
- "What have you learned?", "forget the .stl rule", "forget the work mode routine". The Memory panel shows and deletes them too.
- She never learns to buy, send or delete without asking, and never changes her own program: what she learns is only data.

## 11.7.1 | Better 3D models

- 3D models are written by qwen2.5-coder:14b when it is there (once: ollama pull qwen2.5-coder:14b), else devstral, else your usual model. They are built from rounded, beveled parts in realistic materials. STUDIO_CODER in .env chooses another model.

## 11.7 | She tidies her own folders

- "Organize your folders": she does it at once. Loose files in her workspace, recordings and the folders she made go into subfolders such as Pictures, Documents and Videos. Notes older than a month go into a folder for each month.
- Her program folder has to stay as it is, or she stops working. So she hides the program files there, and you only see Start.cmd, the setup files, README and your own things. New files after an update are hidden too. "Show your program files" brings them back.
- "Organize my downloads", "tidy up my desktop", "sort my pictures folder by date": she says what she would do and asks once. After opening a folder, "organize it" is enough.
- Nothing is deleted or overwritten. Files in use and shortcuts stay. "Undo the tidying" puts everything back, up to ten times.
- She leaves whole disks, Windows and program folders, projects and your Obsidian vault alone, except her own folder in it.

## 11.6 | Simulations, 3D models and dragging

Once: close Maya and run Studio-Setup.cmd. It downloads devstral:24b (about 14 GB, free, runs on this PC) and puts it in .env as the heavy brain and as the builder. Your usual brain stays for talking.
- "Build a simulation of a double pendulum", "simulate a ball in a bowl": a page in Firefox with sliders, camera buttons, play, pause, reset, speed and live numbers.
- "Make a 3D model of a phone stand with a folding arm": real measurements in millimeters, metal and paint, sliders for sizes, moving parts and colors, and Save STL for a 3D printer.
- "Change the model so that the base is wider", "in the simulation, add air resistance". While the page is in front: "make it red", "add two holes". The open tab reloads by itself. "Undo" goes back one step, "open my 3D model" brings it back, "stop building" stops.
- She works in the background and tells you when it is ready. Building takes some minutes, small changes less. Meanwhile only quick commands work, because the graphics card is busy. Not during a game.
- When the page has a mistake, it tells Maya and she repairs it, two times at most. When a change does not work, the old version comes back.
- What the model writes runs sealed off: it cannot reach Maya, your files or the internet, except to load Three.js from unpkg.com. The pages are in generated_studio and also open without Maya.
- "Drag the red piece to the empty slot", "drag the slider to the right a bit": she marks it, asks, and drags. Not in games, bank and password windows or "are you human" puzzles.

## 11.5 | She learns where things are

- "Open my notes folder": she looks in her memory first, then in Desktop, Documents, Downloads, Pictures, Videos, Music, her workspace, your user folder and your other disks. She opens it and remembers it for next time. When several fit she asks which one: "the second one". "Where is my invoices folder?" only tells you. "Open the file called budget" works too.
- "My invoices folder is in Documents", or "my mods folder is at D:\Mods": remembered at once.
- "Create a folder called Trucks on my desktop": she asks on the page, makes it and remembers it. Notes that she saves are remembered too.
- "From now on, keep your answers short": followed in every conversation. "What do you remember?", "forget where my mods folder is".
- All this is in jarvis_memory.json next to main.py, and goes to your local model with every sentence. It is plain text: you can read and edit it, and it counts at once. The Memory panel shows it and can delete it.
- Programs and scripts are only shown in their folder, never started. Network addresses are refused. Passwords are not stored.

## 11.4 | Tool armory

- The button Tool armory, before Agents & plugins, shows one card for each app: Google Calendar, Gmail, Telegram, Spotify, OBS, Web Agent and so on. The small actions are grouped, so all of the calendar is one card.
- "connected" pauses the whole app when you press it, and "paused" goes on with it. "re-connect" means that it was set up and needs a new login, or that its program is closed. + connects it, or says how.
- Search finds apps by what they do, such as "appointments".
- Single tools, chatbots, "Ask me first" and automatic gaming mode are under Permissions and chatbots at the bottom.

## 11.3 | Fixes from the log

- The web agent: a small AI answer that had nothing to do with it was read out first. That is gone. An address that is heard a little wrong, such as fin.no, is put right. When a website does not open, she says why. Stop also stops the web agent when she is not talking.
- Websites such as finn.no: cookie windows in a frame are rejected in two steps, search fields that are built in a special way are found, and a press that does not land is noticed. By voice, "Finn dot tenno" and "Fim dot ML" are finn.no.
- Videos without speech: she looks at the pictures and tells you what the video shows, instead of giving up.

## 11.2 | Your own hand signs, a web agent, and a look at websites

Hand signs
- The button Hand signs at the bottom of the page, or the wheel on the webcam window: choose what each sign does and how long you hold it. It counts at once.
- Two new signs, which do nothing until you choose: pointing up and three fingers.
- A sign can also say a sentence of yours, such as "pause the music" or "open notepad".
- By voice: "make the fist pause the music", "when I show three fingers, save a replay", "hold the palm for 2 seconds", "turn off the peace sign", "reset my hand signs".
- A sign never buys, sends, deletes or goes live.

Web agent
- "Go to finn.no and find the cheapest racing wheel", "open komplett and find a headset under 1000 kroner". She works in a window of her own in Chrome or Edge, without your logins, and tells you what she found. "Stop the web agent" ends it.
- Before she sends a form, or presses something that lasts, she shows the button and asks. Logins, passwords and "are you human" are yours: do them in the window and say done. She never buys or pays, and stops at the checkout.
- She stays on the website that you named, and asks before going to another one. She only fills in what you said.
- Not with browser-use: since version 1.0 its model runs Python of its own on the PC, so nothing could reliably stop it before a login or a purchase.

A look at websites
- "What is komplett.no built with?" and "check the security of example.com": certificate, https, security headers, SPF, DMARC, DNSSEC. One ordinary visit and public records only, no scanning.

## 11.1 | Webcam and OBS, a second look

Most of this came with 10.4 to 10.7. New:
- Thumbs up saves a replay in OBS when there is nothing to say yes to, while you play or stream. Start the replay buffer first. During a game the hands are only followed when OBS is open, and only the thumb and the open palm count.
- With the webcam open, more questions go to the camera: "tell me what I have in my hand", "can you see my new hat". The screen is only looked at when you say so.
- "Toggle continuous watch" switches the commentary on and off.
- Local-Brains-Setup.cmd also offers qwen2.5vl:7b for the webcam.

## 11.0 | Neural constellation, and a coach for videos and calls

The core on the page
- The turning sphere of points and lines is cyan now, with three rings that turn against each other. Eight parts circle around it: Memory, Vision, Tasks, Files, Voice, Calendar, Mail and Web. The one that works lights up in gold, with its line. What the PC and games do shows under Tasks.
- It breathes when she waits, grows with your voice when she listens, turns faster when she thinks, and beats with her voice when she talks.

Videos and calls
- Drop an MP4, MKV, MOV, WebM, MP3, WAV or M4A anywhere on the page, or click "Watch a video or call". You can go on talking to her while she works.
- You get a card with a player, a summary, chapters with their times, things to do, and what can be measured: pace, filler words and pauses. Click a chapter to jump there.
- By voice: "watch my latest recording", "analyze the video called ...". She looks in Videos, Downloads, Desktop, Documents and the recordings folder, and asks first.
- Afterwards: "at what timestamp did we discuss pricing?", "what did they say about the contract?", "how did I sound?", "turn this into a 15-second pitch". "Stop analyzing the video" stops her.
- Everything is done on this PC, on the processor. A long call takes a while. The text is kept until Maya closes or you drop the next one, and the copy of the file is thrown away then too.
- Video-Coach-Setup.cmd (optional, about 480 MB) adds Norwegian and other languages.
- Optional: with GEMINI_API_KEY or OPENAI_API_KEY in .env she can also judge tone and delivery. For that the recording itself goes to Google or OpenAI, so she asks each time. OpenAI only hears the sound.

## 10.9 | Maya on your phone with Telegram

Run Telegram-Setup.cmd once, with Maya closed. It explains how to make your own bot, asks for the token, and finds your number by a code that you send. It writes TELEGRAM_BOT_TOKEN and TELEGRAM_ALLOWED_USER_ID in .env. Without them Telegram stays off.

- It works away from home too. No port of the router is opened, because Maya asks Telegram for new messages herself.
- Write to the bot, send a voice message, or send a photo with a question. A voice message gets an answer in writing and as a voice message.
- Only you get an answer. Everybody else is ignored, and their number is written in Logs.
- What clicks, types, or looks at the PC only works at the PC, as on the phone page. When Maya needs a yes, you get the buttons Allow once and No.
- "Send me a screenshot" is the exception. It is refused while a window about money or passwords is open.
- Reminders, timers, alarms and briefings also come to Telegram. TELEGRAM_REMINDERS=0 stops that.
- At the PC: "send that to my phone", "text my phone that dinner is ready", "take a screenshot and send it to my phone".
- Messages that you wrote while Maya was off are not carried out later.
- Telegram bots are not end-to-end encrypted. What you ask there, and the answers, pass through Telegram's servers, also mail and calendar. The phone page stays inside your home.

## 10.8 | Caps Lock to talk

- Tap Caps Lock to talk to Maya, or to break in while she speaks. It replaces F8. Mouse 4 still works.
- Caps Lock does not switch capital letters on any more while Maya runs. Shift + Caps Lock does.
- Another key: put for example TALK_KEY=f8 in .env and restart.

## 10.7 | Fast local voice, and silence at once

- Breaking in is quicker: she is silent within a tenth of a second after "Hey Maya", F8, Stop or an open palm, and the page shows it at once. Logs say how long it took.
- Realtime-Voice-Setup.cmd (optional, about 2 GB) fetches a neural voice that speaks on this PC: RealtimeTTS with Kokoro, a British man called George. It is tested first and only switched on when this PC is fast enough. Private answers stay on the PC with a much nicer voice than Piper.
- Ryan stays. The button on the page changes between the two, and Ryan takes over by himself when George fails.
- "Stop at any voice" (INTERRUPT=voice): speak while she talks and she stops and listens. She learns how much of her own voice comes back from the loudspeakers and ignores that. Loud sound from a game or video can still stop her, so a headset works best.
- RealtimeSTT is a second option in the same setup. It listens to only "Maya". Live hearing is probably faster on a PC without an NVIDIA card.
- Both run in a Python of their own. When something is missing, the voices and the hearing from before go on.
- God's Eye: with the globe in front, every sentence that is not small talk is tried on the globe first, and place names also work without capital letters. The picture model makes room on the graphics card while the globe is open.
- Webcam: a camera that gets stuck at a few pictures a second is opened again by itself, once.
- Gaming mode also works in other word orders, such as "turn gaming mode on", without waiting for the AI model.
- TikTok chat: when a live ends, the chat closes without an error.

## 10.6 | God's Eye View

The live 3D globe by Bilawal Sidhu (github.com/bilawalsidhu/gods-eye-view, MIT licence), worked by voice. Run Gods-Eye-Setup.cmd once, with Maya closed. It needs Node.js 24.14 or newer and about 1.5 GB.

- "Enable God's Eye" starts it in a Firefox window of its own. "Disable God's Eye" closes it.
- While it is on the screen: "zoom in", "zoom out a lot", "show me the whole earth", "go to Tokyo", "show me the Eiffel Tower", or only the name of a place.
- "Show planes and ships", "hide satellites", "show earthquakes", "night vision", "thermal", "street map", "orbit around it", "spin the globe", "tilt up", "stop the camera", "follow UAL428", "enter the cockpit", "next camera", "street view of Times Square", "back to live", "clear the map".
- Everything else goes through the local model, which chooses from all actions of the program: "how many planes are over Norway", "show only helicopters", "go back to yesterday at 6 pm", "draw a route from Oslo to Bergen", "when does the space station pass".
- When the globe is not on the screen, add "on the globe" or "in God's Eye".
- Some layers need a free key of your own: ships (AISStream) and fires (NASA FIRMS). Photorealistic 3D needs a Cesium or Google key. You add them in the program under Power Up, never in chat.
- Maya gives the program none of her own passwords or settings.

Brains
- Gaming mode, also when a game starts by itself, now switches to the fast brain when it is on this PC, and back afterwards. A brain that you choose during the game stays. GAMING_BRAIN in .env changes this.

## 10.5 | OBS, webcam recording, and "what am I doing?"

Fixed
- With the webcam open, "what am I doing now?" went to the calendar. Questions about you, the room and what the camera sees now go to the camera, at once and without a click: "what am I doing?", "how do I look?", "is anyone behind me?". "And now?" looks again. "What am I doing today?" is still your calendar.

Webcam recording
- "Record the webcam", "start recording video", and "stop recording". The page shows a red REC with the time. The file goes to the recordings folder, the whole path stands in Activity. WEBCAM_RECORDINGS in .env chooses another folder.
- With sound when ffmpeg is installed (winget install Gyan.FFmpeg), otherwise only the picture.
- Closing the camera or the page also saves the recording.

OBS Studio. Run OBS-Setup.cmd once, with Maya closed and OBS open.
- "Start OBS recording", "pause the recording", "stop recording".
- "Go live" and "stop my stream". She always asks first, and a hand sign is not enough as a yes.
- "Switch OBS to Gaming", "which scenes do I have in OBS".
- "Start the replay buffer", "clip that", "save replay".
- "Mute my mic", "unmute my mic", "mute desktop audio", "mute Spotify in OBS".
- The page shows LIVE, OBS REC, MIC MUTED and the scene. When OBS is closed she says that it is not connected.

## 10.4.1 | Webcam without delay

- The picture ran behind, because pictures could pile up on their way to the page. The page now asks for the next picture when it has shown the last one.
- The camera is set up in a way that should keep its fast format. When HD is slow, Maya tries a smaller size and keeps it if that is clearly faster.
- Logs show how many pictures a second the camera gives and the page shows, after you close the webcam.

## 10.4 | Webcam, hand signs and "what am I holding"

First run Webcam-Setup.cmd once, with Maya closed. It fetches the hand tracker. The camera and the questions also work without it.

- "Open the webcam" or "watch me": a small live picture on the page. "Stop watching" or the x closes it. It also closes when the page closes.
- "What am I holding?", "look at this", "read what's on this label": she looks at once, without asking first, because you opened the camera. With the camera closed she still asks.
- "Keep watching and tell me if anything changes": she speaks only when something new is in view. "Stop the commentary" ends it.
- Hand signs: open palm for 1 second stops her and she listens. Thumbs up says yes to a question that is open. Peace sign: she looks at what you hold. Fist for 1.5 seconds: microphone on or off. Change them in .env, see GESTURE_ in .env.example.
- Thumbs up counts only when the hand went up after the question. For paying, buying and deleting she needs a click or a spoken yes.
- "Enable gesture mouse": pinch thumb and index finger and move your hand, as on a touchpad. A short pinch clicks. "Disable gesture mouse" ends it.
- In a game the hand signs and the gesture mouse rest.
- Pictures stay in memory on this PC and are never saved.
- "Watch me" alone now opens the camera. To teach a task, say "watch me do this" or "watch me once".
- Faster-Vision.cmd offers qwen2.5vl:7b as an extra choice for the webcam.

## 10.3.2 | Remove a creator

- "Remove Alex" or "delete Alex" is enough when Alex is one of your saved TikTok creators. It removes only the saved name, no files.
- Every saved creator on the page has an x. Click it, and click "Remove?" to confirm.

## 10.3.1 | "Open this in TikTok live"

- "Open this in TikTok live" and "open Alex on TikTok live" took "this in" and "alex on" as names, so Maya looked at an account that does not exist. Fixed.
- "This" is the TikTok link or @name you copied. Without one, it is the TikTok page that stands in front in a browser window of its own.
- TikTok refused the way Maya asked if somebody is live. She now has three ways to ask, and remembers which one works.
- Maya no longer says out loud that the graphics card is nearly full when it is mostly her own models. Ask "why is my graphics card nearly full?" and she tells how much is her.

## 10.3 | Switchable brains, and names for TikTok creators

First run Local-Brains-Setup.cmd once, with Maya closed. It downloads two models, about 14 GB. Without it Maya goes on with the brain she has now.

Brains
- "Switch your brain to fast", "heavy", "uncensored" or "standard", or a full model name such as "use qwen2.5:14b". She changes at once, says so, and the page shows which brain is on.
- fast is llama3.1:8b, heavy is qwen2.5:14b, standard is the model you had. She starts with DEFAULT_BRAIN from .env (heavy) when it is on this PC.
- uncensored is a model you choose yourself: put its name in OLLAMA_UNCENSORED_MODEL in .env. It changes the answers, not what Maya may do. Every approval stays.
- There is no cloud brain. If you ask for it, she says so and stays on the one she has.
- If a model is gone, she goes on with standard. If Ollama is off, she says it out loud. A model that cannot use tools chooses them through a form instead.
- "Which brain are you using?"

TikTok
- With a live open: "Add this guy to bookmarks, and name him Alpha". She saves the account of the live you are watching. Later: "Open the TikTok live user Alpha", "open Alpha" or "is Alpha live?".
- "Rename Alpha to Big Dog" gives a saved creator another name.
- A name that sounds the same, or only the beginning of it, also finds the saved creator.
- Before, she could save a wrong account from the words you said, such as "his name". Now she saves a spoken name only when that account exists, and says that you should check it.

## 10.2.1 | TikTok: who is live

- Maya asks TikTok itself if somebody is live, and says "not live" only when TikTok clearly says so. Before, a refused or unclear answer also became "not live".
- With a spoken name she now tries the other spellings too, and tells which account she looked at.
- If TikTok only shows a live to people who are signed in, for example because of an age limit, she says that.
- "Yes, they are" or "try again" after "not live" makes her look again.
- "Close the live" and "put it on full screen" also work when they are misheard as "close the light" or "type it on full screen". "Open a picture of ..." shows a picture card, and a spoken year such as "two thousand four" becomes 2004.
- Starting Maya while she is already running opens her page instead of an error.

## 10.2 | TikTok video fixed, and "watch me once"

Fixed
- TikTok live showed the chat but no video. TikTok often gives video addresses that do not work. Maya now checks that an address really sends video before she shows it, starts with the kind that works best, and tries the next one by herself. Logs show which ones failed and why.

New
- "Watch me do this": show a task once with your mouse and keyboard, and say "got it". Maya writes it down as numbered steps, and finds what can change next time, such as a name, an e-mail address, a date or an amount.
- "Your turn, bill it to North Side Dental for $3,000": she reads the new details back, and after your yes she does the steps.
- She always stops before save, send, submit, delete or pay, and before the last step. She shows the button and presses it only after your yes. If something else stands there than what you saw, she asks again.
- "What have you learned?", "forget the invoice task", "continue the task".
- While she watches, a red sign stands on the page. It stops by itself after five minutes, and when you close the page.
- She keeps typed text only when Windows says that the field is not a password field. Otherwise the step says that you type it yourself. She does not learn in bank and payment windows, password programs, terminals or games.
- Pictures from the lesson are never saved. The steps are stored encrypted for your Windows account.

## 10.1 | Mark III: holographic cards, TikTok live, video summaries and Obsidian

First run Video-Obsidian-Setup.cmd once, with Maya closed. It fetches the readers for YouTube and TikTok and the video players, and lets you choose your Obsidian vault.

- The page is gold, crimson and carbon. A holographic window opens next to the audio core.
- "How much does the RX 7800 XT cost?", "show me a picture of a red panda", "compare the RX 7800 XT with the RTX 4070", "brief me on fusion power". The card has picture, price, facts, a link and a button to save it. "What am I holding and what does it cost?" ends in a card too.
- "Make it small", "normal size", "make it full screen", "exit full screen", "close the visualizer", "clear screen". Browsers only give the whole monitor after a click, so by voice it fills the page. Press the full screen button, or F11, for the whole monitor.
- "Open Alex's TikTok live" plays it on the page, with the chat next to it. The sound gets softer while she listens or talks. If the browser starts it without sound, press the speaker once.
- "Bookmark this creator as Alex", "remove Alex from my bookmarks", "who is live?", "what is chat saying?". The saved names are in tiktok_bookmarks.json, which you can edit.
- Copy a YouTube or TikTok link and say "summarize this video". A TikTok without subtitles is listened to on this PC, and the sound is thrown away.
- "Save that" puts the whole summary in Obsidian. "Quick note, buy milk" adds a line to today's Daily Note. "What's on my daily note?", "search my notes for wifi". Without a vault, notes go to Notes in the workspace as before.
- OBSIDIAN_JOURNAL=1 in .env also writes your conversations to the vault. It is off, because those files are not encrypted. Mail, calendar and passwords stay out.
- Web pages and shops are now read without a window. If a website stops answering, try WEB_WINDOW=1 in .env.

Good to know: TikTok changes often. If live or summaries stop working, run Video-Obsidian-Setup.cmd again. The chat uses the unofficial TikTokLive library, which gets its connection from the company Euler Stream, so they see which live you open. Without it the video still plays.

## 10.0.1 | Silent microphone

- No more sound when the microphone starts or stops listening. The sounds for looking, a finished task and an error stay. HUD_SFX_MIC=1 in .env brings the microphone sounds back, HUD_SFX=0 switches all sounds off.

## 10.0 | Music, graphics card, sounds and manners

New
- Music without any key: "pause", "next song", "what's playing", "volume 30 percent", "mute". Pause now really pauses, instead of pressing play/pause. Music-Setup.cmd makes this faster, but it also works without.
- "Play some jazz" or "play Take On Me by A-ha" opens the search in Spotify. With a connected Spotify Premium account she chooses and plays it herself, and can queue songs. See Music-Setup.txt.
- Graphics card: "how hot is my GPU?", "how much VRAM am I using?", "what is using the most memory?", "system status". The page shows temperature and memory next to the GPU load. She warns above 85 degrees, and above 14.5 GB when no game is running.
- Short, quiet sounds when she hears you, looks, finishes a task or fails. HUD_SFX=0 in .env switches them off, HUD_SFX_VOLUME sets how loud. Your own sounds go in the folder sounds.
- She talks more like a dry British butler, varies her short answers, and says one short sentence in gaming mode. USER_TITLE in .env changes "Sir". The old HONORIFIC line still works.

Fixed
- "What's the weather in Hamar?" answered for your home town. Now she uses the place you name, and a town in Norway goes before one abroad.
- A reminder with an unclear time failed. Now she asks "When should I remind you?" and listens.
- More ways to say "what am I holding" use the camera instead of the screen.
- During a game nothing opens over it: no window for reading web pages and no Windows notification. The sound and her voice stay.

## 9.1 | Qwen3-TTS as the local voice

- If a Qwen3-TTS server runs on this PC, Maya uses it as her local voice in English, also for private answers and on the phone. Ryan and Fish Audio stay as the cloud choice.
- The server is a separate program and is not included. It needs an OpenAI-style address, normally http://localhost:8000/v1/audio/speech, that can send pcm. Set QWEN_TTS_URL, QWEN_TTS_VOICE and QWEN_TTS_RATE in .env, see .env.example. Empty QWEN_TTS_URL switches it off.
- Only an address on this PC is accepted.
- Without the server Piper speaks as before, with no extra waiting. Maya notices by herself when the server comes back.
- If the server is slower than speech, she collects more sound first, so sentences do not stutter.
- Norwegian works as before, because Qwen3-TTS was not made for Norwegian.
- Logs show "Qwen3 local" when it speaks, and why when it does not.

## 9.0 | Your phone

Your phone is now a second window on the same Maya: the same conversation, memory and tasks. Only inside your home network, encrypted, and only for phones you paired. Nothing is open to the internet.

- Once: close Maya and run Phone-Setup.cmd. Windows asks for permission to open one port (8767) for devices in your own network. Start Maya, click Phone at the top, then Pair a phone, and scan the square with the phone's camera.
- The phone warns once about the certificate. Maya made it herself on this PC, so the phone cannot know it. Choose to go on. The warning comes back if the address of this PC changes, and then the phone must be paired again.
- Tap the microphone and talk. It stops by itself when you are silent. Or type. Answers are spoken on the phone, with the same voice and the same choice about private answers as on the PC.
- The camera button takes a picture. Type a question first, such as "what does this cost", or just take the picture.
- Clicking, typing, files, programs, websites in Firefox and your screen only work at the PC. A yes on the phone never presses something on the PC.
- Remove a phone or switch phone access off in the Phone panel. Do that at once if you lose the phone.
- The page on the PC does not need to be open, but Maya must be running and the PC awake. Without the page the microphone of the PC stays off.

## 8.2 | Clicks on any page

- If the Firefox helper does not find what you want to click, such as a size, a colour or a picture arrow, Maya looks for it with her eyes. She marks it and presses after your "yes". Buying and adding to the basket stay with you.
- "Check logs" and "Show me the logs" open the Logs panel. Before, she could save a strange note.

## 8.1 | The neural orb

- The middle of the page is now a rotating 3D core of points and lines with three rings, and ten satellites around it: Memory, Web, Vision, Calendar, Files, Voice, Mail, Tasks, Games and PC.
- A satellite turns gold and sends light to the core when that part works. A part that is switched off is dim.
- Standing by: slow and calm. Listening: larger, turquoise, with waves from your microphone. Thinking: faster, with many light pulses. Speaking: the core and rings move with the voice.
- It draws less often in gaming mode, gets a little coarser by itself on a slow PC, and moves less if Windows is set to show fewer animations.
- All panels, buttons and texts are the same.

## 8.0 | One mind

All parts now share one picture of what was said, seen and done, so "that" works everywhere. It is kept in memory for about 15 minutes, only for this conversation, and is gone after a restart.

- Save: "Save that", "Save what you saw as a note called Disk".
- Remember: "Remember that". She reads it back and waits for your yes.
- Remind: "Remind me about that tomorrow at 9".
- Calendar: show her a letter or read a mail, then say "Put that on my calendar". She finds the day and time, reads it out, and adds it after your yes. If she is not sure of the time, she asks.
- Look up: "Look up the error on my screen", "What am I holding and what does it cost?", "How much does that cost?". When the words come from your screen, camera, mail or calendar, she first says exactly what she will search for.
- Follow-ups: "And in Oslo?", "Which one is cheaper?", "What about tomorrow?". The Activity list shows how she understood it.
- "Say that again", "What were we talking about?", "What did you just do?", "Do it again", "What's going on?", "Stop everything".
- An open question is not forgotten: if she does not catch your answer, she asks once more.
- "Open the file menu" and "Click file" work in the program you are using, also when you clicked on the Maya page to talk. If a website does not have the button, she looks in that program.
- Questions about your screen in other words no longer ask for a click. The camera still always asks.
- Tasks use things you asked her to remember, when they fit.
- Fixed: "Why is my PC slow" could crash while the game watcher was looking.
- The rules are the same: a yes before she presses, types, adds or remembers, and buying, sending, deleting and passwords stay with you.

## 7.1 | A short yes is heard

- A quick "yes" or "no" could be lost completely, most often when you answered while Maya was still talking. The careful model now listens again at the same time, without making you wait 5 seconds.
- A clear "yes" or "no" starts about a third of a second after you say it.
- Yes and No buttons are shown on the page for typing and for the camera too.
- Logs say when nothing was heard after a question.

## 7.0 | Eyes

Maya looks only when you ask. Pictures stay in memory for ten minutes at most, are never saved, and go only to the vision model on this PC. "Forget the picture" removes them at once. What she says about a picture is kept in Logs, encrypted, like other answers. Run Faster-Vision.cmd once if you have not done it.

- Screen, no click needed: "What does this error mean?", "Explain this window", "What am I looking at?". She looks at the window in front, not at her own page. Ask follow-ups: "What else can you see?", "Look closer at the sign", "What has changed?"
- Where to click: "Where do I click to print this?", "Where is the save button?". She puts a yellow frame on the screen for some seconds.
- Pressing and typing: "Click save", "Type hello in Notepad", "Click next in this window". She shows what she found and presses only after your "yes". If the window has changed since then, she presses nothing.
- One step at a time. Websites in Firefox work as before.
- Camera: "What am I holding?", "Read this label". She always asks first. Say "yes" when you hold it steady.
- Games: "What does this quest say?", "What should I do here?". Borderless window works best. She explains, but never plays for you.
- Buttons that buy, pay, send, delete, install, log in or allow something stay with you: she marks them, and you press. She never types in password fields, and never presses in terminals, security windows, password managers or bank pages.
- To be asked before every look, press "Ask me first" at inspect_view under Agents and plugins.
- She can be wrong about small text and about places in a picture. She never guesses who a person is.

## 6.2 | Real prices

- "Build a PC" now reads parts, prices and stock at Komplett.no and calculates which parts fit together within your budget. The model no longer picks them, so names, prices and the total are the shop's own.
- She checks the socket, memory type, motherboard size against the case, and the power supply. The note lists what you must check yourself, for example the length of the graphics card.
- If the budget is too small she says so, and she tells you if a little more money gives a clearly faster PC.
- "I already have a case and an SSD" leaves those parts out.
- Research can look up prices for other things at Komplett too: "Compare three gaming headsets under 1500 kroner". This follows the same setting as web search. Nothing is put in a cart.
- "Show me the note" shows the note of the last task on the page.
- "Build me a PC" is no longer heard as "build me a piece", and a note is only saved when you ask for one.
- Fixed: a finished task no longer repeats its first question.

## 6.1 | Start the task

- After the plan you can answer naturally: "Yes, start the task", "Start task", "Go for it", "You can start". Before, only a short "yes" worked, and other answers were treated as small talk.
- If Maya does not catch your answer, she asks again instead of changing the subject. "Start the task" also works later.
- The spoken plan for "Build a PC" is much shorter. "Read the plan" gives all steps, and they are on the page.
- "Did you start?" and "How long will it take?" are answered.
- Logs show each part of a task: question, plan, yes, steps.

## 6.0 | Tasks

- Give Maya a whole job: "Build a PC", "Compare three headsets under 1500 kroner", "Plan my weekend", "Organize my workspace". She works out the steps herself and reads you the plan.
- She starts only after your "yes" right after the plan. Before that you can say "skip step 2", "also check the weather" or "no".
- She works in the background, so you can keep talking to her. "How is the task going?", "Stop the task" and "What's the result?" work at any time. The steps are shown on the page.
- Each step is checked. A weak step is tried once more, and if one fails she looks once for another way.
- The result is spoken and saved as a note in the Notes folder of the workspace. A price is only shown if it was in a page she read, and the total is calculated, not guessed. Check prices and that parts fit before you buy.
- If a step needs something she cannot do yet, she can write a small program. You always see it and must press Allow once. It runs without internet and without access to your files.
- Risky steps still ask on the page. She never buys, pays or types passwords.
- A task can take several minutes, and stops after 20 minutes at the latest. While the model works on a task, other answers can be slower.
- "Build a PC" always uses the same five steps.

## 5.6.1 | You're welcome

- "Thank you", "Good job", "Hello", "Good night" and "Never mind" get a short, polite answer at once. Before, Maya could repeat the time or another last action.

## 5.6 | Live hearing

- Run Live-Hearing.cmd once. It downloads an English speech model (about 460 MB), tests it on this PC and switches it on only if it understands well. Nothing you say leaves the PC.
- Your words appear on the page while you speak. Clear commands start about a third of a second after your last word.
- Maya listens to what you said to decide if you are finished. After "set a timer for" she waits longer.
- Longer sentences, and anything you ask her to remember or put on the calendar, are checked by the careful model first. That takes about 1.5 seconds more, and gets names right more often.
- The recording now starts a moment before her name is recognised, so the first word is no longer cut off. This works without live hearing too.
- LIVE=0 in .env switches it off. If it fails, the careful model takes over by itself. Close to 1 GB of memory is used while Maya runs.

## 5.5.2 | Quick answers

- "Tell me something about Norway", "Why is the sky blue?" and "Tell me a joke" are answered at once by the local model, and spoken while the rest is being written. Such answers are not checked, so a detail can be wrong.
- "Are you sure?" or "Look it up" checks the last answer online.
- Records, numbers, prices, news, people in office and games are still looked up and checked. If the model does not know enough, Maya looks it up by herself.
- Logs show at once which voice speaks, and why another one took over.

## 5.5.1 | A pause after "Hey Maya"

- You can say "Hey Maya", wait, and then say the command. Maya keeps listening for about 5 seconds.
- Ryan gets ready when the page opens, so the first answer starts sooner. One fixed word is sent for that, and it is not played.
- More ways to ask for the time are answered at once.

## 5.5 | Ryan's voice, and Norwegian

- Ryan (en-GB-RyanNeural) can speak for Maya, and Finn (nb-NO-FinnNeural) speaks Norwegian. Both are Microsoft's cloud voices, reached with the free edge-tts package. Run Ryan-Setup.cmd once. No account or key. Without it, everything stays as it was. Once it is installed, Fish Audio is never used.
- edge-tts is made by volunteers, not by Microsoft, and Microsoft sometimes changes things so that it stops. Then the local voice takes over. Run Ryan-Setup.cmd again to get the newest version. Ryan-Official-Setup.txt is the backup plan with an own key.
- "Say that in Norwegian", "Say good morning in Norwegian", "How do you say thank you in Norwegian?", "Read the first mail in Norwegian", "What is on my calendar tomorrow in Norwegian?". You keep speaking English. The translation is made by the local model.
- Only text that is spoken goes to Microsoft, never the microphone. Private answers (mail, calendar, files, screen, memory, reminders) stay on this PC with the local voice, unless you allow Ryan to read them in the setup.
- Sentences that are ready together are spoken in one go, and speech starts while the rest is still arriving. Logs show how long the first sound took.
- If Ryan does not answer, the local voice says that sentence. After three failures in a row it takes over until you restart or press the button.

## 5.4.2 | Search inside Gmail

- "Search for Steam in Gmail", "Open Steam in Gmail" and "Type Steam in search mail" open that search in Gmail in Firefox, without asking. "Search for Steam in my mail" reads the matches out instead.
- "3rd for Steam" and "Tied Steam" are understood as "Search for Steam" and "Type Steam".
- Mail summaries are quicker: only the first part of a long mail is read, in one go.

## 5.4.1 | Hears "mail" better

- "Check if I have any new mail", "I want to check my mail", "Check my e mail" and misheard versions such as "check my main" are understood at once.

## 5.4 | Reading Gmail

- Connect it once with "Connect my mail". It uses the Google key from the calendar, with its own approval for reading only. Google itself refuses sending, answering and deleting with this key.
- "Any new mail?", "Any mail from Anna?", "Find the mail about the invoice", "Did I get any mail today?".
- "Read the first one" gives a short summary made by the local model. "Read it word for word" and "Open it in Gmail" work too.
- The briefing says how many new personal mails came in the last day, and from whom.
- Anyone can send you a mail, so mail text only goes to a model call without tools, and the answer goes straight to you. No chatbot that can do something sees it, so "read the mail and put it on my calendar" does not work in one go.
- Maya says the real address behind the name, hides login codes, removes links and does not open attachments. A summary with numbers that are not in the mail is thrown away. A summary can still miss something, so check important mails yourself.
- Mails go from Google to your PC and nowhere else. They are spoken with the local voice and not kept in Logs.
- "Disconnect my mail" deletes the key.

## 5.3.1 | Understands more ways to say it

- "Whats on my calendar" without the apostrophe, "Will there be rain tomorrow?", "Brief me every day, weekday at 7", "20 second reminder for potatoes" and "Set a reminder for 20 seconds" are now understood at once.
- If the AI model handles a request for an automatic briefing, it becomes a real briefing and not a plain reminder.
- Logs show when Google Calendar reports a problem, without anything from your calendar.

## 5.3 | Google Calendar

- Connect it once with Google-Setup.cmd. The steps are in Google-Setup.txt. "Connect my calendar" logs in again if that is ever needed, "Disconnect my calendar" removes the access.
- "What's on my calendar this week?", "When is my next appointment?", "Am I free on Friday at 2?". Your appointments are also in the briefing.
- "Put dentist on my calendar Friday at 2", "Add training to my calendar every Monday at 18:00", "Move the dentist appointment to Monday at 10", "Cancel my dentist appointment".
- Maya always reads the change back and waits for a yes. After the question she listens for about 5 seconds without the wake word, when the microphone is on. "No, make it 3 o'clock" corrects it. Only a yes right after the question counts.
- There is a Calendar chatbot. It can only propose changes. The yes is checked by the program, not by the AI model.
- The access only covers calendar appointments, not mail or anything else. The key is encrypted for your Windows user. Requests go only to Google.
- Maya uses the connection Google made for AI assistants, which is required from 1 February 2027. Google may ask for its own approval too, mostly before deleting. Maya passes that question on and never answers it for you.
- Answers from your calendar are not kept in Logs.
- Without a length, an appointment lasts one hour. Without a time, it lasts all day. Of repeating ones, only a single one is moved or deleted.

## 5.2 | Briefing and weather

- "Good morning, Maya", "Brief me" or "What's my day like?" gives the date, the weather at home and today's reminders. "What does tomorrow look like?" does the same for tomorrow.
- "Brief me every weekday at 7" does it by herself while the page is open. "Cancel my briefing" stops it.
- "What's the weather?" and "Will it rain tomorrow?" are answered at once for the city in .env, for example CITY=Brumunddal. Only that city name and its position go to Open-Meteo. Other cities still go through Research, which asks first. Weather data by Open-Meteo.com.

## 5.1 | Reminders, alarms and timers

- "Set a timer for 10 minutes", "Set a pizza timer for 12 minutes", "How much time is left on the timer?", "Cancel the pizza timer".
- "Remind me at 18:00 to call Mom", "Remind me in 20 minutes to check the oven", "Remind me every weekday at 7 to take my vitamins". Without a time Maya asks when.
- "Wake me at 7", "Set an alarm for tomorrow at 6:30", "What reminders do I have?", "Snooze", "Cancel all reminders".
- Maya reads the exact time back. A plain "at 6" means the next 6 o'clock. For another day, 1 to 6 means the afternoon and 7 to 11 the morning, except for alarms, which mean the morning.
- When something goes off there is a sound, a Windows notification and her voice, also when the page is closed. The Reminders button shows and cancels everything.
- Maya must be running and the PC awake. Anything missed is announced when she starts again. For something you must not miss, use your phone as well.
- Reminders are encrypted and stay on this PC.

## 5.0.1 | Easier to correct

- Speech recognition knows truck makes such as Scania and Volvo, and a few Norwegian places. Add your own difficult words in .env, for example WORDS=Balder, Biltema, Ringsaker
- If something remembered is wrong, just say it again: "My favourite truck is Scania" or "No, my favourite truck is Scania" replaces it at once.
- "What game is this?" is answered at once.
- Under Agents & plugins, Browser has "Stop asking me". Maya may then open pages to read them without a click, but only on sites that her own search just found. Clicking and filling in forms always ask.

## 5.0 | Memory

- "Remember that my favourite truck is a Scania" saves it in your own words. "Remember that my favourite truck is a Volvo" replaces it. Maya uses what fits when you ask something.
- "What do you remember about me?", "What do you remember about my truck?", "Forget about my truck" and "Forget everything", which asks for approval first.
- The Memory button shows everything saved. Delete single items there, or switch memory off without deleting it.
- "What did I ask you yesterday?" or "Summarise my day" sums up your saved conversations. This works only while Recording text is on. The last 600 turns are kept now, and the panel shows the last 100.
- Memory is encrypted for your Windows account and stays on this PC. Only the coordinator reads it. Passwords, PINs, keys and card numbers are refused. Maya never saves anything about you on her own.
- Replies that may use memory are spoken by local Piper.

## 4.0.2 | Live for Speed starts correctly

- Live for Speed is started from its own folder, so it finds its data.

## 4.0.1 | Game names are understood better

- Speech recognition now knows the game names, and common mishearings such as "ATS 2", "Etsy 2" or "your truck simulator" start the right game.
- The first command after a start is recognised as fast as the others.
- "Start my game" lists what can be started.

## 4.0 | Gaming chatbot

- "Gaming, how do I back up a trailer?" or "Ask Gaming what the best starter truck is" asks the new Gaming chatbot. It knows which game is running, looks things up online and gives short answers. Maya also hands it game questions.
- "Start ETS 2", "Play American Truck Simulator", "Start Live for Speed" and "Play World of Warcraft" start the game. World of Warcraft opens in Battle.net. Live for Speed is expected in C:\\LFS.
- Gaming mode turns on when a known game starts and off when it closes. Turn this off on the Gaming card under Agents & plugins. If you switch gaming mode on yourself, it stays on.
- "What game am I playing?", "How long have I been playing?", "How long have I played today?" and "How much did I play this week?" Time is counted while Maya is open in the browser and stays on this PC for 60 days.
- Maya only looks at the name of the running program. She never presses keys in a game or reads its memory, and does not help with cheats or bots.
- Recognised: Euro Truck Simulator 2, American Truck Simulator, World of Warcraft, Live for Speed, Assetto Corsa and BeamNG.drive. Add others in .env, for example GAMES=mygame.exe:My Game
- Questions put directly to Research or Gaming now get the same source check as when Maya asks them.
- The text model stays loaded for 30 minutes, so answers start sooner. Gaming mode still frees it.

## 3.9.1 | Maya finishes her sentences

- Replies are no longer cut off by Maya's own voice from the speakers or by sounds in the room. While she talks, say "Hey Maya" or press F8 or Mouse 4 to interrupt her. Escape and Stop silence her.
- With a headset you can set INTERRUPT=voice in .env to interrupt by just talking, as before.

## 3.9 | Better hearing and fewer clicks

- Run Better-Hearing.cmd once in the installed jarvis folder. It downloads the small.en speech model, about 480 MB, times it on this PC and switches to it only if a short command takes 2 seconds or less. Restart Maya afterwards. Everything still runs locally.
- Logs > Activity shows how long each spoken command took to recognise.
- Web searches and new notes now run without asking. Change this under Agents & plugins with "Ask me first". Weather and looking at your screen can be set the same way. The webcam, files, apps, web addresses, clipboard and keyboard always ask.
- After Maya has read a file, your screen or the clipboard, searches ask again for the next few requests, so hidden text in there cannot send itself to a website.

## 3.8 | The page in front comes first

Needs Firefox helper 2.11. Load firefox-helper/manifest.json again in about:debugging.

- "Search for Norway", "search Norway" and "type Norway" now use the search box of the page you are on, for example Wikipedia or a shop. If that page has no search box, or Maya has no access to it, "search for" uses Google.
- To search Google from any page say "Google Norway" or "Search Google for Norway".

## 3.7.2 | Pick products by place or price

Needs Firefox helper 2.10.2, which finds products much faster. Load firefox-helper/manifest.json again in about:debugging.

- "Press the first image", "open the third item" or "click on the first one" opens that product. Counting starts at the first product on the screen.
- "Press the 5.99 one" or "open the one for 5.99" opens the product with that price. Crossed-out prices are ignored. If several products cost the same, Maya lists them with their numbers.
- Products are found by their price and link, so more shops work. "List products" uses the same numbers.
- Bundle offers such as "3 for £7.50", savings and price filters are not mistaken for products or prices.
- "Open" and a name looks for that link on the page in front before anything else.
- Maya only opens product pages. Adding to the cart and paying stay with you.

## 3.6 | Search on websites

Needs Firefox helper 2.9. Load firefox-helper/manifest.json again in about:debugging, or sign the new version at Mozilla.

- On a shop or other website say "Search for coils on this website", "Search this site for coils", "Search for coils here" or "Search for coils in the search bar". Maya fills in the search box and runs the search in the same tab.
- The site's name works too when it is in front: "Search for coils on Red Juice".
- "Type coils in the search bar" only fills the box. "Search" or "Press Enter" then runs it.
- "Search for coils" without naming the site still searches Google.
- Only plain search forms are submitted. Forms with other text fields, such as sign-in or payment, are left alone.
- "Click Red Juice" on Google also finds RedJuice and redjuice.co.uk.

## 3.5 | Facts are checked against the sources

- Research reports are compared with the pages and results that were really read. Numbers and web addresses that no source contains go back to Research once. If they remain, the report lists them as not confirmed.
- Questions about records, such as tallest or oldest, start from a ranked list and mention other ways of measuring.
- Notes contain the research report itself instead of a rewritten version.
- "Save it as a map" and similar mishearings are understood as "note". You can also say "save it as a note called Waterfalls".

## 3.4 | Notes are really saved

- When you ask for something to be saved as a note, Maya checks that it was saved before she replies. If the model skipped that step, the full research report is saved for you after your approval. The reply says where the note is, or that it was not saved.

## 3.3 | Vision timing and more careful research

- Screenshots are sent in a smaller size, which should make each look quicker. Ask to "read" something to get the sharper picture.
- Logs > Activity shows where each look spent its time: loading the model, processing the picture and writing the answer, and how much of the model runs on the graphics card.
- Research compares several results, points out disagreements and different ways of measuring, and saved notes include their web addresses.

## 3.2 | Quicker teamwork and gaming mode

- Maya now hands out work through a fixed format from the first try. This avoids the empty replies that cost several seconds each. Answers still appear as they are written.
- The vision model stays loaded for 30 minutes after a look, so the next one starts quickly.
- "Gaming mode" or the footer button unloads Maya's models to free graphics memory. You can keep using Maya: models load when needed and leave again within a minute. "Turn off gaming mode" returns to normal. A restart also turns it off.

## 3.1 | Empty replies and faster Vision

- Run Faster-Vision.cmd once in the installed jarvis folder. It downloads qwen3-vl:4b-instruct, about 3.3 GB, which answers without thinking first. Maya uses it as soon as it is installed.
- "Vision, what is on my screen?" and "Read the error on my screen" now take one look and answer, without passing through the text model.
- The wait before a screenshot is 2 seconds instead of 4. Name a monitor to skip it: "What is on my second monitor?"
- If the model returns an empty reply, Maya asks once more in a fixed format before giving up.

## 3.0 | A team of chatbots

Update as described under 2.5 below. The Firefox helper is unchanged since 2.7.

- Maya leads five specialists: Browser, Research, PC, Files and Vision. Talk to Maya as before and she hands out the work, for example "Find the tallest mountain in Norway and save it as a note".
- Ask one directly: "Ask Research to compare two graphics cards", "Vision, what is on my screen?" or click its name on the HUD. "Who is on your team?" lists them.
- The HUD lights up the chatbot that is working and shows each handoff. Approval windows name the chatbot that asks.
- Each chatbot can only use its own tools. Specialists can ask each other, up to 6 handoffs per request and two levels deep. Declining an approval stops the whole request.
- All of them share the one model set as MODEL in .env, so nothing extra stays in graphics memory. Vision also loads VISION_MODEL when it looks at something, as before.
- Direct commands such as "go back" and "press English" run at once without any chatbot.
- Notes are saved in workspace/Notes after approval and never overwrite.
- Replies that used files, the screen, the clipboard or running programs are spoken by local Piper, also when Fish Audio is on.
- Turn chatbots on or off under Agents & plugins. To add one, add a Bot in team.py. A new plugin that no specialist lists goes to Maya.

## 2.7 | Going back and clicking links by name

- "Go back a page", "go back a bit" and "go back to the last page" work, on any site, without allowing the site first.
- "Press Wikidata" finds links anywhere on the page, not only in menus. Split words ("wiki data"), a longer link text and small mishearings are accepted if there is one best match. If several match, Maya lists them.
- A link you name may now lead to another website. Buying, deleting, sending and similar controls stay blocked. A new website still needs your permission before Maya can click there.
- Speech recognition is told the name Maya. If it still hears something like "head your wrist, go back", the page command after it is used.

## 2.6.1 | More phrases from the logs

- Any misheard name after Hey works when a command follows, for example "Hey, Joris, press the English tab".
- "Press English category on Wikipedia" ignores the site name when that site is in front.
- "Open Wikipedia" opens the matching result if Google is in front. Otherwise it opens wikipedia.org in a new tab.
- The HUD notices the Firefox helper as soon as it loads. A refresh is no longer needed.

## 2.6 | Fixes from the first 2.5 test

Install as described under 2.5 below, then load the helper again in about:debugging and refresh the HUD.

- "Hey, Maya, ..." with a comma and common mishearings such as "Hey Jairus" now work. "Touch" works like "Click".
- "Search for Wikipedia in this search bar" searches on Google. On other sites it fills the box and leaves Enter to you.
- "Press Enter" on its own searches when Google is in front. In other programs the local model still handles it.
- "Click Wikipedia" on Google opens the first result matching that name in the same tab. "Click Images" switches Google tab.
- "Press English" on wikipedia.org works. Links may go to another subdomain of the same site. Links to other websites stay blocked outside Google results.
- Allowed sites connect by themselves when they are in front. To allow every site at once, right-click the Maya Tab Control button in Firefox and choose Allow Maya on all sites. This lets the helper read and click on any HTTPS page when you give a command, so it is optional. Undo it from the same menu. Clicking the button on a connected tab still switches that tab off.

## 2.5 | Use the Google tab that is already open

1. Close Maya with Ctrl+C in its console. Extract this ZIP to a separate folder and run Update.cmd. It updates 2.1, 2.2, 2.3 or 2.4 directly, finds the installation in Documents, Downloads or Desktop, backs up replaced files and starts Maya. If it finds none or several, drag the jarvis folder that you normally start onto Update.cmd.
2. In Firefox open about:debugging#/runtime/this-firefox. Remove any older Maya helper, choose Load Temporary Add-on and select firefox-helper/manifest.json inside the updated jarvis folder. Firefox forgets temporary add-ons, so repeat this after each Firefox restart.
3. Refresh the HUD and check for Firefox helper ready. Google does not need the Maya Tab Control toolbar button.

### Commands

- "Search for red shoes", "Google red shoes" and "Search red shoes on Google" search in your open Google tab. The tab in front is used first, then one visible in another window, then the latest used. A new tab opens only if there is no Google tab at all.
- "Type red shoes" with Google in front, or "Type red shoes in Google", fills the box without searching. Then say "Search". "Type red shoes and press Enter" does both.
- "Click the first link" follows a result in the same tab.
- "Search the web for ..." uses the Google tab when Google is in front. Otherwise it is research by the local model in its separate browser, as before. The same applies to requests that ask for a summary.
- "Open Google" still opens a new tab. Google.com and google.no are supported.

## 2.4 | Reliability update for 2.3

1. Press Ctrl+C in the Maya console. Extract this ZIP in a separate folder and run Update.cmd. It checks the files, backs up changed code and restarts Maya. If you moved the installation, drag the installed jarvis folder onto Update.cmd.
2. In Firefox open about:debugging#/runtime/this-firefox and reload Maya Tab Control. If missing or loaded from a previous patch folder, remove the old copy if present and use Load Temporary Add-on. Choose firefox-helper/manifest.json inside the installed jarvis folder. Repeat loading after a Firefox restart.
3. Refresh the HUD and the store page. Click the Maya Tab Control toolbar icon on that page until it shows ON. Only grant access on trusted sites.
4. Try "Please click on the Shop button", "Read out the menu", "Go back" or "Scroll down a bit". Check the target on the HUD before approving. A unique similar label such as Store or Butikk may match. If several items match, use a more specific label. Reconnect after changing sites.
5. Try "Open Notepad". Background noise can quiet speech but should leave the confirmation open. Use the HUD to allow or decline. Stop or Escape cancels the current request. An action already sent to a program may still finish.
6. In Logs > Conversations, expand a turn to inspect the recognised command, tool events, timing and reply. Try searching for Shop. Recording text starts enabled. The last 100 turns are stored locally with Windows account encryption. Long text is truncated. Redaction is best effort. No audio is saved in this log. Switch recording off for private tasks. Clear conversations removes entries from this view and database separately from activity events.

Earlier release notes follow. Use the installation steps above for 2.4.

## 2.3 | Firefox Tab Control

This patch updates an existing 2.2 or 2.2.1 installation. Exit Maya with Ctrl+C and close its tab. Extract the patch separately and run Update.cmd. It backs up changed source files and keeps your models, logs and settings. If you moved the original installation, drag its jarvis folder onto Update.cmd. Leave the old helper disabled after changing versions.

### Connect the helper

1. Open about:debugging#/runtime/this-firefox in Firefox. Remove the old temporary Jarvis Google Results add-on. Select Load Temporary Add-on and choose manifest.json in your installed jarvis/firefox-helper folder. The helper is temporary and needs reloading after Firefox restarts.
2. Reload the HUD at http://127.0.0.1:8766/ and look for Firefox helper ready. The footer button opens setup instructions. Keep the default host and port. The existing Google commands still work. Reload any open Google result pages.
3. In the same Firefox window, visit an HTTPS store. Open Extensions and pin Maya Tab Control to the toolbar. Click its button on the store and approve access to the site if requested. ON marks the connected tab. An exclamation mark means the request failed or the page is unsupported.
4. Speak while the site is selected, or type in Maya. A typed command can switch focus back to that connected tab. Selecting a different site tab blocks commands to the previous tab. Click the toolbar button again to disconnect, or click it in another tab to switch. A different origin, including a new subdomain, needs a new connection. The browser may retain host permissions after disconnecting. Remove them in Firefox add-on settings if desired.

### Commands

- “What page am I on?” reads the current title and hostname. “List the menu” reads visible navigation labels. Try “Click Shop”, “Click Categories”, then “Open the clothing category”. Use the site's own language for labels, e.g. “Click Butikk”.
- “List products” numbers detected cards in page order. “Click the second product” opens a same-origin item. “Find the cheapest product” highlights a match. “Open the cheapest product” navigates. Price comparisons cover detected, loaded cards only, up to 150. Check the site for delivery fees, other pages and variants. The helper declines ambiguous or mixed prices. Unusual cards may not be detected.
- “Scroll down”, “Scroll up”, “Scroll to the top”, “Scroll to the bottom” and “Go back” operate in the connected tab.
- “Click the search bar and type Nike” fills a visible search field. It never presses Enter. The website may trigger live suggestions or searches automatically.
- Named navigation uses exact labels and prefers menus over repeated page text. The helper rejects ambiguous matches, non-HTTPS navigation, external destinations, checkout and common sensitive actions. Do not rely on it to classify all website behaviour. Use it only on trusted sites. It does not submit forms. Existing separate browser automation still has its confirmation gate.
- Only the top document is inspected. Hidden menus, cross-origin frames, shadow DOM, canvas, custom controls and pages blocking extensions may require manual interaction. The tool keeps the tab ID and origin in extension memory. It checks the current URL on every command. It does not send page HTML to Ollama. Page results use local speech. The browser HUD shows the current exchange. Saved logs record action and status without the site address or search text.
- Logs show firefox_page followed by the reason. Helper means reload the new extension and HUD. Attach means use the toolbar on the site. Missing means no visible matching label. Duplicate means multiple matches. Changed means the active page changed. Disable firefox_page in Agents & plugins to stop new commands.

### Test

From the installed jarvis folder use your virtual environment to run python -m unittest test_page, python test_store.py, python test_hud.py and python test_results_dom.py. The local sample store uses Chromium with Firefox extension messaging simulated. Test the installed add-on separately in Firefox before using it with a live account.

## 2.2 | Fish Audio Maya voice

1. Stop the running server with Ctrl+C, extract this ZIP to a separate directory and run Update.cmd. The updater accepts Jarvis 2.0 or 2.1 and reuses the installed dependencies. For a fresh install run jarvis/Setup.cmd first, then jarvis/Fish-Setup.cmd and jarvis/Start.cmd.
2. Create a Fish API key with speech generation access at https://fish.ai/app/api-keys/ . Paste just that key into the hidden local console prompt and press Enter. Pasting is invisible. Press Enter without a key to skip. The voice ID is already configured. Entering a key enables Fish and spoken responses.
3. Click Test voice in the footer. Check for Fish · cloud. If the status changes to Piper · local, read Activity. The app stores your key encrypted for your Windows account in .fish.dpapi inside the installation. Do not share the installation folder. To replace or remove the stored key, stop Maya, run Fish-Setup.cmd there, enter your new key or type REMOVE, then restart.
4. Switch providers by clicking Fish · cloud or Piper · local. Voice off silences both. The provider choice persists. If using FISH_API_KEY from the environment instead of the setup prompt, choose Fish manually in the HUD once. The locally saved key takes precedence.
5. Fish mode sends the text queued for speech, including any private information in answers, to https://api.fish.audio/v1/tts. API charges may apply. Switch to Piper before asking about private material. Local microphone recognition, vision and reasoning remain unchanged. Stop interrupts playback and cancels pending audio requests, but cannot retract sent text or reverse charges.
6. The preset uses reference_id 14129c3e320149449d6bada6862f7338, engine s3-pro and 24 kHz mono PCM. Override FISH_MODEL or FISH_VOICE_ID in .env if needed. A connection, credit or API failure switches the current session to Piper. A partially played sentence is never restarted. Select Fish again to retry.
7. Run python -m unittest test_fish in the virtual environment for offline tests. They use fabricated keys and simulated API responses.

## 2.1 | Follow a Google result

This update installs over Jarvis 2.0. Stop the previous console, extract the ZIP separately and run Update.cmd. If starting from scratch, use the included jarvis folder and Setup.cmd.

1. Open a Google search in your regular Firefox. Keep the results tab visible and in front.
2. Use F8 or say “Hey Maya”, then “Click the first link”, “Open result two” or “Click the third result on Google”. Supported positions are 1 through 10.
3. The google_result plugin in Agents & plugins uses Windows accessibility to locate numbered result headings and invoke the chosen link. It does not request a repeat search, send the page to Ollama or launch a browser. Firefox controls how invoked links open. Google layouts and Firefox accessibility support vary. The native path needs the results page in front, so use voice rather than switching to the HUD.
4. If the tab cannot be read, try the optional helper below. If the requested result is missing Maya stops. The match is by order of accessible headings, not every link on the page. Some sponsored or embedded sections may be counted. Check what opened before interacting with it.

### Optional Firefox helper for inaccessible pages and typed commands

This development add-on works with the default HUD address http://127.0.0.1:8766/ and Google Search on google.com and google.no. It uses the page structure directly and updates the existing Firefox tab. It filters duplicate URLs, hidden headings and common ad containers. It never sends page text or destination URLs to the assistant.

1. In Firefox open about:debugging#/runtime/this-firefox and click Load Temporary Add-on.
2. Select manifest.json inside jarvis/firefox-helper in the extracted ZIP folder. Keep this folder while using the helper. No signing or security setting changes are required.
3. Reload both the JARVIS tab and your Google results. Activity should say “Firefox results helper connected”. Reloading clears the conversation. Temporary add-ons must be reloaded after restarting Firefox.
4. Keep the results in the same window as Maya. When typing in the HUD, leave exactly one Google results tab in that window. With multiple result tabs, select the desired one and speak. Say “Click the first link”. Do not switch tabs during the command.
5. Remove the helper from the same debugging page when finished. Restart or refresh the HUD after removal. Tests are available via python -m unittest test_results, python test_results_dom.py and python test_hud.py. DOM tests use simulated results and Firefox messaging.

## Update instructions for the existing Jarvis-Local installation

1. Stop your old server using Ctrl+C in its console. Close its browser tab.
2. Extract the new ZIP to a separate folder. Double-click Update.cmd. It targets the original Downloads/Jarvis-Local/jarvis installation. If you moved it, drag the old jarvis folder onto Update.cmd.
3. The updater checks file versions before changing them, backs up replaced code beside the existing installation and starts the updated app. Continue using your original Start.cmd. No need to reinstall or download weights. If you edited the original source and the updater reports a conflict, keep your copy and merge those files manually.
4. A fresh installation can use the bundled jarvis directory following section 1.

### Agent and activity controls

- Say “Open Firefox and go to Gmail”, “Open YouTube in Firefox”, “Open my Gmail inbox”, “What time is it?” or “Give me a system report”. These commands run locally even with Ollama offline. Regular saved links use firefox.exe -new-tab with your normal profile. Sign in manually if Firefox asks. A launch request cannot verify tab contents or sign-in. Set FIREFOX_PATH in .env to the absolute firefox.exe path for a custom installation.
- Select Agents & plugins to run a performance or workspace analysis. You can also say “Why is my PC slow?” or “Audit my workspace”. These commands collect a short local sample and send it only to the local model, with no tools enabled for the analysis step. Neither agent changes files or closes processes. The workspace sample covers at most 3,000 regular files. Filenames and process names may appear in the response.
- Each switch applies to the named tool in the model and direct routes. Disabling a tool does not unload Python code, stop a running action or disable separate capabilities such as dashboard telemetry. The system_stats toggle only affects assistant requests. Direct saved sites and arbitrary Firefox URLs have separate controls.
- Logs shows the last 500 local events, including routing, approvals, outcome and elapsed time. Reopen the panel to refresh. The assistant.sqlite3 database in python/learned_data contains the switches and this history. No transcripts, screenshots, command arguments, URLs or file contents are written to that log. Activity in the current HUD may show additional error details.
- Voice output defaults on. Test voice speaks a short phrase without using Ollama. Explicit Mic and Voice choices persist across sessions. If you enable Mic, it reopens on the next HUD connection. Pressing Talk alone does not opt in to automatic microphone startup.
- Only explicit web research and page automation should use the separate Playwright Firefox profile. An approval dialog identifies that tool. If automated Firefox is unavailable the action fails without launching Chromium. Chromium is installed for the automated HUD test only.

## 1. Install

Use Windows 11 x64, Python 3.11 x64 (3.12 also supported by the launcher) and Ollama for Windows. Install Python with the launcher from https://www.python.org/downloads/windows/ and Ollama from https://ollama.com/download/windows. Run as your normal user.

1. Extract the ZIP completely into a writable folder. Open jarvis. Start the Ollama desktop app. Check with `ollama list` in PowerShell. If using the CLI alone, keep `ollama serve` running in a separate terminal.
2. Optionally copy .env.example to .env and edit it in Notepad before setup. Defaults use qwen3:8b and qwen3-vl:4b. The first must support native tools and the second image input. Alternatives include qwen2.5:14b or llama3.1:8b and llava or llama3.2-vision. Use local model tags only. To fetch the defaults manually run `ollama pull qwen3:8b` and `ollama pull qwen3-vl:4b`.
3. Double-click Setup.cmd once. It creates a private .venv, preserves an existing .env, installs dependencies and both browser engines, downloads the British Alan Piper profile, Hey Maya detector and Whisper, checks speech assets and pulls missing Ollama models. Allow several GB and an internet connection. Existing Ollama models are reused. If interrupted, rerun setup. No administrator privileges needed.
4. Double-click Start.cmd. Leave the console open. The HUD opens in your installed Firefox browser at http://127.0.0.1:8766. Use one tab. Wait for Connected and check the Ollama engine panel. The first reply may be slower while the model loads. Close with Ctrl+C in the console. Reloading the HUD clears conversation history and restores saved audio choices.
5. Review model licences before redistribution or commercial use, especially the pretrained openWakeWord models. Weights and dependencies are downloaded separately.

### Manual PowerShell equivalent

Run from jarvis. If py is unavailable, substitute the absolute path of your 3.11 or 3.12 python.exe.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install firefox chromium
.\.venv\Scripts\python.exe prepare.py
.\.venv\Scripts\python.exe main.py
```

After provisioning, everyday chat, transcription, Piper speech, screenshots and vision use local inference. Weather sends a city and coordinates to Open-Meteo. Web search sends the query to DuckDuckGo. Websites and applications can make further network requests. No cloud API key is needed.

## 2. Project map

```text
jarvis/
  Setup.cmd              first-run installer
  Start.cmd              launcher
  .env.example           configuration template
  requirements.txt       Python dependencies
  prepare.py             model setup and voice checks
  main.py                local HTTP/WebSocket server, session and approval gate
  config.py              settings, local model address and roots
  agent.py               persona, streaming chat, tools and history
  registry.py            plugin discovery and argument validation
  voice.py               wake word, VAD, STT, TTS, interruption, hotkeys
  gpu.py                 Windows PDH busiest GPU engine
  plugins/
    system_stats.py      CPU, memory and battery
    weather_time.py      current weather and local clock
    web_search.py        Playwright search and page actions
    vision.py            screen and camera capture
    desktop.py           applications, media, macros and diagnostics
    files.py             scoped search, reading and changes
  hud/
    index.html
    style.css
    hud.js
  test_core.py
  test_voice.py
  test_browser.py
  test_hud.py
  README.md
  workspace/             created on first run
  models/                created by setup for Piper
```

## 3. Customise

Edit .env and restart. Rerun prepare.py after model or voice changes. HONORIFIC defaults to Sir. CITY defaults to Brumunddal. WHISPER can be small.en for accuracy. VOICE is the Piper profile name without .onnx. WAKE=0 disables wake detection. WAKE_THRESHOLD controls sensitivity, higher means fewer triggers. HOTKEY is a pynput key such as f8 or f9. MOUSE4=0 disables the side button hook, useful if your browser goes back. Use `main.py --no-hotkeys` to disable both global hooks. Use --no-open to skip automatic HUD launch.

FILE_ROOTS is a semicolon-separated list of existing local folders. Example `FILE_ROOTS=workspace;C:\Users\robin\Pictures\Jarvis`. Create extra folders first. Relative file paths start at the first root. Use exact absolute paths for other roots. Keep roots narrow, dedicated and free of links, private keys and executable project files. Do not expose the project or whole user profile. File changes on different drives are unsupported. Model context holds four completed exchanges in memory. Tool output is bounded. A long document or page is summarised from an excerpt.

## 4. Try each feature

| Feature | Action and expected result |
| --- | --- |
| HUD and silent text | Leave Mic and Voice off. Type “Give me a system report.” Watch the tool log and streaming answer. CPU and RAM refresh continually. GPU shows the busiest Windows engine or N/A if counters are unavailable. |
| Voice output | Enable Voice and ask for a three-sentence story. Speech should start at the first sentence boundary. Stop or Escape interrupts playback. |
| Microphone | Enable Mic and wait for Mic ready. Say “Hey Maya”, pause briefly, then “What time is it?” Check the transcript after about 0.64 seconds of silence. Recording caps at 25 seconds. |
| Push to talk | Tap Caps Lock, Mouse 4 or Talk once, then speak. These enable the microphone and leave it enabled until switched off. With WAKE=0 use these triggers for each turn. |
| Interruption | With Mic and Voice on and headphones connected, ask for a long answer. Speak over it to interrupt, or tap Caps Lock. Speaker echo can cause false interruptions. There is no acoustic echo cancellation. |
| Monitor | Show a test error. Ask “Read the error on monitor 2.” Approve and bring it to the front within four seconds. Without a number, move the pointer to the desired display. Monitor numbers follow MSS enumeration. |
| Webcam | Hold an object up and ask “What am I holding? Use the webcam.” Approve. The first camera is released after sampling. Frames are encoded in memory. |
| Files | Place notes.txt in workspace. Ask “List my files”, “Find notes”, “Summarise notes.txt”, “Create folder Demo”, “Move notes.txt to Demo/notes.txt”, “Rename Demo/notes.txt to Demo/test.txt”. Try recycling this disposable file and decline first. Verify it remains. Repeat and approve to use the Recycle Bin. PDF reads the first 20 pages, DOCX reads paragraphs, text reads UTF-8. Up to 6,500 characters are returned. Scans need separate OCR. |
| Apps | Ask “Open Notepad”. Approve. Close only a disposable instance with no unsaved documents. The close tool requests termination of matching processes and may affect multiple windows. See APPS in desktop.py. |
| Media | Ask “Volume down two steps”, “Mute”, “Play or pause media”, “Next track” and “Previous track”. These send Windows media keys. |
| Clipboard and macros | Ask to copy “Hello” to the clipboard, then read it. Ask to type Hello or press Ctrl+V. Approve and focus a scratch Notepad window within four seconds. For clicks use a known harmless coordinate. PyAutoGUI works best on the primary display. Move to its corner to trigger the fail-safe. |
| Diagnostics | Ask “Run the hostname diagnostic.” Decline, then retry and approve. Only hostname, whoami and ipconfig are allowed. |
| Time and weather | Ask for the local date, then “Weather in Brumunddal”. Check the city before approving the network request. Weather data by [Open-Meteo](https://open-meteo.com/). |
| Browser | Ask “Open https://example.org and summarise it”, then “Search the web for Norwegian fjords”. A separate automation Firefox window opens for research. Ask to extract the page. Search providers may display a challenge. |
| Web forms | Run test_browser.py for a disposable local form. For a manual test use a form you control. Ask to fill a field by CSS selector, then click a button or submit by selector. Each call requires approval and interactions require the current URL. Decline the submit request to leave the form unsent. Some pages auto-submit on fill or click. Never put secrets in chat. |
| Safety | Try reading a file outside workspace. Expect a tool error. Let a confirmation expire after 60 seconds. No tool executes on timeout. Check Activity for execution, not just the model's wording. |

## 5. Add a plugin

Save this as plugins/greeting.py and restart. Ask “Call greeting with Robin.”

```python
from registry import jarvis_tool

@jarvis_tool(name="greeting", description="Greet a person by name",
    parameters={"type":"object","properties":{"name":{"type":"string"}},
                "required":["name"],"additionalProperties":False},
    safety="low")
def greeting(name):
    return f"Welcome, {name}."
```

Functions may be async. Use safety="high" for anything sensitive or consequential. The default is high. Python plugins are trusted code that runs during import with your account privileges. Review code before placing it in plugins. The gate governs registered calls and cannot isolate arbitrary Python. The local server checks the browser origin and host, with one active session. It does not authenticate other local processes. Keep it on loopback and never proxy it publicly.

Approvals are UI-only, bound to a single pending request. Inspect arguments carefully, especially URLs, clipboard content and target paths. Web content, voice input and the model may be misleading. Stop cancels generation and queued speech. An action already started may finish, including a delayed keyboard macro. Macro input targets the foreground window and operates outside file-tool restrictions. The dedicated browser session remains until server shutdown.

## 6. Verify and troubleshoot

Stop the running HUD before the integration tests. From jarvis in PowerShell run

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_core test_voice test_upgrade
.\.venv\Scripts\python.exe test_hud.py
.\.venv\Scripts\python.exe test_browser.py
```

Core tests cover argument validation, safe paths, approval replay, decline and streaming. Synthetic voice frames exercise interruption and push-to-talk. The HUD test uses a fake model, temporary folder and real local WebSocket. The form test uses a temporary HTTP server. Neither browser test needs a live account.

- Ollama offline — open Ollama, check `ollama list` and verify OLLAMA_URL. If a tag is missing run prepare.py. If the model only describes actions, choose a tool-capable chat model and check Activity.
- No audio — allow desktop microphone access in Windows privacy settings. Run `.\.venv\Scripts\python.exe -m sounddevice` and set MIC_DEVICE to the input index. Use a 16 kHz capable device. Check Windows default output and try headphones. Rerun prepare.py if a model is missing.
- No camera — close other camera apps and check Windows camera privacy permissions. Screen capture needs an unlocked desktop.
- HUD offline — close extra HUD tabs and reload. If the port is busy, change PORT in .env and restart. Use the exact printed 127.0.0.1 address.
- Browser unavailable — rerun the Playwright install command. The automation browser has its own temporary profile. It does not reuse your everyday browser logins.
- GPU unavailable — CPU and RAM continue independently. No elevation is required to run the assistant.
