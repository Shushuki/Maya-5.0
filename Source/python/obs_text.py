"""A text of hers from a file, on the scene that OBS shows now: the poll, the trivia question, a highlight of the chat.

One way for all of them, with the address and the password of OBS from the settings. After an emergency stop or with privacy on nothing is shown.
It waits for OBS, so it runs in a thread. Whatever goes wrong, the show goes on.
"""
import activity
import guard
import stage

def toggle(source,path,visible,x=40.,y=40.,size=32):
    """True when OBS did it."""
    if visible and stage.hushed():
        return False
    cl = None
    try:
        try:
            cl = guard._obs(0.4)         # a stop must not wait seconds for a slow or closed OBS
        except TypeError:
            cl = guard._obs()
        def ask(what,**data):
            if visible and stage.hushed():
                raise RuntimeError('stopped')
            return cl.send(what,data or None,raw=True) or {}
        scene = ask('GetCurrentProgramScene').get('currentProgramSceneName','')
        if not scene or guard.SCENE.search(scene):       # nothing is ever put on the privacy screen
            return False
        try:
            item = ask('GetSceneItemId',sceneName=scene,sourceName=source).get('sceneItemId')
        except Exception as exc:
            if not isinstance(getattr(exc,'code',None),int):
                raise                # the line broke. That it is not there OBS says with a number
            item = None
        if item is None and not visible:
            return True
        if visible and stage.hushed():                   # the stop came while OBS was answering
            return False
        if item is None:
            item = ask('CreateInput',sceneName=scene,inputName=source,inputKind='text_gdiplus_v3',sceneItemEnabled=True,inputSettings=dict(read_from_file=True,file=str(path),
                font=dict(face='Arial',size=size,flags=1),outline=True,outline_size=3,outline_color=4278190080)).get('sceneItemId')
            if item is not None:
                ask('SetSceneItemTransform',sceneName=scene,sceneItemId=item,sceneItemTransform=dict(positionX=x,positionY=y))
        else:
            ask('SetSceneItemEnabled',sceneName=scene,sceneItemId=item,sceneItemEnabled=bool(visible))
        if visible and stage.hushed() and item is not None:
            ask('SetSceneItemEnabled',sceneName=scene,sceneItemId=item,sceneItemEnabled=False)
            return False
        return True
    except Exception as exc:
        activity.event('obs text','not done / '+type(exc).__name__)
        return False
    finally:
        try:
            cl and cl.disconnect()
        except Exception:
            pass
