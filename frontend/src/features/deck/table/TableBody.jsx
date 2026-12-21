// The lines of the table as the headings put them (a line is a row of the table, or what the screen's `renderLine` draws for it, as "your turn" does): each node of the tree `groupRows` made, a heading with its nodes under it (shut when it is folded), a line of a row, or the folded line of a row that stands in two places.

import FoldedLine from './FoldedLine.jsx'
import TableHeading from './TableHeading.jsx'
import TableRow from './TableRow.jsx'
import { useTableBook } from './TableContext.js'

/** @param {{ nodes: import('./groupTree.js').Node[], columns: string[], depth?: number }} props `columns` are the columns after the title */
export default function TableBody({ nodes, columns, depth = 0 }) {
  const { shut, renderLine } = useTableBook()
  return nodes.map((node) => {
    if (node.type === 'line') return renderLine ? renderLine(node) : <TableRow key={node.id} line={node} columns={columns} />
    if (node.type === 'folded') return <FoldedLine key={node.id} node={node} />
    const open = !shut.has(node.id)
    return (
      <div key={node.id} className="deck-table-body" data-testid="deck-table-body">
        <TableHeading node={node} depth={depth} open={open} />
        {open && <TableBody nodes={node.nodes} columns={columns} depth={depth + 1} />}
      </div>
    )
  })
}
