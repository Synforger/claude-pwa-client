// The band under the bar of the task seat that says which headings and order are in force and which preset the screen opens with, as tags ("Group: milestone › state", "Order: due ↑ › state ↑", "Default: Week"). A tag
// is pressed to open the face at the part it stands for. The headings and the order are the table's; the other views show the preset only.

import { useDisplay } from '../displayState.js'
import { usePresetState } from './presetState.js'
import { effectiveSort } from './tableSort.js'
import { TABLE, groupFits, shownColumns } from './viewShape.js'

/** @param {{ t: Function, kind: string, screen: string, onShow: (part: string) => void }} props `kind` is the kind of view the page shows now, `screen` the screen whose default preset the band names */
export default function ViewBand({ t, kind, screen, onShow }) {
  const display = useDisplay()
  const presets = usePresetState()
  const isTable = kind === TABLE
  const groups = display.tableGroup.filter((group) => groupFits(group, display.rowKind))
  const sort = effectiveSort(display.tableSort, shownColumns({ columns: display.columns, rowKind: display.rowKind, groups }), display.rowKind)
  const none = t('deck.band_none')
  const tags = [
    isTable && { part: 'row_kind', name: t('deck.band_row_kind'), text: t(`deck.view_row_kind_${display.rowKind}`) },
    isTable && { part: 'group', name: t('deck.band_group'), text: groups.length > 0 ? groups.map((group) => t(`deck.view_group_${group}`)).join(' › ') : none },
    isTable && { part: 'sort', name: t('deck.band_sort'), text: sort.length > 0 ? sort.map((part) => `${t(`deck.view_column_${part.column}`)} ${part.direction === 'asc' ? '↑' : '↓'}`).join(' › ') : none },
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
