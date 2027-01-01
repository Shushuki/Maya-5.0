"""n8n and Postiz, with stand-in servers. Nothing is sent before a yes, and never to the wrong place."""
import asyncio
import json
import sys
import tempfile
import unittest
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import patch
from aiohttp import web
import activity,armory,registry,team
registry.discover()
n8n = sys.modules['jarvis_plugin_n8n_tools']
social = sys.modules['jarvis_plugin_social_tools']

ROWS = [dict(id='ig1',name='My Page',identifier='instagram-standalone',profile='mypage',disabled=False),
        dict(id='x1',name='Me',identifier='x',profile='me',disabled=False),dict(id='x2',name='Work',identifier='x',profile='work',disabled=False),
        dict(id='yt',name='Tube',identifier='youtube',profile='tube',disabled=False),dict(id='tt',name='Tok',identifier='tiktok',profile='tok',disabled=False),
        dict(id='li',name='In',identifier='linkedin-page',profile='in',disabled=True),dict(id='fb',name='Facebook Page',identifier='facebook',profile='page',disabled=False),
        dict(id='rd',name='Red',identifier='reddit',profile='red',disabled=False)]

def later(minutes=90):
    return (datetime.now()+timedelta(minutes=minutes)).strftime('%Y-%m-%d %H:%M')

class Case(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.seen,self.asked,self.yes = [],[],True
        self.reply = lambda: web.json_response(dict(ok=True,got='it'))
        app = web.Application()
        async def hook(r):
            self.seen.append(('n8n',r.path,r.headers.get('X-N8N-API-KEY'),await r.json()))
            return self.reply()
        async def rows(r):
            self.seen.append(('list',r.headers.get('Authorization')))
            return web.json_response(ROWS) if r.headers.get('Authorization')=='key' else web.json_response(dict(message='no'),status=401)
        async def upload(r):
            f = (await r.post())['file']
            self.seen.append(('upload',f.filename,f.content_type,f.file.read()))
            return web.json_response(dict(id='m1',path='http://localhost/m1.png'))
        async def posts(r):
            self.seen.append(('post',await r.json()))
            return web.json_response([dict(postId='p1',integration='x')])
        app.router.add_post('/webhook/{path:.+}',hook)
        app.router.add_get('/api/public/v1/integrations',rows)
        app.router.add_post('/api/public/v1/upload',upload)
        app.router.add_post('/api/public/v1/posts',posts)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner,'127.0.0.1',0)
        await site.start()
        url = f'http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}'
        for p in (patch.multiple(n8n,URL=url,KEY='secret'),patch.multiple(social,URL=url,KEY='key'),patch.object(activity,'event',lambda *a:None)):
            p.start()
            self.addCleanup(p.stop)
        self.addAsyncCleanup(self.runner.cleanup)

    async def run_tool(self,tool,**args):
        """As Maya does it: the schema, the question on the page, then the tool."""
        async def ask(name,args):
            self.asked.append((name,args))
            return self.yes
        async def log(text): pass
        return await registry.execute(dict(name=tool,arguments=args),ask,log)

    def kinds(self):
        return [s[0] for s in self.seen]

    async def test_webhook(self):
        out = json.loads(await self.run_tool('trigger_n8n_webhook',webhook_path='/webhook/orders/new/',payload=dict(name='Åse',n=2)))
        self.assertEqual(out,dict(ok=True,got='it'))
        self.assertEqual(self.seen,[('n8n','/webhook/orders/new','secret',dict(name='Åse',n=2))])
        self.assertEqual(len(self.asked),1)

    async def test_nothing_is_sent_after_a_no(self):
        self.yes = False
        for tool,args in (('trigger_n8n_webhook',dict(webhook_path='a',payload={})),('draft_or_schedule_post',dict(platform='x:me',content='Hi')),
                          ('draft_or_schedule_post',dict(platform='x:me',content='Hi',schedule_time=later()))):
            with self.assertRaises(registry.Declined):
                await self.run_tool(tool,**args)
        self.assertEqual((self.seen,len(self.asked)),([],3))

    def test_a_yes_cannot_be_skipped(self):
        with patch.object(registry,'auto',{'trigger_n8n_webhook','draft_or_schedule_post'}):
            for name in ('trigger_n8n_webhook','draft_or_schedule_post'):
                self.assertEqual(registry.tools[name][1],'high')
                self.assertFalse(registry.allowed(name))
        self.assertEqual(registry.tools['list_social_integrations'][1],'low')

    async def test_paths_stay_under_webhook(self):
        for bad in ('../rest/login','a/../../rest','a//b','.'):
            with self.assertRaises(ValueError):
                n8n.clean(bad)
        for bad in ('http://evil.example/x','a?b=1','a%2f..'):
            with self.assertRaises(Exception):
                await self.run_tool('trigger_n8n_webhook',webhook_path=bad,payload={})
        self.assertEqual(self.seen,[])

    async def test_what_n8n_can_answer(self):
        for reply,words in ((lambda:web.Response(status=404),'no published webhook'),(lambda:web.Response(status=403),'refused the key'),
                            (lambda:web.Response(status=500),'Part of it may have run'),(lambda:web.Response(status=302,headers={'Location':'http://evil.example'}),'status 302')):
            self.reply = reply
            with self.assertRaisesRegex(RuntimeError,words):
                await self.run_tool('trigger_n8n_webhook',webhook_path='a',payload={})
        self.reply = lambda:web.Response(text='done')
        self.assertEqual(json.loads(await self.run_tool('trigger_n8n_webhook',webhook_path='a',payload={}))['text'],'done')
        with patch.object(n8n,'URL','http://127.0.0.1:9'),self.assertRaisesRegex(RuntimeError,'Is it running'):
            await self.run_tool('trigger_n8n_webhook',webhook_path='a',payload={})

    def test_the_key_does_not_travel_without_https(self):
        for module,check,name in ((n8n,n8n.base,'URL'),(social,social.api,'URL')):
            for bad in ('http://example.com','ftp://localhost','http://8.8.8.8','http://me:pw@localhost:1','localhost:5678'):
                with patch.object(module,name,bad),self.assertRaises(RuntimeError):
                    check()
            for good in ('http://localhost:1','http://192.168.1.5:1','http://100.101.1.2:1','https://n8n.example.com','http://nas:1'):
                with patch.object(module,name,good):
                    self.assertTrue(check().startswith(good))
        for given,wanted in (('http://localhost:5000','http://localhost:5000/api/public/v1'),('http://localhost:3000/api','http://localhost:3000/api/public/v1'),('http://localhost:3000/public/v1','http://localhost:3000/public/v1')):
            with patch.object(social,'URL',given):
                self.assertEqual(social.api(),wanted)

    async def test_channels(self):
        rows = json.loads(await self.run_tool('list_social_integrations'))
        self.assertEqual((rows[0]['id'],rows[5]['ready'],self.asked),('ig1',False,[]))
        with patch.object(social,'KEY','wrong'),self.assertRaisesRegex(RuntimeError,'refused the key'):
            await self.run_tool('list_social_integrations')
        with patch.object(social,'KEY',''),self.assertRaisesRegex(RuntimeError,'POSTIZ_API_KEY is empty'):
            await self.run_tool('list_social_integrations')

    async def test_a_draft(self):
        said = await self.run_tool('draft_or_schedule_post',platform='Facebook Page',content='Hello')
        sent = self.seen[-1][1]
        self.assertIn('not published',said)
        self.assertEqual((sent['type'],sent['posts'][0]['integration'],sent['posts'][0]['settings']),('draft',{'id':'fb'},{'__type':'facebook'}))

    async def test_a_scheduled_picture(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d)/'cat.png'
            file.write_bytes(b'picture')
            when = later()
            said = await self.run_tool('draft_or_schedule_post',platform='instagram',content='Cat',schedule_time=when,media_path=str(file))
        self.assertEqual(self.kinds(),['list','upload','post'])
        self.assertEqual(self.seen[1][1:],('cat.png','image/png',b'picture'))
        sent = self.seen[-1][1]
        self.assertEqual(sent['type'],'schedule')
        self.assertEqual(datetime.fromisoformat(sent['date'].replace('Z','+00:00')).astimezone().strftime('%Y-%m-%d %H:%M'),when)
        self.assertEqual(sent['posts'][0]['value'],[dict(content='Cat',image=[dict(id='m1',path='http://localhost/m1.png')])])
        self.assertEqual(sent['posts'][0]['settings'],{'__type':'instagram-standalone','post_type':'post'})
        self.assertIn('Scheduled for instagram (mypage)',said)

    async def test_what_is_refused_before_anything_is_posted(self):
        with tempfile.TemporaryDirectory() as d:
            text = Path(d)/'passwords.txt'
            text.write_text('x')
            for args,words in ((dict(platform='x',content='Hi'),'more than one'),(dict(platform='linkedin',content='Hi'),'switched off'),(dict(platform='rd',content='Hi'),'does not post to reddit'),
                               (dict(platform='mastodon',content='Hi'),'Choose Instagram'),(dict(platform='x:nobody',content='Hi'),'no connected channel'),
                               (dict(platform='x:me',content='Hi',schedule_time='2020-01-01 10:00'),'passed'),(dict(platform='x:me',content='Hi',schedule_time='2027-02-31 10:00'),'local time'),
                               (dict(platform='instagram',content='Hi',schedule_time=later()),'needs a picture'),(dict(platform='youtube',content='Hi',schedule_time=later()),'MP4'),
                               (dict(platform='x:me',content='Hi',media_path=str(text)),'takes JPG'),(dict(platform='x:me',content='Hi',media_path=r'\\server\share\a.png'),'on this PC')):
                with self.assertRaisesRegex(ValueError,words):
                    await self.run_tool('draft_or_schedule_post',**args)
        self.assertNotIn('post',self.kinds())
        self.assertNotIn('upload',self.kinds())

    def test_settings_each_platform_needs(self):
        self.assertEqual(social.settings('youtube','\nMy video\nMore')['title'],'My video')
        self.assertEqual(social.settings('tiktok','a')['content_posting_method'],'DIRECT_POST')
        self.assertEqual(social.settings('x','a')['who_can_reply_post'],'everyone')

    def test_jarvis_has_them(self):
        names = {'trigger_n8n_webhook','list_social_integrations','draft_or_schedule_post'}
        self.assertLessEqual(names,team.tools_for(team.BOTS['jarvis']))
        self.assertEqual({t for c in ('n8n','postiz') for t in armory.BY[c].tools},names)
        with patch.object(social,'KEY',''):
            self.assertEqual(armory.state(armory.BY['postiz']),'off')
