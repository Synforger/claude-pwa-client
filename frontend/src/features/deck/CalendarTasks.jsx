// The tasks beside the grid of today, the week and the month: the rows of `calendarRows` as the tree the list draws, a goal as a band, a project as a
// card, a task as a row with its subtasks under it folded into one line (pressed open, they stand one level inside it), each level's coloured line
// running down the whole of what it holds. The folds are the list's and the gantt's (foldState.js). The rows are read only here; the list is where
// they are changed. The title of a row opens its sheet (`DeckSheet.jsx`), where the row can be changed too.

import { useState } from 'react'
import { isOpen } from './boardData.js'
import { FIRST_ROWS, firstRows } from './calendarRows.js'
import { useDisplay } from './displayState.js'
import { useFolds } from './foldState.js'
import { Days } from './RowFacts.jsx'
import { ListContext } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import OpenSheet from './OpenSheet.jsx'
import RowColumns from './RowColumns.jsx'
import SubtaskSummary from './SubtaskSummary.jsx'

const NO_ADVICE = {}

const attributes = (item) => ({ 'data-testid': 'deck-cal-row', 'data-row-id': item.id, 'data-level': item.level, 'data-state': item.state })

function Head({ item, children }) {
  const hasDay = !!(item.due || item.deadline)
  return (
    <>
      <LevelTag level={item.level} />
      <OpenSheet item={item}><span className="deck-list-title" data-testid="deck-cal-title">{item.title}</span></OpenSheet>
      {hasDay && <span className="deck-cal-days"><Days item={item} /></span>}
      {children}
    </>
  )
}

function Row({ node, pressed, openLevels }) {
  const { item } = node
  const below = node.children.map((child) => <Row key={child.item.id} node={child} pressed={pressed} openLevels={openLevels} />)
  if (item.level === 'goal') {
    return (
      <section className="deck-goal" {...attributes(item)}>
        <div className="deck-goal-head"><Head item={item} /></div>
        {below.length > 0 && <div className="deck-goal-body">{below}</div>}
      </section>
    )
  }
  if (item.level === 'project') {
    return (
      <section className="deck-project" {...attributes(item)}>
        <div className="deck-project-head"><Head item={item} /></div>
        {below.length > 0 && <div className="deck-project-body">{below}</div>}
      </section>
    )
  }
  if (item.level === 'subtask') {
    return (
      <div className={`deck-subtask${item.state === 'done' ? ' deck-cal-done' : ''}`} {...attributes(item)}>
        <div className="deck-task-main"><OpenSheet item={item}><span className="deck-list-title" data-testid="deck-cal-title">{item.title}</span></OpenSheet></div>
        <RowColumns node={node} />
      </div>
    )
  }
  const open = isOpen(item, pressed, openLevels)
  return (
    <div className={`deck-task${item.state === 'provisional' ? ' deck-task-provisional' : ''}${item.state === 'done' ? ' deck-cal-done' : ''}`} {...attributes(item)}>
      <div className="deck-task-main">
        <span className="deck-task-name">
          <LevelTag level="task" />
          <OpenSheet item={item}><span className="deck-list-title" data-testid="deck-cal-title">{item.title}</span></OpenSheet>
        </span>
      </div>
      <RowColumns node={node} />
      {below.length > 0 && <SubtaskSummary node={{ ...node, open }}>{open ? below : null}</SubtaskSummary>}
    </div>
  )
}

/**
 * @param {{ rows: ReturnType<import('./calendarRows.js').calendarRows>, today: string | null, withAgent: boolean, scopeKey: string, limited?: boolean, t: Function }} props
 *   `scopeKey` names the days the tasks are for (`today`, `week` or `month`), for the line under the title; `limited` (the tasks stand over the grid) writes
 *   the first few rows only, and a button under them writes the rest and folds it again
 */
export default function CalendarTasks({ rows, today, withAgent, scopeKey, limited = false, t }) {
  const { pressed, toggle } = useFolds()
  const { openLevels } = useDisplay()
  const [showAll, setShowAll] = useState(false)
  const cut = limited && !showAll && rows.count > FIRST_ROWS
  const sections = cut ? firstRows(rows.sections, FIRST_ROWS) : rows.sections
  const context = { t, today, withAgent, advice: NO_ADVICE, toggle }
  return (
    <ListContext.Provider value={context}>
      <div className="deck-group-title" data-testid="deck-cal-tasks-title">{t('deck.calendar_tasks_title', { count: rows.count })}</div>
      <p className="deck-note" data-testid="deck-cal-tasks-note">{t(`deck.calendar_tasks_note_${scopeKey}`)}</p>
      {rows.questionCount > 0 && <p className="deck-note" data-testid="deck-cal-tasks-questions">{t('deck.calendar_tasks_questions', { count: rows.questionCount })}</p>}
      {rows.sections.length === 0 && <p className="dim" data-testid="deck-cal-tasks-empty">{t('deck.calendar_tasks_empty')}</p>}
      <div className="deck-cal-tasks" data-testid="deck-cal-tasks">
        {sections.map(({ book, nodes }) => (
          <div key={book} className="deck-cal-book" data-book={book}>
            {nodes.map((node) => <Row key={node.item.id} node={node} pressed={pressed} openLevels={openLevels} />)}
          </div>
        ))}
      </div>
      {limited && rows.count > FIRST_ROWS && (
        <button type="button" className="deck-choice deck-cal-more" onClick={() => setShowAll(!showAll)} aria-expanded={showAll} data-testid="deck-cal-tasks-more">
          {showAll ? t('deck.calendar_tasks_less') : t('deck.calendar_tasks_more', { count: rows.count - FIRST_ROWS })}
        </button>
      )}
    </ListContext.Provider>
  )
}
