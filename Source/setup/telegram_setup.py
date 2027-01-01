"""Second part of Telegram-Setup.cmd: the token, who the user is, and a try. The token is typed here and never shown or logged."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'python'))      # the program itself
import asyncio
import getpass
import re
import secrets
import sys
import time
import telegram_bot as bot
import places
from config import BASE,TELEGRAM_ALLOWED_USER_ID,TELEGRAM_BOT_TOKEN
from realtime_setup import put

SHAPE = re.compile(r'\d{5,}:[\w-]{30,}')

def owner(update,code):
    """The number of the one who sent the code, in his own chat with the bot."""
    m = update.message
    who,chat = update.effective_user,update.effective_chat
    if m and m.text and who and not who.is_bot and chat.type=='private' and chat.id==who.id and re.sub(r'\D','',m.text)==code:
        return who.id

async def find(line,code,seconds=300):
    until,after = time.time()+seconds,None
    while time.time()<until:
        for update in await line.get_updates(offset=after,timeout=20,allowed_updates=['message']):
            after = update.update_id+1
            number = owner(update,code)
            if number:
                await line.get_updates(offset=after,timeout=0)          # so Jarvis does not get the code as a sentence
                return number

async def main():
    from telegram.error import Forbidden,InvalidToken,TelegramError
    token = TELEGRAM_BOT_TOKEN
    if not token:
        print('\n1. In Telegram, open the chat with @BotFather (with the blue mark) and send: /newbot')
        print('2. Give it a name, and a user name that ends in bot.')
        print('3. BotFather answers with a token. Copy it, and paste it here with a right click. It stays invisible.\n')
        token = getpass.getpass('Token: ').strip()
    if not SHAPE.fullmatch(token):
        print('That is not a token. It looks like 1234567890:AAE... Run this again.')
        return 1
    bot.TOKEN = token
    made = bot.make()
    try:
        await made.initialize()
        me = made.bot.username
        print(f'\nFound your bot: @{me}')
        number = TELEGRAM_ALLOWED_USER_ID
        if not number:
            code = f'{secrets.randbelow(900000)+100000}'
            print(f'\nOpen the chat with @{me} on your phone, press Start, and send this number:   {code}\nI wait five minutes.')
            number = await find(made.bot,code)
            if not number:
                print('Nothing came. Run this again.')
                return 1
        put(places.CONFIG/'.env',TELEGRAM_BOT_TOKEN=token,TELEGRAM_ALLOWED_USER_ID=number)
        bot.USER,bot.app = number,made
        await bot.send('This is Maya. From now on I answer only you here.')
        import numpy as np
        data = bot.opus((np.sin(np.arange(24000)*.12)*6000).astype(np.int16))
        if data:
            await made.bot.send_voice(number,data,duration=1)
        print('\nReady. You got a message on your phone'+(' and a short tone.' if data else '.\nVoice messages back need ffmpeg: winget install Gyan.FFmpeg. Everything else works.'))
        print('Start Maya, and write to your bot.')
        print('\nGood to know: Telegram can read what passes through a bot. Turn on two-step verification in Telegram, under Settings, Privacy and Security.')
        return 0
    except (InvalidToken,Forbidden):
        print('Telegram does not accept this token. Copy it again from BotFather. If it is in .env, empty that line first.')
    except (TelegramError,OSError) as exc:
        print('No connection to Telegram:',type(exc).__name__,'\nIs Maya still running? Close her, check the internet and run this again.')
    finally:
        bot.app = None
        try:
            await made.shutdown()
        except Exception:
            pass
    return 1

if __name__=='__main__':
    sys.exit(asyncio.run(main()))
