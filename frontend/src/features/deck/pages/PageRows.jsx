// The rows under a goal or a project as the page's table: the projects of a goal, the tasks of a project each with its requests under it (the title of a request is drawn one step in). A row's title goes to its page
// (a project) or opens its sheet over this page (a task, a request). Done and cancelled rows are left out until the view shows them, and the table says how many it leaves out. The view's own table, tree,
// kanban and gantt come from the rows view of the table unit (`table/RowsView.jsx`, `{ scope, view }`); until it is in, this plain table is what the page shows. Used by `Page.jsx`.

import { Fragment } from 'react'
import '../DoneRow.css'
import LevelTag from '../LevelTag.jsx'
import { dayText } from '../listFormat.js'
import { doneDayOf } from '../doneDay.js'
import { dueKindText } from '../dueKind.js'
import { parseTierId, tierLabel } from '../tierId.js'
import { pageRowsOf, shownRows } from './pageTree.js'
import { progressOf } from './pageProgress.js'
import { openRowOnPage } from './pageState.js'

const OPERATOR = 'operator'

function holderText(item, { t, withAgent }) {
  if (!item.assignee) return ''
  if (item.assignee === OPERATOR) return t('deck.assignee_operator')
  const tier = parseTierId(item.assignee)
  return tier ? tierLabel(tier, { withAgent }) : item.assignee
}

function stateText(item, t) {
  if (item.state === 'waiting' && item.waiting_on) return t('deck.page_state_waiting_on', { who: item.waiting_on })
  if (item.state === 'done') return `✓ ${t('deck.page_state_done', { day: doneDayOf(item) })}`
  return t(`deck.state_${item.state}`)
}

/** @param {{ page: import('./pageState.js').Page, book: object, view: { showClosed: boolean }, today: string | null, withAgent: boolean, t: Function }} props */
export default function PageRows({ page, book, view, today, withAgent, t }) {
  const { rows, hidden, closedAt } = shownRows(pageRowsOf(page, book), view)
  const words = { t, withAgent }
  const hiddenText = [hidden.done > 0 && t('deck.page_hidden_done', { count: hidden.done }), hidden.cancelled > 0 && t('deck.page_hidden_cancelled', { count: hidden.cancelled })].filter(Boolean).join(t('deck.page_hidden_join'))
  return (
    <section className="deck-page-rows" aria-label={t('deck.page_rows')} data-testid="deck-page-rows">
      <div className="deck-page-table" role="table">
        <div className="deck-page-thead" role="row">
          <span role="columnheader">{t('deck.page_col_title')}</span>
          <span role="columnheader">{t('deck.page_col_holder')}</span>
          <span role="columnheader">{t('deck.page_col_due')}</span>
          <span role="columnheader">{t('deck.page_col_state')}</span>
          <span role="columnheader">{t('deck.page_col_progress')}</span>
        </div>
        {rows.map(({ item, depth }, at) => {
          const progress = item.level === 'project' ? progressOf(item, book.items) : null
          return (
            <Fragment key={item.id}>
            {at === closedAt && <div className="deck-page-sepline dim" data-testid="deck-page-closed-line">{t('deck.page_closed_line', { count: rows.length - closedAt })}</div>}
            <div className={`deck-page-trow deck-page-trow-${item.level}${depth > 0 ? ' deck-page-trow-sub' : ''}${item.state === 'done' ? ' deck-row-done' : ''}`} role="row" data-testid="deck-page-row" data-row-id={item.id} data-level={item.level}>
              <span className="deck-page-cell deck-page-cell-title" role="cell">
                <LevelTag level={item.level} />
                <span className="deck-page-title-text">
                  <button type="button" className="deck-sheet-open deck-list-title" onClick={() => openRowOnPage(item)} data-testid="deck-page-row-title">{item.title}</button>
                  {item.state !== 'done' && item.next_step && <small className="dim">{t('deck.page_next_step', { text: item.next_step })}</small>}
                </span>
              </span>
              <span className="deck-page-cell" role="cell">{holderText(item, words) && <span className="deck-page-chip">{holderText(item, words)}</span>}</span>
              <span className="deck-page-cell" role="cell" title={dueKindText(item, t) || undefined}>{item.due ? dayText(item.due, today) : '—'}</span>
              <span className="deck-page-cell" role="cell">{stateText(item, t)}</span>
              <span className="deck-page-cell" role="cell">{progress ? t('deck.page_progress_task_short', { done: progress.done, total: progress.total }) : ''}</span>
            </div>
            </Fragment>
          )
        })}
        {rows.length === 0 && <p className="deck-page-empty dim" data-testid="deck-page-rows-empty">{t('deck.page_rows_empty')}</p>}
      </div>
      {hiddenText && <p className="deck-page-note dim" data-testid="deck-page-hidden">{t('deck.page_hidden', { text: hiddenText })}</p>}
    </section>
  )
}
