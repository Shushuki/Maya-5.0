import re
import sys
import result_link
import page_commands
import google_commands
import phrases
import games
import memory_commands
import reminders
import briefing
import calm_day
import music
import vault
import learned
import organizer
import visual
import teach_mode
import brains
import godseye
import registry
import telegram_bot
import webcam_vision
import tiktok
import tiktok_bookmarks
import calendar_commands
import mail_commands

def _plugin(name, asked, *extra):
    """A plugin that is not in this copy cannot take the sentence. On the PC the plugin is there and still decides."""
    module = sys.modules.get('jarvis_plugin_'+name)
    parse = getattr(module, 'parse', None)
    if not parse:
        return None
    found = parse(asked, *extra) if extra else parse(asked)
    return found if isinstance(found, tuple) and found and isinstance(found[0], str) else None

def _route_of(found):
    return found if isinstance(found, tuple) and found and isinstance(found[0], str) else None

def direct(text):
    found = route(text)
    if found:
        return found
    found = calendar_commands.again(phrases.tidy(text))
    if found:
        return found
    rest = phrases.misheard(text)
    found = rest and route(rest)
    # Only page navigation is recovered from a garbled wake phrase.
    return found if found and found[0] in ('firefox_page','google_result') else None

def route(text):
    asked = phrases.tidy(text)
    # The answer to "which one?", before anything else takes "the second one".
    chosen = learned.picked(asked)
    if chosen:
        return chosen
    taught = learned.first(asked)
    if taught:
        return taught
    # The globe first when it is on the screen, and again at the end for what nobody else took.
    # Not for a sentence from the phone, where nobody sees the globe.
    coach = _plugin('video_coach', asked)
    if registry.away():
        return telegram_bot.parse(asked,True) or coach or website(asked,_route(text),text)
    globe = _route_of(godseye.parse(asked))
    return coach or telegram_bot.parse(asked) or globe or _route_of(godseye.prefer(asked,website(asked,_route(text),text))) or website(asked,_route(text),text)

def website(asked,found,text):
    """A job on a website, or a look at how one is made. Only when nothing else knows the sentence: "maybe" is a guess."""
    if found and not (found[0]=='firefox_page' and found[1].get('where')=='maybe'):
        return found
    # The words as they were said: tidying up can take an address apart.
    said = re.sub(r'^(?:(?:hey |ok(?:ay)? )?maya[,.!]? )','',text.strip(),flags=re.I)
    for s in (said,asked):
        got = _plugin('osint_tools', s) or _plugin('browser_agent', s)
        if got:
            return got
    # "Make it red" is about the simulation or model in front of him, when nothing else knows the sentence.
    return found or (None if registry.away() else _plugin('blender_studio', asked, True) or _plugin('simulation_studio', asked, True))

def _route(text):
    asked = phrases.tidy(text)
    found = tiktok.parse(asked) if tiktok.doubt else None
    # "Make a dragon in Blender", before the other ways to make something
    if screen := _plugin('live_screen_cohost', asked):
        return screen
    # "Stop watching" alone belongs to "watch me once" and to the webcam, further down.
    if re.search(r"\b(?:watch(?:ing)? my screen|(?:stop|quit|don'?t|do not) watch(?:ing)? (?:the )?screen|(?:start|stop) (?:the )?screen commentary)\b", asked, re.I):
        return ("live_screen_commentary", {"mode": "stop" if re.search(r"\b(?:stop|don'?t|do not|quit|never)\b", asked, re.I) else "start"})
    screen_mod = sys.modules.get('jarvis_plugin_live_screen_cohost')
    if re.fullmatch(r"(?:please )?stop watching(?: now)?[.!]?", asked, re.I) and not teach_mode.recorder and not webcam_vision.on() and screen_mod and screen_mod.watching():
        return ("live_screen_commentary", {"mode": "stop"})
    found = found or _plugin('small_talk', asked) or _plugin('convo_lock', asked)
    found = found or (None if registry.away() else _plugin('blender_studio', asked))
    # "Simulate a pendulum", "make the gear in the 3D model red"
    found = found or (None if registry.away() else _plugin('simulation_studio', asked))
    found = found or (None if teach_mode.recorder else webcam_vision.parse(asked)) or teach_mode.parse(asked) or _plugin('obs_tools', asked, bool(tiktok.current)) or webcam_vision.loose(asked) or brains.parse(asked) or organizer.parse(asked) or learned.parse(asked) or vault.parse(asked) or _plugin('video_summary', asked) or tiktok.parse(asked) or tiktok_bookmarks.parse(asked) or visual.parse(asked)
    if found and found[0] == 'live_screen_commentary':
        return ('live_screen_commentary', {'mode': 'stop' if 'stop' in str(asked).lower() else 'start'})
    if found and not (found[0]=='brief_topic' and briefing.parse(asked)):
        return found
    kept = calendar_commands.reply(calendar_commands.spelled(phrases.tidy(text))) or calm_day.parse(phrases.tidy(text)) or briefing.parse(phrases.tidy(text)) or calendar_commands.parse(phrases.tidy(text)) or reminders.parse(phrases.tidy(text)) or mail_commands.parse(phrases.tidy(text)) or memory_commands.parse(phrases.tidy(text))
    if kept:
        return kept
    google = google_commands.parse(phrases.website(text))
    if google:
        return google
    item = page_commands.shop(phrases.website(text))
    if item:
        return item
    text = phrases.tidy(text)
    s = re.sub(r'\s+',' ',text.lower().strip()).strip(' .?!')
    s = re.sub(r'^(?:(?:hey )?maya|please|could you|can you|would you)[, ]+', '',s)
    s = re.sub(r'(?:,? please)$','',s)
    s = re.sub(r'^(?:please|could you|can you|would you)[, ]+', '',s)
    follow = result_link.followup(s)
    if follow:
        return follow
    s = re.sub(r'\bfire fox\b','firefox',s)
    s = re.sub(r'\bg[ -]?mail(?:\.com)?\b','gmail',s)
    s = re.sub(r'\byou tube\b','youtube',s)
    s = re.sub(r'\bchat gpt\b','chatgpt',s)
    s = re.sub(r'\bmail\.google\.com\b','gmail',s)
    if re.fullmatch(r'(?:(?:turn on|switch on|enable|start|activate|enter|go into) )?(?:the )?(?:gaming|game) mode(?: on)?|(?:free|free up|clear) (?:up )?(?:my |the )?(?:graphics|gpu|video|graphics card) memory',s):
        return 'gaming_mode',dict(on=True)
    if re.fullmatch(r'(?:turn off|switch off|disable|stop|deactivate|exit|leave|end) (?:the )?(?:gaming|game) mode|(?:gaming|game) mode off',s):
        return 'gaming_mode',dict(on=False)
    # Other word orders: "turn gaming mode on", "switch to gaming mode", "put it in gaming mode", "I want gaming mode off now".
    if len(s.split())<=9 and re.search(r'\b(?:gaming|game|gamer) mode\b',s) and not re.search(r"\b(?:what|why|how|is|does|when|if|which|don't|not|never|open|windows|xbox|remind)\b",s) and re.fullmatch(
            r"(?:(?:i want|i need|let's|lets|now|ok|okay|go|back|get|put|set|turn|switch|start|stop|enable|disable|activate|deactivate|exit|leave|end|quit|close|enter|to|into|in|out|of|on|off|it|yourself|you|me|us|the|my|pc|computer|gaming|game|gamer|mode|again|now|have|use) ?)+",s):
        return 'gaming_mode',dict(on=not re.search(r'\b(?:off|out|stop|disable|deactivate|exit|leave|end|quit|close)\b',s))
    m = re.fullmatch(r'(?:play|start|launch|open|run|boot(?: up)?|start up|fire up) (.+)',s)
    game = m and games.spoken(m[1])
    if game:
        return 'play_game',dict(game=game)
    if m and re.fullmatch(r'(?:a |my |the )?(?:truck(?:ing)? )?(?:game|games|truck sim(?:ulator)?|simulator)',m[1]):
        return 'which_game',{}
    if re.fullmatch(r'(?:what|which) game (?:(?:am i|is) (?:playing|running|on|this|it|that)|(?:is this|do i have open))(?: now| right now)?|what am i playing(?: now| right now)?|how long have i (?:been playing|played)(?: (?:now|this|this game|for))?',s):
        return 'game_status',dict(what='now')
    m = re.fullmatch(r'how (?:long|much) (?:have i|did i) (?:been playing|play(?:ed)?|gamed?)(?: games?)? (today|this week)',s)
    if m:
        return 'game_status',dict(what='today' if m[1]=='today' else 'week')
    song = music.parse(phrases.tidy(text),music.connected())
    if song:
        return song
    app=phrases.desktop(s)
    if app:
        return app
    cmd = r'(?:open|launch|start|load|visit|go to|take me to|bring up)'
    prefix = r'(?:(?:open|launch|start|use) firefox(?:,? (?:and |then |and then |to )?|, ?))?'
    s = re.sub(r'^open firefox (?:to |at )?(gmail|youtube|google)$',r'open \1',s)
    match = re.fullmatch(prefix+cmd+r' (?:my )?([a-z]+)(?: inbox)?(?: (?:in|on|using|with) firefox)?',s)
    if match and match[1]=='wikipedia':
        return 'firefox_page',dict(action='google_open',text='wikipedia',where='maybe')
    nav = sys.modules.get('jarvis_plugin_navigation')
    if match and nav and match[1] in getattr(nav, 'SITES', ()):
        return 'open_site',dict(site=match[1])
    if s in ('open firefox','start firefox','launch firefox'):
        return 'application',dict(action='open',app='firefox')
    if re.fullmatch(r"(?:why is|why's|what(?:'s| is)(?: (?:using|filling|on))?|what uses|what fills) (?:my |the )?(?:graphics? (?:card|memory)(?: memory)?|gpu(?: memory)?|vram)(?: (?:is|so|nearly|almost|always|full|used|memory|up|high))*",asked.strip(' .?!'),re.I):
        return 'system_stats',dict(about='gpu')
    if re.fullmatch(r"(?:how (?:hot|warm) is|what(?:'s| is) the temperature (?:of|on)|how(?:'s| is)|check) (?:my |the )?(?:gpu|graphics card|video card)(?: doing)?(?: now| right now)?|(?:my |the )?(?:gpu|graphics card) (?:temperature|temp|status|load|usage)|what(?:'s| is) (?:my |the )?(?:gpu|graphics card) (?:temperature|temp|status|load|usage)(?: now)?|how much (?:vram|video memory|graphics memory|gpu memory) (?:am i using|is (?:used|free|left|in use)|do i have(?: left)?)(?: now)?",s):
        return 'system_stats',dict(about='gpu')
    if re.fullmatch(r"(?:what|which)(?: (?:programs?|process(?:es)?|apps?))?(?:'s| is| are)? (?:using|eating|taking|hogging)(?: up)? (?:the most |the |my |all (?:of )?(?:my |the )?)?(?:cpu|processor|memory|ram|resources|power)|(?:show |tell |list )?(?:me )?(?:the |my )?top (?:3|three|5|five)? ?(?:processes|programs)|(?:the )?busiest programs",s):
        return 'system_stats',dict(about='processes')
    if re.fullmatch(r"how much (?:disk |hard drive |storage |free )?(?:space|storage) (?:do i have(?: left)?|is (?:left|free))(?: on (?:my|the) (?:disk|drive|pc|computer))?",s):
        return 'system_stats',dict(about='disk')
    if s in ('system report','give me a system report','system stats','check system stats'):
        return 'system_stats',{}
    if re.fullmatch(r"(?:(?:tell me |do you know |can you tell me )?what(?:'s| is|s)? (?:the )?(?:time|clock)(?: is it| it is)?|tell me the time|(?:the )?current time|what(?:'s| is)? o'?clock(?: is it)?|how late is it|what'?s time is it)(?: (?:now|right now|please))?",s):
        return 'local_time',{}
    if s in ('why is my pc slow','check my pc performance','run performance agent','am i ready for gaming'):
        return 'performance_agent',{}
    if s in ('audit my workspace','run workspace agent','what is taking up space in my workspace'):
        return 'workspace_agent',{}
    if s in ('volume up','volume down'):
        return 'media',dict(key=s.replace(' ',''))
    page = page_commands.parse(phrases.website(text))
    if page:
        return page
    match = re.fullmatch(r'(?:open|go to|visit) (?:the )?([\w][\w .-]{1,60})',phrases.tidy(text),re.I)
    if match and not re.search(r'\b(?:and|then|file|folder|workspace|google)\b',match[1],re.I):
        return 'firefox_page',dict(action='google_open',text=match[1].strip(),where='maybe')
    return None
