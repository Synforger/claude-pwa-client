// The rows under a theme, a milestone or a PJ as the page's view says: the bar (the kind of view, "Display ▾" and its face) and the rows as a table, a kanban or a gantt, standing under the head of the page. The page
// opens in the group it is in ("the kind of page × the view") as `usePageView.js` decides, and the presets of the bar are that group's. Used by `Page.jsx`.

import TaskBar from '../TaskBar.jsx'
import RowsView from '../table/RowsView.jsx'
import { kindOf } from '../table/rowRelations.js'
import { useCurrentView } from '../table/useCurrentView.js'
import { usePageView } from './usePageView.js'

/** @param {{ page: import('./pageState.js').Page, item: object, t: Function }} props `item` is the row of the page (a theme, a milestone or a PJ) */
export default function PageRowsView({ page, item, t }) {
  const view = useCurrentView()
  const { screen } = usePageView(page)
  return (
    <section className="deck-page-rows" data-testid="deck-page-rows">
      <TaskBar t={t} screen={screen} pageKind={kindOf(item)} />
      <RowsView scope={{ book: item.book, rootId: item.id }} view={view} />
    </section>
  )
}
