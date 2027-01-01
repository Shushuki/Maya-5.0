"""The Tool armory on the page: one card for each app or plugin, not one for each small action.

Every tool of the registry belongs to exactly one card here, or to INSIDE when it is part of Jarvis himself. A test watches that,
so a new tool cannot be forgotten. Single tools can still be switched under "Permissions and chatbots"."""
import importlib.util
from dataclasses import dataclass
import config
import gcal
import registry

@dataclass(frozen=True)
class Card:
    id: str
    name: str
    text: str
    tools: tuple = ()
    state: object = None        # () -> 'on', 'again' (it was connected and needs a new login or start) or 'off'. None: always there
    how: str = ''               # what to do when it is not connected
    words: str = ''             # also found under these

def google(kind):
    return lambda:'again' if kind in gcal.expired else 'on' if gcal.ready(kind) else 'off'

def telegram():
    import telegram_bot as t
    return 'on' if t.on() else 'again' if t.TOKEN and t.USER else 'off'

def spotify():
    import music
    return 'on' if music.connected() else 'again' if music.configured() else 'off'

def obs():
    import sys
    module = sys.modules.get('jarvis_plugin_obs_tools')
    return 'on' if module and module.status.get('on') else 'again' if config.obs()[2] else 'off'

def obsidian():
    return 'on' if config.vault() else 'again' if (config.env('OBSIDIAN_VAULT','') or '').strip() else 'off'

def blender():
    import sys
    module = sys.modules.get('jarvis_plugin_blender_studio')
    return 'on' if module and module.find() else 'off'

def home_phone():
    import phone
    return 'on' if phone.runner else 'paused' if phone.FILE.exists() else 'off'

def globe():
    import godseye
    return 'on' if godseye.installed() else 'off'

def has(package):
    def look():
        try:
            return 'on' if importlib.util.find_spec(package) else 'off'
        except (ImportError,ValueError):
            return 'off'
    return look

SETUP = 'Close Maya, run {} in the setup folder, and start her again.'.format
CARDS = (
    Card('calendar','Google Calendar',"Today's events, free time and new appointments.",
        ('calendar_login','calendar_events','calendar_next','calendar_free','calendar_add','calendar_move','calendar_delete','calendar_answer','calendar_help'),google('calendar'),SETUP('Google-Setup.cmd'),'agenda appointments schedule'),
    Card('mail','Gmail','Reads and finds mail. Cannot send or delete.',('mail_login','mail_list','mail_read','mail_open','mail_show','mail_help'),google('mail'),SETUP('Google-Setup.cmd'),'email inbox google'),
    Card('telegram','Telegram','Talk to Maya and get alerts away from home.',('send_telegram_alert',),telegram,SETUP('Telegram-Setup.cmd'),'phone messages bot alerts'),
    Card('spotify','Spotify','Plays songs, artists and playlists by name.',('play_music',),spotify,'Follow Music-Setup.txt in the setup folder. Spotify asks for a Premium subscription.','music songs playlist'),
    Card('obsidian','Obsidian','Adds to your daily note and searches notes.',('obsidian_append','obsidian_search'),obsidian,SETUP('Video-Obsidian-Setup.cmd'),'notes vault'),
    Card('obs','OBS Studio','Records, streams, switches scenes, saves clips.',
        ('obs_list_scenes','obs_pause_recording','obs_resume_recording','obs_save_replay','obs_set_mute','obs_start_recording','obs_start_replay_buffer','obs_start_stream','obs_stop_recording','obs_stop_replay_buffer','obs_stop_stream','obs_switch_scene'),
        obs,SETUP('OBS-Setup.cmd')+' OBS has to be open.','streaming recording replay'),
    Card('web_agent','Web Agent','Does small jobs on websites. Asks first.',('web_agent','stop_web_agent','continue_web_agent'),has('playwright'),SETUP('Setup.cmd'),'browser automation chrome shopping'),
    Card('search','Web Search','Looks up facts, products and prices.',('web_search','shop_prices','price_card','compare_items','brief_topic','show_picture'),None,'','google internet research'),
    Card('firefox','Firefox','Opens and clicks pages in your browser.',('browser','open_site','firefox_page','firefox_url','google_result'),None,'','browser pages links'),
    Card('tiktok','TikTok Live','Shows a live here, with its chat.',('tiktok_stream','tiktok_read_chat','tiktok_bookmark','tiktok_remove_bookmark','tiktok_who_is_live'),None,'','stream creators'),
    Card('youtube','YouTube Summaries','Sums up a video from its link.',('video_summary',),has('youtube_transcript_api'),SETUP('Video-Obsidian-Setup.cmd'),'video'),
    Card('coach','Video & Call Coach','Summary and chapters of a recording.',('analyze_media_file','ask_about_last_video','stop_media_analysis'),has('faster_whisper'),SETUP('Setup.cmd'),'recording meeting transcript audio'),
    Card('vision','Vision','Explains what is on your screen.',('inspect_view',),None,'','screen eyes picture'),
    Card('webcam','Webcam & Hand Signs','Sees what you hold up, follows your hands.',
        ('open_webcam','close_webcam','what_am_i_holding','keep_watching','toggle_continuous_watch','start_webcam_recording','stop_webcam_recording','gesture_mouse','set_hand_sign','hand_signs'),has('cv2'),SETUP('Webcam-Setup.cmd'),'camera gestures'),
    Card('godseye',"God's Eye View",'A live 3D globe, moved by voice.',('gods_eye','gods_eye_do'),globe,SETUP('Gods-Eye-Setup.cmd'),'map earth flights'),
    Card('inspector','Website Inspector','What a site is built with, and how safe.',('inspect_website_stack','check_domain_dns_security','osint_scope'),None,'','dns ssl osint domain'),
    Card('teach','Watch Me Once','Watches a task once, then repeats it.',('start_watching_demo','stop_watching_demo','replay_learned_task','list_learned_tasks','forget_learned_task'),None,'','automation macro teach'),
    Card('studio','Simulation & 3D Studio','Builds physics and 3D models you can edit.',('build_simulation_or_3d','modify_simulation_or_3d'),None,'','cad webgl three.js devstral physics'),
    Card('blender','Blender','Builds 3D models in Blender while you watch.',('build_in_blender','change_blender_model','open_in_blender','blender_scene'),blender,SETUP('Blender-Setup.cmd'),'3d model bpy print stl glb'),
    Card('files','Files & Notes','Finds and organises files, saves notes.',('files','open_place','make_folder','organize_folder','undo_organize','change_file','workspace_agent','save_note'),None,'','documents folders'),
    Card('windows','Windows','Opens apps, controls sound, checks the PC.',('application','clipboard','macro','drag_item','shell','volume','media','music','now_playing','system_stats','performance_agent'),None,'','pc computer apps volume'),
    Card('games','Games','Starts games and tracks play time.',('game_status','gaming_mode','play_game','which_game'),None,'','gaming steam ets2'),
    Card('reminders','Reminders & Timers','Timers, alarms and your morning briefing.',('set_timer','set_reminder','add_reminder','ask_when','list_reminders','cancel_reminder','snooze','reminder_help','briefing'),None,'','alarm clock'),
    Card('weather','Weather','The forecast at home or anywhere.',('weather','home_weather'),None,'','rain temperature forecast'),
    Card('phone','Phone Page','Maya on your phone, over your own Wi-Fi.',(),home_phone,'Press Phone at the top of the page to pair your phone.','mobile'),
)
BY = {c.id:c for c in CARDS}
# Part of Jarvis himself, so not something to connect or pause here.
INSIDE = frozenset(('local_time','switch_brain','which_brain','remember','suggest_memory','save_memory','forget','forget_everything','recall','day_agent','forget_that','forget_talks','correct_memory','our_talks','keep_practice','close_visualizer','visualizer_size','open_source','run_program','small_talk'))

def state(card):
    """'on', 'paused', 'again' or 'off'"""
    try:
        now = card.state() if card.state else 'on'
    except Exception:
        now = 'off'                 # a card may never stop the page from showing the others
    tools = [t for t in card.tools if t in registry.tools]
    if tools and all(t in registry.disabled for t in tools) and now!='off':
        return 'paused'
    return now

def show(hint=None):
    """For the page. hint: (card, sentence) after a press on + or re-connect."""
    rows = [dict(id=c.id,name=c.name,text=c.text,words=c.words,state=state(c)) for c in CARDS]
    return dict(rows=rows,connected=sum(r['state']=='on' for r in rows),hint=dict(id=hint[0],text=hint[1]) if hint else None)
