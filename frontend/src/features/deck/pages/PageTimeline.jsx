// The timeline of a page: what was done, decided and answered below it, a day at a time with the newest day first, or the oldest by the switch at its heading (a project's begins with "Now": what is moving and what waits). A done entry says the row it was (its title opens it over this page), the first line of its proof and
// what the work made; the first few are shown and the rest stay under "Earlier ›". Used by `Page.jsx`.

import { useState } from 'react'
import { clockOfTime } from '../doneDay.js'
import LevelTag from '../LevelTag.jsx'
import { inListOrder, useListOrder } from '../listOrderState.js'
import OrderToggle from '../OrderToggle.jsx'
import RefLine from '../RefLine.jsx'
import PageNow from './PageNow.jsx'
import { projectOf } from './pageTree.js'
import { TIMELINE_SHOWN, groupByDay, nowFromRows } from './pageFeed.js'
import { fetchTimeline } from './pageApi.js'
import { openPage, openRowOnPage } from './pageState.js'
import { useFeed } from './useFeed.js'

/** @param {{ page: import('./pageState.js').Page, book: { items: object[] }, today: string | null, t: Function }} props */
export default function PageTimeline({ page, book, today, t }) {
  const [isAll, setIsAll] = useState(false)
  const { entries: fetched } = useFeed({ page, read: fetchTimeline })
  const order = useListOrder('page_timeline')
  const entries = inListOrder(fetched, order, 'newest')
  const byId = new Map(book.items.map((row) => [row.id, row]))
  const shown = isAll ? entries : entries.slice(0, TIMELINE_SHOWN)
  const folded = entries.length - shown.length
  return (
    <section className="deck-page-timeline" aria-label={t('deck.page_timeline')} data-testid="deck-page-timeline">
      <div className="deck-page-feed-head"><OrderToggle list="page_timeline" t={t} /></div>
      {entries.length === 0 && <p className="dim" data-testid="deck-page-timeline-empty">{t('deck.page_timeline_empty')}</p>}
      <ol className="deck-page-tl">
        {page.kind === 'project' && <PageNow now={nowFromRows(page, book)} today={today} t={t} />}
        {groupByDay(shown).map((group) => (
          <li key={group.day} className="deck-page-tl-day" data-testid="deck-page-timeline-day">
            <h3>{group.label}</h3>
            <ul>
              {group.entries.map((entry) => {
                const row = byId.get(entry.item_id)
                const project = page.kind === 'goal' && row ? projectOf(row, book.items) : null
                return (
                  <li key={`${entry.kind}:${entry.item_id}:${entry.at}`} className={`deck-page-tl-entry deck-page-tl-${entry.kind}`} data-testid="deck-page-timeline-entry" data-kind={entry.kind}>
                    <div className="deck-page-tl-head">
                      {row && <LevelTag level={row.level} />}
                      <button type="button" className="deck-sheet-open deck-page-tl-title" onClick={() => row && openRowOnPage(row)}>{entry.title}</button>
                      {project && <button type="button" className="deck-page-chip deck-page-chip-project" onClick={() => openPage({ kind: 'project', book: project.book, id: project.id })} data-testid="deck-page-timeline-project">{project.title}</button>}
                      <time className="dim">{t(`deck.page_timeline_${entry.kind}`, { clock: clockOfTime(entry.at) })}</time>
                    </div>
                    {entry.line && <p><RefLine text={entry.line} /></p>}
                    {entry.refs.length > 0 && <div className="deck-page-tl-refs" data-testid="deck-page-timeline-refs">{entry.refs.map((ref, at) => <span key={at}><RefLine text={ref} /></span>)}</div>}
                  </li>
                )
              })}
            </ul>
          </li>
        ))}
      </ol>
      {folded > 0 && <button type="button" className="deck-page-link" onClick={() => setIsAll(true)} data-testid="deck-page-timeline-more">{t('deck.page_timeline_more', { count: folded })}</button>}
    </section>
  )
}
