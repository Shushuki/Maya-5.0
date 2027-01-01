// Runs in the page of God's Eye View. Waits for its actions, and runs what JARVIS asks for.
const tab = crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2) + Date.now();
const runner = () => window.__gevVoiceCommands?.runner;
const post = (what, data) => fetch(`/__jarvis/${what}?tab=${tab}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }).catch(() => {});
let told = '';
function state(force) {
  const now = JSON.stringify({ ready: typeof runner() === 'function', visible: document.visibilityState === 'visible' });
  if (force || now !== told) { told = now; post('state', JSON.parse(now)); }
}
// An answer can hold pictures or parts of the program itself. Only plain data of a sensible length goes back.
function plain(value) {
  const seen = new WeakSet();
  const text = JSON.stringify(value, (key, v) => {
    if (typeof v === 'function' || typeof v === 'bigint') return undefined;
    if (typeof v === 'string' && v.length > 1500) return v.slice(0, 1500);
    if (Array.isArray(v) && v.length > 40) return v.slice(0, 40);
    if (v && typeof v === 'object') { if (seen.has(v)) return undefined; seen.add(v); }
    return v;
  }) || 'null';
  return text.length > 150000 ? { ok: value?.ok, say: value?.say, error: value?.error, summary: value?.summary } : JSON.parse(text);
}
const line = new EventSource(`/__jarvis/events?tab=${tab}`);
line.onopen = () => state(true);
line.onmessage = async (event) => {
  const call = JSON.parse(event.data);
  if (call.bye) { line.close(); location.replace('about:blank'); return; }
  let result;
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), call.limit);
  try {
    result = plain(await Promise.race([
      runner()(call.name, call.args, { signal: stop.signal }),
      new Promise((resolve) => stop.signal.addEventListener('abort', () => resolve({ ok: false, error: 'timeout' }))),
    ]));
  } catch (error) {
    result = { ok: false, error: String(error?.message || error).slice(0, 300) };
  }
  clearTimeout(timer);
  post('result', { id: call.id, result });
};
document.addEventListener('visibilitychange', () => state());
setInterval(state, 1000);
