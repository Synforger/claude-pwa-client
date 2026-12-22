// The heading of a group of rows in the title column of the gantt: the fold, the tag and title of what the rows stand under, how many rows it holds and the "⋯" that closes a theme or a milestone. The table draws its
// headings as rows of their own (`HeadingRow.jsx`); the gantt has one line for a heading, so the values of its columns are left out.

import { CloseButton } from './TableCells.jsx'
import { HeadingFold, HeadingTitle, LEVEL_OF_GROUP } from './HeadingParts.jsx'
import { LateTasks } from './NameNotes.jsx'

/** @param {{ node: import('./groupTree.js').Heading, open: boolean }} props */
export default function TableHeading({ node, open }) {
  const { group, value } = node
  const item = LEVEL_OF_GROUP[group] ? value : null
  return (
    <div className={`deck-table-group deck-table-group-${group}`} data-testid="deck-table-group" data-group={node.id} data-group-kind={group}>
      <HeadingFold node={node} open={open} />
      <span className="deck-table-group-title" data-testid="deck-table-group-title"><HeadingTitle node={node} /></span>
      <span className="deck-table-group-count">{node.count}</span>
      {item && <CloseButton item={item} />}
      {item && (group === 'theme' || group === 'project') && <LateTasks item={item} className="deck-table-group-late" />}
    </div>
  )
}
