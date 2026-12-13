// The "your turn" view, with a switch between the two things that wait for the operator: the questions (and under them the rows already
// answered), and what the tabs hand over: the proposals to decide and the changes they already wrote. Every row of a question stands in the same fixed columns (way and title,
// state, due, deadline, counterpart tab, tier, and the way to the conversation).

import { useMemo, useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { subscribe as subscribeSessions, getSnapshot as getSessionsSnapshot } from '../../state/sessions.js'
import AnsweredRow from './AnsweredRow.jsx'
import './Board.css'
import HelpButton from './HelpButton.jsx'
import HelpPanel from './HelpPanel.jsx'
import { helpRows } from './helpRows.js'
import Inbox from './Inbox.jsx'
import YourTurnRow from './YourTurnRow.jsx'
import './YourTurn.css'
import './Proposals.css'
import YourTurnSwitch from './YourTurnSwitch.jsx'
import { standingKeys } from './boardData.js'
import { useBoard } from './useBoard.js'
import { useYourTurn } from './useYourTurn.js'
import { cardCount } from './changesTree.js'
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
  const { loaded, turn, changes, readFailure, reload } = useYourTurn()
  // The way of a question names the standing rows by id only: the books say which ones they are (until they are read, the way is written whole).
  const { books } = useBoard()
  const standing = useMemo(() => standingKeys(books), [books])
  const { sessions } = useSyncExternalStore(subscribeSessions, getSessionsSnapshot)
  const tabs = useMemo(() => Object.fromEntries(sessions.map((session) => [session.id, session])), [sessions])
  const [view, setView] = useState('questions')
  const tabOf = (entry) => tabs[entry.item.counterpart_tab] || null
  const today = todayText()
  const { open, proposals, answered } = turn

  return (
    <div className="deck-pane deck-pane-board deck-list deck-your-turn" data-testid="deck-your-turn">
      <div className="deck-turn-bar">
        <h2 className="deck-turn-heading">{t('deck.group_open')}</h2>
        <YourTurnSwitch view={view} onChange={setView} counts={{ questions: open.length, proposals: proposals.length + cardCount(changes) }} t={t} />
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
      {view === 'proposals' && <Inbox bundles={proposals} changes={changes} tabOf={(id) => tabs[id] || null} loaded={loaded} t={t} />}
      {view === 'questions' && loaded && open.length === 0 && <p className="dim" data-testid="deck-empty">{t('deck.empty')}</p>}
      {view === 'questions' && open.length > 0 && (
        <Group name="open" title={t('deck.group_open')} count={open.length} heads={<ColumnHeads t={t} />}>
          {open.map((entry) => <YourTurnRow key={entryKey(entry)} entry={entry} tab={tabOf(entry)} today={today} standing={standing} t={t} />)}
        </Group>
      )}
      {view === 'questions' && answered.length > 0 && (
        <Group name="answered" title={t('deck.group_answered')} count={answered.length}>
          {answered.map((entry) => <AnsweredRow key={entryKey(entry)} entry={entry} tab={tabOf(entry)} today={today} standing={standing} t={t} />)}
        </Group>
      )}
    </div>
  )
}
