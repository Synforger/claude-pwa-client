// The facts the head of a goal and of a project say from what Deck worked out under them: the state it derived (with its shape), how far it has come (a bar and "done / all"), the estimate with its actual,
// how it is going (only when it is at risk or late, with the reasons for a tooltip), and the note that done and cancelled rows under it are kept out. A row that carries none of it (a book of a machine
// that does not send them) says what it can by its own state and the counts the list makes.

import { isClosed } from './boardData.js'
import { pctText } from './listFormat.js'
import { useListBook } from './ListContext.js'
import Progress from './Progress.jsx'
import { shownStateOf } from './table/progressOf.js'
import { STATE_MARK } from './stateMarks.js'

const NO_HIDDEN = { done: 0, cancelled: 0 }

/** The state the head shows, with its shape: a goal or a project is shown by what is under it. */
export function DerivedState({ item }) {
  const { t } = useListBook()
  const state = shownStateOf(item)
  return (
    <span className={`deck-table-state deck-table-state-${state}`} data-testid="deck-list-derived-state" data-state={state}>
      {STATE_MARK[state]} {t(state === 'done_ready' ? 'deck.state_done_ready' : `deck.state_${state}`)}
    </span>
  )
}

/** A bar and the words of how many of what is under the row are done; nothing for a row with nothing under it. */
export function ProgressFigure({ progress, wordsKey, testId }) {
  const { t } = useListBook()
  if (!progress || progress.total === 0) return null
  return (
    <span data-testid={testId}>
      <Progress done={progress.done} total={progress.total} label={t(wordsKey, progress)} />
    </span>
  )
}

/** "Estimate 22.10% of which actual 5.70%", for a project that has an estimate. */
export function EstimateFigure({ progress }) {
  const { t } = useListBook()
  if (!progress || progress.estimate_pct == null) return null
  return (
    <span data-testid="deck-list-totals">
      {t('deck.list_estimate_actual', { estimate: pctText(progress.estimate_pct), actual: progress.actual_pct == null ? '—' : pctText(progress.actual_pct) })}
    </span>
  )
}

/** How a project is going, as Deck judges it: a chip for at risk and late (nothing for on track), the reasons for its tooltip. */
export function SituationChip({ item }) {
  const { t } = useListBook()
  const situation = item.situation
  if (!situation || situation.level === 'on_track' || isClosed(item)) return null
  return (
    <span className={`deck-situation deck-situation-${situation.level}`} title={situation.why.join('\n')} data-testid="deck-list-situation" data-level={situation.level}>
      {t(`deck.situation_${situation.level}`)}
    </span>
  )
}

/** "3 done and 2 cancelled are hidden", under the rows of a goal or a project that keeps some out. */
export function HiddenNote({ node }) {
  const { t } = useListBook()
  const { done, cancelled } = node.hiddenClosed ?? NO_HIDDEN
  if (done + cancelled === 0) return null
  const what = [done > 0 && t('deck.table_hidden_done', { count: done }), cancelled > 0 && t('deck.table_hidden_cancelled', { count: cancelled })].filter(Boolean).join(t('deck.table_hidden_join'))
  return <p className="deck-tree-hidden dim" data-testid="deck-list-hidden-note">{t('deck.tree_hidden', { what })}</p>
}
