// A goal's band of the kanban: its name tag and title over the bands of its projects. The yellow line at its left runs down all of them,
// and pressing the fold shuts them. Projects that stand under no goal are drawn as they are, with no band round them.

import LevelTag from './LevelTag.jsx'

/** @param {{ band: import('./kanbanData.js').KanbanBand, open: boolean, onToggle: () => void, t: Function, children: import('react').ReactNode }} props */
export default function KanbanBand({ band, open, onToggle, t, children }) {
  const { goal } = band
  if (!goal) return <div className="deck-kanban-loose">{children}</div>
  return (
    <section className="deck-goal deck-kanban-goal" data-testid="deck-kanban-goal">
      <div className="deck-goal-head">
        <button type="button" className="deck-list-fold" onClick={onToggle} aria-expanded={open} aria-label={t(open ? 'deck.fold' : 'deck.unfold', { title: goal.title })} data-testid="deck-kanban-goal-fold">{open ? '▾' : '▸'}</button>
        <LevelTag level="goal" />
        <span className="deck-list-title" data-testid="deck-kanban-goal-title">{goal.title}</span>
      </div>
      {open && <div className="deck-goal-body">{children}</div>}
    </section>
  )
}
