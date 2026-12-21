// The heading row over a group of rows when the face puts the table under headings: a goal or a project with its progress, a tier, or a state, with how many rows it holds.

import LevelTag from '../LevelTag.jsx'
import { isClosed } from '../boardData.js'
import { holderOf, holderText } from '../holderLabel.js'
import { STATE_MARK } from '../stateMarks.js'
import { shownStateOf } from './progressOf.js'
import { OpenGroupTitle } from './TableGroupTitle.jsx'

/** The words of the heading of a tier or a state group. */
function plainText(group, withAgent, t) {
  if (group.kind === 'state') return t(group.value === 'done_ready' ? 'deck.state_done_ready' : `deck.state_${group.value}`)
  const holder = holderOf(group.sample.item, group.sample.tier)
  return holder ? holderText(holder, { t, withAgent, machine: group.sample.item.machine || null }) : t('deck.sort_no_tier')
}

/** What Deck worked out under the goal or the project that heads a group: how far it has come, the state it derived, and how it is going when that is at risk or late. A row that carries none says nothing. */
function GroupFacts({ item, t }) {
  const { progress, situation } = item
  const state = shownStateOf(item)
  const going = situation && situation.level !== 'on_track' && !isClosed(item) ? situation : null
  return (
    <span className="deck-table-group-facts" data-testid="deck-table-group-facts">
      {progress && progress.total > 0 && <span data-testid="deck-table-group-progress">{t(`deck.table_progress_${item.level}`, { done: progress.done, total: progress.total })}</span>}
      {progress && <span className={`deck-table-state deck-table-state-${state}`} data-testid="deck-table-group-state" data-state={state}>{STATE_MARK[state]} {t(state === 'done_ready' ? 'deck.state_done_ready' : `deck.state_${state}`)}</span>}
      {going && <span className={`deck-situation deck-situation-${going.level}`} title={going.why.join('\n')} data-testid="deck-table-group-situation" data-level={going.level}>{t(`deck.situation_${going.level}`)}</span>}
    </span>
  )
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
        {group.value && <GroupFacts item={group.value} t={t} />}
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
