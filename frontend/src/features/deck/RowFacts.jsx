// The small facts a row of the list shows at its right: its state, its due day, its deadline, and for a goal or a project its health.

import { describeRow } from './boardRow.js'
import { dayText } from './listFormat.js'
import { useListBook } from './ListContext.js'
import { labelOr } from './labelOr.js'

export function StateText({ item }) {
  const { t } = useListBook()
  const text = item.state === 'provisional' ? t('deck.list_provisional') : t(`deck.state_${item.state}`)
  return <span className={`deck-row-state deck-row-state-${item.state}`} data-testid="deck-list-state">{text}</span>
}

export function Due({ item }) {
  const { t, today } = useListBook()
  const info = describeRow(item)
  if (!info.due) return null
  return <span className={`deck-row-due${info.dueMark ? ` deck-row-due-${info.dueMark}` : ''}`} data-testid="deck-list-due">{t('deck.list_due', { date: dayText(info.due, today) })}</span>
}

export function Deadline({ item }) {
  const { t, today } = useListBook()
  const info = describeRow(item)
  if (!info.deadline) return null
  return <span className="deck-row-deadline" title={t('deck.deadline', { date: info.deadline })} data-testid="deck-list-deadline">{t('deck.list_deadline', { date: dayText(info.deadline, today) })}</span>
}

export function Days({ item }) {
  return (
    <>
      <Due item={item} />
      <Deadline item={item} />
    </>
  )
}

export function HealthChips({ item }) {
  const { t, advice } = useListBook()
  const info = describeRow(item, advice)
  return (
    <>
      {info.health && <span className={`deck-health deck-health-${info.health}`} data-testid="deck-list-health">{t(`deck.health_${info.health}`)}</span>}
      {info.advice && <span className={`deck-health deck-health-advice deck-health-${info.advice}`} data-testid="deck-list-advice">{t('deck.health_advice', { health: labelOr(t, `deck.health_${info.advice}`, info.advice) })}</span>}
    </>
  )
}
