// The cells after the title of a row of "your turn", one for each column the table shows (where the row belongs: the themes, milestones, PJ and task; its state, due day, ⚑ deadline, the tab that asks and who holds it; then the
// way to the conversation), an empty cell where there is no value, so a value keeps its place from row to row. The cells of the places are the task table's (table/KindCells.jsx).

import { Fragment } from 'react'
import { openPreferringApp } from '../../_common/appLink.js'
import { machineLabel } from './agentNames.js'
import { PlacesCell } from './table/KindCells.jsx'
import { tierLabel } from './tierId.js'

const PLACE_COLUMNS = new Set(['theme', 'milestone', 'project', 'task'])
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
 *  "Talk ›"), in the iPhone app when it is installed and else in a new window (`openPreferringApp`). A row without that page falls back to the row's own page there. */
export function TalkThere({ row, t }) {
  const url = row.talkUrl || row.openUrl
  if (!url) return null
  return <a className="deck-turn-link" href={url} target="_blank" rel="noopener noreferrer" onClick={(event) => { event.preventDefault(); openPreferringApp(url) }} data-testid="deck-row-talk-there">{t('deck.turn_go')}</a>
}

/** @param {{ row: object, columns: string[], places: { theme: object[], milestone: object[], project: object[], task: object[] }, counterpart: object | null, t: Function, onGo: (() => void) | null, busy?: boolean, stateKey?: string, stateWhen?: string, stateNote?: string | null, extra?: import('react').ReactNode }} props
 *  `columns` are the columns after the title; `onGo` goes to the conversation (null for a row with no tab); `stateKey` names the state's words when they are not the row's state's;
 *  `stateWhen` is the time the state was reached, after its words; `stateNote` is a line under them; `extra` stands under the "Talk ›" in the last column. */
export default function RowCells({ row, columns, places, counterpart, t, onGo, busy = false, stateKey, stateWhen, stateNote, extra }) {
  const label = (column) => t(`deck.table_column_${column}`)
  const cells = {
    state: (
      <div className="deck-table-cell" data-column="state" data-label={label('state')}>
        <span className={`deck-row-state deck-row-state-${row.state}`} data-testid="deck-row-state">{t(stateKey ?? `deck.state_${row.state}`)}</span>
        {stateWhen ? ' ' : null}
        {stateWhen && <span className="deck-turn-when" data-testid="deck-row-when">{stateWhen}</span>}
        {stateNote && <span className="deck-turn-state-note" data-testid="deck-row-state-note">{stateNote}</span>}
      </div>
    ),
    due: (
      <div className="deck-table-cell" data-column="due" data-label={label('due')}>
        {row.due && <span className={`deck-row-due${row.dueMark ? ` deck-row-due-${row.dueMark}` : ''}`} data-testid="deck-row-due">{t('deck.list_due', { date: row.due })}</span>}
      </div>
    ),
    deadline: (
      <div className="deck-table-cell" data-column="deadline" data-label={label('deadline')}>
        {row.deadline && <span className="deck-row-deadline" data-testid="deck-row-deadline">{t('deck.list_deadline', { date: row.deadline })}</span>}
      </div>
    ),
    tab: <div className="deck-table-cell" data-column="tab" data-label={label('tab')}><TabCell counterpart={counterpart} t={t} /></div>,
    assignee: <div className="deck-table-cell" data-column="assignee" data-label={label('assignee')}><TierCell row={row} t={t} /></div>,
    go: (
      <div className="deck-table-cell deck-turn-go" data-column="go">
        {row.machine ? <TalkThere row={row} t={t} /> : onGo && <button type="button" className="deck-turn-link" disabled={busy} onClick={onGo} data-testid="deck-row-go">{t('deck.turn_go')}</button>}
        {extra}
      </div>
    ),
  }
  return columns.map((column) => (PLACE_COLUMNS.has(column) ? <PlacesCell key={column} row={{ places }} kind={column} /> : <Fragment key={column}>{cells[column]}</Fragment>))
}
