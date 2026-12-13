// What the tabs put forward, one card for each bundle (ProposalCard), the oldest first. The operator decides here, or says what is wrong in
// the conversation of the tab that put it forward.

import ProposalCard from './ProposalCard.jsx'
import { bundleKey } from './proposalData.js'

/** @param {{ bundles: object[], tabOf: (bundle: object) => object | null, loaded: boolean, t: Function }} props */
export default function Proposals({ bundles, tabOf, loaded, t }) {
  return (
    <section className="deck-group" data-testid="deck-group-proposals">
      {loaded && bundles.length === 0 && <p className="dim" data-testid="deck-proposals-empty">{t('deck.proposal_empty')}</p>}
      <div className="deck-group-rows">
        {bundles.map((bundle) => <ProposalCard key={bundleKey(bundle)} bundle={bundle} tab={tabOf(bundle)} t={t} />)}
      </div>
    </section>
  )
}
