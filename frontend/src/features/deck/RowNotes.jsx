// The lines under the title of a row of the list: what the task does next, how many of its subtasks are done, who it waits for, the child
// tabs that work on a subtask, the fork that holds a question of the operator's, why a row was cancelled, and for a goal or a project the late tasks under it. Each draws nothing when the row has none.

import { useSyncExternalStore } from 'react'
import { subscribe as subscribeSessions, getSnapshot as getSessionsSnapshot } from '../../state/sessions.js'
import { isClosed } from './boardData.js'
import { holderText } from './holderLabel.js'
import { useListBook } from './ListContext.js'
import { blockersOf, progressOf } from './listStats.js'
import ProposalEntry from './ProposalEntry.jsx'
import { RowDrawer } from './RowDrawer.jsx'
import { rowOf } from './yourTurnRow.js'

function blockerText(blocker, { t, withAgent }) {
  if (blocker.kind === 'book') return t('deck.list_blocked_by_book', { book: blocker.book })
  if (blocker.kind === 'wait') return t('deck.list_waiting', { text: blocker.text })
  if (!blocker.holder) return t('deck.list_blocked_by', { title: blocker.title })
  return t('deck.list_blocked_by_holder', { title: blocker.title, holder: holderText(blocker.holder, { t, withAgent }) })
}

/** "Waiting for: <row> (<who holds it>)", one line for each row, book or wait that holds the row back. */
export function Blockers({ item }) {
  const book = useListBook()
  return blockersOf(item, book.facts).map((blocker) => (
    <div key={`${blocker.kind}:${blocker.title || blocker.book || blocker.text}`} className="deck-task-note" data-testid="deck-list-blocker">{blockerText(blocker, book)}</div>
  ))
}

/** What a task that is not closed does next (the field `next_step`). */
export function NextStep({ item }) {
  const { t } = useListBook()
  if (!item.next_step || isClosed(item)) return null
  return <div className="deck-task-note" data-testid="deck-list-next-step">{t('deck.list_next_step', { text: item.next_step })}</div>
}

/** How many of a task's subtasks are done out of all of them (cancelled ones are not counted). */
export function SubtaskProgress({ item }) {
  const { t, facts } = useListBook()
  const subtasks = progressOf(item, facts, 'subtask')
  if (subtasks.total === 0) return null
  return <div className="deck-task-note" data-testid="deck-list-subtask-progress">{t('deck.list_subtask_progress', subtasks)}</div>
}

/** How many child tabs that took the subtask up are working on it now (a child tab is never written as the holder). */
export function WorkingChildren({ item }) {
  const { t, workingChildren } = useListBook()
  const count = workingChildren[String(item.id)] || 0
  if (count === 0) return null
  return <div className="deck-task-note" data-testid="deck-list-working-children">{t('deck.list_working_children', { count })}</div>
}

/** The fork that holds a question of the operator's (made when its tab had something else on hand): "⑂ <its name>", indented under the row, with "asleep" while the list's row of the fork's tab says it sleeps. A fork whose tab has no row in the list shows no "asleep". */
export function ForkLine({ item }) {
  const { t, forks } = useListBook()
  const { sessions } = useSyncExternalStore(subscribeSessions, getSessionsSnapshot)
  const fork = forks[String(item.id)]
  if (!fork) return null
  const asleep = sessions.some((session) => session.id === fork.tab && session.asleep)
  return (
    <div className="deck-task-note deck-fork-note" data-testid="deck-list-fork">
      {t('deck.list_fork', { title: fork.title })}{asleep ? <span className="deck-fork-asleep"> {t('deck.list_fork_asleep')}</span> : null}
    </div>
  )
}

/** Why a row was cancelled, under the cancelled row. */
export function CancelReason({ item }) {
  const { t } = useListBook()
  if (item.state !== 'cancelled' || !item.cancel_reason) return null
  return <div className="deck-task-note" data-testid="deck-list-cancel-reason">{t('deck.list_cancel_reason', { text: item.cancel_reason })}</div>
}

/** "Obstacle: late — <the late tasks>" under a goal or a project. */
export function Obstacle({ item }) {
  const { t, obstacles } = useListBook()
  const titles = obstacles[String(item.id)] || []
  if (titles.length === 0) return null
  return (
    <div className="deck-obstacle" data-testid="deck-list-obstacle">
      {t('deck.list_obstacle')} <span className="deck-late">{t('deck.list_late')}</span> — {titles.join(' / ')}
    </div>
  )
}

/** In a proposal's drawer: what the proposal says about the row (`ProposalEntry`), and the row's own drawer when it was pressed. Draws nothing in the list. */
export function ProposalNotes({ item }) {
  const { t, today, proposal } = useListBook()
  if (!proposal) return null
  const entry = proposal.entryOf.get(item.id)
  const shown = proposal.shown.has(item.id)
  if (!entry && !shown) return null
  return (
    <div className="deck-proposal-notes" data-testid="deck-proposal-notes">
      {entry && <ProposalEntry bundle={proposal.bundle} entry={entry} t={t} />}
      {shown && <RowDrawer row={rowOf({ item, path: [] }, today)} counterpart={null} t={t} />}
    </div>
  )
}
