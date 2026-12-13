// The tasks beside the grid of today, the week and the month: the rows of `calendarRows` as the tree the list draws, a goal as a band, a project as a
// card, a task as a row with its subtasks one level inside it, each level's coloured line running down the whole of what it holds. The rows are read
// only here; the list is where they are changed.

import { Days } from './RowFacts.jsx'
import { ListContext } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import RowColumns from './RowColumns.jsx'

const NO_ADVICE = {}

const attributes = (item) => ({ 'data-testid': 'deck-cal-row', 'data-row-id': item.id, 'data-level': item.level, 'data-state': item.state })

function Head({ item, children }) {
  const hasDay = !!(item.due || item.deadline)
  return (
    <>
      <LevelTag level={item.level} />
      <span className="deck-list-title" data-testid="deck-cal-title">{item.title}</span>
      {hasDay && <span className="deck-cal-days"><Days item={item} /></span>}
      {children}
    </>
  )
}

function Row({ node }) {
  const { item } = node
  const below = node.children.map((child) => <Row key={child.item.id} node={child} />)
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
        <div className="deck-task-main"><span className="deck-list-title" data-testid="deck-cal-title">{item.title}</span></div>
        <RowColumns node={node} />
      </div>
    )
  }
  return (
    <div className={`deck-task${item.state === 'provisional' ? ' deck-task-provisional' : ''}${item.state === 'done' ? ' deck-cal-done' : ''}`} {...attributes(item)}>
      <div className="deck-task-main">
        <span className="deck-task-name">
          <LevelTag level="task" />
          <span className="deck-list-title" data-testid="deck-cal-title">{item.title}</span>
        </span>
      </div>
      <RowColumns node={node} />
      {below.length > 0 && <div className="deck-subs">{below}</div>}
    </div>
  )
}

/**
 * @param {{ rows: ReturnType<import('./calendarRows.js').calendarRows>, today: string | null, withAgent: boolean, scopeKey: string, t: Function }} props
 *   `scopeKey` names the days the tasks are for (`today`, `week` or `month`), for the line under the title
 */
export default function CalendarTasks({ rows, today, withAgent, scopeKey, t }) {
  const context = { t, today, withAgent, advice: NO_ADVICE }
  return (
    <ListContext.Provider value={context}>
      <div className="deck-group-title" data-testid="deck-cal-tasks-title">{t('deck.calendar_tasks_title', { count: rows.count })}</div>
      <p className="deck-note" data-testid="deck-cal-tasks-note">{t(`deck.calendar_tasks_note_${scopeKey}`)}</p>
      {rows.sections.length === 0 && <p className="dim" data-testid="deck-cal-tasks-empty">{t('deck.calendar_tasks_empty')}</p>}
      <div className="deck-cal-tasks" data-testid="deck-cal-tasks">
        {rows.sections.map(({ book, nodes }) => (
          <div key={book} className="deck-cal-book" data-book={book}>
            {nodes.map((node) => <Row key={node.item.id} node={node} />)}
          </div>
        ))}
      </div>
    </ListContext.Provider>
  )
}
