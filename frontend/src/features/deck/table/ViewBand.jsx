// The band under the bar of the task seat and of "your turn" that says which headings and order are in force and which preset the screen opens with, as tags ("Group: milestone › state", "Order: due ↑ › state ↑", "Default: Week"). A tag
// is pressed to open the face at the part it stands for. The headings and the order are the table's, the gantt's and the turn's; the kanban shows the preset only.

import { useDisplay } from '../displayState.js'
import { TURN_KIND } from '../turn/turnShape.js'
import { usePresetState } from './presetState.js'
import { effectiveSort } from './tableSort.js'
import { GANTT, TABLE, groupFits, shownColumns, viewForKind } from './viewShape.js'

const arrowOf = (direction) => (direction === 'asc' ? '↑' : '↓')

/** @param {{ t: Function, kind: string, screen: string, onShow: (part: string) => void }} props `kind` is the kind of view the screen shows now (the table, "your turn" with `TURN_KIND`, the kanban or the gantt), `screen` the screen whose default preset the band names, `pageKind` the kind of the row the page stands in (null for the seat and "your turn") */
export default function ViewBand({ t, kind, screen, pageKind = null, onShow }) {
  const display = viewForKind(useDisplay(), kind)
  const presets = usePresetState()
  // the gantt draws the table's rows, so it has the table's tags
  const isTable = kind === TABLE || kind === GANTT
  const isTurn = kind === TURN_KIND
  const none = t('deck.band_none')
  const groups = (isTurn ? display.turnGroup : display.tableGroup.filter((group) => groupFits(group, display.rowKind)))
  const tableOrder = effectiveSort(display.tableSort, shownColumns({ columns: display.columns, rowKind: display.rowKind, groups, pageKind }), display.rowKind)
  const order = isTurn ? display.turnSort.map((part) => `${t(`deck.turn_sort_${part.column}`)} ${arrowOf(part.direction)}`) : tableOrder.map((part) => `${t(`deck.view_column_${part.column}`)} ${arrowOf(part.direction)}`)
  const tags = [
    isTable && { part: 'row_kind', name: t('deck.band_row_kind'), text: t(`deck.view_row_kind_${display.rowKind}`) },
    (isTable || isTurn) && { part: 'group', name: t('deck.band_group'), text: groups.length > 0 ? groups.map((group) => t(`deck.view_group_${group}`)).join(' › ') : none },
    (isTable || isTurn) && { part: 'sort', name: t('deck.band_sort'), text: order.length > 0 ? order.join(' › ') : none },
    { part: 'presets', name: t('deck.band_preset'), text: presets.defaults[screen] ?? none },
  ].filter(Boolean)
  return (
    <div className="deck-view-band" role="group" aria-label={t('deck.band')} data-testid="deck-view-band">
      {tags.map((tag) => (
        <button key={tag.part} type="button" className="deck-view-tag" data-view-band={tag.part} title={t('deck.band_press')} onClick={() => onShow(tag.part)} data-testid={`deck-view-tag-${tag.part}`}>
          <span className="deck-view-tag-name">{tag.name}</span> {tag.text}
        </button>
      ))}
    </div>
  )
}
