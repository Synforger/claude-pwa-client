// A goal's band of the kanban: its name tag and title over the bands of its projects. The yellow line at its left runs down all of them,
// and pressing the fold shuts them (pressing the title goes to the goal's page) (a shut band says how many cards it holds, as a standing goal is shut at first). Projects that stand under no goal are drawn as they are, with no band round them,
// and so are the projects on the page of the goal itself (`bare`: the head of the page already says the goal).

import LevelTag from './LevelTag.jsx'
import { pressRow } from './openSheetPress.js'

/** @param {{ band: import('./kanbanData.js').KanbanBand, open: boolean, bare?: boolean, onToggle: () => void, t: Function, children: import('react').ReactNode }} props */
export default function KanbanBand({ band, open, bare = false, onToggle, t, children }) {
  const { goal } = band
  const cardCount = band.lanes.reduce((sum, lane) => sum + lane.count, 0)
  if (!goal || bare) return <div className="deck-kanban-loose">{children}</div>
  return (
    <section className="deck-goal deck-kanban-goal" data-testid="deck-kanban-goal">
      <div className="deck-goal-head">
        <button type="button" className="deck-list-fold" onClick={onToggle} aria-expanded={open} aria-label={t(open ? 'deck.fold' : 'deck.unfold', { title: goal.title })} data-testid="deck-kanban-goal-fold">{open ? '▾' : '▸'}</button>
        <LevelTag level="goal" />
        <button type="button" className="deck-list-title deck-kanban-band-title" aria-label={t('deck.kanban_open', { title: goal.title })} onClick={() => pressRow(goal)} data-testid="deck-kanban-goal-title">{goal.title}</button>
        {!open && <span className="dim" data-testid="deck-kanban-goal-count">{t('deck.kanban_band_count', { count: cardCount })}</span>}
      </div>
      {open && <div className="deck-goal-body">{children}</div>}
    </section>
  )
}
