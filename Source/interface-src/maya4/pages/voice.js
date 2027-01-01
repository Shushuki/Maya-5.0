// Voice page for Maya's window. Data comes from the host. A missing number is "not known yet".
import {h, clear, page, card, row, btn, icon} from '../ui/kit.js'
import {UNKNOWN, isNum, hasAction, knownText, focusKey, restoreFocus} from './rules.js'

function slide(label, value, min, max, step, say, onChange) {
  const out = h('output')
  const r = h('input', {
    type: 'range', min, max, step, 'aria-label': label,
    disabled: !(onChange && isNum(value))
  })
  const paint = v => {
    r.value = String(v)
    r.style.setProperty('--p', ((v - min) / (max - min) * 100) + '%')
    out.textContent = say(v)
  }
  if (isNum(value)) paint(value)
  else {
    r.value = String(min)
    r.style.setProperty('--p', '0%')
    out.textContent = UNKNOWN
  }
  if (onChange && isNum(value)) {
    r.addEventListener('input', () => {
      const v = +r.value
      r.style.setProperty('--p', ((v - min) / (max - min) * 100) + '%')
      out.textContent = say(v)
    })
    r.addEventListener('change', () => onChange(+r.value))
  }
  return h('div.slide', r, out)
}

export function start(element, data, actions) {
  if (!element) return
  data = data && typeof data === 'object' ? data : {}
  actions = actions && typeof actions === 'object' ? actions : {}
  const keep = focusKey(element)
  clear(element)

  const name = knownText(data.voiceName, 80)
  const voices = Array.isArray(data.voices) ? data.voices.map(v => knownText(v, 40)).filter(Boolean) : []
  const speed = isNum(data.speed) ? data.speed : null
  const volume = isNum(data.volume) ? data.volume : null
  const voiceOn = typeof data.voiceOn === 'boolean' ? data.voiceOn : null

  const kids = []
  if (data.demo) kids.push(h('p', h('span.tag.sim', 'DEMO')))

  const voiceCtl = []
  if (hasAction(actions, 'setVoice') && voices.length) {
    const sel = h('select', {
      'aria-label': 'Choose a voice',
      onchange: () => actions.setVoice(sel.value)
    }, voices.map(v => h('option', {value: v, selected: v === name}, v)))
    if (name && !voices.includes(name)) sel.prepend(h('option', {value: name, selected: true}, name))
    voiceCtl.push(h('div.pick', sel, icon('down', 14)))
  }

  kids.push(card('Which voice is on', {sub: 'The name comes from the program. If it has not sent one, this page does not guess.'},
    row('Voice', name || UNKNOWN, voiceCtl[0] || null, {icon: 'sound'}),
    row('Voice output', voiceOn === null ? UNKNOWN : (voiceOn ? 'On' : 'Off'),
      hasAction(actions, 'setVoiceOn') && voiceOn !== null
        ? h('button.sw', {
          type: 'button', role: 'switch', 'aria-label': 'Voice output',
          'aria-checked': String(voiceOn),
          onclick: () => actions.setVoiceOn(!voiceOn)
        }, h('i'))
        : null,
      {icon: voiceOn === false ? 'mute' : 'sound'})
  ))

  kids.push(card('Speed and volume', {sub: 'A slider appears only when the program has sent the number and the host can change it.'},
    row('Speed', speed === null ? UNKNOWN : 'Kokoro pace, 50 is the original speed',
      speed === null ? null : slide('Speed', speed, 0, 100, 1, v => String(Math.round(v)), hasAction(actions, 'setSpeed') ? actions.setSpeed : null),
      {icon: 'sliders'}),
    row('Volume', volume === null ? UNKNOWN : 'How loud her voice is',
      volume === null ? null : slide('Volume', volume, 0, 100, 1, v => Math.round(v) + ' %', hasAction(actions, 'setVolume') ? actions.setVolume : null),
      {icon: 'sound'})
  ))

  const acts = h('div.acts')
  if (hasAction(actions, 'test')) acts.append(btn('Test', {class: 'main', icon: 'play', on: () => actions.test()}))
  if (hasAction(actions, 'stop')) acts.append(btn('Stop', {class: 'stop', icon: 'stop', on: () => actions.stop()}))
  if (acts.childNodes.length) {
    kids.push(card('Try the voice', {sub: 'Test speaks one short line. Stop ends what she is saying now.'}, acts))
  }

  const status = knownText(data.status, 200)
  if (status) kids.push(h('p.sub', {role: 'status'}, status))

  element.append(page('Voice', 'Which voice is on, how fast it is, and how loud it is.', ...kids))
  restoreFocus(element, keep)
}

export const MayaVoice = {start}
