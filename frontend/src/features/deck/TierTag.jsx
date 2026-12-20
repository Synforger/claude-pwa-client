// The tag at the right of a row that says who holds it: the tier as "AP / Deck", "You" for a row of the operator, a person's name.

import { holderOf, holderText } from './holderLabel.js'
import { useListBook } from './ListContext.js'

export default function TierTag({ node }) {
  const { t, withAgent } = useListBook()
  const holder = holderOf(node.item, node.tier)
  if (!holder) return null
  const text = holderText(holder, { t, withAgent, machine: node.item.machine || null })
  if (holder.kind === 'operator') return <span className="deck-tag deck-tag-operator" data-testid="deck-list-assignee">{text}</span>
  if (holder.kind === 'person') return <span className="deck-tag" title={text} data-testid="deck-list-assignee">{text}</span>
  return <span className="deck-tag" title={text} data-testid="deck-list-tier-tag">{text}</span>
}
