// The cells of one row of the table, one component for each column: the title (with its level tag and what the task does next), the chips of the projects of a goal or of where a task stands, who holds
// the row (a press on the tier narrows the split to it), the due day, the state, the progress and the estimate with its actual. A cell a row has no value for is empty, so a value keeps its place from row to row.

import LevelTag from '../LevelTag.jsx'
import { describeRow } from '../boardRow.js'
import { isClosed } from '../boardData.js'
import { holderOf, holderText } from '../holderLabel.js'
import { isEstimateDue } from '../dueKind.js'
import { dayText, pctText } from '../listFormat.js'
import { chooseSplit } from '../splitState.js'
import { BELOW, tierChoiceOf } from '../splitScope.js'
import { hasPage, openRowTarget } from './openRowTarget.js'

/** The projects of a goal shown as chips before "N more". */
const CHIPS_SHOWN = 2

const STATE_MARK = { doing: '▶', done_ready: '◉', waiting: '⏸', todo: '○', someday: '◌', provisional: '◇', done: '✓', cancelled: '✕' }
const ROW_MARK = { doing: '◐', done_ready: '◉', waiting: '⏸', todo: '○', someday: '◌', provisional: '◇', done: '✓', cancelled: '✕' }

/** The mark at the head of a row, which says its state by a shape and is not pressed. */
export function MarkCell({ state }) {
  return <div className={`deck-table-mark deck-table-mark-${state}`} aria-hidden="true">{ROW_MARK[state] || '○'}</div>
}

function OpenButton({ item, className, children }) {
  return <button type="button" className={className} onClick={() => openRowTarget(item)} data-testid="deck-table-open" data-has-page={hasPage(item) || undefined}>{children}</button>
}

/** The title: the level tag, the title pressed to open the row, and under a task that is not closed what it does next. A request stands one step in. */
export function NameCell({ row, request, t }) {
  const { item } = row
  return (
    <div className="deck-table-cell deck-table-name" data-column="name">
      <LevelTag level={item.level} />
      <span className="deck-table-title">
        <OpenButton item={item} className="deck-table-title-button">{item.title}</OpenButton>
        {item.level === 'task' && item.next_step && !isClosed(item) && <small data-testid="deck-table-next-step">{t('deck.list_next_step', { text: item.next_step })}</small>}
      </span>
      {request && <span className="deck-table-request-mark" aria-hidden="true" />}
    </div>
  )
}

function Chip({ item, tone }) {
  return <OpenButton item={item} className={`deck-table-chip deck-table-chip-${tone}`}>{item.title}</OpenButton>
}

/** The chips of the projects a goal holds (the first few, then "N more", then what the face keeps out); a task listed with others stands under the chips of its goal and its project. */
export function ProjectsCell({ row, t }) {
  if (row.item.level === 'goal') {
    const more = row.projects.length - CHIPS_SHOWN
    return (
      <div className="deck-table-cell deck-table-chips" data-column="pj" data-label={t('deck.table_column_pj')}>
        {row.projects.slice(0, CHIPS_SHOWN).map((project) => <Chip key={project.id} item={project} tone="project" />)}
        {more > 0 && <span className="deck-table-more" data-testid="deck-table-more">{t('deck.table_more', { count: more })}</span>}
        {row.projects.length === 0 && row.projectsHidden > 0 && <span className="deck-table-more" data-testid="deck-table-projects-hidden">{t('deck.table_projects_hidden', { count: row.projectsHidden })}</span>}
      </div>
    )
  }
  return (
    <div className="deck-table-cell deck-table-chips" data-column="pj" data-label={t('deck.table_column_pj')}>
      {row.goal && <Chip item={row.goal} tone="goal" />}
      {row.pj && <Chip item={row.pj} tone="project" />}
    </div>
  )
}

/** Who holds the row. The tag of a tier narrows the split to the tier when it is pressed; the operator's tag and a person's name are not a tier and are only read. */
export function HolderCell({ row, withAgent, t }) {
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

/** The due day, pale when it is only an estimate and red when it has passed. A row that is closed has none to come. */
export function DueCell({ row, today, t }) {
  const info = describeRow(row.item)
  const day = row.item.deadline || info.due
  return (
    <div className="deck-table-cell" data-column="due" data-label={t('deck.table_column_due')}>
      {day && !isClosed(row.item) && (
        <span className={`deck-table-due${info.dueMark ? ` deck-row-due-${info.dueMark}` : ''}`} data-testid="deck-table-due">
          {dayText(day, today)}
          {isEstimateDue(row.item) && <span className="deck-table-estimate-tag">{t('deck.table_due_estimate')}</span>}
        </span>
      )}
    </div>
  )
}

/** The state with its shape; a row that waits says on whom, a row that is done says the day. */
export function StateCell({ row, today, t }) {
  const { item, state } = row
  const label = t(state === 'done_ready' ? 'deck.state_done_ready' : `deck.state_${state}`)
  const doneDay = item.state === 'done' ? dayText((item.done_at || item.updated_at || '').slice(0, 10), today) : ''
  const waiting = state === 'waiting' && item.waiting_on ? t('deck.table_waiting_on', { who: item.waiting_on }) : ''
  return (
    <div className="deck-table-cell" data-column="state" data-label={t('deck.table_column_state')}>
      <span className={`deck-table-state deck-table-state-${state}`} data-testid="deck-table-state" data-state={state}>
        {STATE_MARK[state]} {waiting || label}{doneDay && ` ${doneDay}`}
      </span>
    </div>
  )
}

/** "PJ done 1 / 5" with a bar for a goal, "Tasks …" for a project, "Requests …" for a task that has some; nothing for a row with none under it. */
export function ProgressCell({ row, t }) {
  const { progress, item } = row
  const empty = <div className="deck-table-cell" data-column="progress" data-label={t('deck.table_column_progress')} />
  if (!progress || item.level === 'subtask') return empty
  if (progress.total === 0) return item.level === 'goal' || item.level === 'project' ? <div className="deck-table-cell" data-column="progress" data-label={t('deck.table_column_progress')}>—</div> : empty
  return (
    <div className="deck-table-cell" data-column="progress" data-label={t('deck.table_column_progress')}>
      <span data-testid="deck-table-progress">{t(`deck.table_progress_${item.level}`, { done: progress.done, total: progress.total })}</span>
      {item.level !== 'task' && <span className={`deck-table-meter deck-table-meter-${item.level}`} aria-hidden="true"><i style={{ width: `${Math.round((progress.done / progress.total) * 100)}%` }} /></span>}
    </div>
  )
}

/** The estimate of a goal or a project with its actual, as shares of the 7-day window. */
export function EstimateCell({ row, t }) {
  const { progress } = row
  const text = progress && progress.estimate_pct !== null ? t('deck.table_estimate', { estimate: pctText(progress.estimate_pct), actual: progress.actual_pct === null ? '—' : pctText(progress.actual_pct) }) : ''
  return <div className="deck-table-cell" data-column="estimate" data-label={t('deck.table_column_estimate')} data-testid="deck-table-estimate">{text}</div>
}
