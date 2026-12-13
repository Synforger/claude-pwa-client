// The cells at the right of the head of a row of "your turn", in fixed columns (state, due, deadline, counterpart tab, tier, then what the
// row offers to do), an empty cell where there is no value, so a value keeps its place from row to row. The grid is the row's own.

import { openConversation } from './RowHead.jsx'
import { tierLabel } from './tierId.js'

const FORK_MARK = '⑂'

function TabCell({ counterpart, t }) {
  if (!counterpart) return null
  const fork = counterpart.kind === 'fork'
  const note = counterpart.kind === 'gone' ? t('deck.turn_tab_closed') : counterpart.asleep ? t('deck.turn_tab_asleep') : null
  return (
    <>
      <span className={`deck-row-tab${fork ? ' deck-turn-fork' : ''}`} data-testid="deck-row-tab" data-kind={counterpart.kind}>
        {fork ? `${FORK_MARK} ${counterpart.name}` : counterpart.name}
      </span>
      {note && <span className="deck-turn-tab-note" data-testid="deck-row-tab-note">{note}</span>}
    </>
  )
}

function TierCell({ row, t }) {
  if (row.isOperator) return <span className="deck-tag deck-tag-operator" data-testid="deck-row-tier">{t('deck.assignee_operator')}</span>
  if (!row.tier) return null
  return <span className="deck-tag" data-testid="deck-row-tier">{tierLabel(row.tier, { withAgent: false })}</span>
}

/** @param {{ row: object, counterpart: object | null, t: Function, stateKey?: string, whenText?: string, action?: import('react').ReactNode }} props
 *  `stateKey` names the state's words when they are not the row's state's; `whenText` stands in the due column when it is not the due day;
 *  `action` stands in the last column in place of the way to the conversation. */
export default function RowCells({ row, counterpart, t, stateKey, whenText, action }) {
  const goes = counterpart && counterpart.kind !== 'gone'
  const dueText = whenText ?? (row.due ? t('deck.list_due', { date: row.due }) : '')
  return (
    <>
      <span className="deck-turn-cell deck-turn-state" data-col="state">
        <span className={`deck-row-state deck-row-state-${row.state}`} data-testid="deck-row-state">{t(stateKey ?? `deck.state_${row.state}`)}</span>
      </span>
      <span className="deck-turn-cell deck-turn-due" data-col="due">
        {dueText && <span className={`deck-row-due${row.dueMark && !whenText ? ` deck-row-due-${row.dueMark}` : ''}`} data-testid="deck-row-due">{dueText}</span>}
      </span>
      <span className="deck-turn-cell deck-turn-deadline" data-col="deadline">
        {row.deadline && <span className="deck-row-deadline" data-testid="deck-row-deadline">{t('deck.list_deadline', { date: row.deadline })}</span>}
      </span>
      <span className="deck-turn-cell deck-turn-tab" data-col="tab"><TabCell counterpart={counterpart} t={t} /></span>
      <span className="deck-turn-cell deck-turn-tier" data-col="tier"><TierCell row={row} t={t} /></span>
      <span className="deck-turn-cell deck-turn-go" data-col="go">
        {action ?? (goes && (
          <button type="button" className="deck-turn-link" onClick={() => openConversation(counterpart.id)} data-testid="deck-row-go">{t('deck.turn_go')}</button>
        ))}
      </span>
    </>
  )
}
