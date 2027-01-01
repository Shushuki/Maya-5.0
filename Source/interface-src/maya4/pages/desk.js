// Maya Studio. Everything here comes from desk.py, twice a second while this page is open. Nothing is counted or guessed here.
import {h, clear, page, btn, icon, store} from '../ui/kit.js'

const MICS = [['usual', 'Usual', 'Say my name, then go on without it for a moment'], ['open', 'Open', 'I listen all the time, no name needed'], ['name', 'Only my name', 'I answer after “Hey Maya”'], ['key', 'Only the key', 'I answer when you press the talk key'], ['off', 'Off', 'My ears are off'], ['viewers', 'To viewers', 'You talk to your viewers. I stay out of it until you switch back'], ['private', 'Private', 'Your microphone in OBS goes off, and I answer here in writing']]
const STATE = {idle: 'Waiting', listening: 'Listening', thinking: 'Thinking', speaking: 'Speaking', researching: 'Looking it up', executing: 'Working', error: 'Something went wrong', interrupted: 'Interrupted', sleeping: 'Asleep'}
const KIND = {queued: 'waits', answered: 'answered', ignored: 'ignored', expired: 'too old', skipped: 'skipped', filtered: 'held back'}
const KEYN = {private: 'Private talk', deafen: 'Talk to viewers', robin: 'Your microphone for viewers', mute: 'Mute Maya', skip: 'Skip this line', auto: 'Maya hosts', afk: 'AFK and back', emergency: 'Emergency stop'}
const FACE = {happy: 'Happy', laughing: 'Laughing', smug: 'Smug', shocked: 'Shocked', angry: 'Annoyed', blush: 'Shy', thinking: 'Curious', sad: 'Sad'}
const str = (x, n = 300) => typeof x === 'string' ? x.slice(0, n) : typeof x === 'number' ? String(x) : ''
const ago = s => s < 60 ? s + ' s' : Math.round(s / 60) + ' min'

export function desk(link) {
  let d = null, said = '', saidT = 0, where = 'all', catching = '', fixing = 0, talkSaid = '', waitSaid = false, tk = {}
  const words = {}, order = t => { if (!t) return; if (d?.private) return told('End the private talk first.'); link.send('question', t) ? told('Sent: ' + t) : told('Maya is not connected.') }
  const act = (what, value = true) => link.send('deskSet', {[what]: value})
  const sections = {}
  // A part is drawn anew only when it changed, and never under a finger or a cursor.
  let down = false
  addEventListener('pointerdown', () => { down = true }, true)
  for (const k of ['pointerup', 'pointercancel']) addEventListener(k, () => { down = false }, true)
  function part(name, title, draw, o = {}) {
    const body = h('div.dkb'), key = 'dk_' + name, head = h('button.dkh', {type: 'button', 'aria-expanded': 'true', onclick: () => { s.shut = !s.shut; keep(); paint() }}, h('h2', title), h('span.dkx'), icon('down', 16))
    const el = h('section.card.dk.dk-' + name, {class: o.small ? '' : 'more'}, head, body), s = sections[name] = {el, body, draw, sig: null, shut: shut().includes(name)}
    if (name === 'line') body.addEventListener('click', () => { s.free = Date.now() + 1500 })
    const paint = () => { el.classList.toggle('shut', s.shut); head.setAttribute('aria-expanded', String(!s.shut)) }
    const keep = () => store.set('deskshut', Object.keys(sections).filter(k => sections[k].shut).join(' '))
    s.note = head.querySelector('.dkx'); paint(); return el
  }
  // Robin picks a message. One that still waits goes first; any other is brought up by Robin, and her line is checked like every other
  const answer = r => {
    const waits = (d?.line || []).find(x => x.who === r.who && x.text === r.text)
    if (waits ? act('first', waits.id) : act('topic', ('Answer ' + str(r.who, 40) + ', who wrote this in the chat: ' + str(r.text)).slice(0, 200))) told('She answers ' + r.who + ' next.')
  }
  const shut = () => str(store.get('deskshut')).split(' ')
  const show = (name, data, note = '') => {
    const s = sections[name], sig = JSON.stringify([data, note])
    if (s.sig === sig) return
    if (s.body.contains(document.activeElement) && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) || down && s.body.matches(':hover')) return
    if (['chat', 'line'].includes(name) && s.sig && s.body.matches(':hover') && s.tab === where && !(s.free > Date.now())) { s.note.textContent = 'holds still while you point'; return }
    s.tab = where
    const at = s.body.contains(document.activeElement) ? document.activeElement.getAttribute('aria-label') || document.activeElement.textContent : null, lists = () => [s.body, ...s.body.querySelectorAll('.dkscroll')], tops = lists().map(e => [e.scrollTop, e.scrollHeight - e.scrollTop - e.clientHeight < 30])
    s.sig = sig; s.note.textContent = note; clear(s.body).append(...s.draw(data).flat(9).filter(x => x != null && x !== false))
    lists().forEach((e, n) => { const [top, low] = tops[n] || [0, true]; e.scrollTop = e.classList.contains('dkend') && low ? 1e6 : top })
    if (at) [...s.body.querySelectorAll('button')].find(b => (b.getAttribute('aria-label') || b.textContent) === at)?.focus({preventScroll: true})
  }
  const line = (left, main, sub, ...right) => h('div.dkl', left, h('div.dkt', h('p', main), sub && h('small', sub)), ...right)
  const small = (t, go, cls = '') => btn(t, {class: 'small ' + cls, on: go})
  const sw = (name, on, go) => h('button.sw', {type: 'button', role: 'switch', 'aria-label': name, 'aria-checked': String(!!on), onclick: go}, h('i'))
  const choose = (k, v) => act('choose', {[k]: v})
  const pair = (name, sub, ctl) => h('div.row', h('div.rt', h('b', name), sub && h('small', sub)), ctl)
  const slide = (k, name, min, max, step, say) => { const out = h('output', say(d.set[k])), r = h('input', {type: 'range', min, max, step, 'aria-label': name, oninput: () => { out.textContent = say(+r.value); r.style.setProperty('--p', (r.value - min) / (max - min) * 100 + '%') }, onchange: () => { choose(k, +r.value); r.blur() }}); r.value = d.set[k]; r.style.setProperty('--p', (d.set[k] - min) / (max - min) * 100 + '%'); return h('div.slide', r, out) }

  /* ---- always in reach ---- */
  const bar = h('div.dkbar'), note = h('p.dknote', {role: 'status'})
  const big = (name, ic, label, on, go, o = {}) => h('button.dkbtn', {type: 'button', class: (on ? 'on ' : '') + (o.cls || ''), 'aria-pressed': o.plain ? null : String(!!on), disabled: !!o.off, title: o.tip || null, onclick: go}, icon(ic, 20), h('span', label), d.keys.on && d.set.keys[name] && !d.keys.taken.includes(name) ? h('kbd', d.set.keys[name]) : null)
  let barSig = ''
  const drawBar = () => {
    const sig = JSON.stringify([d.show, d.away, d.paused, d.mute, d.deaf, d.private, d.robin, d.keys, d.set.keys, d.obs.on]); if (sig === barSig || down && bar.matches(':hover')) return; barSig = sig
    clear(bar).append(
      h('div.dkslot', d.show ? big('end', 'stop', 'End show', false, () => act('end'), {plain: true}) : h('div.dkstart', h('small', 'Start'), small('Twitch', () => act('start', 'twitch')), small('TikTok', () => act('start', 'tiktok')), small('Practice', () => act('start', 'practice')))),
        big('pause', d.paused ? 'play' : 'pause', d.paused ? 'Go on' : 'Pause', d.paused, () => act(d.paused ? 'resume' : 'pause'), {off: !d.show}),
        big('auto', 'star', 'Maya hosts', d.away, () => act('auto'), {off: !d.show, tip: 'She carries the show alone, without a word about it'}),
        big('afk', 'clock', d.away ? 'I’m back' : 'AFK', false, () => act('afk'), {off: !d.show, plain: true, tip: 'You leave, and she takes over'}),
      big('mute', d.mute ? 'mute' : 'sound', d.mute ? 'Maya is muted' : 'Mute Maya', d.mute, () => act('mute')),
        big('deafen', d.deaf ? 'micoff' : 'mic', d.deaf ? 'She stays out' : 'Talk to viewers', d.deaf, () => act('deafen'), {tip: 'She does not answer you until you switch back. “Stop” still works'}),
        big('robin', d.robin.muted ? 'micoff' : 'mic', !d.robin.known ? 'Your mic: OBS is off' : d.robin.muted ? 'You are muted' : 'Mute yourself', d.robin.muted, () => act('robin'), {off: !d.robin.known, tip: 'Your microphone in OBS. She still hears you'}),
        big('private', 'lock', 'Private', d.private, () => act('private'), {tip: 'Viewers do not hear you, and she answers here in writing'}),
      big('skip', 'right', 'Skip line', false, () => act('skip'), {plain: true}), big('clear', 'close', 'Empty the line', false, () => act('clear'), {plain: true, tip: 'Everything that waits is dropped. Gifts keep their thanks'}), big('emergency', 'warn', 'Emergency stop', false, () => act('emergency'), {plain: true, cls: 'stop'}))
  }

  /* ---- the parts ---- */
  const field = h('input.find', {type: 'text', maxlength: 200, placeholder: 'A subject for her next line', 'aria-label': 'A subject for her next line'})
  const topic = () => { if (field.value.trim() && act('topic', field.value.trim())) field.value = '' }
  field.addEventListener('keydown', e => { if (e.key === 'Enter') topic() })
  const lights = s => h('div.dklights', s.map(([t, on, bad]) => h('span', {class: on ? bad ? 'bad' : 'on' : ''}, h('i'), t)))
  for (const _ of [
    part('now', 'Right now', x => [
      h('div.dkstate', {class: x.state}, h('i'), h('b', x.hushed ? 'Silent after a stop' : x.mute && x.state === 'speaking' ? 'Muted' : STATE[x.state] || x.state), h('span', x.showname || 'No show is running')),
      lights([['Hosts alone', x.away], ['Paused', x.paused], ['Muted', x.mute], ['Stays out', x.deaf], ['Private', x.private], ['Twitch', x.twitch], ['TikTok ' + (x.tik === 'live' ? '' : x.tik === 'waiting' || x.tik === 'connecting' ? '(looking)' : ''), ['live', 'waiting', 'connecting'].includes(x.tik)], ['OBS', x.obs], ['On air', x.live, true], ['Recording', x.rec, true]]),
      x.quiet ? h('p.dkquiet', h('b', 'Why she is quiet '), x.quiet) : null,
      x.says ? line(h('em', 'Says'), x.says) : null, x.next ? line(h('em', 'Next'), x.next, 'Ready. It is said when there is a pause, unless something else comes first') : null,
      ...x.heard.map(r => line(h('em', 'You'), r.text, r.why)),
      x.fixed.length ? h('p.dkp', h('b', 'Last problems '), h('small.dkago', x.fixed.map(f => f.at + ' ' + f.what).join('. '))) : null,
      x.model ? h('p.dkp', h('small.dkago', 'Her brain: ' + x.model)) : null], {small: true}),
    part('draft', 'Look at it first', x => x.length ? x.map(r => { const t = h('textarea', {rows: 2, maxLength: 400, 'aria-label': 'Her line, you can change it'}); t.value = r.text; return h('div.dkdraft', h('small', 'To ' + (r.to || 'chat')), t, h('div.acts', small('Say it', () => { t.blur(); act('draft', {id: r.id, do: 'ok', text: t.value}) }, 'main'), small('Another one', () => { t.blur(); act('draft', {id: r.id, do: 'again'}) }), small('Skip', () => { t.blur(); act('draft', {id: r.id, do: 'skip'}) }))) }) : [h('p.sub', 'Her next line to the chat appears here before anybody hears it. You have 20 seconds. Without an answer it is dropped, only thanks for gifts are said.')], {small: true}),
    part('talk', 'Private talk', x => [h('p.sub', 'Viewers do not hear you through OBS, and nobody hears her. Nothing of this is kept: it is gone when you end it.'), ...x.map(r => h('p.dkp', {class: r.who === 'Maya' ? 'her' : ''}, h('b', r.who + ' '), r.text))], {small: true}),
    part('line', 'Who waits', x => [h('div.dkask', field, small('Bring it up', topic)), ...(x.length ? x.map(r => line(h('span.tag', r.rank), h('b', r.who), r.text, h('small.dkago', ago(r.waits)), small('First', () => act('first', r.id)), small('Skip', () => act('drop', r.id)))) : [h('p.sub', 'Nobody waits.')])], {small: true}),
    part('chat', 'Chat and gifts', x => [h('div.seg', [['all', 'All'], ['twitch', 'Twitch'], ['tiktok', 'TikTok'], ['gifts', 'Gifts']].map(([k, t]) => h('button', {type: 'button', 'aria-checked': String(where === k), role: 'radio', onclick: () => { where = k; draw() }}, t))),
      ...(x.length ? x.map(r => line(h('span.tag.dks', {class: r.state}, KIND[r.state] || r.state), h('b', r.who), [r.kind === 'chat' ? '' : r.kind, r.text].filter(Boolean).join(': ') + (r.why ? ' (' + r.why + ')' : ''), h('small.dkago', ago(r.ago)), r.text && ['chat', 'redeem'].includes(r.kind) ? small(r.state === 'answered' ? 'Again' : 'Answer', () => answer(r)) : null)) : [h('p.sub', 'Nothing yet. People who only join are not listed, and nobody is greeted for it.')])]),
    part('mic', 'How she hears you', x => [
      h('div.dkmics', {role: 'radiogroup', 'aria-label': 'How she hears you'}, MICS.map(([k, t, tip]) => h('button', {type: 'button', role: 'radio', 'aria-checked': String(x.mic === k), onclick: () => act('mic', k)}, h('b', t), h('small', tip)))),
      pair('When you talk into her line', x.finish ? 'She ends it and remembers what you said. A question comes after the sentence, her name or “no, wrong” at the next breath, “stop” at once' : 'She falls silent at once', h('div.seg', [['finish', 'She goes on'], ['stop', 'She stops']].map(([k, t]) => h('button', {type: 'button', role: 'radio', 'aria-checked': String(x.set.talkover === k), onclick: () => choose('talkover', k)}, t)))),
      x.can ? null : h('p.sub', 'The fast ears (RealtimeSTT) are on. They can not hear you while she speaks, so this only works with the usual ears.'),
      pair('How long she waits after your last word', 'Longer when your sentence sounds unfinished', slide('wait', 'How long she waits after your last word', 500, 2000, 50, v => (v / 1000).toFixed(2) + ' s')),
      pair('Quiet moments', 'How long it stays quiet before she starts something herself', slide('calm', 'Quiet moments', 40, 250, 10, v => v === 100 ? 'usual' : v < 100 ? 'shorter, ' + v + ' %' : 'longer, ' + v + ' %')),
      pair('I want to read her lines first', 'Only what she says to the chat, and only while this page is open', sw('I want to read her lines first', x.set.manual, () => choose('manual', !x.set.manual))),
      pair('Recap when I come back', 'Off: she says one short sentence, and you ask “what did I miss?”', sw('Recap when I come back', x.set.recap, () => choose('recap', !x.set.recap)))]),
    part('teach', 'Help her understand you', x => [
      h('p.sub', 'This is what she heard, the newest at the bottom. When something is wrong, press Fix and write what you really said. She remembers it from then on.'),
      h('div.dkscroll.dkend.dkheard', x.spoken.length ? x.spoken.map(r => {
        if (fixing !== r.id) return line(null, r.text, r.fixed ? 'Corrected' : '', small('Fix', () => { fixing = r.id; draw(); sections.teach.body.querySelector('input')?.focus() }))
        const f = h('input.find', {type: 'text', maxlength: 300, 'aria-label': 'What you really said'}); f.value = r.text
        const ok = () => { fixing = 0; f.blur(); act('teach', {id: r.id, text: f.value}); draw() }
        f.addEventListener('keydown', e => { if (e.key === 'Enter') ok(); if (e.key === 'Escape') { e.stopPropagation(); fixing = 0; f.blur(); draw() } })
        return h('div.dkask', f, small('Save', ok, 'main'), small('Cancel', () => { fixing = 0; f.blur(); draw() }))
      }) : h('p.sub', 'Nothing heard yet. Say something to her.')),
      h('p.dkp.dktop2', h('b', 'What you taught her')),
      h('div.dkscroll.dktaught', x.taught.length ? x.taught.map(r => line(null, '“' + r.was + '” means “' + r.right + '”', '', small('Forget', () => act('unteach', r.was)))) : h('p.sub', 'Nothing yet.')),
      h('p.sub', 'Her hearing right now: ' + x.ears + '. To find the one that fits your voice best, close her and open Understand My Voice.bat in the Maya-5.0 folder.')]),
    part('play', 'Games and songs', x => {
      const ask = (t, say, cls = '', off = false) => { const e = small(t, () => say && order(say()), cls); e.disabled = off; return e }
      const box = (k, label, tip) => { const f = h('input.find', {type: 'text', maxlength: 60, placeholder: tip, 'aria-label': label, 'data-k': k, oninput: () => { words[k] = f.value }}); f.value = words[k] || ''; f.addEventListener('keydown', e => { if (e.key === 'Enter') f.nextElementSibling?.click() }); return f }
      const get = k => str(words[k], 60).replace(/[.!?"<>]+/g, ' ').trim(), take = (k, f) => () => { const t = get(k); words[k] = ''; setTimeout(() => { for (const i of sections.play.body.querySelectorAll('input')) i.value = words[i.dataset.k] || '' }, 0); return t && f(t) }, off = !x.on, no = !x.on
      return [
        h('p.dkp', h('b', 'Games'), ' ', h('small.dkago', x.on ? x.game ? 'One is running' : 'Viewers play by commenting' : 'On TikTok and in the simulator')),
        h('div.dkplay', ask('Quiz', () => 'start quiz', '', off), ask('Guess the word', () => 'start word game', '', off), ask('Boss fight', () => 'start boss fight', '', off), ask('Battle', () => 'battle', '', off), ask('Surprise me', () => 'start a game', '', off), ask('Stop the game', () => 'stop the game', 'danger', no)),
        h('div.dkask.dktop2', box('battle', 'Your own battle', 'Your own battle: cats or dogs'), ask('Start', take('battle', t => { const m = /^(.+?)\s+(?:or|vs\.?|against|eller)\s+(.+)$/i.exec(t); if (!m) { told('Write two things with “or” between them, like: cats or dogs.'); words.battle = t; return '' } return 'battle ' + m[1] + ' or ' + m[2] }), '', off)),
        h('p.dkp.dktop2', h('b', 'On the screen')),
        h('div.dkplay', ask('Top gifters', () => 'show top gifters', '', no), ask('Goal: followers', () => { const n = parseInt(get('goal')); return 'set a goal of ' + (n > 0 ? n : 25) + ' followers' }, '', no), ask('Goal: likes', () => { const n = parseInt(get('goal')); return 'set a goal of ' + (n > 0 ? n : 5000) + ' likes' }, '', no), ask('No goal', () => 'remove the goal', '', no)),
        h('div.dkask.dktop2', box('goal', 'How many for the goal', 'How many for the goal, for example 50')),
        h('p.dkp.dktop2', h('b', 'Songs')),
        h('div.dkplay', ask('Sing a song', () => 'sing a song', 'main'), ask('Her newest song', () => 'sing your new song'), ask('Which songs?', () => 'which songs do you know'), h('button.btn.small.danger', {type: 'button', onclick: () => act('skip')}, 'Stop singing')),
        h('div.dkask.dktop2', box('song', 'A song by name', 'A song by name: Pixel Purr'), ask('Sing it', take('song', t => 'sing ' + t))),
        h('div.dkask', box('write', 'A new song about', 'A new song about: pizza'), ask('Write it', take('write', t => 'write a song about ' + t)))]
    }),
    part('obs', 'OBS', x => x.on ? [
      x.scenes.length ? h('div.dkscenes', x.scenes.map(s => h('button', {type: 'button', 'aria-pressed': String(s === x.scene), onclick: () => act('scene', s)}, s))) : null,
      ...x.sounds.map(r => pair(r.name, r.muted ? 'Viewers do not hear it' : 'Viewers hear it', sw(r.name, !r.muted, () => act('sound', {name: r.name, muted: !r.muted})))),
      x.frames.fps !== undefined ? h('p.sub', x.frames.fps + ' pictures a second · ' + x.frames.late + ' late · ' + x.frames.dropped + ' of ' + x.frames.total + ' dropped on the way to the stream') : null,
      pair('Scene for AFK', 'It comes when you leave and goes when you are back', (() => { const s = h('select', {'aria-label': 'Scene for AFK', onchange: () => { choose('afkscene', s.value); s.blur() }}, h('option', {value: ''}, 'Change nothing'), x.scenes.map(n => h('option', {value: n}, n))); s.value = x.scenes.includes(x.afk) ? x.afk : ''; return h('div.pick', s, icon('down', 14)) })())] : [h('p.sub', 'OBS is not connected. Open it, and I find it within some seconds. Sound and scenes in TikTok LIVE Studio can only be changed there.')]),
    part('face', 'Her face', x => [h('p.sub', 'The face shows in VTube Studio. With “Hear it” she says one line with it, but not while viewers could hear it.'), h('div.dkfaces', x.map(f => h('span', small(FACE[f] || f, () => act('face', f)), h('button.dkear', {type: 'button', 'aria-label': 'Hear ' + (FACE[f] || f), title: 'Hear it', onclick: () => act('hear', f)}, icon('sound', 15)))))]),
    part('speed', 'How fast she is', x => {
      const t = (k, name, sub) => h('div.dkn', h('small', name), h('b', x.clock[k] ? x.clock[k].last + ' s' : '–'), h('small', x.clock[k] ? 'usually ' + x.clock[k].middle + ' s' : sub))
      const n = (name, v, sub = '') => h('div.dkn', h('small', name), h('b', v), h('small', sub))
      return [h('div.dknums', t('hear', 'Writing down your words', 'not measured yet'), t('token', 'Her first word is thought', 'not measured yet'), t('sound', 'You hear her', 'not measured yet'), t('whole', 'The whole answer', 'not measured yet'),
        n('Messages', String(x.counts.received || 0), (x.counts.answered || 0) + ' answered, ' + (x.counts.skipped || 0) + ' not'), n('Waiting', String(x.waits)), n('Longest silence', x.silence ? x.silence + ' s' : '–', 'in this show'),
        x.pc.cpu !== undefined ? n('Processor', Math.round(x.pc.cpu) + ' %') : null, x.pc.ram !== undefined ? n('Memory', Math.round(x.pc.ram) + ' %') : null, x.pc.vram !== undefined ? n('Graphics memory', x.pc.vram.toFixed(1) + ' GB', x.pc.vram_total ? 'of ' + x.pc.vram_total.toFixed(0) : '') : null)]
    }),
    part('keys', 'Keys', x => [
      pair('Talk key', catching === 'talk' ? 'Press the key you want, or a side button of your mouse. Esc changes nothing' : x.told || 'Press it once and talk. It always works', h('span.mb', h('button.dkkey', {type: 'button', 'aria-label': 'Talk key', class: catching === 'talk' ? 'wait' : '', onclick: () => { catching = catching === 'talk' ? '' : 'talk'; draw() }}, catching === 'talk' ? 'Press a key…' : x.talk[0] && !/^Mouse/.test(x.talk[0]) ? x.talk[0] : 'None'),
        x.talk[0] === 'Caps Lock' ? null : small('Back to Caps Lock', () => { catching = ''; choose('talk', 'caps_lock') }))),
      pair('Talk button on the mouse', 'The two buttons at the side', h('div.seg', [['Mouse4', 'Mouse 4'], ['Mouse5', 'Mouse 5'], ['none', 'None']].map(([k, t]) => h('button', {type: 'button', role: 'radio', 'aria-checked': String(x.mouse === k), onclick: () => choose('talkmouse', k)}, t)))),
      pair('When they work', x.on ? 'They work right now' : 'They are asleep, so other programs can use them', h('div.seg', [['show', 'During a show'], ['always', 'Always'], ['off', 'Never']].map(([k, t]) => h('button', {type: 'button', role: 'radio', 'aria-checked': String(x.when === k), onclick: () => choose('when', k)}, t)))),
      ...Object.entries(KEYN).map(([k, t]) => pair(t, x.clash[k] ? 'OBS uses this key for “' + x.clash[k] + '”, so I leave it alone. Choose another one' : x.taken.includes(k) ? 'Another program holds this key. Choose another one' : '', h('span.mb', h('button.dkkey', {type: 'button', 'aria-label': 'Key for ' + t, class: catching === k ? 'wait' : '', onclick: () => { catching = catching === k ? '' : k; draw() }}, catching === k ? 'Press a key…' : x.keys[k] || 'None'), x.keys[k] ? small('Remove', () => { catching = ''; choose('keys', {[k]: ''}) }) : null))),
      h('p.sub', 'Your safety keys (Ctrl+Alt+F9, F10 and F12) stay as they are and always work.')])
  ]);
  addEventListener('keydown', e => {
    if (!catching || store.get('page') !== 'desk') return
    e.preventDefault(); e.stopPropagation()
    if (e.key === 'Escape') { catching = ''; return draw() }
    if (catching === 'talk') {
      if (['ControlLeft', 'AltLeft', 'AltRight', 'ShiftLeft', 'MetaLeft', 'MetaRight'].includes(e.code)) return        // hold one of them and press another key
      const c = e.code, side = {ControlRight: [163, 'Right Ctrl'], ShiftRight: [161, 'Right Shift']}[c]
      const plain = c.replace(/^(Key|Digit|Arrow)/, '').replace(/^Numpad/, 'Num ').replace(/([a-z])([A-Z])/g, '$1 $2'), sign = /^(Backquote|Backslash|Bracket|Semicolon|Quote|Comma|Period|Slash|Minus|Equal|Intl)/.test(c) && /^[^:<>]$/.test(e.key) ? e.key.toUpperCase() : plain || 'Key ' + e.keyCode
      const mods = side ? 0 : (e.altKey ? 1 : 0) + (e.ctrlKey ? 2 : 0) + (e.shiftKey ? 4 : 0), name = side ? side[1] : [mods & 2 && 'Ctrl', mods & 1 && 'Alt', mods & 4 && 'Shift', sign].filter(Boolean).join('+')
      catching = ''; talkSaid = ''; waitSaid = true; choose('talk', c === 'CapsLock' ? 'caps_lock' : 'key:' + mods + ':' + (side ? side[0] : e.keyCode) + ':' + name.slice(0, 24)); return draw()
    }
    if (['Control', 'Alt', 'Shift', 'Meta', 'AltGraph'].includes(e.key)) return
    const c = e.code, k = /^F\d+$/.test(c) ? c : /^Key[A-Z]$/.test(c) ? c[3] : /^Digit\d$/.test(c) ? c[5] : /^Numpad\d$/.test(c) ? 'Num' + c[6] : ''
    const name = catching; catching = ''
    if (k) choose('keys', {[name]: [e.ctrlKey && 'Ctrl', e.altKey && 'Alt', e.shiftKey && 'Shift', k].filter(Boolean).join('+')}); else told('That key does not work here.')
    draw()
  }, true)

  addEventListener('mousedown', e => { if (catching !== 'talk' || e.button < 3) return; e.preventDefault(); catching = ''; talkSaid = ''; waitSaid = true; choose('talkmouse', e.button === 3 ? 'Mouse4' : 'Mouse5'); draw() }, true)
  for (const k of ['mouseup', 'auxclick']) addEventListener(k, e => { if (e.button > 2 && store.get('page') === 'desk') e.preventDefault() }, true)        // a side button must not leave the page
  const told = t => { if (waitSaid) { waitSaid = false; talkSaid = str(t, 200); if (d) setTimeout(draw, 0) } said = str(t, 400); clearTimeout(saidT); note.textContent = said; note.classList.add('on'); saidT = setTimeout(() => note.classList.remove('on'), 6000) }
  function draw() {
    if (!d) return
    drawBar()
    const tik = d.tiktok
    show('now', {state: d.state, showname: d.showname, hushed: d.hushed, mute: d.mute, away: d.away, paused: d.paused, deaf: d.deaf, private: d.private, twitch: d.twitch, tik, obs: d.obs.on, live: d.obs.live, rec: d.obs.recording, says: d.says, next: d.next, heard: d.robinsaid.slice(0, 3).map(r => ({text: r.text, why: r.why})), quiet: !d.show || d.state === 'speaking' || !d.quiet ? '' : d.quiet.why && d.quiet.since > 6 ? d.quiet.why : d.silence > 45 ? 'She looks for something good to say. Nothing is in the way.' : '', fixed: d.quiet?.last || [], model: d.quiet?.model || ''})
    sections.draft.el.hidden = !d.set.manual; sections.talk.el.hidden = !d.private
    const ids = d.drafts.map(r => [r.id, r.text]); if (JSON.stringify(ids) !== sections.draft.ids) { sections.draft.ids = JSON.stringify(ids); sections.draft.sig = null; if (!ids.length) document.activeElement?.closest?.('.dk-draft') && document.activeElement.blur(); show('draft', d.drafts, ids.length ? 'now' : '') }
    show('talk', d.talk)
    show('line', d.line, d.line.length ? String(d.line.length) : '')
    show('chat', d.trail.filter(r => where === 'all' || where === 'gifts' ? where === 'all' || !['chat', 'redeem'].includes(r.kind) : where === 'tiktok' ? r.where === 'tiktok' : ['cohost', 'twitch'].includes(r.where)).slice(0, 25).map(r => ({...r, ago: r.ago < 60 ? Math.floor(r.ago / 5) * 5 : r.ago})))
    sections.chat.was !== where && (sections.chat.was = where, sections.chat.sig = null)
    show('mic', {mic: d.mic, set: d.set, finish: d.set.talkover === 'finish', can: d.can.finish})
    show('teach', {spoken: (d.spoken || []), taught: d.taught || [], ears: d.ears || '', fixing})
    show('play', {on: !!(tk.on || tk.testing) || d.show === 'tiktok', game: !!tk.game})
    show('obs', {...d.obs, afk: d.set.afkscene})
    show('face', d.faces)
    show('speed', {clock: d.clock, counts: d.counts, silence: d.silence, pc: Object.fromEntries(Object.entries(d.pc).map(([k, v]) => [k, Math.round(v * 10) / 10])), waits: d.line.length})
    show('keys', {keys: d.set.keys, when: d.set.when, on: d.keys.on, taken: d.keys.taken, clash: d.keys.clash || {}, talk: d.keys.talk || [], mouse: d.set.talkmouse, catching, told: talkSaid})
  }
  // Each box has one place. Only the width of the window changes the number of columns, never what stands in a box
  const ROOMS = {3: [['now', 'draft', 'talk', 'line', 'chat'], ['mic', 'teach'], ['play', 'obs', 'face', 'speed', 'keys']], 2: [['now', 'draft', 'talk', 'line', 'chat', 'obs'], ['play', 'mic', 'teach', 'face', 'speed', 'keys']], 1: [['now', 'draft', 'talk', 'line', 'play', 'mic', 'teach', 'chat', 'obs', 'face', 'speed', 'keys']]}
  const grid = h('div.dkgrid')
  let many = 0
  const arrange = () => { const w = grid.clientWidth, n = store.get('desksmall') || w && w < 800 ? 1 : w && w < 1180 ? 2 : 3; if (n === many) return; many = n; clear(grid).append(...ROOMS[n].map(c => h('div.dkcol', c.map(k => sections[k].el)))) }
  new ResizeObserver(arrange).observe(grid); arrange()
  const tiny = btn('', {class: 'small', on: () => store.flip('desksmall')})
  const el = page('Maya Studio', 'Only you see this page. Nothing on it goes to the stream.', h('div.dktop', bar, note, tiny), grid)
  el.classList.add('deskpage')
  store.on('desksmall', v => { arrange(); el.classList.toggle('tiny', v); tiny.lastChild ? tiny.lastChild.textContent = v ? 'Show everything' : 'Small view' : tiny.append(h('span', v ? 'Show everything' : 'Small view')) })
  link.on('tiktok', x => { if (x && typeof x === 'object') { tk = {...tk, ...x}; if (d && el.isConnected) draw() } })
  link.on('desk', x => { if (x && typeof x === 'object' && x.set) { d = x; if (el.isConnected) draw() } }).on('deskSaid', t => told(t))
    .on('online', on => { el.classList.toggle('gone', !on); if (on && el.isConnected) act('watch', true) }).on('hello', () => { if (el.isConnected) act('watch', true) })
  return {el, open: () => { act('watch', true); setTimeout(draw, 0) }, left: () => { catching = ''; act('watch', false) }}
}
