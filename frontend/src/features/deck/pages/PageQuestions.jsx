// The questions the operator was asked below a project and what they answered, newest first: the title of the question (it opens its row over this page), when it was answered and the answer. The questions come
// from the questions table's door when it answers, else from the rows that hold an answer (`pageFeed.js`). Used by `Page.jsx`.

import { clockOfTime, dayOfTime } from '../doneDay.js'
import RefLine from '../RefLine.jsx'
import { fetchQuestions } from './pageApi.js'
import { questionsFromRows } from './pageFeed.js'
import { openRowOnPage } from './pageState.js'
import { useFeed } from './useFeed.js'

/** @param {{ page: import('./pageState.js').Page, book: { items: object[] }, t: Function }} props */
export default function PageQuestions({ page, book, t }) {
  const { entries } = useFeed({ page, read: fetchQuestions, fromRows: questionsFromRows })
  const byId = new Map(book.items.map((row) => [row.id, row]))
  const waiting = entries.filter((entry) => !entry.answer && entry.needs_human).length
  return (
    <section className="deck-page-questions" aria-label={t('deck.page_questions')} data-testid="deck-page-questions">
      <p className="dim deck-page-note">{t('deck.page_questions_note', { count: waiting })}</p>
      {entries.map((entry) => (
        <article key={entry.id} className="deck-page-question" data-testid="deck-page-question">
          <div className="deck-page-question-head">
            {entry.answered_at
              ? <span className="deck-page-chip deck-page-chip-answered">{t('deck.page_answered_at', { day: dayOfTime(entry.answered_at), clock: clockOfTime(entry.answered_at) })}</span>
              : <span className="deck-page-chip">{t('deck.page_unanswered')}</span>}
            <button type="button" className="deck-sheet-open deck-page-question-title" onClick={() => byId.has(entry.item_id) && openRowOnPage(byId.get(entry.item_id))}>{entry.title}</button>
          </div>
          {entry.answer && <p><RefLine text={entry.answer} titleOf={(id) => byId.get(id)?.title ?? null} onOpenRow={(id) => byId.has(id) && openRowOnPage(byId.get(id))} /></p>}
        </article>
      ))}
      {entries.length === 0 && <p className="dim" data-testid="deck-page-questions-empty">{t('deck.page_questions_empty')}</p>}
    </section>
  )
}
