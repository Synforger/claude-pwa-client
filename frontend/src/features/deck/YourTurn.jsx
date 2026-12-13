// The "your turn" view: what waits for the operator, the provisional rows to make firm, and the rows already answered. Every row stands in
// the same fixed columns (way and title, state, due, deadline, counterpart tab, tier, and the way to the conversation).

import { useMemo, useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { subscribe as subscribeSessions, getSnapshot as getSessionsSnapshot } from '../../state/sessions.js'
import AnsweredRow from './AnsweredRow.jsx'
import './Board.css'
import HelpButton from './HelpButton.jsx'
import HelpPanel from './HelpPanel.jsx'
import { helpRows } from './helpRows.js'
import ProvisionalRow from './ProvisionalRow.jsx'
import YourTurnRow from './YourTurnRow.jsx'
import './YourTurn.css'
import { useYourTurn } from './useYourTurn.js'
import { entryKey } from './yourTurnData.js'
import { todayText } from './yourTurnRow.js'

const COLUMNS = ['way', 'state', 'due', 'deadline', 'tab', 'tier']

function Group({ name, title, count, heads, children }) {
  return (
    <section className="deck-group" data-testid={`deck-group-${name}`}>
      <div className="deck-group-title">{title} ({count})</div>
      {heads}
      <div className="deck-group-rows">{children}</div>
    </section>
  )
}

/** The names of the columns, once over the rows; the rows of a narrow screen hold their values as lines, so it is hidden there. */
function ColumnHeads({ t }) {
  return (
    <div className="deck-turn-heads" aria-hidden="true" data-testid="deck-turn-heads">
      <span className="deck-turn-head-toggle" />
      {COLUMNS.map((name) => <span key={name} className={`deck-turn-head-${name}`}>{t(`deck.turn_col_${name}`)}</span>)}
    </div>
  )
}

export default function YourTurn() {
  const t = useT()
  const [helpOpen, setHelpOpen] = useState(false)
  const { loaded, turn, readFailure, reload } = useYourTurn()
  const { sessions } = useSyncExternalStore(subscribeSessions, getSessionsSnapshot)
  const tabs = useMemo(() => Object.fromEntries(sessions.map((session) => [session.id, session])), [sessions])
  // The tab a row talks with: its counterpart, else (a provisional row) the tab that made it.
  const tabOf = (entry) => tabs[entry.item.counterpart_tab || entry.made_by] || null
  const today = todayText()
  const { open, provisional, answered } = turn

  return (
    <div className="deck-pane deck-pane-board deck-list deck-your-turn" data-testid="deck-your-turn">
      <div className="deck-turn-bar">
        <h2 className="deck-turn-heading">{t('deck.group_open')}</h2>
        <HelpButton t={t} open={helpOpen} onToggle={() => setHelpOpen((was) => !was)} testId="deck-turn-help" />
        {helpOpen && <HelpPanel t={t} screen="turn" rows={helpRows(t, 'turn')} />}
      </div>
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {loaded && open.length === 0 && <p className="dim" data-testid="deck-empty">{t('deck.empty')}</p>}
      {open.length > 0 && (
        <Group name="open" title={t('deck.group_open')} count={open.length} heads={<ColumnHeads t={t} />}>
          {open.map((entry) => <YourTurnRow key={entryKey(entry)} entry={entry} tab={tabOf(entry)} today={today} t={t} />)}
        </Group>
      )}
      {provisional.length > 0 && (
        <Group name="provisional" title={t('deck.group_provisional')} count={provisional.length}>
          {provisional.map((entry) => <ProvisionalRow key={entryKey(entry)} entry={entry} tab={tabOf(entry)} today={today} t={t} />)}
        </Group>
      )}
      {answered.length > 0 && (
        <Group name="answered" title={t('deck.group_answered')} count={answered.length}>
          {answered.map((entry) => <AnsweredRow key={entryKey(entry)} entry={entry} tab={tabOf(entry)} today={today} t={t} />)}
        </Group>
      )}
    </div>
  )
}
