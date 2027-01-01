"""Start a workflow in your own n8n through its Webhook node. Every call asks first on the page, because a workflow can send mail or change accounts.

.env: N8N_BASE_URL (http://localhost:5678) and N8N_API_KEY, both optional.
The key goes along as the header X-N8N-API-KEY. n8n itself does not check that for webhooks. In the Webhook node, choose
Authentication: Header Auth, with the name X-N8N-API-KEY and the same value. Use a password of its own, not the API key of your n8n account."""
import asyncio
import ipaddress
import json
import os
import re
import socket
from urllib.parse import urlsplit
import aiohttp
import armory
from registry import jarvis_tool,schema

SET = bool(os.getenv('N8N_BASE_URL','').strip())
URL = (os.getenv('N8N_BASE_URL','').strip() or 'http://localhost:5678').rstrip('/')
KEY = os.environ.pop('N8N_API_KEY','').strip()       # taken out, so no program that Jarvis starts can read it
WAIT = 60           # seconds a workflow may take before it answers
LARGEST = 1_000_000  # bytes of an answer

def base():
    """The address of n8n. Without https only on this PC or the home network, because the key goes along."""
    p = urlsplit(URL)
    host = p.hostname or ''
    try:
        near = not ipaddress.ip_address(host).is_global
    except ValueError:
        near = '.' not in host or host.endswith(('.local','.lan','.localhost','.home.arpa'))
    if p.scheme not in ('http','https') or not host or p.username or p.query or p.fragment or (p.scheme=='http' and not near):
        raise RuntimeError('N8N_BASE_URL in .env is not usable. Use an address such as http://localhost:5678, or https outside your own network.')
    return URL

def clean(path):
    """orders/new from /webhook/orders/new/. Never a way out of /webhook/. A spoken name, "Jarvis test", becomes jarvis-test."""
    path = path.strip()
    if ' ' in path:
        path = '-'.join(path.lower().split())
    path = path.strip('/').removeprefix('webhook/').strip('/')
    if not path or any(part in ('','.','..') for part in path.split('/')):
        raise ValueError('That is not a webhook path. Give the last part of the Production URL in the Webhook node.')
    return path

@jarvis_tool('trigger_n8n_webhook',"Start one of the user's own n8n workflows: sends payload as JSON to its webhook and returns the JSON answer. "
             "The user must approve every call on the page, because the workflow can send messages or change accounts. Use it only when the user asks for that workflow, "
             "with the webhook path the user gave. Never invent a path, and never call it again by yourself after an error.",
             schema(['webhook_path','payload'],
                    webhook_path=dict(type='string',minLength=1,maxLength=200,pattern=r'^[A-Za-z0-9_\-./ ]+$',description='The part after /webhook/, for example new-lead'),
                    payload=dict(type='object',maxProperties=100,description='The JSON fields for the workflow. {} when it needs none.')),'high')
async def trigger_n8n_webhook(webhook_path,payload):
    path = clean(webhook_path)
    if len(json.dumps(payload))>20000:
        raise ValueError('That is too much to check before sending. Keep it under 20,000 characters.')
    status,text = await send(path,payload)
    # The model may write a spoken name as Jarvis-Test or jarvis_test. n8n started nothing when it does not know the path, so the plain spelling is safe to try.
    plain = re.sub(r'[\s_-]+','-',path.lower())
    if status==404 and 'not registered' in text and plain!=path:
        status,text = await send(plain,payload)
    return outcome(path,status,text)

async def send(path,payload):
    """One POST to the webhook. Returns the status and the text of the answer."""
    address = base()
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=WAIT,sock_connect=5)) as c:
            async with c.post(f'{address}/webhook/{path}',json=payload,headers={'X-N8N-API-KEY':KEY} if KEY else {},allow_redirects=False) as r:
                status = r.status
                body = bytearray()
                async for part in r.content.iter_chunked(65536):
                    body += part
                    if len(body)>LARGEST:
                        raise RuntimeError('The workflow ran, but its answer is too large to read.')
    except aiohttp.ClientConnectorError:
        raise RuntimeError(f'n8n does not answer at {address}. Is it running?') from None
    except (asyncio.TimeoutError,aiohttp.ClientError):
        raise RuntimeError('n8n took the request but gave no complete answer. The workflow may have run, so look under Executions in n8n before trying again.') from None
    return status,body.decode('utf-8','replace').strip()

def outcome(path,status,text):
    """The answer of the workflow as JSON, or an error that says what to do."""
    if status==404:
        raise RuntimeError(f'n8n has no published webhook "{path}" for POST. Publish the workflow, and check the path and HTTP Method in the Webhook node.')
    if status in (401,403):
        raise RuntimeError('n8n refused the key. The Header Auth in the Webhook node must have the name X-N8N-API-KEY and the value of N8N_API_KEY in .env.')
    if status>=500:
        raise RuntimeError(f'The workflow failed (status {status}). Part of it may have run, so look under Executions in n8n before trying again.')
    if not 200<=status<300:
        raise RuntimeError(f'n8n answered with status {status}: {text[:300]}')
    try:
        return json.dumps(json.loads(text),ensure_ascii=False) if text else '{}'
    except ValueError:
        return json.dumps(dict(status=status,text=text),ensure_ascii=False)       # a workflow can also answer with plain text

def state():
    """For the card in the Tool armory: on when something answers there."""
    p = urlsplit(base())
    try:
        socket.create_connection((p.hostname,p.port or (443 if p.scheme=='https' else 80)),.3).close()
        return 'on'
    except OSError:
        return 'again' if SET else 'off'

if 'n8n' not in armory.BY:
    armory.CARDS += (armory.Card('n8n','n8n','Starts your own workflows. Asks first.',('trigger_n8n_webhook',),state,
                                 'Start n8n on this PC. For another address, fill in N8N_BASE_URL in .env and start Maya again.','automation workflow webhook'),)
    armory.BY['n8n'] = armory.CARDS[-1]

def parse(text: str):
    return None

