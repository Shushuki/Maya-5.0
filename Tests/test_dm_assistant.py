"""Drafts for Instagram and Messenger: sentences, the way from page to clipboard, and that nothing of a conversation is kept. The page, the model and the clipboard are stand-ins."""
import re
import sys
import time
import unittest
from unittest.mock import AsyncMock,patch
import activity,agent,armory,brains,eyes,journal,mind,registry,result_link,tasks,team,visual
registry.discover()
plugin = sys.modules['jarvis_plugin_dm_assistant']
MARK = 'zebraquartz'
CHAT = dict(status='ok',tab=5,thread='/direct/t/77',who='Alex '+MARK,rows=[dict(me=True,text='hey'),dict(me=False,text=f'are you live tonight? {MARK}')])

class Bridge:
    site_ready = True
    def __init__(self,**answers):
        self.answers,self.asked = dict(dm_read=CHAT,dm_put=dict(status='ok'),dm_send=dict(status='ok'))|answers,[]
    async def page(self,command):
        self.asked.append(command)
        return self.answers[command['action']]

class Sentences(unittest.TestCase):
    def setUp(self):
        plugin.draft,plugin.drafted,plugin.ended = None,0,0

    def test_open(self):
        for s,app in (('Maya, open my Instagram DMs','instagram'),('open my DMs','instagram'),('open Messenger','messenger'),('open my Facebook messages','messenger'),('check my DMs on Instagram','instagram')):
            self.assertEqual(agent.direct(s),('open_dm_inbox',dict(app=app)),s)

    def test_draft(self):
        for s in ('Maya, draft a reply to this DM','draft a reply to this D.M.','read this DM and draft a reply','help me answer this message','what should I say to this DM','reply to this Instagram message','draft a short reply to my last message on Messenger'):
            self.assertEqual(agent.direct(s),('read_and_draft_dm',{}),s)
        self.assertEqual(agent.direct('Draft a reply to this DM saying I am busy on Friday.'),('read_and_draft_dm',dict(wish='I am busy on Friday')))

    def test_not_ours(self):
        for s in ('draft a reply to this comment','draft a reply to that mail','read my mail','open my mail','send that video to my phone','copy that','send it','put it in the reply box','read my last message','send a message to my phone'):
            self.assertFalse(((agent.direct(s) or ('',))[0]).endswith(('_dm','_dm_reply','_dm_inbox')),s)

    def test_approval_needs_a_draft(self):
        plugin.draft,plugin.drafted = plugin.Draft('yes!','Alex','Instagram',dict(tab=5,thread='/direct/t/77')),time.time()
        self.assertEqual(agent.direct('copy that reply'),('approve_dm_reply',{}))
        self.assertEqual(agent.direct('put it in the reply box'),('approve_dm_reply',dict(insert=True)))
        self.assertEqual(agent.direct('send it'),('send_dm_reply',dict(to='Alex on Instagram',reply='yes!')))
        # A newer draft of a comment is what "that reply" means then
        with patch.object(plugin,'others',lambda:True):
            for s in ('copy that reply','send it'):
                self.assertNotIn((agent.direct(s) or ('',))[0],('approve_dm_reply','send_dm_reply'))
        plugin.draft.site = ''
        self.assertEqual(agent.direct('send it'),('approve_dm_reply',{}))
        plugin.drafted -= plugin.KEEP+1
        self.assertEqual(agent.direct('send it'),('approve_dm_reply',{}))       # it says that there is no draft

    def test_places(self):
        names = {'open_dm_inbox','read_and_draft_dm','approve_dm_reply','send_dm_reply'}
        self.assertEqual(set(armory.BY['dm'].tools),names)
        self.assertTrue(names<=registry.PC_ONLY)
        self.assertEqual(team.tools_for(team.BOTS['jarvis'])&names,{'open_dm_inbox','read_and_draft_dm'})
        self.assertEqual(registry.tools['send_dm_reply'][1],'high')

class Turns(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        plugin.draft,plugin.drafted,plugin.ended,eyes.pending = None,0,0,None
        self.clip,self.memory,self.history,self.asked = [],{},[],[]
        self.model = ['not live tonight, maybe tomorrow']
        async def ask_json(system,user,form):
            self.asked.append((system,user))
            return dict(asked=[dict(question='are you live tonight?',answer='')]) if 'asked' in form['properties'] else dict(reply=self.model[0])
        import pyperclip
        for p in (patch.object(tasks,'ask_json',ask_json),patch.object(pyperclip,'copy',self.clip.append),patch.object(pyperclip,'paste',lambda:self.pasted)):
            p.start()
            self.addCleanup(p.stop)
        self.pasted = ''

    async def say(self,text,bridge=None,yes=True):
        """One sentence, as main.py handles it. (shown on the page, spoken, record)"""
        shown,spoken = [],[]
        async def emit(kind,data):
            if kind=='token':
                row.reply += data
                shown.append(data)
        row = journal.Record(text,'typed')
        tokens = [(journal.current,journal.current.set(row)),(visual.out,visual.out.set(emit)),(result_link.session,result_link.session.set(bridge))]
        self.approve = AsyncMock(return_value=yes)
        try:
            await agent.answer(text,self.history,emit,lambda s,**k:spoken.append(s),self.approve,lambda s,**k:spoken.append(s),self.memory)
        finally:
            for var,token in tokens:
                var.reset(token)
        with patch('vault.log_turn') as notes:
            row.save(1)
        notes.assert_not_called() if row.hidden else None
        return '\n'.join(shown),' '.join(spoken),row

    async def test_page_to_sent(self):
        bridge = Bridge()
        shown,spoken,row = await self.say(f'draft a reply to this DM saying not tonight',bridge)
        self.assertIn('Draft: not live tonight, maybe tomorrow',shown)
        self.assertIn('Alex '+MARK,shown)
        self.assertNotIn(MARK,spoken)
        self.assertNotIn('not live',spoken)
        self.assertEqual(self.clip,[])
        _,spoken,_ = await self.say('copy that reply',bridge)
        self.assertEqual(self.clip,['not live tonight, maybe tomorrow'])
        self.assertIn('Shall I put it in the reply box',spoken)
        self.assertEqual([c['action'] for c in bridge.asked],['dm_read'])
        await self.say('yes',bridge)
        self.assertEqual(bridge.asked[-1],dict(action='dm_put',text='not live tonight, maybe tomorrow',tab=5,thread='/direct/t/77'))
        await self.say('send it',bridge,yes=False)
        self.approve.assert_awaited_once_with('send_dm_reply',dict(to=f'Alex {MARK} on Instagram',reply='not live tonight, maybe tomorrow'))
        self.assertNotIn('dm_send',[c['action'] for c in bridge.asked])
        shown,_,_ = await self.say('send it',bridge)
        self.assertEqual((shown,bridge.asked[-1]['action']),('Sent.','dm_send'))
        shown,_,_ = await self.say('send it',bridge)
        self.assertIn('no draft',shown)
        self.assertEqual([c['action'] for c in bridge.asked].count('dm_send'),1)
        # Nothing of it is kept, not in the log, the events, the history or what "that" points at
        saved = repr(journal.recent())+repr(activity.recent())+repr(self.history)+repr([(m.said,m.answer) for m in mind.past])
        for word in (MARK,'maybe tomorrow'):
            self.assertNotIn(word,saved)

    async def test_send_while_the_question_is_open(self):
        bridge = Bridge()
        await self.say('draft a reply to this DM saying no',bridge)
        await self.say('copy that reply',bridge)
        shown,_,_ = await self.say('send it',bridge)
        self.assertEqual(shown,'Sent.')

    async def test_unknown_answers(self):
        self.model[0] = "tonight [live or not]"
        bridge = Bridge()
        shown,spoken,_ = await self.say('draft a reply to this DM',bridge)
        self.assertIn('nobody told me: are you live tonight?',shown)
        self.assertIn('something that I do not know',spoken)
        self.assertIn('Unknown, so a spot',self.asked[-1][1])
        shown,_,_ = await self.say('send it',bridge)
        self.assertIn('open spot',shown)
        self.approve.assert_not_awaited()
        self.assertEqual([c['action'] for c in bridge.asked],['dm_read'])

    async def test_clipboard(self):
        self.pasted = f'yo {MARK} still selling it?'
        for bridge in (None,Bridge(dm_read=dict(status='not_dm')),Bridge(dm_read=dict(status='blocked')),Bridge(dm_read=dict(status='no_chat'))):
            shown,spoken,_ = await self.say('draft a reply to this DM saying yes',bridge)
            self.assertIn('To the message you copied',shown)
            self.assertNotIn('send it',spoken)
        shown,_,_ = await self.say('send it')
        self.assertIn('Paste it',shown)
        self.pasted = 'https://example.com/'+'a'*40
        shown,_,_ = await self.say('draft a reply to this DM',Bridge(dm_read=dict(status='no_chat')))
        self.assertIn('No conversation is open',shown)

    async def test_links_of_strangers_and_enter(self):
        self.model[0] = 'sure\nlook http://evil.example/x'
        await self.say('draft a reply to this DM',Bridge())
        self.assertEqual(plugin.draft.text,'sure look [link]')

    async def test_trouble(self):
        for status,words in (('box_full','already something'),('changed','no longer open'),('timeout','did not answer')):
            bridge = Bridge(dm_put=dict(status=status))
            await self.say('draft a reply to this DM saying no',bridge)
            shown,_,_ = await self.say('send it',bridge)
            self.assertIn(words,shown)
            self.assertIn('Nothing was sent',shown)
            self.assertNotIn('dm_send',[c['action'] for c in bridge.asked])
        bridge = Bridge(dm_send=dict(status='unsure'))
        await self.say('draft a reply to this DM saying no',bridge)
        shown,_,_ = await self.say('send it',bridge)
        self.assertIn('did not confirm',shown)
        self.assertFalse(plugin.ready())

    async def test_only_the_local_model(self):
        with patch.object(brains,'active',('','gpt-oss:120b-cloud')):
            shown,_,_ = await self.say('draft a reply to this DM',Bridge())
        self.assertIn('should stay here',shown)
        self.assertEqual(self.asked,[])

    async def test_open(self):
        with patch('firefox.subprocess.Popen') as start,patch('firefox.executable',lambda:'firefox.exe'):
            await self.say('open my Instagram DMs')
            start.assert_called_once_with(['firefox.exe','-new-tab','https://www.instagram.com/direct/inbox/'],shell=False)

if __name__=='__main__':
    unittest.main()
