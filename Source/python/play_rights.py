"""What Maya may do in her playground. Robin decides it on the page Permissions, and every part asks here before it does something, not the page.

off: never. ask: when Robin wants it. auto: also by herself, inside the limits of that part. review: she makes it, and Robin says yes before others see it.
A viewer, a website, a text from Discord or a line of Maya can change nothing here: only playground.panel() writes, and only the window on this PC gets there.
"""
import time
import play_store as store

ALL = dict(            # name: (title, text, what can be chosen, the first value)
    websites=('Create websites','Own ideas, and wishes that you allowed',('off','ask','auto'),'ask'),
    games=('Create games','Small games and quizzes for the browser',('off','ask','auto'),'ask'),
    previews=('Run previews','In a closed box without internet and files',('off','ask'),'ask'),
    save=('Save creations','Kept on this PC',('off','ask','auto'),'auto'),
    search=('Look on the internet','Wikipedia and Wikimedia Commons, without an account',('off','ask','auto'),'ask'),
    images=('Find pictures','Only pictures with a free licence',('off','ask','auto'),'ask'),
    memes=('Create memes','Own drawings with her own text',('off','ask','auto'),'ask'),
    show=('Show on stream','The picture for OBS and LIVE Studio',('off','review','auto'),'off'),
    discord=('Answer in Discord channels','Only in channels that you choose, when somebody speaks to her',('off','auto'),'off'),
    dms=('Answer Discord messages','Only people who began and said yes with /chat',('off','auto'),'off'),
    dm_memes=('Send wished memes on Discord','Only to people who switched it on with /preferences',('off','auto'),'off'),
    share=('Share a creation on Discord','Each time only after your click',('off','review'),'off'))
NOT_BUILT = (('Discord voice','Discord only lets programs into calls that can do its own encryption. The package for that is not installed here, so this is not built.'),
    ('Publish a website on the internet','Not built on purpose. Export a ZIP and put it online yourself.'))
WHERE = dict(alone=('When she has an idea of her own',False),twitch=('During a Twitch show',False),tiktok=('During a TikTok show',False),practice=('During practice',False),videos=('Also names of free videos',False))
NUMBERS = dict(cooldown=(20,5,240,'Minutes between two searches of her own'),ideas=(45,10,600,'Minutes between two things that she begins by herself'))

def path():
    return store.HOME/'rights.json'
def all_():
    have = store.read(path(),{})
    return dict({k:have[k] if have.get(k) in v[2] else v[3] for k,v in ALL.items()},
        where={k:have.get('where',{}).get(k) is True for k in WHERE},
        **{k:min(v[2],max(v[1],have[k])) if type(have.get(k)) is int else v[0] for k,v in NUMBERS.items()})
def put(name,value):
    """One change from the page. False when that is not possible."""
    now = all_()
    if name in ALL and value in ALL[name][2]:
        now[name] = value
    elif name in WHERE and type(value) is bool:
        now['where'][name] = value
    elif name in NUMBERS and type(value) is int and NUMBERS[name][1]<=value<=NUMBERS[name][2]:
        now[name] = value
    else:
        return False
    now['changed'] = time.time()
    store.write(path(),now)
    return True
class No(PermissionError):
    """Robin did not allow this. The text says where he can."""
def need(name,own=False):
    """Goes on when it is allowed. own: Maya wants it by herself, nobody asked for it."""
    now = all_()[name]
    if now=='off':
        raise No(f'"{ALL[name][0]}" is off. You can switch it on under Permissions.')
    if own and now!='auto':
        raise No(f'"{ALL[name][0]}" is only for when you ask.')
def search(where,own):
    """May she look something up here? where: '' without a show, twitch, tiktok or practice."""
    need('search',own)
    now = all_()['where']
    if own and not now['alone']:
        raise No('Own searches are off.')
    if where and not now.get(where):
        raise No(f'Searches are off: {WHERE[where][0].lower()}.')
