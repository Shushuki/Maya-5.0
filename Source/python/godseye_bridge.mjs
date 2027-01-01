// Starts God's Eye View exactly as its own "npm run dev" does, and adds one small thing: a line between its page and JARVIS.
// Nothing in the program itself is changed. Its page offers window.__gevVoiceCommands.runner(name, arguments), the same actions that its
// own voice control uses. JARVIS sends a name and arguments, the page runs them and sends back what the program says.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { timingSafeEqual } from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(process.env.GODSEYE_BRIDGE || fileURLToPath(import.meta.url));
const DIR = process.env.GODSEYE_DIR || '';
const KEY = process.env.GODSEYE_KEY || '';
const theirs = (file) => import(pathToFileURL(path.join(DIR, file)).href);

const same = (a, b) => {
  const x = Buffer.from(String(a || '')), y = Buffer.from(String(b || ''));
  return x.length === y.length && x.length > 20 && timingSafeEqual(x, y);
};
const body = (req, most) => new Promise((resolve, reject) => {
  let text = '';
  req.setEncoding('utf8');
  req.on('data', (part) => { text += part; if (text.length > most) { reject(new Error('too long')); req.destroy(); } });
  req.on('end', () => { try { resolve(JSON.parse(text || '{}')); } catch (error) { reject(error); } });
  req.on('error', reject);
});
const answer = (res, status, data) => {
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json');
  res.setHeader('Cache-Control', 'no-store');
  res.end(JSON.stringify(data));
};

/** The requests under /__jarvis/. about() gives the actions and layers of this version of the program. */
export function createBridge({ key = KEY, about = async () => ({ tools: [], layers: [] }), quit = () => process.exit(0) } = {}) {
  const pages = new Map();        // tab -> { res, ready, visible, at }
  const waiting = new Map();      // number of a call -> how to answer it
  let last = 0;
  const best = () => [...pages.values()].filter((p) => p.ready).sort((a, b) => b.visible - a.visible || b.at - a.at)[0];
  const send = (page, data) => page.res.write(`data: ${JSON.stringify(data)}\n\n`);
  return async function bridge(req, res, next) {
    const url = new URL(req.url || '/', 'http://x');
    if (!url.pathname.startsWith('/__jarvis/')) return next();
    const what = url.pathname.slice(10);
    // Only names of this PC, so a website cannot reach it through a name that points here.
    if (!/^(?:127\.0\.0\.1|localhost)(?::\d+)?$/.test(req.headers.host || '')) return answer(res, 403, { error: 'host' });
    try {
      if (['hello', 'about', 'call', 'quit'].includes(what)) {        // from JARVIS
        if (!same(req.headers['x-jarvis-key'], key)) return answer(res, 403, { error: 'key' });
        if (what === 'hello') { const p = best(); return answer(res, 200, { pages: pages.size, ready: !!p, visible: !!p?.visible }); }
        if (what === 'about') return answer(res, 200, await about());
        if (what === 'quit') { for (const p of pages.values()) send(p, { bye: true }); answer(res, 200, {}); setTimeout(quit, 250); return; }
        const { name, args, seconds } = await body(req, 100_000);
        const page = best();
        if (!page) return answer(res, 409, { error: 'no page' });
        const id = ++last, limit = Math.min(120, Math.max(3, Number(seconds) || 30)) * 1000;
        const said = await new Promise((resolve) => {
          const timer = setTimeout(() => { waiting.delete(id); resolve({ ok: false, error: 'timeout' }); }, limit + 1500);
          waiting.set(id, (result) => { clearTimeout(timer); waiting.delete(id); resolve(result); });
          send(page, { id, name: String(name), args: args || {}, limit });
        });
        return answer(res, 200, { result: said, visible: page.visible });
      }
      // From the page of the program itself, and from no other website
      if ((req.headers['sec-fetch-site'] || 'same-origin') !== 'same-origin') return answer(res, 403, { error: 'origin' });
      if (what === 'page.js') {
        res.setHeader('Content-Type', 'text/javascript');
        res.setHeader('Cache-Control', 'no-store');
        return res.end(readFileSync(path.join(HERE, 'godseye_page.js')));
      }
      const tab = String(url.searchParams.get('tab') || '').slice(0, 60);
      if (what === 'events' && tab) {
        res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-store', Connection: 'keep-alive' });
        res.write(': hello\n\n');
        const page = { res, ready: false, visible: false, at: Date.now() };
        pages.set(tab, page);
        const beat = setInterval(() => res.write(': \n\n'), 15_000);
        req.on('close', () => { clearInterval(beat); if (pages.get(tab) === page) pages.delete(tab); });
        return;
      }
      if (what === 'state' && req.method === 'POST' && pages.has(tab)) {
        const data = await body(req, 2_000);
        Object.assign(pages.get(tab), { ready: data.ready === true, visible: data.visible === true, at: Date.now() });
        return answer(res, 200, {});
      }
      if (what === 'result' && req.method === 'POST') {
        const data = await body(req, 400_000);
        waiting.get(data.id)?.(data.result ?? null);
        return answer(res, 200, {});
      }
      return answer(res, 404, { error: 'unknown' });
    } catch (error) {
      if (!res.headersSent) answer(res, 400, { error: String(error?.message || error).slice(0, 200) });
    }
  };
}

/** What the program can do, read from its own files, so a newer version brings its new actions along. */
async function capabilities() {
  const [{ standaloneVoiceTools }, manifest] = await Promise.all([theirs('server/standalone/voiceTools.js'), theirs('src/voice/layerManifest.js')]);
  const rows = Object.values(manifest).find((v) => Array.isArray(v) && v[0]?.id && Array.isArray(v[0]?.aliases)) || [];
  return { tools: standaloneVoiceTools().map(({ name, description, parameters }) => ({ name, description, parameters })), layers: rows.map(({ id, aliases }) => ({ id, aliases })) };
}

export default async (env) => {
  const found = (await theirs('server/standalone/vite.config.js')).default;
  const config = typeof found === 'function' ? await found(env) : await found;
  const bridge = createBridge({ about: capabilities });
  const plugin = {
    name: 'jarvis-bridge',
    configureServer(server) { server.middlewares.use(bridge); },
    transformIndexHtml: () => [{ tag: 'script', attrs: { type: 'module', src: '/__jarvis/page.js' }, injectTo: 'body' }],
  };
  // When JARVIS is gone, this line closes and the program stops as well.
  process.stdin.on('end', () => process.exit(0)).on('error', () => process.exit(0)).resume();
  return { ...config, root: config.root || DIR, plugins: [plugin, ...(config.plugins || [])] };
};
