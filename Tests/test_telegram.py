"""Telegram: only the user, text, voice, photos, a yes with buttons, and messages that Maya sends. Without the package and without internet."""
import asyncio
import datetime
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import numpy as np
import activity,agent,brains,eyes,gcal,main,phone,registry,reminders,routing,tasks,test_eyes
import telegram_bot as bot
ME = 4711

async def model(payload):
    yield {'content':'Fine, thank you.'}

class File:
    """A file on the server of Telegram."""
    def __init__(self,data,**kw):
        self.data,self.file_size = data,len(data)
        self.__dict__.update(kw)
    async def get_file(self): return self
    async def download_to_drive(self,path):
        self.path = Path(path)
        self.path.write_bytes(self.data)

def update(user=ME,chat=None,kind='private',query=None,ago=0,**kw):
    parts = dict(text=None,voice=None,audio=None,photo=(),document=None,caption=None,date=datetime.datetime.fromtimestamp(time.time()-ago,datetime.timezone.utc))
    return types.SimpleNamespace(effective_user=types.SimpleNamespace(id=user) if user else None,effective_chat=types.SimpleNamespace(id=chat or user,type=kind),
        message=None if query else types.SimpleNamespace(**dict(parts,**kw)),callback_query=query)

class Base(test_eyes.Base):
    async def asyncSetUp(self):
        self.asked = types.SimpleNamespace(edit_reply_markup=AsyncMock())
        self.line = types.SimpleNamespace(send_message=AsyncMock(return_value=self.asked),send_photo=AsyncMock(),send_voice=AsyncMock(),send_chat_action=AsyncMock())
        buttons = types.SimpleNamespace(InlineKeyboardButton=lambda text,callback_data:(text,callback_data),InlineKeyboardMarkup=lambda rows:rows)
        for p in (patch.multiple(bot,USER=ME,TOKEN='x',app=types.SimpleNamespace(bot=self.line),get_session=main.for_phone,_strangers={},_opened=time.time(),_told=False,jobs=set()),
                  patch.object(agent,'chat',model),patch.multiple(main,quiet=None,kept=None,present=None),patch.dict(sys.modules,telegram=buttons),patch.object(brains,'tell',None)):
            p.start();self.addCleanup(p.stop)
        self.session = await main.for_phone()
        self.addCleanup(self.session.voice.close)
        self.session.voice.speak = self.session.voice.speak_local = self.at_pc = Mock()
        self.addCleanup(lambda:(setattr(gcal,'tell',None),setattr(tasks,'tell',None),setattr(tasks,'show',None)))
    async def get(self,wait=True,**kw):
        await bot.incoming(update(**kw))
        while wait and bot.jobs:
            await asyncio.gather(*list(bot.jobs))
    def texts(self):
        return [c.args[1] for c in self.line.send_message.await_args_list]
    def log(self):
        return [r[2] for r in activity.recent() if r[1]=='telegram']

class Telegram(Base):
    async def test_strangers(self):
        opened = AsyncMock()
        with patch.object(bot,'get_session',opened):
            for who in (dict(user=666),dict(user=666,chat=ME),dict(user=ME,chat=-100,kind='supergroup'),dict(user=None,chat=-5,kind='channel'),dict(user=666,query=types.SimpleNamespace(data='y:1',answer=AsyncMock()))):
                await self.get(text='open the garage',**who)
            await self.get(user=666,voice=File(b'x',duration=2))
            opened.assert_not_awaited()
            with patch.object(bot,'USER',0):                                     # no number set: nobody at all, not everybody
                await self.get(user=0,chat=0,text='hi')
            opened.assert_not_awaited()
        self.line.send_message.assert_not_awaited()                              # not even "go away"
        self.assertEqual(sum('refused / user 666' in e for e in self.log()),1)   # written down, but Logs cannot be filled
        self.assertFalse(any('garage' in e for e in self.log()))

    async def test_text(self):
        await self.get(text='How are you feeling about whales?')
        self.assertEqual(self.texts(),['Fine, thank you.'])
        self.line.send_voice.assert_not_awaited()
        self.at_pc.assert_not_called()                                           # he does not talk to an empty room
        self.assertEqual({c.args[0] for c in self.line.send_message.await_args_list},{ME})
        await self.get(text='what time is it')                                   # the same commands as at the PC
        self.assertRegex(self.texts()[-1],r'^It is \d\d:\d\d')
        for s in ('open notepad','open YouTube','what is on my screen?'):
            await self.get(text=s)
            self.assertIn('only works at the PC',self.texts()[-1],s)
        await self.get(text='/start')
        self.assertIn('Online',self.texts()[-1])
        await self.get(text='stop')
        self.assertEqual(self.texts()[-1],'Stopped.')
        async def broken(payload):
            raise OSError('no model')
            yield
        with patch.object(agent,'chat',broken):
            await self.get(text='How are you feeling about birds?')
        self.assertTrue(self.texts()[-1])

    async def test_written_while_off(self):
        """After a night without the PC, old commands are not carried out all at once."""
        with patch.object(bot,'handle',AsyncMock()) as handle:
            await self.get(text='play music',ago=4000)
            await self.get(text='play music',ago=3900)
            handle.assert_not_awaited()
            self.assertEqual(len(self.texts()),1)
            await self.get(text='play music')
            handle.assert_awaited_once()

    async def test_voice(self):
        voice = File(b'OggS-sound',duration=datetime.timedelta(seconds=3))
        got,spoken = [],[]
        def listen(raw,most): got.append((raw,most));return 'What time is it?'
        def sound(self,epoch,voice,text,private,lang): spoken.append((text,private));return (np.ones(22050,np.int16)*500).tobytes(),22050
        with patch.object(phone,'listen',listen),patch.object(phone.Mouth,'sound',sound),patch.object(bot,'opus',lambda s:b'OggS'+bytes([len(s)//24000])):
            await self.get(voice=voice)
        self.assertEqual(got,[(b'OggS-sound',bot.LONGEST)])
        self.assertFalse(voice.path.exists() or voice.path.parent.exists())      # the recording is gone
        self.assertRegex(self.texts()[0],r'(?s)^"What time is it\?".*It is \d\d:\d\d')
        self.assertTrue(spoken)
        self.assertEqual(self.line.send_voice.await_args.args,(ME,b'OggS\x01'))   # brought to one speed
        self.at_pc.assert_not_called()
        # Nothing said, too long, or not a recording
        with patch.object(phone,'listen',lambda *a:''):
            await self.get(voice=File(b'x',duration=1))
        self.assertIn('nothing',self.texts()[-1])
        await self.get(voice=File(b'x',duration=500))
        self.assertIn('too long',self.texts()[-1])
        bad = File(b'x',duration=1)
        with patch.object(phone,'listen',Mock(side_effect=ValueError)):
            await self.get(voice=bad)
        self.assertIn('could not read',self.texts()[-1])
        self.assertFalse(bad.path.parent.exists())

    def test_voice_file(self):
        with patch.dict(sys.modules,av=None):
            with patch.object(bot.shutil,'which',lambda n:None):
                self.assertIsNone(bot.opus(np.zeros(2400,np.int16)))
            with patch.object(bot.shutil,'which',lambda n:'ffmpeg'),patch.object(bot.subprocess,'run',Mock(return_value=types.SimpleNamespace(returncode=0,stdout=b'OggS'))) as run:
                self.assertEqual(bot.opus(np.zeros(2400,np.int16)),b'OggS')
                self.assertIn('libopus',run.call_args.args[0])

    async def test_photo(self):
        from PIL import Image
        out = io.BytesIO();Image.new('RGB',(3000,2000),'#aa3344').save(out,'JPEG')
        small,large = File(b'small'),File(out.getvalue())
        seen = AsyncMock(return_value='A red mug.')
        with patch.object(eyes,'ask',seen):
            await self.get(photo=(small,large),caption='What colour is it?')
            self.assertIn('What colour is it',seen.await_args.args[0])
            self.assertEqual(self.texts(),['A red mug.'])
            await self.get(photo=(large,))
            self.assertIn('Describe what is in this image',seen.await_args.args[0])
            await self.get(document=File(out.getvalue(),mime_type='image/png'))
            self.assertEqual(seen.await_count,3)
        self.assertFalse(large.path.parent.exists())
        await self.get(photo=(small,))
        self.assertIn('could not read that picture',self.texts()[-1])
        await self.get(document=File(b'x',mime_type='application/x-msdownload'))
        self.assertIn('text, voice messages and photos',self.texts()[-1])

    async def test_yes_with_a_button(self):
        """While he waits for the answer, the button gets through. Only for this question, and only the user's."""
        self.session.where,self.session.far = 'phone',bot.Far()
        wait = asyncio.create_task(self.session.gate.ask('mail_send',dict(to='Bob',text='Hello')))
        await asyncio.sleep(.05)
        sent = self.line.send_message.await_args
        self.assertIn('Hello',sent.args[1])
        (yes,no), = sent.kwargs['reply_markup']
        self.assertEqual((yes[0],no[0]),('Allow once','No'))
        press = lambda data:types.SimpleNamespace(data=data,answer=AsyncMock())
        await self.get(user=666,query=press(yes[1]))
        await self.get(query=press('y:'+'0'*32))
        await self.get(text='yes')
        self.assertFalse(wait.done())
        await self.get(query=press(yes[1]))
        self.assertTrue(await wait)
        self.asked.edit_reply_markup.assert_awaited_once()
        wait = asyncio.create_task(self.session.gate.ask('mail_send',dict(to='Bob',text='x'*9000)))
        await asyncio.sleep(.05)
        self.assertGreater(sum(t.count('x') for t in self.texts()),8999)         # all of it can be read
        await self.get(query=press(self.line.send_message.await_args.kwargs['reply_markup'][0][1][1]))
        self.assertFalse(await wait)
        # A question from the PC is not answered from here
        self.session.where,self.session.far = 'pc',None
        wait = asyncio.create_task(self.session.gate.ask('macro',{}))
        await asyncio.sleep(.02)
        await self.get(query=press('y:'+self.session.gate.pending[0]))
        self.assertFalse(wait.done())
        wait.cancel()

    async def test_long_answers(self):
        text = 'One sentence here. '*900
        parts = list(bot.pieces(text))
        self.assertTrue(all(len(p)<=4000 for p in parts))
        self.assertEqual(' '.join(parts),text.strip())
        self.assertEqual(''.join(bot.pieces('x'*9000)),'x'*9000)

class Alerts(Base):
    async def run_tool(self,**args):
        return await registry.execute(dict(name='send_telegram_alert',arguments=args),AsyncMock(return_value=False),AsyncMock())

    async def test_message(self):
        self.assertEqual(await self.run_tool(message='The oven is on',urgent=True),'Sent to your phone.')
        self.assertIn('The oven is on',self.texts()[0])
        self.line.send_message.side_effect = OSError('https://api.telegram.org/botSECRET')
        with self.assertRaises(RuntimeError) as e:
            await self.run_tool(message='x')
        self.assertNotIn('SECRET',str(e.exception)+str(self.log()))
        with patch.multiple(bot,app=None,TOKEN=''),self.assertRaises(RuntimeError) as e:
            await self.run_tool(message='x')
        self.assertIn('Telegram-Setup.cmd',str(e.exception))

    async def test_screenshot(self):
        self.session.save_turns = False
        with patch.object(eyes,'whole_screen',lambda w:eyes.photograph(w)):
            with self.assertRaises(PermissionError):                             # the model may not decide this by itself
                await self.run_tool(message='x',screenshot=True)
            await self.get(text='send me a screenshot')
            self.assertEqual(self.line.send_photo.await_args.args[0],ME)
            self.assertTrue(self.line.send_photo.await_args.args[1].startswith(b'\xff\xd8'))
            self.line.send_photo.reset_mock()
            for title,exe in (('BankID - Mozilla Firefox','firefox.exe'),('Vault','KeePassXC.exe')):
                self.open.append(test_eyes.W(9,title,exe,(0,0,500,500)))
                await self.get(text='send me a screenshot')
                self.assertIn('Minimise it',self.texts()[-1])
                self.open.pop()
            self.line.send_photo.assert_not_awaited()

    async def test_sentences(self):
        self.session.scroll.append(['jarvis','The code is 12.'])
        with patch.object(bot,'recent',lambda:'The code is 12.'):
            for s,want in (('send that to my phone','The code is 12.'),('text my phone that dinner is ready','dinner is ready'),('send a message to my phone saying hello there','hello there'),
                           ('message me on Telegram: call Mum','call Mum'),('send the message good night to my phone','good night')):
                self.assertEqual(routing.direct(s),('send_telegram_alert',dict(message=want)),s)
            for s in ('take a screenshot and send it to my phone','send my screen to Telegram'):
                self.assertTrue(routing.direct(s)[1].get('screenshot'),s)
            for s in ('send the weather to my phone','notify my phone when the download is done','send an email to Bob','what is a screenshot','message Bob on Telegram'):
                self.assertNotEqual((routing.direct(s) or ('',))[0],'send_telegram_alert',s)

    async def test_reminders(self):
        with patch.object(reminders,'notify'),patch.object(main,'missed',[]),patch.object(activity,'DB',Path(tempfile.mkdtemp())/'t.db'):
            reminders.add('reminder','stretch',time.time()-1)
            ring = asyncio.create_task(main.ring(None))
            await asyncio.sleep(.3)
            self.assertEqual([t for t in self.texts() if 'stretch' in t],['\u23f0 Reminder: stretch.'])
            self.session.where,self.session.far = 'phone',bot.Far()              # he spoke from Telegram last: once, not twice
            reminders.add('reminder','drink water',time.time()-1)
            await asyncio.sleep(.8)
            self.assertEqual(sum('drink water' in t for t in self.texts()),1)
            with patch.dict(os.environ,TELEGRAM_REMINDERS='0'):
                self.session.far = None
                reminders.add('reminder','sleep',time.time()-1)
                await asyncio.sleep(.8)
            self.assertFalse(any('sleep' in t for t in self.texts()))
            ring.cancel()
        with patch.object(sys.modules['briefing'],'text',AsyncMock(return_value='Good morning. It is Monday.')):
            await reminders.to_telegram(dict(kind='briefing',due=time.time(),text=''))
        self.assertEqual(self.texts()[-1],'Good morning. It is Monday.')
        await self.session.announce('Your research is done.')                    # nobody spoke from Telegram: it stays at the PC
        self.assertNotIn('Your research is done.',self.texts())
        self.session.far = bot.Far()
        await self.session.announce('Your research is done.')
        self.assertEqual(self.texts()[-1],'Your research is done.')

class Start(unittest.IsolatedAsyncioTestCase):
    async def test_off_without_a_token(self):
        with tempfile.TemporaryDirectory() as d,patch.object(activity,'DB',Path(d)/'t.db'),patch.object(bot,'job',None):
            for token,user in (('',ME),('',0),('x',0)):
                with patch.multiple(bot,TOKEN=token,USER=user),patch('builtins.print'):
                    bot.start()
                    self.assertIsNone(bot.job)
            with patch.multiple(bot,TOKEN='x',USER=ME),patch.dict(sys.modules,{'telegram':None}),patch('builtins.print') as said:
                bot.start()                                                      # the package is not there yet
                self.assertIsNone(bot.job)
                self.assertIn('Telegram-Setup.cmd',said.call_args.args[0])
            await bot.stop()
            self.assertFalse(await bot.alert('x'))

    def test_settings(self):
        code = 'import config,os,json;print(json.dumps([config.TELEGRAM_BOT_TOKEN,config.TELEGRAM_ALLOWED_USER_ID,os.environ.get("TELEGRAM_BOT_TOKEN")]))'
        for token,user,want in (('1:ab','4711',['1:ab',4711,None]),('','',['',0,None]),('1:ab','@robin',['1:ab',0,None])):
            out = subprocess.run([sys.executable,'-c',code],env=dict(os.environ,TELEGRAM_BOT_TOKEN=token,TELEGRAM_ALLOWED_USER_ID=user),capture_output=True,text=True,check=True).stdout
            self.assertEqual(json.loads(out.splitlines()[-1]),want)              # and programs that Maya starts do not get the token

    def test_only_who_sent_the_code(self):
        import telegram_setup as setup
        u = lambda text,user=5,chat=5,kind='private':types.SimpleNamespace(message=types.SimpleNamespace(text=text),effective_user=types.SimpleNamespace(id=user,is_bot=False),effective_chat=types.SimpleNamespace(id=chat,type=kind))
        self.assertEqual(setup.owner(u('123456'),'123456'),5)
        for other in (u('/start'),u('123457'),u('123456',chat=-9,kind='group')):
            self.assertIsNone(setup.owner(other,'123456'))

if __name__=='__main__':
    unittest.main()
