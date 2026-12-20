// The "your turn" view, with a switch between the two things that wait for the operator: the questions (and under them the rows already
// answered), and what the tabs hand over: the proposals to decide and the changes they already wrote. Every row of a question stands in the same fixed columns (way and title,
// state, due, deadline, counterpart tab, tier, and the way to the conversation).

import { useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { useIsWide } from '../../_common/useIsWide.js'
import { subscribe as subscribeSessions, getSnapshot as getSessionsSnapshot } from '../../state/sessions.js'
import AnsweredRow from './AnsweredRow.jsx'
import './Board.css'
import HelpButton from './HelpButton.jsx'
import HelpPanel from './HelpPanel.jsx'
import { helpRows } from './helpRows.js'
import Inbox from './Inbox.jsx'
import { TURN_PROPOSALS, TURN_QUESTIONS, useSeats } from './seatState.js'
import YourTurnRow from './YourTurnRow.jsx'
import './YourTurn.css'
import './Proposals.css'
import YourTurnSwitch from './YourTurnSwitch.jsx'
import { useYourTurn } from './useYourTurn.js'
import { cardCount } from './changesTree.js'
import PeerDownNote from './PeerDownNote.jsx'
import SplitBar from './SplitBar.jsx'
import MachineHeading, { groupByMachine, useMachineHeadings } from './MachineHeading.jsx'
import SortHeading from './SortHeading.jsx'
import SortMenu from './SortMenu.jsx'
import { PROPOSALS, TURN, groupRecords, sortRecords, turnRecord } from './sortData.js'
import { useSort } from './sortState.js'
import { splitTurn, tierOfRow } from './turnSplit.js'
import { useSplitScope } from './useSplitScope.js'
import { entryKey } from './yourTurnData.js'
import { todayText } from './yourTurnRow.js'

const COLUMNS = ['way', 'state', 'due', 'deadline', 'tab', 'tier']
// From this width of the pane the order and the headings are two buttons; below it one (SortMenu.jsx).
const SORT_WIDE_PX = 640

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
  const paneRef = useRef(null)
  const wide = useIsWide(paneRef, SORT_WIDE_PX)
  const { loaded, turn, changes, peers, readFailure, reload } = useYourTurn()
  const { sessions } = useSyncExternalStore(subscribeSessions, getSessionsSnapshot)
  const tabs = useMemo(() => Object.fromEntries(sessions.map((session) => [session.id, session])), [sessions])
  const { turnView: view, choose } = useSeats()
  const turnSort = useSort(TURN)
  const proposalSort = useSort(PROPOSALS)
  const cut = useSplitScope()
  const tabOf = (entry) => (entry.item.machine ? null : tabs[entry.item.counterpart_tab] || null)
  const today = todayText()
  // what the split every screen shares leaves of what waits (machine, company or personal, tier)
  const shown = useMemo(() => splitTurn(turn, changes, { ...cut, tabs }), [turn, changes, cut, tabs])
  const { open, proposals, answered } = shown
  const cutAway = turn.open.length > 0 && open.length === 0
  // the questions in the order chosen (the one order of what to do, the nearest day, who has waited longest ...), and each one's record for the headings
  const records = useMemo(
    () => sortRecords(open.map((entry) => turnRecord(entry, tierOfRow(entry.item, tabs, entry.path))), turnSort.order, today),
    [open, tabs, turnSort.order, today],
  )
  const recordOf = useMemo(() => new Map(records.map((record) => [record.ref, record])), [records])
  // with every machine chosen the rows stand under the name of the machine they are of
  const headings = useMachineHeadings(cut.names)
  // the questions of one machine (or of all) under the headings chosen; the key of a heading holds the machine, since every machine has a "within 3 days" and the
  // headings of all the machines stand in one list (two headings with one key leave old headings on the screen and push the rows away)
  const underHeadings = (entries, render, machine = null) => groupRecords(entries.map((entry) => recordOf.get(entry)), turnSort.group, today).flatMap((group) => [
    <SortHeading key={`${machine ?? ''}:${group.id}`} group={group} t={t} withAgent={false} />, ...group.records.map((record) => render(record.ref)),
  ])
  const groupedOpen = (render) => (headings.show
    ? groupByMachine(records.map((record) => record.ref), (entry) => entry.item.machine, headings.order).flatMap(({ machine, items }) => [<MachineHeading key={`heading-${machine ?? ''}`} machine={machine} t={t} />, ...underHeadings(items, render, machine)])
    : underHeadings(records.map((record) => record.ref), render))
  const grouped = (entries, render) => (headings.show
    ? groupByMachine(entries, (entry) => entry.item.machine, headings.order).flatMap(({ machine, items }) => [<MachineHeading key={`heading-${machine ?? ''}`} machine={machine} t={t} />, ...items.map(render)])
    : entries.map(render))

  return (
    <div className="deck-pane deck-pane-board deck-list deck-your-turn" data-testid="deck-your-turn" ref={paneRef}>
      <div className="deck-turn-bar">
        <h2 className="deck-turn-heading">{t('deck.group_open')}</h2>
        <YourTurnSwitch view={view} onChange={(name) => choose({ turnView: name })} counts={{ questions: open.length, proposals: proposals.filter((bundle) => !bundle.blocked).length + cardCount(shown.changes) }} t={t} />
        <HelpButton t={t} open={helpOpen} onToggle={() => setHelpOpen((was) => !was)} testId="deck-turn-help" />
        {helpOpen && <HelpPanel t={t} screen="turn" rows={helpRows(t, 'turn')} />}
      </div>
      <div className="deck-sort-bar" data-testid="deck-turn-sortbar">
        <SortMenu screen={view === TURN_PROPOSALS ? PROPOSALS : TURN} narrow={!wide} t={t} testId="deck-turn-sort" />
      </div>
      <SplitBar t={t} testId="deck-turn-split" />
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      <PeerDownNote down={peers.down} t={t} />
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {view === TURN_PROPOSALS && <Inbox bundles={proposals} sort={proposalSort} today={today} changes={shown.changes} tabOf={(id) => tabs[id] || null} loaded={loaded} headings={headings} t={t} />}
      {view === TURN_QUESTIONS && loaded && open.length === 0 && !cutAway && <p className="dim" data-testid="deck-empty">{t('deck.empty')}</p>}
      {view === TURN_QUESTIONS && loaded && cutAway && <p className="dim" data-testid="deck-turn-none-shown">{t('deck.turn_none_shown')}</p>}
      {view === TURN_QUESTIONS && open.length > 0 && (
        <Group name="open" title={t('deck.group_open')} count={open.length} heads={<ColumnHeads t={t} />}>
          {groupedOpen((entry) => <YourTurnRow key={entryKey(entry)} entry={entry} tab={tabOf(entry)} today={today} t={t} />)}
        </Group>
      )}
      {view === TURN_QUESTIONS && answered.length > 0 && (
        <Group name="answered" title={t('deck.group_answered')} count={answered.length}>
          {grouped(answered, (entry) => <AnsweredRow key={entryKey(entry)} entry={entry} tab={tabOf(entry)} today={today} t={t} />)}
        </Group>
      )}
    </div>
  )
}
