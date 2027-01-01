// Highlights page. Private moments never appear. While live, only moments marked public.
import {h, clear, page, card, btn, icon} from '../ui/kit.js'
import {hasAction, knownText, visibleMoments, matchesFilter, focusKey, restoreFocus} from './rules.js'

const held = new WeakMap()

export function start(element, data, actions) {
  if (!element) return
  data = data && typeof data === 'object' ? data : {}
  actions = actions && typeof actions === 'object' ? actions : {}

  const state = held.get(element) || {filter: ''}
  held.set(element, state)

  const keepFilter = document.activeElement && element.contains(document.activeElement) && document.activeElement.id === 'maya-highlights-filter'
  const caret = keepFilter ? document.activeElement.selectionStart : null
  const keep = keepFilter ? null : focusKey(element)

  clear(element)

  const streaming = !!data.streaming
  const raw = data.moments
  const moments = raw == null ? null : visibleMoments(raw, {streaming})
  const shown = moments ? moments.filter(m => matchesFilter(m, state.filter)) : []

  const kids = []
  if (data.demo) kids.push(h('p', h('span.tag.sim', 'DEMO')))
  if (streaming) kids.push(h('p', h('span.tag.warn', 'Live: only what viewers could see or hear')))

  const filter = h('input.find', {
    id: 'maya-highlights-filter',
    type: 'search',
    value: state.filter,
    placeholder: 'A time or a word',
    'aria-label': 'Filter highlights',
    autocomplete: 'off',
    oninput: () => {
      state.filter = filter.value
      start(element, data, actions)
    }
  })

  const headRight = h('div.acts')
  if (hasAction(actions, 'refresh')) headRight.append(btn('Refresh', {class: 'small', on: () => actions.refresh()}))
  if (hasAction(actions, 'clear') && moments && moments.length) headRight.append(btn('Clear', {class: 'small', on: () => actions.clear()}))

  const list = h('div.hl-list')
  if (raw == null) {
    list.append(h('p.sub', 'The list is not known yet.'))
  } else if (!moments.length) {
    list.append(h('div.empty', icon('star', 24), h('b', streaming ? 'Nothing public to show' : 'No moments yet'),
      h('p', streaming ? 'While you are live, this page shows only moments viewers could also see or hear.' : 'Marked moments of the show will appear here.')))
  } else if (!shown.length) {
    list.append(h('p.sub', 'No moments match this filter.'))
  } else {
    for (const moment of shown) {
      const time = knownText(moment.time, 20) || 'No time'
      const text = knownText(moment.text, 240) || 'No text'
      const buttons = h('div.acts')
      if (hasAction(actions, 'copyTime')) {
        buttons.append(btn('Copy time', {class: 'small', icon: 'copy', on: () => actions.copyTime(moment)}))
      }
      if (hasAction(actions, 'remove')) {
        buttons.append(btn('Remove from list', {class: 'small', on: () => actions.remove(moment)}))
      }
      list.append(h('article.hl-item',
        h('time', time),
        h('p', text),
        buttons.childNodes.length ? buttons : null
      ))
    }
  }

  kids.push(card('Moments', {
    sub: data.markersOn === false ? 'Markers are off. The program is not keeping new moments.' : 'Local time. Private things are never on this page.',
    right: headRight.childNodes.length ? headRight : null
  }, h('label.lab2', {for: 'maya-highlights-filter'}, 'Filter'), filter, list))

  const status = knownText(data.status, 200)
  if (status) kids.push(h('p.sub', {role: 'status'}, status))

  element.append(page('Highlights', 'Moments from the show, with a time and a short text.', ...kids))

  if (keepFilter) {
    const again = element.querySelector('#maya-highlights-filter')
    if (again) {
      again.focus()
      if (caret !== null && again.setSelectionRange) again.setSelectionRange(caret, caret)
    }
  } else restoreFocus(element, keep)
}

export const MayaHighlights = {start}
