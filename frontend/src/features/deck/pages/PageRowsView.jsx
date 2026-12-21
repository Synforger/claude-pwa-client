// The rows under a theme, a milestone or a PJ as the page's view says: the bar (the kind of view, "Display ▾" and its face) and the rows as a table, a kanban or a gantt, standing under the row of the page.
// The page opens with the preset the pages of rows chose as their default (table/useViewPage.js). What is chosen is the one choice every screen reads (seatState.js, displayState.js), so the face and the bar are the
// task seat's. Used by `Page.jsx`.

import TaskBar from '../TaskBar.jsx'
import RowsView from '../table/RowsView.jsx'
import { useCurrentView } from '../table/useCurrentView.js'
import { SCREEN_PAGE } from '../table/presetState.js'
import { useDefaultPreset } from '../table/useViewPage.js'

/** @param {{ item: object, t: Function }} props `item` is the row of the page (a theme, a milestone or a PJ) */
export default function PageRowsView({ item, t }) {
  const view = useCurrentView()
  useDefaultPreset(SCREEN_PAGE, { key: item.id })
  return (
    <section className="deck-page-rows" data-testid="deck-page-rows">
      <TaskBar t={t} screen={SCREEN_PAGE} />
      <RowsView scope={{ book: item.book, rootId: item.id }} view={view} />
    </section>
  )
}
