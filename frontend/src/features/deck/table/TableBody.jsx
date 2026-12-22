// The lines of the table as the headings put them (a line is a row of the table, or what the screen's `renderLine` draws for it, as "your turn" does): each node of the tree `groupRows` made, a heading as a row of the
// table, a line of a row, or the folded line of a row that stands in two places; what is under a heading that is folded is left out. Each stands in the area of lanes at its left (`LinedRow.jsx`).

import FoldedLine from './FoldedLine.jsx'
import HeadingRow from './HeadingRow.jsx'
import LinedRow from './LinedRow.jsx'
import TableRow from './TableRow.jsx'
import { headingDepth, laneRowsOf } from './laneRows.js'
import { useTableBook } from './TableContext.js'

/** @param {{ nodes: import('./groupTree.js').Node[], columns: string[], laneCount?: number }} props `columns` are the columns after the title, `laneCount` the lanes of the whole table (what the nodes need when it is not given) */
export default function TableBody({ nodes, columns, laneCount = headingDepth(nodes) }) {
  const { shut, renderLine } = useTableBook()
  return laneRowsOf(nodes, shut).map(({ node, lanes }) => (
    <LinedRow key={node.id} lanes={lanes} count={laneCount}>
      {node.type === 'heading' && <HeadingRow node={node} open={!shut.has(node.id)} columns={columns} depth={lanes.length - 1} />}
      {node.type === 'line' && (renderLine ? renderLine(node) : <TableRow line={node} columns={columns} />)}
      {node.type === 'folded' && <FoldedLine node={node} />}
    </LinedRow>
  ))
}
