// The "your turn" view, with a switch between the four groups of what the operator does here: the questions to answer (and under them the rows already
// answered), the things they do with their own hands, the proposals the tabs put forward to decide, and what they only look at (the rows they asked for that were done and the changes a tab already wrote).
// Every group is the same table as the tasks' (turn/TurnTable.jsx), with one choice of how it shows: a row of it stands in the columns the face chooses (where it belongs, state, due, deadline, counterpart tab, holder, and
// the way to the conversation where the row has no line of actions that holds it), under the headings and in the order the face stacks (the bands of the due day, nearest first, to begin with).
// It has a zoom (`ZoomPane.jsx`), kept for the proposals and for the rest (the questions, the dos and the looks) apart: the buttons stand at the right of the heading, and what is under the heading is drawn larger and smaller.

import { useCallback, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { useIsWide } from '../../_common/useIsWide.js'
import { subscribe as subscribeSessions, getSnapshot as getSessionsSnapshot } from '../../state/sessions.js'
import AnsweredRow from './AnsweredRow.jsx'
import ChangedCard from './ChangedCard.jsx'
import DisplayButton from './DisplayButton.jsx'
import DoRow from './DoRow.jsx'
import './Board.css'
import HelpButton from './HelpButton.jsx'
import HelpPanel from './HelpPanel.jsx'
import { helpRows } from './helpRows.js'
import { TURN_DOS, TURN_PROPOSALS, TURN_QUESTIONS, TURN_WATCH, useSeats } from './seatState.js'
import NewsRow from './NewsRow.jsx'
import ProposalCard from './ProposalCard.jsx'
import SeeAll from './SeeAll.jsx'
import YourTurnRow from './YourTurnRow.jsx'
import './YourTurn.css'
import './Proposals.css'
import YourTurnSwitch from './YourTurnSwitch.jsx'
import ZoomBody from './ZoomBody.jsx'
import ZoomControl from './ZoomControl.jsx'
import ZoomPane from './ZoomPane.jsx'
import { useZoomPane } from './ZoomContext.js'
import { useYourTurn } from './useYourTurn.js'
import { cardCount, cardsOf } from './changesTree.js'
import PeerDownNote from './PeerDownNote.jsx'
import SplitBar from './SplitBar.jsx'
import { useMachineHeadings } from './MachineHeading.jsx'
import { columnsSwitchPx } from './table/tableWidth.js'
import { useBoard } from './useBoard.js'
import { useDisplay } from './displayState.js'
import { useDisplayMenu } from './useDisplayMenu.js'
import { splitTurn } from './turnSplit.js'
import { useSplitScope } from './useSplitScope.js'
import ViewBand from './table/ViewBand.jsx'
import TurnFace from './turn/TurnFace.jsx'
import TurnTable from './turn/TurnTable.jsx'
import { ANSWERED_ROW, CHANGED_ROW, DO_ROW, NEWS_ROW, PROPOSAL_ROW, QUESTION_ROW } from './turn/turnRows.js'
import { changedSources, entrySources, newsSources, proposalSources } from './turn/turnSources.js'
import { placesResolverOf } from './turn/turnPlaces.js'
import { SCREEN_TURN, TURN_KIND, shownTurnColumns } from './turn/turnShape.js'
import { useDefaultTurnPreset } from './turn/useTurnPresets.js'
import WatchView from './WatchView.jsx'
import { DO, QUESTION, kindOf } from './yourTurnData.js'
import { todayText } from './yourTurnRow.js'

const ROW_OF = { [QUESTION_ROW]: YourTurnRow, [DO_ROW]: DoRow, [ANSWERED_ROW]: AnsweredRow, [NEWS_ROW]: NewsRow, [PROPOSAL_ROW]: ProposalCard, [CHANGED_ROW]: ChangedCard }
// The cards of changes are this machine's own, so they stand under no name of a machine
const NO_HEADINGS = Object.freeze({ show: false, order: Object.freeze([]) })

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
  const { loaded, turn, changes, peers, readFailure, reload } = useYourTurn()
  const { sessions } = useSyncExternalStore(subscribeSessions, getSessionsSnapshot)
  const tabs = useMemo(() => Object.fromEntries(sessions.map((session) => [session.id, session])), [sessions])
  const { turnView: view, choose } = useSeats()
  const display = useDisplay()
  const menu = useDisplayMenu()
  useDefaultTurnPreset()
  const cut = useSplitScope()
  const today = todayText()
  // what the split every screen shares leaves of what waits (machine, company or personal, tier)
  const shown = useMemo(() => splitTurn(turn, changes, { ...cut, tabs }), [turn, changes, cut, tabs])
  const { open, proposals, answered, news } = shown
  const cutAway = (kind) => turn.open.some((entry) => kindOf(entry) === kind) && !open.some((entry) => kindOf(entry) === kind)
  // where each row belongs, read from the rows of every book (this machine's and the others')
  const { books: ownBooks, machines } = useBoard()
  const resolver = useMemo(
    () => placesResolverOf([...ownBooks.map((book) => ({ ...book, machine: null })), ...machines.flatMap((block) => block.books.map((book) => ({ ...book, machine: block.machine })))]),
    [ownBooks, machines],
  )
  // what waits, as the rows of the tables: the questions to answer, the things to do, the rows answered, the proposals, the news and the cards of changes
  const questions = useMemo(() => entrySources(QUESTION_ROW, open.filter((entry) => kindOf(entry) === QUESTION)), [open])
  const dos = useMemo(() => entrySources(DO_ROW, open.filter((entry) => kindOf(entry) === DO)), [open])
  const answeredRows = useMemo(() => entrySources(ANSWERED_ROW, answered), [answered])
  const looks = useMemo(() => newsSources(news), [news])
  const proposalRows = useMemo(() => proposalSources(proposals, { t, resolver, books: ownBooks, machines }), [proposals, t, resolver, ownBooks, machines])
  const changedRows = useMemo(() => changedSources(cardsOf(shown.changes), { t, resolver }), [shown.changes, t, resolver])
  // the columns after the title, one choice for every table: a row with a line of actions that holds the way to the conversation has no column for it
  const [goColumns, lineColumns, doColumns] = useMemo(() => {
    const line = shownTurnColumns({ columns: display.turnColumns, groups: display.turnGroup, go: false })
    // a do is a request made for the operator (`is_open_do` in the backend), so who holds every row of the table of the dos is the same one: the column of the holder is not drawn there
    return [shownTurnColumns({ columns: display.turnColumns, groups: display.turnGroup }), line, line.filter((column) => column !== 'assignee')]
  }, [display.turnColumns, display.turnGroup])
  // the table is laid in columns when a row of the pane has 640 px after the zoom (drawn smaller the same pane holds a wider row), else each row is a card; the columns that do not fit go sideways
  const tableWide = useIsWide(paneRef, columnsSwitchPx(zoom))
  const renderRow = useCallback((turnRow, places) => {
    const Row = ROW_OF[turnRow.turnKind]
    // only the rows answered have no line of actions, so only their table has the column of the way to the conversation
    const columns = { [ANSWERED_ROW]: goColumns, [DO_ROW]: doColumns }[turnRow.turnKind] ?? lineColumns
    return <Row key={turnRow.key} turn={turnRow} places={places} columns={columns} today={today} t={t} />
  }, [goColumns, lineColumns, doColumns, today, t])
  // with every machine chosen the rows stand under the name of the machine they are of
  const headings = useMachineHeadings(cut.names)
  const table = (name, title, sources, columns, machineHeadings = headings) => (
    <TurnTable
      name={name} title={title} sources={sources} display={display} columns={columns} resolver={resolver} tabs={tabs} today={today}
      wide={tableWide} headings={machineHeadings} renderRow={renderRow} t={t}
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
        <div className="deck-sort-bar" data-testid="deck-turn-sortbar">
          <DisplayButton t={t} open={menu.open} onToggle={menu.toggle} buttonRef={menu.buttonRef} testId="deck-turn-display" />
        </div>
        <ViewBand t={t} kind={TURN_KIND} screen={SCREEN_TURN} onShow={menu.show} />
        {menu.open && <TurnFace t={t} faceRef={menu.faceRef} part={menu.part} />}
        <SplitBar t={t} testId="deck-turn-split" />
        {readFailure && (
          <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
            <span>{t('deck.read_failed')}</span>
            <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
          </div>
        )}
        <PeerDownNote down={peers.down} t={t} />
        {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
        {view === TURN_PROPOSALS && (
          <div className="deck-inbox" data-testid="deck-inbox">
            {loaded && proposals.length === 0 && <p className="dim" data-testid="deck-proposals-empty">{t('deck.proposal_empty')}</p>}
            {proposalRows.length > 0 && table('proposals', null, proposalRows, lineColumns)}
          </div>
        )}
        {view === TURN_WATCH && (
          <WatchView
            seeAll={<SeeAll news={news} changes={shown.changes} t={t} />}
            newsTable={looks.length > 0 ? table('news', t('deck.watch_news'), looks, lineColumns) : null}
            changedTable={changedRows.length > 0 ? table('changed', t('deck.inbox_changed'), changedRows, lineColumns, NO_HEADINGS) : null}
            loaded={loaded} t={t}
          />
        )}
        {view === TURN_QUESTIONS && loaded && questions.length === 0 && !cutAway(QUESTION) && <p className="dim" data-testid="deck-empty">{t('deck.empty')}</p>}
        {view === TURN_QUESTIONS && loaded && cutAway(QUESTION) && <p className="dim" data-testid="deck-turn-none-shown">{t('deck.turn_none_shown')}</p>}
        {view === TURN_QUESTIONS && questions.length > 0 && table('open', null, questions, lineColumns)}
        {view === TURN_DOS && loaded && dos.length === 0 && !cutAway(DO) && <p className="dim" data-testid="deck-do-empty">{t('deck.do_empty')}</p>}
        {view === TURN_DOS && loaded && cutAway(DO) && <p className="dim" data-testid="deck-turn-none-shown">{t('deck.turn_none_shown')}</p>}
        {view === TURN_DOS && dos.length > 0 && table('do', null, dos, doColumns)}
        {view === TURN_QUESTIONS && answeredRows.length > 0 && table('answered', t('deck.group_answered'), answeredRows, goColumns)}
      </ZoomBody>
    </div>
  )
}
