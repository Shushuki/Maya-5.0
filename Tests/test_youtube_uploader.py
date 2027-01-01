"""The YouTube uploader against a small server on this PC that behaves as Google's documentation says. Nothing goes to Google."""
import json
import shutil
import sys
import tempfile
import threading
import types
import unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs,urlencode,urlsplit
import urllib.request
import activity,armory,registry
registry.discover()
up = sys.modules['jarvis_plugin_youtube_uploader']
KEYS = dict(installed=dict(client_id='1-a.apps.googleusercontent.com',client_secret='not-a-real-one'))

class Google(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self,*a): pass
    def reply(self,status,data=None,**headers):
        raw = json.dumps(data).encode() if data is not None else b''
        self.send_response(status)
        for k,v in headers.items(): self.send_header(k,v)
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def do_POST(self):
        g,raw = self.server,self.rfile.read(int(self.headers['Content-Length']))
        if self.path=='/token':
            form = {k:v[0] for k,v in parse_qs(raw.decode()).items()}
            g.forms.append(form)
            return self.reply(*g.token)
        g.starts.append((self.path,json.loads(raw),dict(self.headers)))
        if g.refuse:
            return self.reply(*g.refuse.pop(0))
        self.reply(200,{},Location=f'http://127.0.0.1:{g.server_port}/put')
    def do_PUT(self):
        g,raw = self.server,self.rfile.read(int(self.headers.get('Content-Length') or 0))
        span = self.headers['Content-Range']
        g.spans.append(span)
        if g.trouble:
            what = g.trouble.pop(0)
            if what=='half':                    # half of it arrived, and then the line broke
                g.got += raw[:len(raw)//2//4*4]
                self.close_connection = True
                return self.connection.close()
            if what=='lost':                    # all arrived, but the answer never comes
                g.got += raw
                self.close_connection = True
                return self.connection.close()
            if isinstance(what,int):
                return self.reply(what,{})
        if not span.startswith('bytes */'):
            at = int(span.split()[1].split('-')[0])
            assert at<=len(g.got),span
            g.got = g.got[:at]+raw            # aiohttp sends a piece twice when the line breaks, and Google takes that as one
        if len(g.got)==g.size:
            return self.reply(200,dict(id='abc123',status=dict(privacyStatus=g.privacy)))
        self.reply(308,**({'Range':f'bytes=0-{len(g.got)-1}'} if g.got else {}))

class Case(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree,self.temp,True)
        self.g = g = ThreadingHTTPServer(('127.0.0.1',0),Google)
        g.daemon_threads = True
        g.forms,g.starts,g.spans,g.trouble,g.refuse,g.got,g.privacy = [],[],[],[],[],b'','public'
        g.token = 200,dict(access_token='short',refresh_token='long',expires_in=3599,scope=up.SCOPE)
        threading.Thread(target=g.serve_forever,kwargs=dict(poll_interval=.02),daemon=True).start()
        self.addCleanup(g.server_close); self.addCleanup(g.shutdown)
        here = f'http://127.0.0.1:{g.server_port}'
        real = up.urlsplit
        # The address for the pieces must be Google's own. Only the test lets its own server through
        def split(a):
            return types.SimpleNamespace(scheme='https',hostname='www.googleapis.com') if a==here+'/put' else real(a)
        for p in (patch.object(activity,'event',lambda *a:None),patch.multiple(up,CLIENT=self.temp/'client_secrets.json',LOGIN=self.temp/'youtube_token.json',TOKEN=here+'/token',UPLOAD=here+'/upload',PIECE=1000,PATIENCE=0,_access=('',0),urlsplit=split)):
            p.start()
            self.addCleanup(p.stop)
        up.CLIENT.write_text(json.dumps(KEYS))
        up.keep('long')
        self.film = self.temp/'film.mp4'
        self.film.write_bytes(bytes(range(250))*14)
        g.size = 3500
    async def send(self,**more):
        return await up.upload(self.film,'He gave me a brush','Text',['AI'],**more)

class Upload(Case):
    async def test_all_of_it(self):
        self.assertEqual(await self.send(),dict(id='abc123',url='https://www.youtube.com/shorts/abc123',privacy='public'))
        self.assertEqual(self.g.got,self.film.read_bytes())
        path,body,headers = self.g.starts[0]
        self.assertIn('uploadType=resumable',path)
        self.assertIs(body['status']['containsSyntheticMedia'],True)
        self.assertIs(body['status']['selfDeclaredMadeForKids'],False)
        self.assertEqual((body['status']['privacyStatus'],body['snippet']['title']),('public','He gave me a brush #Shorts'))
        self.assertIn('#Shorts',body['snippet']['description'])
        self.assertEqual(headers['Authorization'],'Bearer short')
    async def test_the_line_breaks(self):
        self.g.trouble = [None,'half',503]
        await self.send()
        self.assertEqual(self.g.got,self.film.read_bytes())       # nothing twice, nothing missing
        self.assertEqual(len(self.g.starts),1)
    async def test_the_answer_gets_lost(self):
        self.g.trouble = [None,None,None,'lost']
        self.assertEqual((await self.send())['id'],'abc123')     # it asks, and hears that all is there
    async def test_lost_for_good(self):
        self.g.trouble = [None,None,None,'lost']+[503]*20
        with self.assertRaises(up.Unsure):
            await self.send()
        self.assertEqual(len(self.g.starts),1)
    async def test_never_arrived(self):
        self.g.trouble = [503]*20
        with self.assertRaises(up.Problem) as c:
            await self.send()
        self.assertNotIsInstance(c.exception,up.Unsure)
    async def test_refused(self):
        self.g.refuse = [(403,dict(error=dict(errors=[dict(reason='quotaExceeded')])))]
        with self.assertRaisesRegex(up.Problem,'midnight'):
            await self.send()
        self.assertEqual(self.g.spans,[])
    async def test_old_short_key(self):
        self.g.refuse = [(401,{})]
        await self.send()
        self.assertEqual(len(self.g.forms),2)
    async def test_login_ran_out(self):
        self.g.token = 400,dict(error='invalid_grant')
        with self.assertRaisesRegex(up.Problem,'--login'):
            await self.send()
    async def test_foreign_address(self):
        with patch.object(up,'urlsplit',urlsplit),self.assertRaisesRegex(up.Problem,'no address'):
            await self.send()
        self.assertEqual(self.g.spans,[])
    async def test_privacy(self):
        with patch.object(up,'env',lambda k,d='':'private' if k=='YOUTUBE_PRIVACY' else d):
            await self.send()
        self.assertEqual(self.g.starts[0][1]['status']['privacyStatus'],'private')
        with patch.object(up,'env',lambda k,d='':'everybody'),self.assertRaises(up.Problem):
            up.privacy()

class Login(Case):
    def test_kept_encrypted(self):
        self.assertNotIn('long',up.LOGIN.read_text().replace('belong',''))
        self.assertEqual(up.kept(),'long')
    def test_the_whole_way(self):
        up.LOGIN.unlink()
        seen = {}
        def page(address):
            asked = {k:v[0] for k,v in parse_qs(urlsplit(address).query).items()}
            seen.update(asked)
            def answer():
                for state in ('wrong',asked['state']):
                    try: urllib.request.urlopen(asked['redirect_uri']+'/?'+urlencode(dict(state=state,code='c-'+state)),timeout=5).read()
                    except urllib.error.HTTPError: pass
            threading.Thread(target=answer,daemon=True).start()
        up.login(page,wait=10)
        self.assertEqual((seen['scope'],seen['access_type'],seen['code_challenge_method']),(up.SCOPE,'offline','S256'))
        self.assertEqual(self.g.forms[0]['code'],'c-'+seen['state'])        # the one with the wrong word was not taken
        self.assertEqual(up.kept(),'long')
    def test_wrong_file(self):
        for text,want in (('{"web":{}}','not the key file'),('{"web":{"client_id":"x"}}','website'),('x','not the key file')):
            up.CLIENT.write_text(text)
            with self.assertRaisesRegex(up.Problem,want):
                up.client()
        up.CLIENT.unlink()
        self.assertFalse(up.connected())

class About(Case):
    def test_limits(self):
        got = up.about('<b>'+'word '*60,'x'*9000,['tag number '+str(n) for n in range(90)])['snippet']
        self.assertLessEqual(len(got['title']),100)
        self.assertLessEqual(len(got['description'].encode()),5000)
        self.assertLessEqual(sum(len(t)+3 for t in got['tags']),500)
        self.assertNotRegex(got['title'],'[<>]')
    async def test_only_her_own_videos(self):
        self.assertIn('own video folders',await up.upload_youtube_short(str(self.film),'x'))
        self.assertEqual(self.g.starts,[])
    def test_card(self):
        self.assertIn('upload_youtube_short',armory.BY['youtube_uploads'].tools)
    def test_always_asks(self):
        self.assertEqual(registry.tools['upload_youtube_short'][1],'high')

if __name__=='__main__':
    unittest.main()
