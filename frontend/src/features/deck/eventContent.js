// What an event of a calendar is drawn with inside FullCalendar's grids: the small tag of its book in front of its time and title. An event with no tag (a day of
// a task) gets `true`, which is how FullCalendar is told to draw it as it would (an `undefined` draws nothing). Called by `WeekGrid.jsx` and `MonthGrid.jsx` as their `eventContent`.

const TAG_CLASS = 'deck-tag deck-event-tag'

const textNode = (className, text) => {
  const node = document.createElement('span')
  node.className = className
  node.textContent = text
  node.title = text
  return node
}

/**
 * @param {{ event: { title: string, extendedProps: { tag?: string } }, timeText?: string }} arg what FullCalendar gives for an event
 * @returns {{ domNodes: HTMLElement[] } | true} the tag, the time and the title; `true` (FullCalendar's own drawing) for an event with no tag
 */
export function eventContent({ event, timeText }) {
  const tag = event.extendedProps?.tag
  if (!tag) return true
  const nodes = [textNode(TAG_CLASS, tag)]
  if (timeText) nodes.push(textNode('fc-event-time', timeText))
  nodes.push(textNode('fc-event-title', event.title))
  return { domNodes: nodes }
}

/**
 * Writes the words of how sure a day is (`extendedProps.dueNote` of the event of a due day) as the tooltip of the event, for FullCalendar's `eventDidMount`.
 * @param {{ event: { extendedProps: { dueNote?: string } }, el: HTMLElement }} arg
 */
export function noteOnEvent({ event, el }) {
  const note = event.extendedProps?.dueNote
  if (note) el.title = note
}
