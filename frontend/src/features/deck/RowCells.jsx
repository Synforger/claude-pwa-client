// The cells at the right of the head of a row of "your turn", in fixed columns (state, due, deadline, counterpart tab, tier, then the way to
// the conversation), an empty cell where there is no value, so a value keeps its place from row to row. The grid is the row's own.

import { machineLabel } from './agentNames.js'
import { tierLabel } from './tierId.js'

const FORK_MARK = '⑂'

function TabCell({ counterpart, t }) {
  if (!counterpart) return null
  const fork = counterpart.kind === 'fork'
  const note = counterpart.kind === 'gone' ? t('deck.turn_tab_closed') : counterpart.asleep ? t('deck.turn_tab_asleep') : null
  return (
    <>
      {counterpart.name && (
        <span className={`deck-row-tab${fork ? ' deck-turn-fork' : ''}`} data-testid="deck-row-tab" data-kind={counterpart.kind}>
          {fork ? `${FORK_MARK} ${counterpart.name}` : counterpart.name}
        </span>
      )}
      {note && <span className="deck-turn-tab-note" data-testid="deck-row-tab-note">{note}</span>}
    </>
  )
}

function TierCell({ row, t }) {
  const machine = row.machine && <span className="deck-tag deck-tag-machine" title={row.machine} data-testid="deck-row-machine">{machineLabel(row.machine)}</span>
  if (row.isOperator) return <>{machine}<span className="deck-tag deck-tag-operator" data-testid="deck-row-tier">{t('deck.assignee_operator')}</span></>
  if (!row.tier) return machine || null
  const label = tierLabel(row.tier, { withAgent: false, machine: row.machine || null })
  return <>{machine}<span className="deck-tag" title={label} data-testid="deck-row-tier">{label}</span></>
}

/** "Talk ›" of a row of another machine: the page that takes the operator to the row's conversation in that machine's client (its backend chooses the tab, as it does for its own
 *  "Talk ›"), in a new window. A row without that page falls back to the row's own page there. */
function TalkThere({ row, t }) {
  const url = row.talkUrl || row.openUrl
  if (!url) return null
  return <a className="deck-turn-link" href={url} target="_blank" rel="noopener noreferrer" data-testid="deck-row-talk-there">{t('deck.turn_go')}</a>
}

/** @param {{ row: object, counterpart: object | null, t: Function, onGo: (() => void) | null, busy?: boolean, stateKey?: string, whenText?: string, extra?: import('react').ReactNode }} props
 *  `onGo` goes to the conversation (null for a row with no tab); `stateKey` names the state's words when they are not the row's state's;
 *  `whenText` stands in the due column when it is not the due day; `extra` stands under the "Talk ›" in the last column. */
export default function RowCells({ row, counterpart, t, onGo, busy = false, stateKey, whenText, extra }) {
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
        {row.machine ? <TalkThere row={row} t={t} /> : onGo && <button type="button" className="deck-turn-link" disabled={busy} onClick={onGo} data-testid="deck-row-go">{t('deck.turn_go')}</button>}
        {extra}
      </span>
    </>
  )
}
