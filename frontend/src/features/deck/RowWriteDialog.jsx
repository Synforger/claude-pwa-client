// The window of the write that is open in the list of rows, if any: the closing of a goal or the move of a deadline. Called by `table/TableView.jsx`.

import DeadlineDialog from './DeadlineDialog.jsx'
import GoalCloseDialog from './GoalCloseDialog.jsx'

/** @param {{ write: ReturnType<import('./useRowWrite.js').useRowWrite>, t: Function }} props */
export default function RowWriteDialog({ write, t }) {
  const { dialog, codes, busy, close } = write
  if (!dialog) return null
  // Reopened on another row, the window starts from that row's fields.
  const key = `${dialog.kind}:${dialog.item.id}`
  if (dialog.kind === 'goal') return <GoalCloseDialog key={key} item={dialog.item} codes={codes} busy={busy} onSubmit={write.closeGoal} onClose={close} t={t} />
  return <DeadlineDialog key={key} item={dialog.item} codes={codes} busy={busy} onSave={write.saveDeadline} onRemove={write.removeDeadline} onClose={close} t={t} />
}
