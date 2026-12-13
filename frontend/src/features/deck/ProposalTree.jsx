// The tree of one open proposal: the steps of the way from the goal each inside the one before, in the colour of their level, and at the
// foot of the way the entries (ProposalEntry). Used by ProposalCard.jsx.

import ProposalEntry from './ProposalEntry.jsx'
import { treeOf } from './proposalTree.js'

function Nodes({ nodes, bundle, t }) {
  return nodes.map((node) => (
    <span key={node.id} className={`deck-turn-level deck-turn-level-${node.level}`} data-testid="deck-proposal-node" data-level={node.level}>
      {node.entry
        ? <ProposalEntry bundle={bundle} entry={node.entry} t={t} />
        : <span className="deck-turn-step" data-testid="deck-proposal-step">{node.title}</span>}
      <Nodes nodes={node.children} bundle={bundle} t={t} />
    </span>
  ))
}

export default function ProposalTree({ bundle, t }) {
  return (
    <div className="deck-proposal-tree" data-testid="deck-proposal-tree">
      <Nodes nodes={treeOf(bundle.entries)} bundle={bundle} t={t} />
    </div>
  )
}
