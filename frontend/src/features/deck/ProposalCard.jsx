// One proposal (the bundle a tab put forward) as one card, as a pull request is read. Shut it says what the proposal does (the sentence the tab
// gave it; a bundle made before there was one names the titles of its first rows and how many rows it adds, moves and cancels instead), under it those counts and the places the
// rows land in, who put it forward (the tier and the tab's title, never the tab's id), why and out of what conversation, and the "Talk ›" to that
// conversation, always: to the tab that put it forward, or to the tab of its tier when that tab is gone (the backend decides which, no fork is made; the sentence
// of the proposal is only written in the input field). Beside it, always, the head has "Pass" (decide the whole bundle by what it recommends) and "Take back", and one line
// for a sentence (it may be empty; under the buttons when the card is narrow): a press decides or takes back at once, with the sentence in the line (trimmed) if there is one, which is kept
// in the record of the rows and told to the tab that put the proposal forward. There is no second step and no undo; a bundle taken back stays as a row that says so. The ▸ opens the tree of what it would do, drawn with the parts of the list (ProposalTree). The rows of no proposal stand in one card of their own,
// whose heading says so, and have "Pass" only, which decides at once with no line (there is no tab to say a sentence to). A proposal of the other machine has the same buttons: its decision is carried to
// that machine, which writes it in its book and tells its tab (proposalDecide.js); a machine that does not answer is said in the card and nothing is written.
// An entry the rules would refuse now (`problems`, said by the backend before anything is pressed) is marked on its row and in the head ("N entries cannot be passed"), and "Pass" decides only the entries
// that pass (each alone, the sentence with the last; none to pass: it cannot be pressed): the card stays with the ones left for the tab that put them forward to mend, and a bundle that has some is not in the count.

import { useState } from 'react'
import { applyBundleDecided, applyEntryDecided } from './deckState.js'
import { DrawerToggle } from './RowDrawer.jsx'
import PlaceBox from './table/PlaceBox.jsx'
import './table/Table.css'
import { bundleKey, proposalEntryKey } from './proposalData.js'
import { refusedEntries } from './refusedRows.js'
import { confirmBundleEntry, decideBundle, decidePassing, withdrawBundle } from './proposalDecide.js'
import { countsOf, routeOf } from './proposalTree.js'
import { touchIsKnown, touchOf, touchText } from './lastTouch.js'
import ProposalForm, { hasForm } from './ProposalForm.jsx'
import ProposalNote from './ProposalNote.jsx'
import ProposalTree from './ProposalTree.jsx'
import { openPreferringApp } from '../../_common/appLink.js'
import { machineLabel } from './agentNames.js'
import { parseTierId, tierLabel } from './tierId.js'
import { errorText } from './YourTurnRow.jsx'
import { proposalPrefill } from './talkPrefill.js'
import { useGoToConversation } from './useGoToConversation.js'
import { counterpartOf } from './yourTurnRow.js'

const FORK_MARK = '⑂'
const COUNT_ORDER = ['add', 'move', 'cancel', 'edit']
// how many row titles the heading of a bundle with no sentence names
const UNTITLED_SHOWN = 2

/** "足す 3・移す 1": what the bundle does, each kind it has. */
function countsText(entries, t) {
  const counts = countsOf(entries)
  return COUNT_ORDER.filter((kind) => counts[kind] > 0).map((kind) => t(`deck.proposal_n_${kind}`, { count: counts[kind] })).join(t('deck.proposal_n_sep'))
}

/** The heading of a bundle made before it carried a sentence of what it does: the titles of its first rows and what it does to them. */
function untitledText(entries, counts, t) {
  const titles = entries.slice(0, UNTITLED_SHOWN).map((entry) => t('deck.proposal_quoted', { title: entry.item.title })).join('')
  const more = entries.length - UNTITLED_SHOWN
  return t('deck.proposal_untitled', { titles, more: more > 0 ? t('deck.proposal_untitled_more', { count: more }) : '', counts })
}

/** Who put the bundle forward: the tier as the list names it, and the title of the tab (a fork with its mark); a tab that is gone leaves the tier. */
function whoText(bundle, counterpart, withAgent) {
  const tier = parseTierId(bundle.tier)
  const tab = counterpart && counterpart.kind !== 'gone' && counterpart.name ? `${counterpart.kind === 'fork' ? `${FORK_MARK} ` : ''}${counterpart.name}` : ''
  return [tier ? tierLabel(tier, { withAgent, machine: bundle.machine || null }) : '', tab].filter(Boolean).join(' · ')
}

/** A place of the way as a row the tag opens: the step with the book and the machine of the bundle. */
const placeItem = (step, bundle) => ({ ...step, book: bundle.book, machine: bundle.machine || null })

/** @param {{ bundle: object, tab: object | null, withAgent: boolean, bookRows: object[], t: Function }} props `tab` is the tab that put the bundle forward, from the list of tabs, `bookRows` the rows of the bundle's book (empty before they are read) */
export default function ProposalCard({ bundle, tab, withAgent, bookRows, t }) {
  const loose = bundle.id === null
  const counterpart = counterpartOf(bundle.tab, tab)
  const [open, setOpen] = useState(false)
  const [deciding, setDeciding] = useState(false)
  const [withdrawing, setWithdrawing] = useState(false)
  const [error, setError] = useState(null)
  // The sentence in the line of the head: it stays when a decision is refused
  const [note, setNote] = useState('')
  const busy = deciding || withdrawing
  const counts = countsText(bundle.entries, t)
  const heading = loose ? t('deck.proposal_loose_title', { count: bundle.entries.length }) : bundle.summary || untitledText(bundle.entries, counts, t)
  const { go, opening, error: openError } = useGoToConversation(counterpart, null, loose ? null : { book: bundle.book, id: bundle.id }, proposalPrefill(bundle, heading, t))
  const places = routeOf(bundle.entries, bookRows)
  const who = whoText(bundle, counterpart, withAgent)

  const blocked = bundle.entries.filter((entry) => entry.problems?.length).length
  const nothingPasses = blocked > 0 && blocked === bundle.entries.length

  const decide = async () => {
    setDeciding(true)
    setError(null)
    try {
      if (blocked > 0) {
        // Entries the rules would refuse are left for the tab that put them forward: only the ones that pass are decided, and the card stays with the rest
        await decidePassing(bundle, note.trim(), (entry) => applyEntryDecided(bundleKey(bundle), proposalEntryKey(entry)))
        setNote('')
        setDeciding(false)
        return
      }
      await decideBundle(bundle, note.trim())
      applyBundleDecided(bundleKey(bundle))
    } catch (caught) {
      setError(caught)
      setDeciding(false)
    }
  }

  const withdraw = async () => {
    setWithdrawing(true)
    setError(null)
    try {
      await withdrawBundle(bundle, note.trim())
      applyBundleDecided(bundleKey(bundle))
    } catch (caught) {
      setError(caught)
      setWithdrawing(false)
    }
  }

  // The entries a refused decision is about: the rest of the bundle was not written (a bundle is decided whole or not at all), and the ones that
  // pass can be decided alone.
  const titleOf = (item, entryId) => (bundle.entries.find((entry) => entry.item.id === item) ?? bundle.entries.find((entry) => entry.id === entryId))?.item.title
  const refused = loose ? [] : refusedEntries(error, t)
  const refusedIds = new Set(refused.map((one) => one.entry))
  const passing = refused.length ? bundle.entries.filter((entry) => entry.id !== null && !refusedIds.has(entry.id)) : []

  const passRest = async () => {
    setDeciding(true)
    try {
      for (const entry of passing) {
        await confirmBundleEntry(bundle, entry)
        applyEntryDecided(bundleKey(bundle), proposalEntryKey(entry))
      }
      setDeciding(false)
    } catch (caught) {
      setError(caught)
      setDeciding(false)
    }
  }

  const shown = error || openError
  return (
    <article className="deck-proposal" data-testid="deck-proposal" data-book={bundle.book} data-proposal={bundle.id ?? ''} data-machine={bundle.machine || undefined}>
      <div className="deck-proposal-head">
        <DrawerToggle open={open} onToggle={() => setOpen(!open)} title={heading} t={t} />
        <span className="deck-proposal-title" data-testid="deck-proposal-title">{heading}</span>
        <span className="deck-proposal-actions" data-testid="deck-proposal-actions">
          {!bundle.machine && go && !loose && <button type="button" className="deck-turn-link" disabled={opening} onClick={go} data-testid="deck-proposal-go">{t('deck.turn_go')}</button>}
          {bundle.machine && bundle.talk_url && <a className="deck-turn-link" href={bundle.talk_url} target="_blank" rel="noopener noreferrer" onClick={(event) => { event.preventDefault(); openPreferringApp(bundle.talk_url) }} data-testid="deck-proposal-talk-there">{t('deck.turn_go')}</a>}
          <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={busy || nothingPasses} onClick={decide} data-testid="deck-proposal-decide">{t('deck.proposal_decide')}</button>
          {!loose && <button type="button" className="deck-turn-button" disabled={busy} onClick={withdraw} data-testid="deck-proposal-withdraw">{t('deck.proposal_withdraw')}</button>}
          {!loose && <ProposalNote value={note} busy={busy} onChange={setNote} t={t} />}
        </span>
        <span className="deck-proposal-meta">
          {(bundle.summary || loose) && counts && <span data-testid="deck-proposal-counts">{counts}</span>}
          {places.length > 0 && (
            <span className="deck-proposal-route" data-testid="deck-proposal-route">
              {t('deck.proposal_route')}
              {places.map(({ goal, projects }) => (
                <span key={goal?.id ?? 'none'} className="deck-proposal-place">
                  {goal && <PlaceBox way={[placeItem(goal, bundle)]} t={t} />}
                  {goal && projects.length > 0 && ' › '}
                  {projects.map((project) => <PlaceBox key={project.id} way={[placeItem(project, bundle)]} t={t} />)}
                </span>
              ))}
            </span>
          )}
          {bundle.machine && <span className="deck-tag deck-tag-machine" title={bundle.machine} data-testid="deck-proposal-machine">{machineLabel(bundle.machine)}</span>}
          {who && <span className="deck-tag" title={who} data-testid="deck-proposal-by">{who}</span>}
        </span>
        {blocked > 0 && <span className="deck-turn-error deck-proposal-blocked" data-testid="deck-proposal-blocked">{t('deck.proposal_blocked_head', { count: blocked })}</span>}
        {touchIsKnown(bundle) && <span className="deck-proposal-touch" data-testid="deck-proposal-touch">{touchText(touchOf(bundle.last_touch), t)}</span>}
        {bundle.reason && !hasForm(bundle) && <span className="deck-proposal-reason" data-testid="deck-proposal-reason">{t('deck.proposal_reason_line', { text: bundle.reason })}</span>}
        {bundle.context && <span className="deck-proposal-context" data-testid="deck-proposal-context">{t('deck.proposal_context_line', { text: bundle.context })}</span>}
      </div>
      {open && (
        <div className="deck-proposal-body" data-testid="deck-proposal-body">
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
        <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={deciding} onClick={passRest} data-testid="deck-proposal-pass-rest">
          {t('deck.proposal_pass_rest', { count: passing.length })}
        </button>
      )}
    </article>
  )
}
