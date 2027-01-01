// Turns messages that Maya's program already sends, or that CONNECT.md asks for, into page data.
// A missing field stays missing. The pages then say "not known yet".
import {isNum, asText, freeMemory} from './rules.js'

const SAFE_MARKS = new Set([
  'Audience laughter', 'Raid', 'Personal best', 'Victory', 'Defeat',
  'Race finished', 'Lap time', 'Game over', 'Checkpoint'
])

export function emptyState() {
  return {
    hello: null,
    output: null,
    studio: null,
    stats: null,
    mode: null,
    streamCheck: null,
    provider: null,
    performance: null,
    voice: null
  }
}

export function takePage(state, kind, data) {
  if (!state || typeof state !== 'object') return state
  if (kind === 'hello' && data && typeof data === 'object') state.hello = data
  else if (kind === 'output') state.output = !!data
  else if (kind === 'studio' && data && typeof data === 'object' && !data.error) state.studio = data
  else if (kind === 'stats' && data && typeof data === 'object') state.stats = data
  else if (kind === 'mode' && data && typeof data === 'object') state.mode = data
  else if (kind === 'streamCheck' && data && typeof data === 'object' && data.rows) state.streamCheck = data
  else if (kind === 'provider' && data && typeof data === 'object') state.provider = data
  else if (kind === 'performance' && data && typeof data === 'object') state.performance = data
  else if (kind === 'voice' && data && typeof data === 'object') state.voice = data
  else if (kind === 'mic' && state.hello && typeof data === 'boolean') state.hello = {...state.hello, mic: data}
  return state
}

function streamingOf(state) {
  const mode = state.mode || (state.hello && state.hello.mode)
  if (mode && typeof mode === 'object') return !!(mode.streaming || mode.hide)
  return false
}

export function voiceData(state) {
  const hello = state.hello || {}
  const studio = state.studio || {}
  const voice = state.voice || {}
  const provider = state.provider || {}
  const delivery = studio.levels && isNum(studio.levels.delivery) ? studio.levels.delivery : null
  let voiceOn = null
  if (typeof state.output === 'boolean') voiceOn = state.output
  else if (typeof hello.sound === 'boolean') voiceOn = hello.sound

  let voiceName = knownName(voice.name)
  if (!voiceName && knownName(provider.local)) voiceName = knownName(provider.local)

  return {
    demo: false,
    voiceName: voiceName || null,
    voices: Array.isArray(voice.voices) ? voice.voices.map(v => asText(v, 40)).filter(Boolean) : null,
    speed: isNum(voice.speed) ? voice.speed : delivery,
    volume: isNum(voice.volume) ? voice.volume : null,
    voiceOn,
    status: knownName(voice.status) || ''
  }
}

function knownName(value) {
  const t = asText(value, 80).trim()
  return t || ''
}

function markMoment(raw, index) {
  if (raw && typeof raw === 'object') {
    return {
      id: asText(raw.id, 40) || String(index),
      time: asText(raw.time, 20),
      text: asText(raw.text, 240),
      public: raw.public === true,
      private: raw.private === true
    }
  }
  const line = asText(raw, 240)
  const m = /^(\d{2}:\d{2}:\d{2})\s+(.*)$/.exec(line)
  const time = m ? m[1] : ''
  const text = m ? m[2] : line
  return {
    id: String(index),
    time,
    text,
    public: SAFE_MARKS.has(text),
    private: false
  }
}

export function highlightsData(state) {
  const studio = state.studio || {}
  const extra = state.performance && Array.isArray(state.performance.moments) ? state.performance.moments : null
  const marks = extra || (Array.isArray(studio.marks) ? studio.marks : null)
  return {
    demo: false,
    streaming: streamingOf(state),
    moments: marks ? marks.map(markMoment) : null,
    markersOn: studio.options && typeof studio.options.markers === 'boolean' ? studio.options.markers : null
  }
}

function metric(src, key) {
  if (!src || typeof src !== 'object') return null
  const item = src[key]
  if (item && typeof item === 'object') return item
  if (isNum(item) || (typeof item === 'string' && item.trim())) return {value: item}
  return null
}

export function performanceData(state) {
  const stats = state.stats || {}
  const sent = state.performance || {}
  const used = isNum(sent.vram) ? sent.vram : (isNum(stats.vram) ? stats.vram : null)
  const total = isNum(sent.vram_total) ? sent.vram_total : (isNum(stats.vram_total) ? stats.vram_total : null)
  const free = isNum(sent.freeGraphicsMemory) ? sent.freeGraphicsMemory : freeMemory(used, total)

  const graphics = metric(sent, 'graphicsMemory') || (isNum(used) || isNum(total) ? {
    used, total, free,
    value: isNum(used) && isNum(total) ? used.toFixed(1) + ' of ' + total.toFixed(0) + ' GB used' : null
  } : null)

  return {
    demo: false,
    graphicsMemory: graphics,
    freeGraphicsMemory: isNum(free) ? {value: free, unit: 'GB'} : (metric(sent, 'freeGraphicsMemory')),
    answerTime: metric(sent, 'answerTime'),
    longestSilence: metric(sent, 'longestSilence'),
    droppedFrames: metric(sent, 'droppedFrames'),
    errors: metric(sent, 'errors'),
    secondVoiceFits: typeof sent.secondVoiceFits === 'boolean' ? sent.secondVoiceFits : null,
    secondVoiceHint: knownName(sent.secondVoiceHint) || null
  }
}

export function voiceActions(link) {
  if (!link || typeof link.send !== 'function') return {}
  return {
    setVoiceOn: on => link.send('outputSet', !!on),
    setSpeed: value => link.send('studio', {delivery: Math.round(value)}),
    test: () => link.send('testVoice'),
    stop: () => link.send('interrupt')
  }
}

export function highlightsActions(link) {
  if (!link || typeof link.send !== 'function') return {}
  return {
    refresh: () => link.send('studio'),
    clear: () => link.send('studio', {clear: true})
  }
}
