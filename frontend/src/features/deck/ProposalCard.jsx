// One proposal (the bundle a tab put forward) as one row of the table of "your turn", read as a pull request is read. Its title cell says what the proposal does (the sentence the tab
// gave it; a bundle made before there was one names the titles of its first rows and how many rows it adds, moves and cancels instead), under it those counts, why and out of what conversation; where the
// rows land, who put it forward (the tier and the tab's title, never the tab's id) and its machine are in the columns, and are not said twice. Under the cells stands the line of actions, always: the "Talk ›" to that
// conversation: to the tab that put it forward, or to the tab of its tier when that tab is gone (the backend decides which, no fork is made; the sentence
// of the proposal is only written in the input field). Beside it the line has "Pass" (decide the whole bundle by what it recommends) and "Take back", and one line
// for a sentence (it may be empty; under the buttons when the card is narrow): a press decides or takes back at once, with the sentence in the line (trimmed) if there is one, which is kept
// in the record of the rows and told to the tab that put the proposal forward. There is no second step and no undo; a bundle taken back stays as a row that says so. The ▸ opens the tree of what it would do, drawn with the parts of the list (ProposalTree). The rows of no proposal stand in one row of their own,
// whose title says so, and have "Pass" only, which decides at once with no line (there is no tab to say a sentence to). A proposal of the other machine has the same buttons: its decision is carried to
// that machine, which writes it in its book and tells its tab (proposalDecide.js); a machine that does not answer is said in the row and nothing is written. A proposal that stands under two headings is one: a press holds every place of it (sharedRowState.js).
// An entry the rules would refuse now (`problems`, said by the backend before anything is pressed) is marked on its row of the tree, in the title cell and in the state column ("N cannot be passed"), and "Pass" decides only the entries
// that pass (each alone, the sentence with the last; none to pass: it cannot be pressed): the row stays with the ones left for the tab that put them forward to mend, and a bundle that has some is not in the count.

import { useState } from 'react'
import { applyBundleDecided, applyEntryDecided } from './deckState.js'
import { DrawerToggle } from './RowDrawer.jsx'
import RowCells from './RowCells.jsx'
import RowHead from './RowHead.jsx'
import { blockedCount, bundleKey, nothingPasses, proposalEntryKey } from './proposalData.js'
import { refusedEntries } from './refusedRows.js'
import { confirmBundleEntry, decideBundle, decidePassing, withdrawBundle } from './proposalDecide.js'
import { countsText } from './proposalTree.js'
import { touchIsKnown, touchOf, touchText } from './lastTouch.js'
import ProposalForm, { hasForm } from './ProposalForm.jsx'
import ProposalNote from './ProposalNote.jsx'
import ProposalTree from './ProposalTree.jsx'
import { openPreferringApp } from '../../_common/appLink.js'
import { errorText } from './YourTurnRow.jsx'
import { proposalPrefill } from './talkPrefill.js'
import { useGoToConversation } from './useGoToConversation.js'
import { useSharedRowState } from './sharedRowState.js'
import { counterpartOf } from './yourTurnRow.js'

// What a proposal holds while it is decided: the press on its way, the failure, and the sentence of its line (it stays when a decision is refused)
const UNDECIDED = Object.freeze({ deciding: false, withdrawing: false, error: null, note: '' })

/** @param {{ turn: object, places?: number, columns: string[], t: Function }} props `turn` is the row of the table (`turnRowOf`): `payload` is the bundle, `tab` the tab that put it forward */
export default function ProposalCard({ turn, places, columns, t }) {
  const bundle = turn.payload
  const loose = bundle.id === null
  const here = !bundle.machine
  // A proposal of another machine has no tab on this one (its id could be any)
  const counterpart = here ? counterpartOf(bundle.tab, turn.tab) : null
  const [open, setOpen] = useState(false)
  const [{ deciding, withdrawing, error, note }, patch] = useSharedRowState(turn.key, UNDECIDED)
  const busy = deciding || withdrawing
  const heading = turn.item.title
  const counts = countsText(bundle.entries, t)
  const { go, opening, error: openError } = useGoToConversation(counterpart, null, loose ? null : { book: bundle.book, id: bundle.id }, proposalPrefill(bundle, heading, t))
  const blocked = blockedCount(bundle)

  const decide = async () => {
    patch({ deciding: true, error: null })
    try {
      if (blocked > 0) {
        // Entries the rules would refuse are left for the tab that put them forward: only the ones that pass are decided, and the row stays with the rest
        await decidePassing(bundle, note.trim(), (entry) => applyEntryDecided(bundleKey(bundle), proposalEntryKey(entry)))
        patch({ note: '', deciding: false })
        return
      }
      await decideBundle(bundle, note.trim())
      applyBundleDecided(bundleKey(bundle))
    } catch (caught) {
      patch({ error: caught, deciding: false })
    }
  }

  const withdraw = async () => {
    patch({ withdrawing: true, error: null })
    try {
      await withdrawBundle(bundle, note.trim())
      applyBundleDecided(bundleKey(bundle))
    } catch (caught) {
      patch({ error: caught, withdrawing: false })
    }
  }

  // The entries a refused decision is about: the rest of the bundle was not written (a bundle is decided whole or not at all), and the ones that
  // pass can be decided alone.
  const titleOf = (item, entryId) => (bundle.entries.find((entry) => entry.item.id === item) ?? bundle.entries.find((entry) => entry.id === entryId))?.item.title
  const refused = loose ? [] : refusedEntries(error, t)
  const refusedIds = new Set(refused.map((one) => one.entry))
  const passing = refused.length ? bundle.entries.filter((entry) => entry.id !== null && !refusedIds.has(entry.id)) : []

  const passRest = async () => {
    patch({ deciding: true })
    try {
      for (const entry of passing) {
        await confirmBundleEntry(bundle, entry)
        applyEntryDecided(bundleKey(bundle), proposalEntryKey(entry))
      }
      patch({ deciding: false })
    } catch (caught) {
      patch({ error: caught, deciding: false })
    }
  }

  // what the columns say of the row (the state, the machine and the tier that put it forward); a proposal has no day
  const cells = { machine: bundle.machine || null, state: turn.state, due: '', deadline: '', dueMark: null, isOperator: false, tier: turn.tier }
  const shown = error || openError
  return (
    <div className="deck-table-row deck-turn-row deck-turn-proposal" data-testid="deck-proposal" data-book={bundle.book} data-proposal={bundle.id ?? ''} data-machine={bundle.machine || undefined}>
      <DrawerToggle open={open} onToggle={() => setOpen(!open)} title={heading} t={t} />
      <RowHead row={{ title: heading, level: 'proposal' }} onGo={null} places={places} titleTestId="deck-proposal-title">
        {(bundle.summary || loose) && counts && <span className="deck-turn-line" data-testid="deck-proposal-counts">{counts}</span>}
        {blocked > 0 && <span className="deck-turn-line deck-proposal-blocked" data-testid="deck-proposal-blocked">{t('deck.proposal_blocked_head', { count: blocked })}</span>}
        {touchIsKnown(bundle) && <span className="deck-turn-line deck-turn-touch" data-testid="deck-proposal-touch">{touchText(touchOf(bundle.last_touch), t)}</span>}
        {bundle.reason && !hasForm(bundle) && <span className="deck-turn-line deck-proposal-reason" data-testid="deck-proposal-reason">{t('deck.proposal_reason_line', { text: bundle.reason })}</span>}
        {bundle.context && <span className="deck-turn-line deck-proposal-context" data-testid="deck-proposal-context">{t('deck.proposal_context_line', { text: bundle.context })}</span>}
      </RowHead>
      <RowCells row={cells} columns={columns} places={turn.places} counterpart={counterpart} t={t} onGo={null} stateNote={blocked > 0 ? t('deck.proposal_blocked_short', { count: blocked }) : null} />
      <div className="deck-do-actions deck-turn-actions" data-testid="deck-proposal-actions">
        {here && go && !loose && <button type="button" className="deck-turn-link" disabled={opening} onClick={go} data-testid="deck-proposal-go">{t('deck.turn_go')}</button>}
        {!here && bundle.talk_url && <a className="deck-turn-link" href={bundle.talk_url} target="_blank" rel="noopener noreferrer" onClick={(event) => { event.preventDefault(); openPreferringApp(bundle.talk_url) }} data-testid="deck-proposal-talk-there">{t('deck.turn_go')}</a>}
        <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={busy || nothingPasses(bundle)} onClick={decide} data-testid="deck-proposal-decide">{t('deck.proposal_decide')}</button>
        {!loose && <button type="button" className="deck-turn-button" disabled={busy} onClick={withdraw} data-testid="deck-proposal-withdraw">{t('deck.proposal_withdraw')}</button>}
        {!loose && <ProposalNote value={note} busy={busy} onChange={(text) => patch({ note: text })} t={t} />}
      </div>
      {open && (
        <div className="deck-turn-drawer deck-proposal-body" data-testid="deck-proposal-body">
          <ProposalForm bundle={bundle} t={t} />
          <ProposalTree bundle={bundle} t={t} />
        </div>
      )}
      {shown && (
        <p className="deck-turn-error" role="alert" data-testid="deck-proposal-error-line">
          {refused.length > 0 && `${t('deck.proposal_refused_head', { count: refused.length })}\n`}
          {errorText(shown, t, titleOf)}
        </p>
      )}
      {passing.length > 0 && (
        <div className="deck-do-actions">
          <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={deciding} onClick={passRest} data-testid="deck-proposal-pass-rest">
            {t('deck.proposal_pass_rest', { count: passing.length })}
          </button>
        </div>
      )}
    </div>
  )
}
