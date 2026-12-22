// The questions the operator was asked below a project and what they answered (newest first, or the oldest by the switch at its heading): the title of the question (it opens its row over this page), when it was answered and the answer. They are read from
// the questions table's door for the rows below the page that show a question (`pageFeed.js`). Used by `Page.jsx`.

import { useCallback, useMemo } from 'react'
import { clockOfTime, dayOfTime } from '../doneDay.js'
import { inListOrder, useListOrder } from '../listOrderState.js'
import OrderToggle from '../OrderToggle.jsx'
import RefLine from '../RefLine.jsx'
import { fetchQuestionsOf } from './pageApi.js'
import { questionRowsOf } from './pageFeed.js'
import { openRowOnPage } from './pageState.js'
import { useFeed } from './useFeed.js'

/** @param {{ page: import('./pageState.js').Page, book: { items: object[] }, t: Function }} props */
export default function PageQuestions({ page, book, t }) {
  const rows = useMemo(() => questionRowsOf(page, book), [page, book])
  const rowsKey = rows.map((row) => row.id).join(',')
  // eslint-disable-next-line react-hooks/exhaustive-deps -- `rowsKey` stands for `rows`: the same rows are not read again
  const read = useCallback((_row, signal) => fetchQuestionsOf(rows, signal), [rowsKey])
  const { entries: fetched } = useFeed({ page, read })
  const order = useListOrder('page_questions')
  const entries = inListOrder(fetched, order, 'newest')
  const byId = new Map(book.items.map((row) => [row.id, row]))
  const waiting = entries.filter((entry) => !entry.answer && entry.needs_human).length
  return (
    <section className="deck-page-questions" aria-label={t('deck.page_questions')} data-testid="deck-page-questions">
      <div className="deck-page-feed-head"><p className="dim deck-page-note">{t('deck.page_questions_note', { count: waiting })}</p><OrderToggle list="page_questions" t={t} /></div>
      {entries.map((entry) => (
        <article key={entry.id} className="deck-page-question" data-testid="deck-page-question">
          <div className="deck-page-question-head">
            {entry.answered_at
              ? <span className="deck-page-chip deck-page-chip-answered">{t('deck.page_answered_at', { day: dayOfTime(entry.answered_at), clock: clockOfTime(entry.answered_at) })}</span>
              : <span className="deck-page-chip">{t('deck.page_unanswered')}</span>}
            <button type="button" className="deck-sheet-open deck-page-question-title" onClick={() => byId.has(entry.item_id) && openRowOnPage(byId.get(entry.item_id))}>{entry.title}</button>
          </div>
          {entry.answer && <p><RefLine text={entry.answer} /></p>}
        </article>
      ))}
      {entries.length === 0 && <p className="dim" data-testid="deck-page-questions-empty">{t('deck.page_questions_empty')}</p>}
    </section>
  )
}
