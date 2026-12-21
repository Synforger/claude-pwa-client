// The rows under a theme, a milestone or a PJ as the page's view says: the bar (the kind of view, "Display ▾" and its face) and the rows as a table, a kanban or a gantt, standing under the row of the page.
// The page opens with the preset the pages of rows chose as their default (table/useViewPage.js), and what is chosen in it stays in the page: its choices are a layer over the ones every screen reads
// (viewLayer.js), dropped when the page is left, so the seat shows what it had. Used by `Page.jsx`.

import TaskBar from '../TaskBar.jsx'
import RowsView from '../table/RowsView.jsx'
import { useCurrentView } from '../table/useCurrentView.js'
import { SCREEN_PAGE } from '../table/presetState.js'
import { useDefaultPreset } from '../table/useViewPage.js'
import { useViewLayer } from '../useViewLayer.js'

/** @param {{ item: object, t: Function }} props `item` is the row of the page (a theme, a milestone or a PJ) */
export default function PageRowsView({ item, t }) {
  const view = useCurrentView()
  const key = `${item.book}:${item.id}`
  useViewLayer(key)
  useDefaultPreset(SCREEN_PAGE, { key })
  return (
    <section className="deck-page-rows" data-testid="deck-page-rows">
      <TaskBar t={t} screen={SCREEN_PAGE} />
      <RowsView scope={{ book: item.book, rootId: item.id }} view={view} />
    </section>
  )
}
