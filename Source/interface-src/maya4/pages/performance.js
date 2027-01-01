// Performance page. Every number must come from the program. Else the page says "not known yet".
import {h, clear, page, card, row} from '../ui/kit.js'
import {UNKNOWN, isNum, levelOf, knownText, freeMemory} from './rules.js'

const WORD = {green: 'Fine', yellow: 'Take a look', red: 'Fix first', '': UNKNOWN}

function reading(item) {
  if (item == null) return {value: null, text: '', level: '', sentence: ''}
  if (typeof item === 'number' || typeof item === 'string') {
    return {value: item, text: String(item), level: '', sentence: ''}
  }
  if (typeof item !== 'object') return {value: null, text: '', level: '', sentence: ''}
  let value = null
  let text = ''
  if (isNum(item.value)) {
    value = item.value
    text = knownText(item.unit, 12) ? (String(item.value) + ' ' + knownText(item.unit, 12)) : String(item.value)
  } else if (knownText(item.value, 80)) {
    text = knownText(item.value, 80)
  } else if (isNum(item.used) && isNum(item.total)) {
    value = item.used
    text = item.used.toFixed(1) + ' of ' + item.total.toFixed(0) + ' GB used'
  }
  return {
    value,
    text,
    level: levelOf(item.level),
    sentence: knownText(item.sentence, 200)
  }
}

function metricCard(title, item, fallbackSentence) {
  const got = reading(item)
  const known = !!got.text
  const level = known ? got.level : ''
  return h('section.card.perf1', {'aria-label': title},
    h('header', h('h2', title), known && level ? h('span.tag', {class: level === 'green' ? 'ok' : level === 'yellow' ? 'warn' : ''}, WORD[level]) : null),
    h('p.perf-value', known ? got.text : UNKNOWN),
    h('p.sub', got.sentence || (known ? fallbackSentence : 'The program has not sent this reading.'))
  )
}

export function start(element, data, actions) {
  if (!element) return
  data = data && typeof data === 'object' ? data : {}
  clear(element)

  const kids = []
  if (data.demo) kids.push(h('p', h('span.tag.sim', 'DEMO')))

  const gfx = data.graphicsMemory
  let freeItem = data.freeGraphicsMemory
  if (freeItem == null && gfx && typeof gfx === 'object') {
    const free = isNum(gfx.free) ? gfx.free : freeMemory(gfx.used, gfx.total)
    if (isNum(free)) freeItem = {value: free, unit: 'GB', level: gfx.level, sentence: gfx.freeSentence}
  }

  kids.push(h('div.perf-grid',
    metricCard('Graphics memory', gfx, 'How much of the graphics card is in use.'),
    metricCard('Free graphics memory', freeItem, 'How much of the graphics card is still free.'),
    metricCard('Answer time', data.answerTime, 'How long a recent answer took.'),
    metricCard('Longest silence', data.longestSilence, 'The longest quiet stretch of this show.'),
    metricCard('Dropped frames', data.droppedFrames, 'Frames the picture did not keep up with.'),
    metricCard('Errors', data.errors, 'Errors the program counted.')
  ))

  let hint = knownText(data.secondVoiceHint, 240)
  if (!hint) {
    if (data.secondVoiceFits === true) hint = 'A second voice fits in the free graphics memory.'
    else if (data.secondVoiceFits === false) hint = 'A second voice does not fit. Stay on the normal voice, or free some graphics memory.'
    else hint = UNKNOWN
  }
  kids.push(card('Second voice', {sub: 'A simple hint, only when the program can tell.'},
    row('Does a second voice fit?', hint, null, {icon: data.secondVoiceFits === false ? 'warn' : 'sound'})
  ))

  const status = knownText(data.status, 200)
  if (status) kids.push(h('p.sub', {role: 'status'}, status))

  element.append(page('Performance', 'Readings from this PC. A missing reading is not filled in.', ...kids))
}

export const MayaPerformance = {start}
