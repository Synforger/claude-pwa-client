// The second place of a row that stands in two (a PJ in two themes, a task with two labels): one folded line with the title and a tag "also in N other places". The tag opens the headings above the row's own place and goes there.

import { openRowTarget } from './openRowTarget.js'
import { useTableBook } from './TableContext.js'

/** @param {{ node: import('./groupTree.js').Folded }} props */
export default function FoldedLine({ node }) {
  const { t, jump } = useTableBook()
  const { item } = node.row
  return (
    <div className="deck-table-folded" data-testid="deck-table-folded" data-row-id={item.id} data-line-id={node.id}>
      <span className="deck-table-fold-mark" aria-hidden="true">↳</span>
      <button type="button" className="deck-table-title-button" onClick={() => openRowTarget(item)}>{item.title}</button>
      <button type="button" className="deck-table-other" title={t('deck.table_other_go')} onClick={() => jump(node.homePath, node.homeId)} data-testid="deck-table-other">{t('deck.table_other_places', { count: node.others })}</button>
    </div>
  )
}
