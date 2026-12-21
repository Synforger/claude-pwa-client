// The small facts a row of the tree shows at its right: its state (with the day it was done), its due day and its deadline.

import { describeRow } from './boardRow.js'
import { doneDayOf } from './doneDay.js'
import { dueFollowShort, dueKindText, isEstimateDue } from './dueKind.js'
import { dayText } from './listFormat.js'
import { useListBook } from './ListContext.js'
import './RowWrite.css'

/** The state in words, with the day a row was done after it. */
export function StateText({ item }) {
  const { t, today } = useListBook()
  const text = item.state === 'provisional' ? t('deck.list_provisional') : t(`deck.state_${item.state}`)
  const doneDay = item.state === 'done' ? dayText(doneDayOf(item), today) : ''
  return <span className={`deck-row-state deck-row-state-${item.state}`} data-testid="deck-list-state">{text}{doneDay && <span className="deck-row-done-day" data-testid="deck-list-done-day"> {doneDay}</span>}</span>
}

export function Due({ item }) {
  const { t, today } = useListBook()
  const info = describeRow(item)
  if (!info.due) return null
  const classes = ['deck-row-due', ...(info.dueMark ? [`deck-row-due-${info.dueMark}`] : []), ...(isEstimateDue(item) ? ['deck-row-due-estimate'] : [])]
  const follows = dueFollowShort(item, t)
  return (
    <span className={classes.join(' ')} title={dueKindText(item, t) || undefined} data-testid="deck-list-due" data-due-kind={item.due_kind || undefined}>
      {t('deck.list_due', { date: dayText(info.due, today) })}
      {follows && <span className="deck-row-due-follows" data-testid="deck-list-due-follows">{follows}</span>}
    </span>
  )
}

/** The ⚑ deadline of a row; in the list it is pressed to move or take off the deadline. */
export function Deadline({ item }) {
  const { t, today, ask } = useListBook()
  const info = describeRow(item)
  if (!info.deadline) return null
  const text = t('deck.list_deadline', { date: dayText(info.deadline, today) })
  if (!ask) return <span className="deck-row-deadline" title={t('deck.deadline', { date: info.deadline })} data-testid="deck-list-deadline">{text}</span>
  return (
    <button type="button" className="deck-row-deadline deck-row-deadline-edit" title={t('deck.deadline', { date: info.deadline })} aria-label={t('deck.deadline_open', { title: item.title, date: info.deadline })}
      onClick={() => ask.moveDeadline(item)} data-testid="deck-list-deadline">{text}</button>
  )
}

export function Days({ item }) {
  return (
    <>
      <Due item={item} />
      <Deadline item={item} />
    </>
  )
}
