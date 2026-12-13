// One proposal (the bundle a tab put forward, with the reason it gave) as one card. Shut it shows who put it forward, why, how many entries
// it holds and the "Talk ›" to that tab's conversation; the ▸ opens the tree of what it would do and the one button that decides the whole
// bundle by what it recommends. Each entry in the tree has its own button for deciding it alone.

import { useState } from 'react'
import { postConfirm, postDecideProposal } from './deckApi.js'
import { applyBundleDecided } from './deckState.js'
import { DrawerToggle } from './RowDrawer.jsx'
import { bundleKey } from './proposalData.js'
import ProposalTree from './ProposalTree.jsx'
import { errorText } from './YourTurnRow.jsx'
import { useGoToConversation } from './useGoToConversation.js'
import { counterpartOf } from './yourTurnRow.js'

/** Decide the bundle: one door for a proposal, and for the provisional rows of no proposal one confirm for each row. */
async function decideBundle(bundle) {
  if (bundle.id !== null) return postDecideProposal({ book: bundle.book, proposal: bundle.id })
  for (const entry of bundle.entries) await postConfirm({ book: bundle.book, id: entry.item.id })
  return null
}

/** @param {{ bundle: object, tab: object | null, t: Function }} props `tab` is the tab that put the bundle forward, from the list of tabs */
export default function ProposalCard({ bundle, tab, t }) {
  const counterpart = counterpartOf(bundle.tab, tab)
  const { go, opening, error: openError } = useGoToConversation(counterpart)
  const [open, setOpen] = useState(false)
  const [deciding, setDeciding] = useState(false)
  const [error, setError] = useState(null)
  const who = counterpart ? counterpart.name : t('deck.proposal_loose')

  const decide = async () => {
    setDeciding(true)
    setError(null)
    try {
      await decideBundle(bundle)
      applyBundleDecided(bundleKey(bundle))
    } catch (caught) {
      setError(caught)
      setDeciding(false)
    }
  }

  const shown = error || openError
  return (
    <article className="deck-proposal" data-testid="deck-proposal" data-book={bundle.book} data-proposal={bundle.id ?? ''}>
      <div className="deck-proposal-head">
        <DrawerToggle open={open} onToggle={() => setOpen(!open)} title={who} t={t} />
        <span className="deck-proposal-who">
          <span className="deck-proposal-tab" data-testid="deck-proposal-tab">{counterpart?.kind === 'fork' ? `⑂ ${who}` : who}</span>
          {bundle.name && <span className="deck-proposal-name" data-testid="deck-proposal-name">{bundle.name}</span>}
          <span className="deck-tag" data-testid="deck-proposal-count">{t('deck.proposal_count', { count: bundle.entries.length })}</span>
        </span>
        {go && <button type="button" className="deck-turn-link" disabled={opening} onClick={go} data-testid="deck-proposal-go">{t('deck.turn_go')}</button>}
        {bundle.reason && <span className="deck-proposal-reason" data-testid="deck-proposal-reason">{bundle.reason}</span>}
      </div>
      {open && (
        <div className="deck-proposal-body" data-testid="deck-proposal-body">
          <ProposalTree bundle={bundle} t={t} />
          <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={deciding} onClick={decide} data-testid="deck-proposal-decide">{t('deck.turn_decide')}</button>
        </div>
      )}
      {shown && <p className="deck-turn-error" role="alert" data-testid="deck-proposal-error-line">{errorText(shown, t)}</p>}
    </article>
  )
}
