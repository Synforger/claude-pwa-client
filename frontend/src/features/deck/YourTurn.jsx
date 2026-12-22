// The "your turn" view, with a switch between the four groups of what the operator does here: the questions to answer (and under them the rows already
// answered), the things they do with their own hands, the proposals the tabs put forward to decide, and what they only look at (the changes a tab already wrote and the rows they asked for that were done).
// Every group but the proposals is the same table as the tasks' (turn/TurnTable.jsx): a row of it stands in the columns the face chooses (where it belongs, state, due, deadline, counterpart tab, holder, and the way to the conversation),
// under the headings and in the order the face stacks (the bands of the due day, nearest first, to begin with); the proposals stay cards.
// It has a zoom (`ZoomPane.jsx`), kept for the proposals and for the rest (the questions, the dos and the looks) apart: the buttons stand at the right of the heading, and what is under the heading is drawn larger and smaller.

import { useCallback, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { useIsWide } from '../../_common/useIsWide.js'
import { subscribe as subscribeSessions, getSnapshot as getSessionsSnapshot } from '../../state/sessions.js'
import AnsweredRow from './AnsweredRow.jsx'
import DisplayButton from './DisplayButton.jsx'
import DoRow from './DoRow.jsx'
import './Board.css'
import HelpButton from './HelpButton.jsx'
import HelpPanel from './HelpPanel.jsx'
import { helpRows } from './helpRows.js'
import Inbox from './Inbox.jsx'
import { TURN_DOS, TURN_PROPOSALS, TURN_QUESTIONS, TURN_WATCH, useSeats } from './seatState.js'
import NewsRow from './NewsRow.jsx'
import YourTurnRow from './YourTurnRow.jsx'
import './YourTurn.css'
import './Proposals.css'
import YourTurnSwitch from './YourTurnSwitch.jsx'
import ZoomBody from './ZoomBody.jsx'
import ZoomControl from './ZoomControl.jsx'
import ZoomPane from './ZoomPane.jsx'
import { useZoomPane } from './ZoomContext.js'
import { useYourTurn } from './useYourTurn.js'
import { cardCount } from './changesTree.js'
import PeerDownNote from './PeerDownNote.jsx'
import SplitBar from './SplitBar.jsx'
import { useMachineHeadings } from './MachineHeading.jsx'
import SortMenu from './SortMenu.jsx'
import { PROPOSALS } from './sortData.js'
import { useSort } from './sortState.js'
import { COLUMNS_FROM_PX, columnsSwitchPx, fixedColumnsFromPx, TURN_COLUMN_WIDTH } from './table/tableWidth.js'
import { useBoard } from './useBoard.js'
import { useDisplay } from './displayState.js'
import { useDisplayMenu } from './useDisplayMenu.js'
import { splitTurn } from './turnSplit.js'
import { useSplitScope } from './useSplitScope.js'
import ViewBand from './table/ViewBand.jsx'
import TurnFace from './turn/TurnFace.jsx'
import TurnTable from './turn/TurnTable.jsx'
import { ANSWERED_ROW, DO_ROW, NEWS_ROW, QUESTION_ROW } from './turn/turnRows.js'
import { placesResolverOf } from './turn/turnPlaces.js'
import { SCREEN_TURN, TURN_KIND, shownTurnColumns } from './turn/turnShape.js'
import { useDefaultTurnPreset } from './turn/useTurnPresets.js'
import WatchView from './WatchView.jsx'
import { DO, QUESTION, entryKey, kindOf, newsKey } from './yourTurnData.js'
import { todayText } from './yourTurnRow.js'

// From the width `COLUMNS_FROM_PX` of the pane the order and the headings of the proposals are two buttons; below it one (SortMenu.jsx).
// What the rows answered and the looks are shown in: no headings, the one moved last first.
const PLAIN_VIEW = Object.freeze({ turnGroup: [], turnSort: [{ column: 'moved', direction: 'desc' }] })
/** The rows of a table out of the entries of one kind (a key for each, so that a row keeps its place across a read). */
const sourcesOf = (kind, entries) => entries.map((entry) => ({ kind, key: `${kind}:${entryKey(entry)}`, entry }))
const ROW_OF = { [QUESTION_ROW]: YourTurnRow, [DO_ROW]: DoRow, [ANSWERED_ROW]: AnsweredRow, [NEWS_ROW]: NewsRow }

export default function YourTurn() {
  const { turnView } = useSeats()
  return (
    <ZoomPane screen={turnView === TURN_PROPOSALS ? 'proposals' : 'turn'} data-testid="deck-turn-zoom">
      <TurnPane />
    </ZoomPane>
  )
}

/** What your turn draws, at the zoom of the frame round it. */
function TurnPane() {
  const t = useT()
  const paneRef = useRef(null)
  const [helpOpen, setHelpOpen] = useState(false)
  const { zoom } = useZoomPane().zoom
  // the order and the headings are two buttons when the pane has the room at zoom 1: a pane drawn smaller has that room in less width
  const wide = useIsWide(paneRef, COLUMNS_FROM_PX * zoom)
  const { loaded, turn, changes, peers, readFailure, reload } = useYourTurn()
  const { sessions } = useSyncExternalStore(subscribeSessions, getSessionsSnapshot)
  const tabs = useMemo(() => Object.fromEntries(sessions.map((session) => [session.id, session])), [sessions])
  const { turnView: view, choose } = useSeats()
  const proposalSort = useSort(PROPOSALS)
  const display = useDisplay()
  const menu = useDisplayMenu()
  useDefaultTurnPreset()
  const cut = useSplitScope()
  const today = todayText()
  // what the split every screen shares leaves of what waits (machine, company or personal, tier)
  const shown = useMemo(() => splitTurn(turn, changes, { ...cut, tabs }), [turn, changes, cut, tabs])
  const { open, proposals, answered, news } = shown
  const cutAway = (kind) => turn.open.some((entry) => kindOf(entry) === kind) && !open.some((entry) => kindOf(entry) === kind)
  // what waits, as the rows of the tables: the questions to answer, the things to do, the rows answered and the looks
  const questions = useMemo(() => sourcesOf(QUESTION_ROW, open.filter((entry) => kindOf(entry) === QUESTION)), [open])
  const dos = useMemo(() => sourcesOf(DO_ROW, open.filter((entry) => kindOf(entry) === DO)), [open])
  const answeredRows = useMemo(() => sourcesOf(ANSWERED_ROW, answered), [answered])
  const looks = useMemo(() => news.map((line) => ({ kind: NEWS_ROW, key: `${NEWS_ROW}:${newsKey(line)}`, entry: { item: line.item, path: line.path || [] }, payload: line })), [news])
  // where each row belongs, read from the rows of every book (this machine's and the others')
  const { books: ownBooks, machines } = useBoard()
  const resolver = useMemo(
    () => placesResolverOf([...ownBooks.map((book) => ({ ...book, machine: null })), ...machines.flatMap((block) => block.books.map((book) => ({ ...book, machine: block.machine })))]),
    [ownBooks, machines],
  )
  // the columns after the title: the face's choice for the rows that wait, and the ones no heading is over for the rows answered and the looks
  const waitingColumns = useMemo(() => shownTurnColumns({ columns: display.turnColumns, groups: display.turnGroup }), [display.turnColumns, display.turnGroup])
  const questionColumns = useMemo(() => shownTurnColumns({ columns: display.turnColumns, groups: display.turnGroup, go: false }), [display.turnColumns, display.turnGroup])
  // a do is a request made for the operator (`is_open_do` in the backend), so who holds every row of the table of the dos is the same one: the column of the holder is not drawn there
  const doColumns = useMemo(() => waitingColumns.filter((column) => column !== 'assignee'), [waitingColumns])
  const plainColumns = useMemo(() => shownTurnColumns({ columns: display.turnColumns, groups: [] }), [display.turnColumns])
  // the tables are laid in columns when a row of the pane holds the title at its least and the fixed columns of every table after the zoom (drawn smaller the same pane holds a wider row), else each row is a card; a table has at most as many lanes of headings as the groups chosen
  const lanes = display.turnGroup.length
  const tableWide = useIsWide(paneRef, columnsSwitchPx(zoom, [waitingColumns, questionColumns, doColumns, plainColumns].map((columns) => fixedColumnsFromPx(columns, TURN_COLUMN_WIDTH, lanes))))
  const renderRow = useCallback((turnRow, places) => {
    const Row = ROW_OF[turnRow.turnKind]
    const columns = { [QUESTION_ROW]: questionColumns, [DO_ROW]: doColumns }[turnRow.turnKind] ?? plainColumns
    return <Row key={turnRow.key} turn={turnRow} places={places} columns={columns} today={today} t={t} />
  }, [questionColumns, doColumns, plainColumns, today, t])
  // with every machine chosen the rows stand under the name of the machine they are of
  const headings = useMachineHeadings(cut.names)
  const table = (name, title, sources, { plain = false, columns = waitingColumns } = {}) => (
    <TurnTable
      name={name} title={title} sources={sources} display={plain ? PLAIN_VIEW : display} columns={plain ? plainColumns : columns} resolver={resolver} tabs={tabs} today={today}
      wide={tableWide} headings={headings} head={!plain} renderRow={renderRow} t={t}
    />
  )

  return (
    <div className="deck-pane deck-pane-board deck-list deck-your-turn" data-testid="deck-your-turn" ref={paneRef}>
      <div className="deck-turn-bar">
        <h2 className="deck-turn-heading">{t('deck.group_open')}</h2>
        <YourTurnSwitch
          view={view} onChange={(name) => choose({ turnView: name })} t={t}
          counts={{ questions: questions.length, dos: dos.length, proposals: proposals.filter((bundle) => !bundle.blocked).length, watch: cardCount(shown.changes) + news.length }}
        />
        <HelpButton t={t} open={helpOpen} onToggle={() => setHelpOpen((was) => !was)} testId="deck-turn-help" />
        <ZoomControl t={t} />
        {helpOpen && <HelpPanel t={t} screen="turn" rows={helpRows(t, 'turn')} />}
      </div>
      <ZoomBody className="deck-turn-body">
        {view === TURN_PROPOSALS && (
          <div className="deck-sort-bar" data-testid="deck-turn-sortbar">
            <SortMenu screen={PROPOSALS} narrow={!wide} t={t} testId="deck-turn-sort" />
          </div>
        )}
        {(view === TURN_QUESTIONS || view === TURN_DOS) && (
          <div className="deck-sort-bar" data-testid="deck-turn-sortbar">
            <DisplayButton t={t} open={menu.open} onToggle={menu.toggle} buttonRef={menu.buttonRef} testId="deck-turn-display" />
          </div>
        )}
        {(view === TURN_QUESTIONS || view === TURN_DOS) && <ViewBand t={t} kind={TURN_KIND} screen={SCREEN_TURN} onShow={menu.show} />}
        {(view === TURN_QUESTIONS || view === TURN_DOS) && menu.open && <TurnFace t={t} faceRef={menu.faceRef} part={menu.part} />}
        <SplitBar t={t} testId="deck-turn-split" />
        {readFailure && (
          <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
            <span>{t('deck.read_failed')}</span>
            <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
          </div>
        )}
        <PeerDownNote down={peers.down} t={t} />
        {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
        {view === TURN_PROPOSALS && <Inbox bundles={proposals} sort={proposalSort} today={today} tabOf={(id) => tabs[id] || null} loaded={loaded} headings={headings} t={t} />}
        {view === TURN_WATCH && (
          <WatchView
            newsTable={looks.length > 0 ? table('news', t('deck.watch_news'), looks, { plain: true }) : null} newsCount={looks.length} changes={shown.changes}
            tabOf={(id) => tabs[id] || null} loaded={loaded} t={t}
          />
        )}
        {view === TURN_QUESTIONS && loaded && questions.length === 0 && !cutAway(QUESTION) && <p className="dim" data-testid="deck-empty">{t('deck.empty')}</p>}
        {view === TURN_QUESTIONS && loaded && cutAway(QUESTION) && <p className="dim" data-testid="deck-turn-none-shown">{t('deck.turn_none_shown')}</p>}
        {view === TURN_QUESTIONS && questions.length > 0 && table('open', null, questions, { columns: questionColumns })}
        {view === TURN_DOS && loaded && dos.length === 0 && !cutAway(DO) && <p className="dim" data-testid="deck-do-empty">{t('deck.do_empty')}</p>}
        {view === TURN_DOS && loaded && cutAway(DO) && <p className="dim" data-testid="deck-turn-none-shown">{t('deck.turn_none_shown')}</p>}
        {view === TURN_DOS && dos.length > 0 && table('do', null, dos, { columns: doColumns })}
        {view === TURN_QUESTIONS && answeredRows.length > 0 && table('answered', t('deck.group_answered'), answeredRows, { plain: true })}
      </ZoomBody>
    </div>
  )
}
