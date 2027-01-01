"""Messages from Jarvis to the user's own phone. See telegram_bot."""
import asyncio
import io
import re
import journal
import telegram_bot
from registry import jarvis_tool,schema

SECRET = re.compile(r'keepass|1password|bitwarden|lastpass|dashlane|credentialui|consent\.exe',re.I)
def photograph():
    """The screen as a JPEG. Not while a window about money, passwords or the safety of the PC is open, because the picture goes to Telegram."""
    import eyes
    for w in eyes.windows():
        if not w.own and (SECRET.search(w.exe) or eyes.TITLES.search(w.title)):
            raise eyes.Problem('A window about money, passwords or system settings is open. I do not send a picture of that. Minimise it first.')
    front = next((w for w in eyes.windows() if not w.own),None)
    shot = eyes.whole_screen(front) if front else eyes.photograph(None,1)
    out = io.BytesIO()
    image = shot.image.convert('RGB')
    image.thumbnail((2560,2560))
    image.save(out,'JPEG',quality=88)
    return out.getvalue()

@jarvis_tool('send_telegram_alert',"Send a message to the user's own phone with Telegram. It cannot reach anybody else. Use it when the user asks for something on his phone. screenshot adds a picture of the PC screen, only when the user asked for one.",
             schema(['message'],message=dict(type='string',minLength=1,maxLength=4000),screenshot=dict(type='boolean'),urgent=dict(type='boolean')),'low')
async def send_telegram_alert(message,screenshot=False,urgent=False):
    if not telegram_bot.on():
        raise RuntimeError(telegram_bot.SETUP if not (telegram_bot.TOKEN and telegram_bot.USER) else 'I have no connection to Telegram right now.')
    picture = None
    if screenshot:
        row = journal.current.get()
        if not row or not re.search(r'screen|desktop|monitor|picture of (?:my|the) pc',row.text,re.I):
            raise PermissionError('A picture of the screen is only sent when the user asks for it himself.')
        import eyes
        try:
            picture = await asyncio.to_thread(photograph)
        except eyes.Problem as exc:
            return str(exc)
    if not await telegram_bot.alert(('\u2757 ' if urgent else '')+message,picture):
        raise RuntimeError('Telegram did not take the message.')
    return 'Sent to your phone.'

def parse(text: str):
    return None

