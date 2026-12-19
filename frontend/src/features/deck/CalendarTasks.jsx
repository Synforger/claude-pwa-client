// The tasks beside the grid of today, the week and the month: the rows of `calendarRows` as one line in the order of what to do first (the list's order), each
// row drawn as the list draws a task: its name tag, its title, the titles of the rows above it under the title, and the columns of its facts at the right.
// The rows are read only here; the list is where they are changed. The title of a row opens its sheet (`DeckSheet.jsx`), where the row can be changed too.

import { useState } from 'react'
import { FIRST_ROWS, firstRows } from './calendarRows.js'
import { ListContext } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import OpenSheet from './OpenSheet.jsx'
import RowColumns from './RowColumns.jsx'

const NO_ADVICE = {}
const PATH_SEPARATOR = ' › '

function Row({ row }) {
  const { item, path } = row
  const way = path.map((above) => above.title).join(PATH_SEPARATOR)
  return (
    <div
      className={`deck-task deck-cal-row${item.state === 'provisional' ? ' deck-task-provisional' : ''}${item.state === 'done' ? ' deck-cal-done' : ''}`}
      data-testid="deck-cal-row"
      data-row-id={item.id}
      data-level={item.level}
      data-state={item.state}
    >
      <div className="deck-task-main">
        <span className="deck-task-name">
          <LevelTag level={item.level} />
          <OpenSheet item={item}><span className="deck-list-title" data-testid="deck-cal-title">{item.title}</span></OpenSheet>
        </span>
        {way && <div className="deck-task-note deck-cal-path" title={way} data-testid="deck-cal-path">{way}</div>}
      </div>
      <RowColumns node={row} />
    </div>
  )
}

/**
 * @param {{ rows: ReturnType<import('./calendarRows.js').calendarRows>, today: string | null, withAgent: boolean, scopeKey: string, limited?: boolean, t: Function }} props
 *   `scopeKey` names the days the tasks are for (`today`, `week` or `month`), for the line under the title; `limited` (the tasks stand over the grid) writes
 *   the first few rows only, and a button under them writes the rest and folds it again
 */
export default function CalendarTasks({ rows, today, withAgent, scopeKey, limited = false, t }) {
  const [showAll, setShowAll] = useState(false)
  const cut = limited && !showAll && rows.count > FIRST_ROWS
  const sections = cut ? firstRows(rows.sections, FIRST_ROWS) : rows.sections
  const context = { t, today, withAgent, advice: NO_ADVICE }
  return (
    <ListContext.Provider value={context}>
      <div className="deck-group-title" data-testid="deck-cal-tasks-title">{t('deck.calendar_tasks_title', { count: rows.count })}</div>
      <p className="deck-note" data-testid="deck-cal-tasks-note">{t(`deck.calendar_tasks_note_${scopeKey}`)}</p>
      {rows.questionCount > 0 && <p className="deck-note" data-testid="deck-cal-tasks-questions">{t('deck.calendar_tasks_questions', { count: rows.questionCount })}</p>}
      {rows.sections.length === 0 && <p className="dim" data-testid="deck-cal-tasks-empty">{t('deck.calendar_tasks_empty')}</p>}
      <div className="deck-cal-tasks" data-testid="deck-cal-tasks">
        {sections.map(({ book, rows: bookRows }) => (
          <div key={book} className="deck-cal-book" data-book={book}>
            {bookRows.map((row) => <Row key={row.item.id} row={row} />)}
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
