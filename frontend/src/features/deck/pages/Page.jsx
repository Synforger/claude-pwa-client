// One page of Deck, in the one form every page has: the way to it, its head (why and what), how far it has come, the rows under it, the questions asked below it (a project's) and its timeline.
// Which of these a kind of page has is decided here (a goal: its projects; a project: its tasks and requests, the questions; a milestone: the projects tied to it); the rows under it are the view's table
// (`PageRows.jsx`), which shows what is done only while the view asks for it. Used by `PageHost.jsx`.

import { useState } from 'react'
import MilestoneProjects from './MilestoneProjects.jsx'
import PageCrumbs from './PageCrumbs.jsx'
import PageHead from './PageHead.jsx'
import PageProgress from './PageProgress.jsx'
import PageQuestions from './PageQuestions.jsx'
import PageRows from './PageRows.jsx'
import PageTimeline from './PageTimeline.jsx'
import './Page.css'

const BELOW = { goal: 'deck.page_below_goal', project: 'deck.page_below_project', milestone: 'deck.page_below_milestone' }

/** @param {{ page: import('./pageState.js').Page, book: { name: string, items: object[], links: object[] }, item: object, today: string | null, withAgent: boolean, t: Function }} props `item` is the row of the page */
export default function Page({ page, book, item, today, withAgent, t }) {
  const [showClosed, setShowClosed] = useState(false)
  const isMilestone = page.kind === 'milestone'
  return (
    <article className="deck-page" data-testid="deck-page" data-kind={page.kind}>
      <PageCrumbs item={item} book={book} t={t} />
      <PageHead item={item} book={book} today={today} withAgent={withAgent} t={t} />
      {!isMilestone && item.progress && (
        <>
          <h2 className="deck-page-sec">{t('deck.page_progress')}</h2>
          <PageProgress item={item} book={book} today={today} t={t} />
        </>
      )}
      <h2 className="deck-page-sec">
        {t(BELOW[page.kind])}
        {!isMilestone && (
          <label className="deck-page-closed-toggle">
            <input type="checkbox" checked={showClosed} onChange={(event) => setShowClosed(event.target.checked)} data-testid="deck-page-show-closed" /> {t('deck.page_show_closed')}
          </label>
        )}
      </h2>
      {isMilestone
        ? <MilestoneProjects milestone={item} book={book} today={today} t={t} />
        : <PageRows page={page} book={book} view={{ showClosed }} today={today} withAgent={withAgent} t={t} />}
      {page.kind === 'project' && (
        <>
          <h2 className="deck-page-sec">{t('deck.page_questions')}</h2>
          <PageQuestions page={page} book={book} t={t} />
        </>
      )}
      <h2 className="deck-page-sec">{t('deck.page_timeline')}</h2>
      <PageTimeline page={page} book={book} today={today} t={t} />
    </article>
  )
}
