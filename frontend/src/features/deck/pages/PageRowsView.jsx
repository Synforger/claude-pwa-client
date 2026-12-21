// The rows under a goal or a project as the page's view says: the bar (the kind of view, "Display ▾" and its face) and the rows as a table, a tree, a kanban or a gantt, standing under the row of the page.
// The page opens with the view it saved under its own key (`item:<book>:<id>`) and "save this view for this page" keeps it there. What is chosen is the one choice every screen reads
// (seatState.js, displayState.js), so the face and the bar are the task seat's. Used by `Page.jsx`.

import TaskBar from '../TaskBar.jsx'
import RowsView from '../table/RowsView.jsx'
import { useCurrentView } from '../table/useCurrentView.js'
import { useSavedView } from '../table/useViewPage.js'

/** The key the view of the page of a row is kept under. */
export const pageKeyOf = (item) => `item:${item.book}:${item.id}`

/** @param {{ item: object, t: Function }} props `item` is the row of the page (a goal or a project) */
export default function PageRowsView({ item, t }) {
  const view = useCurrentView()
  const pageKey = pageKeyOf(item)
  useSavedView(pageKey)
  return (
    <section className="deck-page-rows" data-testid="deck-page-rows">
      <TaskBar t={t} pageKey={pageKey} />
      <RowsView scope={{ book: item.book, rootId: item.id }} view={view} />
    </section>
  )
}
