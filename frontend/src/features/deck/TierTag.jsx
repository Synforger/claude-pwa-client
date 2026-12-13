// The tag at the right of a row that says who holds it: the tier as "AP / Deck", "You" for a row of the operator, a person's name.

import { describeRow } from './boardRow.js'
import { useListBook } from './ListContext.js'
import { tierLabel } from './tierId.js'

export default function TierTag({ node }) {
  const { t, withAgent, advice } = useListBook()
  const info = describeRow(node.item, advice)
  if (info.isOperator) return <span className="deck-tag deck-tag-operator" data-testid="deck-list-assignee">{t('deck.assignee_operator')}</span>
  if (info.assignee) return <span className="deck-tag" title={info.assignee} data-testid="deck-list-assignee">{info.assignee}</span>
  if (!node.tier) return null
  const label = tierLabel(node.tier, { withAgent })
  return <span className="deck-tag" title={label} data-testid="deck-list-tier-tag">{label}</span>
}
