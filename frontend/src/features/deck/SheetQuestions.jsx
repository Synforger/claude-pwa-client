// The questions put to the operator on the row of an open sheet and on the rows under it, newest first: when each was answered (or that it waits), its title and its answer, read from the questions table's door
// (`pages/pageApi.js`). None, no section. Used by `ItemSheet.jsx`.

import { useCallback, useMemo } from 'react'
import { clockOfTime, dayOfTime } from './doneDay.js'
import RefLine from './RefLine.jsx'
import { fetchQuestionsOf } from './pages/pageApi.js'
import { questionRowsOf } from './pages/pageFeed.js'
import { useFeed } from './pages/useFeed.js'

/** @param {{ item: { book: string, id: number }, book: { items: object[] }, t: Function }} props `book` is the book of the row */
export default function SheetQuestions({ item, book, t }) {
  const page = useMemo(() => ({ kind: 'task', book: item.book, id: item.id }), [item.book, item.id])
  const rows = useMemo(() => questionRowsOf(page, book), [page, book])
  const rowsKey = rows.map((row) => row.id).join(',')
  // eslint-disable-next-line react-hooks/exhaustive-deps -- `rowsKey` stands for `rows`: the same rows are not read again
  const read = useCallback((_row, signal) => fetchQuestionsOf(rows, signal), [rowsKey])
  const { entries } = useFeed({ page, read })
  if (entries.length === 0) return null
  return (
    <section className="deck-sheet-questions" aria-label={t('deck.page_questions')} data-testid="deck-sheet-questions">
      <h3>{t('deck.page_questions')}</h3>
      {entries.map((entry) => (
        <article key={entry.id} data-testid="deck-sheet-question">
          <div className="deck-sheet-question-head">
            {entry.answered_at
              ? <span className="deck-page-chip deck-page-chip-answered">{t('deck.page_answered_at', { day: dayOfTime(entry.answered_at), clock: clockOfTime(entry.answered_at) })}</span>
              : <span className="deck-page-chip">{t('deck.page_unanswered')}</span>}
            <b>{entry.title}</b>
          </div>
          {entry.answer && <p><RefLine text={entry.answer} /></p>}
        </article>
      ))}
    </section>
  )
}
