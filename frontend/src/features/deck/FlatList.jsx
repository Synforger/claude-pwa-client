// The flat list: the tasks and the requests of the books in one column, each with the way down to it (goal › PJ) in small letters over it, in the order the operator chose over the
// whole (sortData.js) and, when asked, under headings (the band of days, the state, the tier, the milestone). A row is drawn by the same parts as in the tree (TaskRow, SubtaskRow) with
// the facts of its own book; it has no handle and no write of its own, since an order that is not the hand's has no places to give.

import { ListContext } from './ListContext.js'
import ListNode from './ListNode.jsx'
import SortHeading from './SortHeading.jsx'

/** @param {{ groups: ReturnType<typeof import('./sortData.js').groupRecords>, contexts: Map<string, object>, withAgent: boolean, t: Function }} props `contexts` is what the rows of a book read (ListContext.js), by the key of the book */
export default function FlatList({ groups, contexts, withAgent, t }) {
  return (
    <div className="deck-flat" data-testid="deck-flat">
      {groups.map((group) => (
        <section key={group.id} className="deck-group deck-flat-group" data-testid="deck-flat-group" data-group={group.id}>
          <SortHeading group={group} t={t} withAgent={withAgent} />
          {group.records.map((record) => {
            const { node, way, bookKey } = record.ref
            return (
              <ListContext.Provider key={`${bookKey}:${node.item.id}`} value={contexts.get(bookKey)}>
                <div className="deck-flat-row" data-testid="deck-flat-row">
                  {way.length > 0 && <div className="deck-flat-way" data-testid="deck-flat-way">{way.join(' › ')}</div>}
                  <ListNode node={node} />
                </div>
              </ListContext.Provider>
            )
          })}
        </section>
      ))}
    </div>
  )
}
