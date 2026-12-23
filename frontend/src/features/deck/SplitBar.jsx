// The four choices every screen of Deck is split by, in one line under the bar of a seat: which agent (by the name the settings give it, agentNames.js), which machine, the company's
// books or the personal ones, and which tier (a tier "and below", or "only" that tier; the tiers are those of the chosen agent that the rows left by the machine and books steps
// stand in, and every agent's with "all"). Every choice has "all". The choice is shared by all the screens and kept on the device (splitState.js); what each choice lets through is in splitScope.js.
// The machine and the books choices are drawn only when there is something to choose (`splitOffers`), and neither before the rows are read, so that they do not come and go.

import { useMemo } from 'react'
import { tierChoices } from './rowScope.js'
import { agentName, machineLabel } from './agentNames.js'
import { ALL, BELOW, COMPANY, HERE, ONLY, PERSONAL, agentChoice, agentChoices, flatBooks, machineChoice, machineNames, parseTierChoice, splitBooks, tierChoiceOf } from './splitScope.js'
import { useSplit } from './splitState.js'
import { hasSeveralAgents, isUnder, tierLabel } from './tierId.js'
import { useBoard } from './useBoard.js'

function Choice({ label, value, onChange, testId, children }) {
  return (
    <label className="deck-task-select deck-split-choice">
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)} data-testid={testId}>{children}</select>
    </label>
  )
}

/** @param {{ t: Function, testId?: string }} props `testId` is the one of the bar; the four choices are `<testId>-agent`, `-machine`, `-kind` and `-tier` */
export default function SplitBar({ t, testId = 'deck-split' }) {
  const { books, machines, peers } = useBoard()
  const { split, offers, choose } = useSplit()
  const names = machineNames(peers)
  const machine = machineChoice(split, names)
  const agents = useMemo(() => agentChoices(books, machines), [books, machines])
  const agent = agentChoice(split, agents)
  // The tiers to pick from are those of the rows the first two steps let through (so a tier of the other machine is not offered while this machine is chosen).
  const left = useMemo(() => flatBooks(splitBooks(books, machines, { ...split, machine }, names)), [books, machines, split, machine, names])
  const tiers = useMemo(() => tierChoices(left).filter((tier) => agent === ALL || tier.agent === agent), [left, agent])
  const withAgent = agent === ALL && hasSeveralAgents(left)
  const named = parseTierChoice(split.tier)
  const tierValue = named && tiers.some((tier) => tier.id === named.id) ? split.tier : ALL

  return (
    <div className="deck-split-bar" role="group" aria-label={t('deck.split_label')} data-testid={testId}>
      <Choice label={t('deck.split_agent')} value={agent} onChange={(value) => choose({ agent: value, tier: ALL })} testId={`${testId}-agent`}>
        <option value={ALL}>{t('deck.split_all')}</option>
        {agents.map((id) => <option key={id} value={id}>{agentName(id)}</option>)}
      </Choice>
      {offers?.machine && (
        <Choice label={t('deck.split_machine')} value={machine} onChange={(value) => choose({ machine: value })} testId={`${testId}-machine`}>
          <option value={ALL}>{t('deck.split_all')}</option>
          <option value={HERE}>{t('deck.split_here')}</option>
          {names.map((name) => <option key={name} value={name}>{machineLabel(name)}</option>)}
        </Choice>
      )}
      {offers?.kind && (
        <Choice label={t('deck.split_kind')} value={split.kind} onChange={(value) => choose({ kind: value })} testId={`${testId}-kind`}>
          <option value={ALL}>{t('deck.split_all')}</option>
          <option value={COMPANY}>{t('deck.split_company')}</option>
          <option value={PERSONAL}>{t('deck.split_personal')}</option>
        </Choice>
      )}
      <Choice label={t('deck.split_tier')} value={tierValue} onChange={(value) => choose({ tier: value })} testId={`${testId}-tier`}>
        <option value={ALL}>{t('deck.split_all')}</option>
        {tiers.map((tier) => {
          const label = tierLabel(tier, { withAgent })
          // A tier with no tier below it holds the same rows "and below" and "only", so it has the one choice.
          const hasBelow = tiers.some((other) => other.id !== tier.id && isUnder(other, tier))
          return [
            <option key={`${BELOW}:${tier.id}`} value={tierChoiceOf(BELOW, tier.id)}>{t('deck.split_tier_below', { tier: label })}</option>,
            hasBelow && <option key={`${ONLY}:${tier.id}`} value={tierChoiceOf(ONLY, tier.id)}>{t('deck.split_tier_only', { tier: label })}</option>,
          ]
        })}
      </Choice>
    </div>
  )
}
