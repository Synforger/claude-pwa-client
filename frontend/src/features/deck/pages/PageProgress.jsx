// How far the page's row has come, from below (`pageProgress.js`): the done of all as a bar and a number (what is cancelled is outside), the estimate of its own against what was spent, what is moving,
// waiting and not begun, the last thing done, and for a goal what is late or needs a look. Nothing here is written by anyone. Used by `Page.jsx`.

import { dayOfTime } from '../doneDay.js'
import { pctText } from '../listFormat.js'
import { barShare, progressOf } from './pageProgress.js'
import { childrenOf, descendantsOf } from './pageTree.js'
import { openRowOnPage } from './pageState.js'

const LATE_MARKS = ['overdue', 'due_passed', 'late_start', 'deadline_soon']

/** The rows below a goal that are open and late or about to be, each with the mark that says it. */
function attention(item, items) {
  return descendantsOf(items, item.id)
    .filter((row) => row.level !== 'project' && row.state !== 'done' && row.state !== 'cancelled')
    .map((row) => ({ row, mark: (row.marks ?? []).find((mark) => LATE_MARKS.includes(mark)) }))
    .filter(({ mark }) => !!mark)
}

/** @param {{ item: object, book: { items: object[] }, t: Function }} props `item` is the row of a goal or a project */
export default function PageProgress({ item, book, t }) {
  const items = book.items
  const progress = progressOf(item, items)
  const below = childrenOf(items, item.id)
  const cancelled = below.filter((row) => row.state === 'cancelled').length
  const kind = item.level === 'goal' ? 'project' : 'task'
  const lastDone = [...descendantsOf(items, item.id)].filter((row) => row.state === 'done' && row.done_at).sort((a, b) => b.done_at.localeCompare(a.done_at))[0]
  const flagged = item.level === 'goal' ? attention(item, items) : []
  const share = barShare(progress.done, progress.total)
  return (
    <section className="deck-page-progress" aria-label={t('deck.page_progress')} data-testid="deck-page-progress">
      <div className="deck-page-progress-cell">
        <div className="deck-page-big" data-testid="deck-page-progress-count">
          {t(`deck.page_progress_${kind}`, { done: progress.done, total: progress.total })}
          {cancelled > 0 && <small>{t('deck.page_progress_cancelled', { count: cancelled })}</small>}
          {kind === 'task' && <small>{share}%</small>}
        </div>
        <div className="deck-page-meter" role="progressbar" aria-valuemin={0} aria-valuemax={progress.total} aria-valuenow={progress.done}><i style={{ width: `${share}%` }} /></div>
        <p className="deck-page-sub" data-testid="deck-page-progress-split">{t('deck.page_progress_split', { doing: progress.doing, waiting: progress.waiting, todo: progress.todo })}</p>
      </div>
      <div className="deck-page-progress-cell">
        <div className="deck-page-big" data-testid="deck-page-progress-estimate">
          {progress.estimate_pct === null ? t('deck.page_progress_no_estimate') : t('deck.page_progress_estimate', { estimate: pctText(progress.estimate_pct) })}
          {progress.estimate_pct !== null && progress.actual_pct !== null && <small>{t('deck.page_progress_actual', { actual: pctText(progress.actual_pct) })}</small>}
        </div>
        {progress.estimate_pct !== null && <div className="deck-page-meter deck-page-meter-estimate" aria-hidden="true"><i style={{ width: `${barShare(progress.actual_pct ?? 0, progress.estimate_pct)}%` }} /></div>}
        <p className="deck-page-sub">{t('deck.page_progress_window')}</p>
      </div>
      {lastDone && <p className="deck-page-sub deck-page-progress-full" data-testid="deck-page-last-done">{t('deck.page_last_done', { day: dayOfTime(lastDone.done_at), title: lastDone.title })}</p>}
      {flagged.length > 0 && (
        <div className="deck-page-progress-full" data-testid="deck-page-attention">
          <p className="deck-page-sub">{t('deck.page_attention', { count: flagged.length })}</p>
          <ul>
            {flagged.map(({ row, mark }) => (
              <li key={row.id}>
                <span className="deck-mark deck-mark-late">{t(`deck.mark_${mark}`)}</span>{' '}
                <button type="button" className="deck-page-link" onClick={() => openRowOnPage(row)} data-testid="deck-page-attention-row">{row.title}</button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
