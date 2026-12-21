// The tag a project or a gantt row wears for a milestone it works toward (`→ ◆ 12/24`, the milestone's title in its tooltip). Pressed, it goes to the page of the milestone. Used by `ProjectCard.jsx` and
// `GanttTitle.jsx`.

import { milestoneTagText } from './milestoneData.js'
import { openRowOnPage } from './pages/pageState.js'

/** @param {{ milestone: object, t: Function, today: string | null, testId: string }} props */
export default function MilestoneTag({ milestone, t, today, testId }) {
  return (
    <button type="button" className="deck-tag deck-tag-milestone" title={t('deck.milestone_toward', { title: milestone.title })} onClick={() => openRowOnPage(milestone)} data-testid={testId}>
      {milestoneTagText(milestone, t, today)}
    </button>
  )
}
