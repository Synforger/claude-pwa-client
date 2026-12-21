// The heading row over a group of rows when the face puts the table under headings: a goal or a project with its progress, a tier, or a state, with how many rows it holds.

import LevelTag from '../LevelTag.jsx'
import { holderOf, holderText } from '../holderLabel.js'
import { OpenGroupTitle } from './TableGroupTitle.jsx'

/** The words of the heading of a tier or a state group. */
function plainText(group, withAgent, t) {
  if (group.kind === 'state') return t(group.value === 'done_ready' ? 'deck.state_done_ready' : `deck.state_${group.value}`)
  const holder = holderOf(group.sample.item, group.sample.tier)
  return holder ? holderText(holder, { t, withAgent, machine: group.sample.item.machine || null }) : t('deck.sort_no_tier')
}

/** @param {{ group: object, withAgent: boolean, t: Function }} props */
export default function TableGroupHead({ group, withAgent, t }) {
  if (group.kind === 'none') return null
  const count = group.lines.filter((line) => !line.request).length
  if (group.kind === 'goal' || group.kind === 'project') {
    return (
      <div className="deck-table-group" data-testid="deck-table-group" data-group={group.id}>
        {group.value ? <><LevelTag level={group.kind} /><OpenGroupTitle item={group.value} /></> : <span>{t(`deck.table_no_${group.kind}`)}</span>}
        <span className="deck-table-group-count">{count}</span>
      </div>
    )
  }
  return (
    <div className="deck-table-group" data-testid="deck-table-group" data-group={group.id}>
      <span>{plainText(group, withAgent, t)}</span>
      <span className="deck-table-group-count">{count}</span>
    </div>
  )
}
