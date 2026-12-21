// One page of Deck, in the one form every page has: the way to it, its head (why and what), how far it has come, the rows under it, the questions asked below it (a project's) and its timeline.
// Which of these a kind of page has is decided here (a goal: its projects; a project: its tasks and requests, the questions; a milestone: the projects tied to it); the rows under it are the view's table
// (`PageRowsView.jsx`: the bar and the view the page saved, table, tree, kanban or gantt). Used by `PageHost.jsx`.
// The page has a zoom (`ZoomPane.jsx`) with its buttons at the right of the way at the top: the head, the progress, the questions and the timeline are drawn larger and smaller with it. The rows under the
// page are not: they are a table, a tree, a kanban or a gantt, each with the zoom of its own screen.

import ZoomBody from '../ZoomBody.jsx'
import ZoomControl from '../ZoomControl.jsx'
import ZoomPane from '../ZoomPane.jsx'
import MilestoneProjects from './MilestoneProjects.jsx'
import PageCrumbs from './PageCrumbs.jsx'
import PageHead from './PageHead.jsx'
import PageProgress from './PageProgress.jsx'
import PageQuestions from './PageQuestions.jsx'
import PageRowsView from './PageRowsView.jsx'
import PageTimeline from './PageTimeline.jsx'
import './Page.css'

const BELOW = { goal: 'deck.page_below_goal', project: 'deck.page_below_project', milestone: 'deck.page_below_milestone' }

/** @param {{ page: import('./pageState.js').Page, book: { name: string, items: object[], links: object[] }, item: object, today: string | null, withAgent: boolean, t: Function }} props `item` is the row of the page */
export default function Page({ page, book, item, today, withAgent, t }) {
  const isMilestone = page.kind === 'milestone'
  return (
    <ZoomPane screen="page" as="article" className="deck-page" data-testid="deck-page" data-kind={page.kind}>
      <div className="deck-page-top">
        <PageCrumbs item={item} book={book} t={t} />
        <ZoomControl t={t} />
      </div>
      <ZoomBody className="deck-page-part">
        <PageHead item={item} book={book} today={today} withAgent={withAgent} t={t} />
        {!isMilestone && item.progress && (
          <>
            <h2 className="deck-page-sec">{t('deck.page_progress')}</h2>
            <PageProgress item={item} book={book} today={today} t={t} />
          </>
        )}
        <h2 className="deck-page-sec">{t(BELOW[page.kind])}</h2>
        {isMilestone && <MilestoneProjects milestone={item} book={book} today={today} t={t} />}
      </ZoomBody>
      {!isMilestone && <PageRowsView item={item} t={t} />}
      <ZoomBody className="deck-page-part">
        {page.kind === 'project' && (
          <>
            <h2 className="deck-page-sec">{t('deck.page_questions')}</h2>
            <PageQuestions page={page} book={book} t={t} />
          </>
        )}
        <h2 className="deck-page-sec">{t('deck.page_timeline')}</h2>
        <PageTimeline page={page} book={book} today={today} t={t} />
      </ZoomBody>
    </ZoomPane>
  )
}
