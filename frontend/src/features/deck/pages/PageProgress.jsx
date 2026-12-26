// How far the page's row has come, as the backend works it out from below (`pageProgress.js`): the done of all as a bar and a number (what is cancelled is outside), the estimate against what was spent (and its
// head and children), what is moving, waiting and not begun, the last thing done, the days the waiting tasks are to be looked at again, and for a goal the projects that are late or at risk with the reasons Deck gives.
// Nothing here is written by anyone. Used by `Page.jsx`.

import { dayOfTime } from '../doneDay.js'
import { dayText, pctText } from '../listFormat.js'
import LevelTag from '../LevelTag.jsx'
import { barShare, progressOf } from './pageProgress.js'
import { childrenOf, descendantsOf } from './pageTree.js'
import { openPage } from './pageState.js'

/** The days the waiting tasks under a row are to be looked at again, each with how many: `[{ day, count }]` in the order of the days, and how many wait with no day. */
function lookAgainDays(items, row) {
  const waiting = descendantsOf(items, row.id).filter((task) => task.level === 'task' && task.state === 'waiting')
  const counts = new Map()
  for (const task of waiting.filter((one) => one.next_check)) counts.set(task.next_check, (counts.get(task.next_check) ?? 0) + 1)
  return { total: waiting.length, days: [...counts.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([day, count]) => ({ day, count })), undated: waiting.filter((task) => !task.next_check).length }
}

/** The projects of a goal that are not on track, with the reasons. */
const flaggedProjects = (items, goal) => childrenOf(items, goal.id).filter((row) => row.level === 'project' && row.situation && row.situation.level !== 'on_track')

/** The split of a share into the head's and the children's, when the row says both. */
const splitText = (item, t) => (item.estimate_head_pct != null && item.estimate_children_pct != null
  ? t('deck.page_progress_split_shares', { head: pctText(item.estimate_head_pct), children: pctText(item.estimate_children_pct) })
  : '')

/** @param {{ item: object, book: { items: object[] }, today: string | null, t: Function }} props `item` is the row of a goal or a project */
export default function PageProgress({ item, book, today, t }) {
  const progress = progressOf(item)
  if (!progress) return null
  const items = book.items
  const below = childrenOf(items, item.id)
  const cancelled = below.filter((row) => row.state === 'cancelled').length
  const kind = item.level === 'goal' ? 'project' : 'task'
  const lastDone = [...descendantsOf(items, item.id)].filter((row) => row.state === 'done' && row.done_at).sort((a, b) => b.done_at.localeCompare(a.done_at))[0]
  const again = lookAgainDays(items, item)
  const flagged = item.level === 'goal' ? flaggedProjects(items, item) : []
  const share = barShare(progress.done, progress.total)
  const spent = item.actual_head_pct != null && item.actual_children_pct != null
    ? t('deck.page_progress_spent_shares', { head: pctText(item.actual_head_pct), children: pctText(item.actual_children_pct) })
    : ''
  return (
    <section className="deck-page-progress" aria-label={t('deck.page_progress')} data-testid="deck-page-progress">
      <div className="deck-page-progress-cell">
        <div className="deck-page-big" data-testid="deck-page-progress-count">
          {t(`deck.page_progress_${kind}`, { done: progress.done, total: progress.total })}
          {cancelled > 0 && <small>{t('deck.page_progress_cancelled', { count: cancelled })}</small>}
          {kind === 'task' && <small>{share}%</small>}
        </div>
        <div className="deck-page-meter" role="progressbar" aria-valuemin={0} aria-valuemax={progress.total} aria-valuenow={progress.done}><i style={{ width: `${share}%` }} /></div>
        <p className="deck-page-sub" data-testid="deck-page-progress-split">{t('deck.page_progress_split', { doing: progress.doing, waiting: progress.waiting, review: progress.review ?? 0, todo: progress.todo })}</p>
      </div>
      <div className="deck-page-progress-cell">
        <div className="deck-page-big" data-testid="deck-page-progress-estimate">
          {progress.estimate_pct === null ? t('deck.page_progress_no_estimate') : t('deck.page_progress_estimate', { estimate: pctText(progress.estimate_pct) })}
          {progress.estimate_pct !== null && progress.actual_pct !== null && <small>{t('deck.page_progress_actual', { actual: pctText(progress.actual_pct) })}</small>}
        </div>
        {progress.estimate_pct !== null && <div className="deck-page-meter deck-page-meter-estimate" aria-hidden="true"><i style={{ width: `${barShare(progress.actual_pct ?? 0, progress.estimate_pct)}%` }} /></div>}
        <p className="deck-page-sub" data-testid="deck-page-progress-shares">{[t('deck.page_progress_window'), splitText(item, t), spent].filter(Boolean).join(' · ')}</p>
      </div>
      {(lastDone || again.total > 0) && (
        <p className="deck-page-sub deck-page-progress-full" data-testid="deck-page-progress-last">
          {lastDone && <span data-testid="deck-page-last-done">{t('deck.page_last_done', { day: dayOfTime(lastDone.done_at), title: lastDone.title })}</span>}
          {lastDone && again.total > 0 && ' · '}
          {again.total > 0 && (
            <span data-testid="deck-page-look-again">
              {t('deck.page_look_again', { count: again.total })}
              {again.days.map(({ day, count }) => ` ${dayText(day, today)} (${t('deck.page_look_again_count', { count })})`).join(' ·')}
              {again.undated > 0 && ` · ${t('deck.page_look_again_undated', { count: again.undated })}`}
            </span>
          )}
        </p>
      )}
      {flagged.length > 0 && (
        <div className="deck-page-progress-full" data-testid="deck-page-attention">
          <p className="deck-page-sub">{t('deck.page_attention', { count: flagged.length })}</p>
          <ul>
            {flagged.map((row) => (
              <li key={row.id} className="deck-page-attention-row" data-testid="deck-page-attention-row" data-level={row.situation.level}>
                <span className={`deck-page-situation deck-page-situation-${row.situation.level}`}>{t(`deck.page_situation_${row.situation.level}`)}</span>
                <LevelTag level="project" />
                <button type="button" className="deck-page-link" onClick={() => openPage({ kind: 'project', book: row.book, id: row.id })}>{row.title}</button>
                <ul className="deck-page-why">{row.situation.why.map((why) => <li key={why}>{why}</li>)}</ul>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
