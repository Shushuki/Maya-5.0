// Shared rules for the three pages. No invented numbers, no HTML from text, no private lines.
export const UNKNOWN = 'not known yet'

export function asText(value, n = 400) {
  if (value === null || value === undefined) return ''
  return String(value).slice(0, n)
}

export function isNum(value) {
  return typeof value === 'number' && Number.isFinite(value)
}

export function knownText(value, n = 400) {
  const t = asText(value, n).trim()
  return t
}

export function showNumber(value, format) {
  if (!isNum(value)) return UNKNOWN
  return format ? format(value) : String(value)
}

export function levelOf(level) {
  const raw = asText(level).toLowerCase()
  return raw === 'green' || raw === 'yellow' || raw === 'red' ? raw : ''
}

export function hasAction(actions, name) {
  return !!(actions && typeof actions[name] === 'function')
}

/** Moments the page may show. Private is never shown. While live, only public: true. */
export function visibleMoments(moments, {streaming = false} = {}) {
  if (!Array.isArray(moments)) return []
  const out = []
  for (const m of moments) {
    if (!m || typeof m !== 'object') continue
    if (m.private === true) continue
    if (streaming && m.public !== true) continue
    out.push(m)
  }
  return out
}

export function matchesFilter(moment, filter) {
  const needle = asText(filter).trim().toLowerCase()
  if (!needle) return true
  const hay = (asText(moment && moment.time) + ' ' + asText(moment && moment.text)).toLowerCase()
  return hay.indexOf(needle) !== -1
}

/** Free graphics memory, only when both used and total came from the program. */
export function freeMemory(used, total) {
  if (!isNum(used) || !isNum(total)) return null
  return Math.round((total - used) * 10) / 10
}

export function focusKey(element) {
  const active = document.activeElement
  if (!active || !element.contains(active)) return null
  return active.getAttribute('aria-label') || active.id || null
}

export function restoreFocus(element, key) {
  if (!key) return
  const again = element.querySelector('[aria-label="' + CSS.escape(key) + '"]') || element.querySelector('#' + CSS.escape(key))
  if (again && typeof again.focus === 'function') again.focus()
}
