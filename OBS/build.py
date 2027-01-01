"""Makes the pages, the pictures behind them and the scene collection "Maya 5.0": python OBS/build.py [--pictures]
Nothing here speaks to OBS or changes it. Robin imports the file: Scene Collection, Import. Their own collections stay as they are."""
import json
import sys
import uuid
from pathlib import Path
HERE = Path(__file__).resolve().parent; PAGES = HERE/'pages'; W,H = 1920,1080
#        scene                   page          title                      below it                                         countdown  height of the lines
KINDS = [('Starting Soon','starting','Starting soon','Get a drink and find a good seat.',10,.42),
 ('Be Right Back','brb','Be right back','The chat is still open.',0,.42),
 ('Technical Difficulties','technical','One moment, please','Something needs a little repair. The stream goes on shortly.',0,.42),
 ('Ending Soon','ending','Thanks for watching','See you next time.',0,.42),
 ('Intermission','intermission','Intermission','A few minutes to stretch your legs.',0,.42),
 ('Privacy','privacy','Back in a moment','',0,.42),
 ('Just Chatting','chatting','','',0,0)]            # no lines here: only Maya herself moves
OVERLAY = 'http://127.0.0.1:8766/?view=obs'
ID = lambda name:str(uuid.uuid5(uuid.NAMESPACE_URL,'maya-5.0/'+name))        # the same at every build
def page(kind,title,sub,minutes,height,still=False):
    t = (HERE/'page.html').read_text('utf-8')
    for k,v in dict(TITLE=title,SUB=sub,MINUTES=str(minutes),HEIGHT=str(height),STILL='true' if still else 'false',MOTION='Slow lines.').items(): t = t.replace('{'+k+'}',v)
    assert 'n<26' in t
    return t if height else t.replace('n<26','n<0')
def source(kind,name,settings,**more):
    return dict(dict(prev_ver=553648131,name=name,uuid=ID(name),id=kind,versioned_id=kind,settings=settings,mixers=0,sync=0,flags=0,volume=1.0,balance=.5,enabled=True,muted=False,hotkeys={},deinterlace_mode=0,deinterlace_field_order=0,
        monitoring_type=0,private_settings={},**{'push-to-mute':False,'push-to-mute-delay':0,'push-to-talk':False,'push-to-talk-delay':0}),**more)
def browser(name,**settings): return source('browser_source',name,dict(width=W,height=H,fps=30,css='',shutdown=False,restart_when_active=False,reroute_audio=False,**settings),mixers=255)
def item(n,name,visible=True,locked=True):
    """Fills the picture, whatever size the canvas has."""
    return dict(name=name,source_uuid=ID(name),visible=visible,locked=locked,rot=0.0,align=5,bounds_type=2,bounds_align=0,bounds_crop=False,crop_left=0,crop_top=0,crop_right=0,crop_bottom=0,id=n,group_item_backup=False,
        scale_ref=dict(x=float(W),y=float(H)),pos=dict(x=0.,y=0.),pos_rel=dict(x=-W/H,y=-1.),scale=dict(x=1.,y=1.),scale_rel=dict(x=1.,y=1.),bounds=dict(x=float(W),y=float(H)),bounds_rel=dict(x=2*W/H,y=2.),scale_filter='disable',
        blend_method='default',blend_type='normal',show_transition=dict(duration=0),hide_transition=dict(duration=0),private_settings={})
def scene(name,rows,cut=False):
    items = [item(n+1,r) for n,r in enumerate(rows)]
    return source('scene',name,dict(custom_size=False,id_counter=len(items),items=items),private_settings=dict(transition='Cut',transition_duration=0) if cut else {})
def collection():
    P = PAGES.as_posix(); out = []
    for _,kind,*_rest in KINDS:
        out.append(source('image_source','Picture '+kind,dict(file=f'{P}/{kind}.png',unload=False)))
        if kind!='privacy': out.append(browser('Motion '+kind,is_local_file=True,local_file=f'{P}/{kind}.html'))
    out += [browser('Maya',url=OVERLAY+'&y=.4&subs=.74'),browser('Maya in the corner',url=OVERLAY+'&x=.88&y=.8&zoom=.34&subs=.9'),browser('Maya large',url=OVERLAY+'&y=.44&zoom=1.35&subs=.84'),browser('Maya at the side',url=OVERLAY+'&x=.76&y=.42&zoom=.62&subs=.88'),browser('Maya beside Robin',url=OVERLAY+'&x=.76&y=.36&zoom=.62&subs=.88&askx=.6&asky=.55'),source('game_capture','Game',dict(capture_mode='any_fullscreen',capture_cursor=True)),
        # One window only. Names from obs-studio plugins/win-capture/game-capture.c and libobs/util/windows/window-helpers.c
        source('game_capture','Maya figure',dict(capture_mode='window',window='VTube Studio:UnityWndClass:VTube Studio.exe',allow_transparency=True,capture_cursor=False)),
        browser('Maya subtitles',url=OVERLAY+'&subs=.74&lines=0')]
    scenes = {name:['Picture '+kind,'Motion '+kind] for name,kind,*_ in KINDS}
    scenes['Privacy'] = ['Picture privacy']                     # one picture from the disk: nothing in it can fail or show anything
    scenes['Just Chatting'] += ['Maya','Maya figure']           # later items sit higher: the figure is above Maya, Maya keeps the subtitles
    scenes['Gameplay'] = ['Game','Maya in the corner']
    back = ['Picture chatting','Motion chatting']
    scenes['Maya Solo'] = back+['Maya large','Maya figure']
    scenes['Robin and Maya'] = back+['Maya beside Robin','Maya figure']       # the left side stays free for Robin's camera
    scenes['Community Games'] = back+['Maya at the side','Maya figure']       # questions, polls and trivia come on the left
    scenes['Watching Content'] = back+['Maya in the corner','Maya figure']      # Robin puts the window in, or nothing is shown
    order = ['Starting Soon','Just Chatting','Maya Solo','Robin and Maya','Gameplay','Watching Content','Community Games','Be Right Back','Intermission','Technical Difficulties','Ending Soon','Privacy']
    out += [scene(n,scenes[n],n=='Privacy') for n in order]
    audio = lambda kind,name,dev:source(kind,name,dict(device_id=dev),mixers=255)
    return dict(name='Maya 5.0',DesktopAudioDevice1=audio('wasapi_output_capture','Desktop Audio','default'),AuxAudioDevice1=audio('wasapi_input_capture','Mic/Aux','default'),sources=out,groups=[],scene_order=[dict(name=n) for n in order],
        current_scene='Starting Soon',current_program_scene='Starting Soon',current_transition='Fade',transition_duration=300,transitions=[],quick_transitions=[],saved_projectors=[],preview_locked=False,scaling_enabled=False,scaling_level=0,
        scaling_off_x=0.0,scaling_off_y=0.0,modules={},resolution=dict(x=W,y=H),version=2)
def main():
    PAGES.mkdir(exist_ok=True)
    for _,kind,title,sub,minutes,height in KINDS: (PAGES/f'{kind}.html').write_text(page(kind,title,sub,minutes,height).replace('<div class="mark"><i></i><span>Maya</span></div><main><h1></h1><p></p><time></time></main>',''),'utf-8',newline='\n')
    (HERE/'Maya 5.0.json').write_text(json.dumps(collection(),indent=1),'utf-8',newline='\n')
    if '--pictures' in sys.argv:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(channel='chrome',headless=True); g = b.new_page(viewport=dict(width=W,height=H))
            for _,kind,title,sub,minutes,height in KINDS:
                g.set_content(page(kind,title,sub,minutes,height,True) if title else page(kind,'','',0,height,True).replace('class="mark"','hidden')); g.wait_for_timeout(250); g.screenshot(path=str(PAGES/f'{kind}.png'))
            b.close()
    print(len(collection()['sources']),'sources')
if __name__=='__main__': main()
