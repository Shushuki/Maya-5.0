import asyncio
import os
import time
from pathlib import Path
import games
import phrases
from registry import jarvis_tool,schema,choice

STARTABLE = [name for name,where,_ in games.KNOWN.values() if where]

@jarvis_tool('game_status','Which game is running now, for how long, and how much was played today and in the last 7 days.',
             schema(what=choice('now','today','week')),'low')
async def game_status(what='now'):
    now = await asyncio.to_thread(games.running)
    if now:
        games.save(now[0],now[1],time.time())
    if what=='now':
        return f'You are playing {now[0]}. You started {games.length(time.time()-now[1])} ago.' if now else 'I do not see a game running.'
    seconds = games.total(None,games.midnight() if what=='today' else time.time()-7*86400)
    when = 'today' if what=='today' else 'in the last 7 days'
    return f'You have played {games.length(seconds)} {when}, as far as I have seen.' if seconds>=60 else f'I have not seen you play {when}.'

@jarvis_tool('which_game','Name the games that can be started by voice.',schema(),'low')
def which_game():
    return 'Which one? I can start '+', '.join(STARTABLE[:-1])+' or '+STARTABLE[-1]+'.'

@jarvis_tool('play_game','Start one of the known games when the user says so.',schema(['game'],game=choice(*STARTABLE)),'low')
def play_game(game):
    where = games.target(game)
    if '://' in where:
        os.startfile(where)
    elif Path(where).is_file():
        # A game looks for its data in the folder it is started from.
        os.startfile(where,cwd=str(Path(where).parent))
    else:
        raise FileNotFoundError(game+' is not installed where I looked.')
    return 'Opening World of Warcraft in Battle.net.' if game=='World of Warcraft' else phrases.said('truck' if 'Truck' in game else 'game',game)

def parse(text: str):
    return None

