// The cells of one row of the table, one component for each column that is a fact of the row: the mark of its state (or the handle of the hand's drag), the title (with its level tag, the way up through its own
// kind, and what the task does next, cut to a line), who holds the row (a press on the tier narrows the split to it), the due day, the state (a theme says how many rows under it are open and late), the progress
// and the estimate with its actual. A cell a row has no value for is empty, so a value keeps its place from row to row. The cells of the kinds are KindCells.jsx.

import { useState } from 'react'
import LevelTag from '../LevelTag.jsx'
import ThemeCounts from '../ThemeCounts.jsx'
import { describeRow } from '../boardRow.js'
import { isClosed } from '../boardData.js'
import { blockersOf } from '../listStats.js'
import { blockerText } from '../RowNotes.jsx'
import { doneDayOf } from '../doneDay.js'
import { holderOf, holderText } from '../holderLabel.js'
import { isEstimateDue } from '../dueKind.js'
import { dayText, pctText } from '../listFormat.js'
import { milestoneLeftText } from '../milestoneData.js'
import { openProposals } from '../seatState.js'
import { chooseSplit } from '../splitState.js'
import { BELOW, tierChoiceOf } from '../splitScope.js'
import { ROW_MARK, STATE_MARK } from '../stateMarks.js'
import { hasPage, openRowTarget } from './openRowTarget.js'
import { CancelReason, LateTasks, WorkingChildren } from './NameNotes.jsx'
import PlaceBox from './PlaceBox.jsx'
import PlacesMark from './PlacesMark.jsx'
import { parentKeyOf } from './dragParent.js'
import { useBookReads, useTableBook } from './TableContext.js'
import '../RowWrite.css'

const LEVEL_OF_KIND = { theme: 'goal', milestone: 'milestone', project: 'project', task: 'task', request: 'subtask' }
const NESTING_KINDS = new Set(['theme', 'milestone'])

/** The mark at the head of a row, which says its state by a shape and is not pressed; with the hand's order first it is the handle a row is dragged by (also by the arrow keys). A theme has no state, so no mark. */
export function MarkCell({ row, draggable }) {
  const { t, handlers, drag } = useTableBook()
  if (draggable) {
    return (
      <button type="button" className={`deck-table-handle${drag?.id === row.item.id && drag.parent === parentKeyOf(row.item) ? ' deck-table-handle-dragging' : ''}`} aria-label={t('deck.table_handle')} title={t('deck.table_handle')} {...handlers} data-testid="deck-table-handle">⠿</button>
    )
  }
  return <div className={`deck-table-mark deck-table-mark-${row.state ?? 'none'}`} aria-hidden="true">{row.state ? ROW_MARK[row.state] || '○' : ''}</div>
}

function OpenButton({ item, className, children }) {
  return <button type="button" className={className} onClick={() => openRowTarget(item)} data-testid="deck-table-open" data-has-page={hasPage(item) || undefined}>{children}</button>
}

/** What a task does next, cut to one line with "…" at the end; a press opens it whole (and shuts it again). */
function NextStep({ text }) {
  const { t } = useTableBook()
  const [open, setOpen] = useState(false)
  return (
    <small className={`deck-table-next${open ? ' deck-table-next-open' : ''}`}>
      <button type="button" className="deck-table-next-button" aria-expanded={open} title={open ? t('deck.table_next_shut') : t('deck.table_next_open')} onClick={() => setOpen((was) => !was)} data-testid="deck-table-next-step">
        {t('deck.list_next_step', { text })}
      </button>
    </small>
  )
}

/** The "⋯" that closes a theme or a milestone, drawn only for the operator on this machine's own book (a row that is closed, and the standing theme, are not closed). */
export function CloseButton({ item }) {
  const { t } = useTableBook()
  const ask = useBookReads(item)?.ask
  if (!ask || (item.level !== 'goal' && item.level !== 'milestone') || item.permanent_key || isClosed(item)) return null
  return <button type="button" className="deck-goal-close" aria-label={t('deck.goal_close_open', { title: item.title })} title={t('deck.goal_close_hint')} onClick={() => ask.closeGoal(item)} data-testid="deck-goal-close-open">⋯</button>
}

/** The rows and books a task waits for, one line each: "Waiting for: <row> (<who holds it>)". What it waits for in words is in its state. */
function Blockers({ item }) {
  const table = useTableBook()
  const facts = useBookReads(item)?.facts
  if (!facts || isClosed(item)) return null
  return blockersOf(item, facts).filter((blocker) => blocker.kind !== 'wait').map((blocker) => (
    <small key={`${blocker.kind}:${blocker.title || blocker.book}`} className="deck-table-blocker" data-testid="deck-table-blocker">{blockerText(blocker, table)}</small>
  ))
}

/** The level tag of a row's title, as the table draws it and the gantt draws it too. */
export function KindTag({ row }) {
  return <LevelTag level={LEVEL_OF_KIND[row.kind]} />
}

/** The line of a title that the table and the gantt share: the title pressed to open the row, inside the boxes of the way up through the row's own kind (a theme in a theme). */
export function TitleLine({ row }) {
  const { t, wayOf } = useTableBook()
  const { item, kind } = row
  const way = NESTING_KINDS.has(kind) ? wayOf(item) : []
  const title = <OpenButton item={item} className="deck-table-title-button">{item.title}</OpenButton>
  return (
    <span className="deck-table-title-line">
      {way.length > 0 ? <PlaceBox way={way} leaf={title} leafTone={LEVEL_OF_KIND[kind]} here t={t} /> : title}
    </span>
  )
}

/** The title cell: the level tag, the line of the title and, under a task that is not closed, what it does next and what it waits for. A request stands one step in. */
export function NameCell({ row, request, places = 1 }) {
  const { item, kind } = row
  return (
    <div className="deck-table-cell deck-table-name" data-column="name">
      <KindTag row={row} />
      <span className="deck-table-title">
        <TitleLine row={row} />
        <PlacesMark count={places} />
        {kind === 'task' && item.next_step && !isClosed(item) && <NextStep text={item.next_step} />}
        {(kind === 'task' || kind === 'request') && <Blockers item={item} />}
        {(kind === 'theme' || kind === 'project') && <LateTasks item={item} />}
        <WorkingChildren item={item} />
        <CancelReason item={item} />
      </span>
      <CloseButton item={item} />
      {request && <span className="deck-table-request-mark" aria-hidden="true" />}
    </div>
  )
}

/** Who holds the row. The tag of a tier narrows the split to the tier when it is pressed; the operator's tag and a person's name are not a tier and are only read. */
export function HolderCell({ row }) {
  const { t, withAgent } = useTableBook()
  const holder = holderOf(row.item, row.tier)
  if (!holder) return <div className="deck-table-cell" data-column="assignee" data-label={t('deck.table_column_assignee')} />
  const text = holderText(holder, { t, withAgent, machine: row.item.machine || null })
  return (
    <div className="deck-table-cell" data-column="assignee" data-label={t('deck.table_column_assignee')}>
      {holder.kind === 'tier'
        ? <button type="button" className="deck-tag deck-table-tier" title={t('deck.table_narrow_to', { tier: text })} onClick={() => chooseSplit({ tier: tierChoiceOf(BELOW, holder.tier.id) })} data-testid="deck-table-tier">{text}</button>
        : <span className={`deck-tag${holder.kind === 'operator' ? ' deck-tag-operator' : ''}`} data-testid="deck-table-holder">{text}</span>}
    </div>
  )
}

/** The due day, pale when it is only an estimate and red when it has passed; a milestone says under it how many days are left. A row that is closed has none to come. */
export function DueCell({ row }) {
  const { t, today } = useTableBook()
  const info = describeRow(row.item)
  const left = row.kind === 'milestone' ? milestoneLeftText(row.item, t, today) : ''
  return (
    <div className="deck-table-cell" data-column="due" data-label={t('deck.table_column_due')}>
      {info.due && !isClosed(row.item) && (
        <span className={`deck-table-due${info.dueMark ? ` deck-row-due-${info.dueMark}` : ''}${isEstimateDue(row.item) ? ' deck-table-due-estimate' : ''}`} data-testid="deck-table-due">
          {dayText(info.due, today)}
          {isEstimateDue(row.item) && <span className="deck-table-estimate-tag">{t('deck.table_due_estimate')}</span>}
        </span>
      )}
      {left && <small className="deck-table-left" data-testid="deck-table-left">{left}</small>}
    </div>
  )
}

/** The ⚑ deadline day, which the operator moves with a press (a book of another machine only reads it). A row that is closed has none to come. */
export function DeadlineCell({ row }) {
  const { t, today } = useTableBook()
  const ask = useBookReads(row.item)?.ask
  const { item } = row
  const info = describeRow(item)
  const label = t('deck.table_column_deadline')
  if (!item.deadline || isClosed(item)) return <div className="deck-table-cell" data-column="deadline" data-label={label} />
  const mark = info.dueMark ? ` deck-row-due-${info.dueMark}` : ''
  return (
    <div className="deck-table-cell" data-column="deadline" data-label={label}>
      {ask
        ? <button type="button" className={`deck-table-deadline${mark}`} aria-label={t('deck.deadline_open', { title: item.title, date: item.deadline })} onClick={() => ask.moveDeadline(item)} data-testid="deck-table-deadline">{t('deck.list_deadline', { date: dayText(item.deadline, today) })}</button>
        : <span className={`deck-table-deadline${mark}`} data-testid="deck-table-deadline">{t('deck.list_deadline', { date: dayText(item.deadline, today) })}</span>}
    </div>
  )
}

/** The state with its shape; a row that waits says on whom, a row that is done says the day. A theme has no state: it says how many of the rows under it are open and how many of those are late. */
export function StateCell({ row }) {
  const { t, today } = useTableBook()
  const { item, state } = row
  if (row.kind === 'theme') {
    return (
      <div className="deck-table-cell" data-column="state" data-label={t('deck.table_column_state')}>
        <ThemeCounts item={item} t={t} testId="deck-table-theme-counts" />
        {row.proposalCount > 0 && <button type="button" className="deck-table-theme-proposals" onClick={openProposals} data-testid="deck-table-theme-proposals">{t('deck.list_goal_proposals', { count: row.proposalCount })}</button>}
      </div>
    )
  }
  const label = t(state === 'done_ready' ? 'deck.state_done_ready' : `deck.state_${state}`)
  const doneDay = item.state === 'done' ? dayText(doneDayOf(item), today) : ''
  const waiting = state === 'waiting' && item.waiting_on ? t('deck.table_waiting_on', { who: item.waiting_on }) : ''
  const { situation } = item
  const going = row.kind === 'project' && situation && situation.level !== 'on_track' && !isClosed(item) ? situation : null
  return (
    <div className="deck-table-cell" data-column="state" data-label={t('deck.table_column_state')}>
      <span className={`deck-table-state deck-table-state-${state}`} data-testid="deck-table-state" data-state={state}>
        {STATE_MARK[state]} {waiting || label}{doneDay && ` ${doneDay}`}
      </span>
      {going && <span className={`deck-situation deck-situation-${going.level}`} title={going.why.join('\n')} data-testid="deck-table-situation" data-level={going.level}>{t(`deck.situation_${going.level}`)}</span>}
    </div>
  )
}

/** "PJ done 1 / 5" with a bar for a milestone (and "Tasks done 0 / 1" on a line of its own under it when tasks stand straight under it), "Tasks …" for a PJ, "Requests …" for a task that has some; nothing for a row with none under it. */
export function ProgressCell({ row }) {
  const { t } = useTableBook()
  const { progress, kind } = row
  const label = t('deck.table_column_progress')
  const empty = <div className="deck-table-cell" data-column="progress" data-label={label} />
  if (!progress || kind === 'request' || kind === 'theme') return empty
  const tasks = kind === 'milestone' && progress.tasks?.total > 0 ? progress.tasks : null
  if (progress.total === 0 && !tasks) return kind === 'milestone' || kind === 'project' ? <div className="deck-table-cell" data-column="progress" data-label={label}>—</div> : empty
  const total = progress.total + (tasks?.total ?? 0)
  const done = progress.done + (tasks?.done ?? 0)
  return (
    <div className="deck-table-cell" data-column="progress" data-label={label}>
      {progress.total > 0 && <span data-testid="deck-table-progress">{t(`deck.table_progress_${kind}`, { done: progress.done, total: progress.total })}</span>}
      {tasks && <span data-testid="deck-table-progress-tasks">{t('deck.table_progress_milestone_tasks', { done: tasks.done, total: tasks.total })}</span>}
      {kind !== 'task' && <span className={`deck-table-meter deck-table-meter-${kind}`} aria-hidden="true"><i style={{ width: `${Math.round((done / total) * 100)}%` }} /></span>}
    </div>
  )
}

/** The estimate of a PJ with its actual, as shares of the 7-day window. */
export function EstimateCell({ row }) {
  const { t } = useTableBook()
  const { progress } = row
  const text = progress && progress.estimate_pct !== null ? t('deck.table_estimate', { estimate: pctText(progress.estimate_pct), actual: progress.actual_pct === null ? '—' : pctText(progress.actual_pct) }) : ''
  return <div className="deck-table-cell" data-column="estimate" data-label={t('deck.table_column_estimate')} data-testid="deck-table-estimate">{text}</div>
}
