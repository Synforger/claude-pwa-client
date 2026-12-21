// A stack the face edits: the headings and the order of the table are lists of choices, the strongest first. Each place has the ▲▼ that move it, the ✕ that takes it out (and, for an order, the button that turns
// its direction); a place is also dragged over another to change their places. A select at the foot adds a choice that is not in the stack yet.

import { useState } from 'react'

/**
 * @param {{ items: { id: string, label: string, direction?: string, directionLabel?: string, muted?: string }[], choices: { id: string, label: string }[], addLabel: string, emptyLabel: string, testId: string,
 *   onAdd: (id: string) => void, onRemove: (at: number) => void, onMove: (from: number, to: number) => void, onTurn?: (at: number) => void, t: Function }} props
 */
export default function StackEditor({ items, choices, addLabel, emptyLabel, testId, onAdd, onRemove, onMove, onTurn, t }) {
  const [from, setFrom] = useState(null)
  return (
    <div className="deck-stack" data-testid={testId}>
      {items.length === 0 && <span className="deck-display-note" data-testid={`${testId}-empty`}>{emptyLabel}</span>}
      {items.map((item, at) => (
        <div
          key={item.id}
          className={`deck-stack-item${from === at ? ' deck-stack-item-dragging' : ''}${item.muted ? ' deck-stack-item-muted' : ''}`}
          draggable
          onDragStart={() => setFrom(at)}
          onDragOver={(event) => event.preventDefault()}
          onDrop={() => { if (from !== null) onMove(from, at); setFrom(null) }}
          onDragEnd={() => setFrom(null)}
          title={item.muted}
          data-testid={`${testId}-item`}
          data-id={item.id}
          data-muted={item.muted ? 'true' : undefined}
        >
          <span className="deck-stack-rank" aria-hidden="true">{at + 1}</span>
          <span className="deck-stack-label">{item.label}</span>
          {onTurn && (
            <button type="button" className="deck-choice" onClick={() => onTurn(at)} data-testid={`${testId}-turn`}>{item.directionLabel}</button>
          )}
          <button type="button" className="deck-choice" disabled={at === 0} aria-label={t('deck.view_stack_up')} onClick={() => onMove(at, at - 1)} data-testid={`${testId}-up`}>▲</button>
          <button type="button" className="deck-choice" disabled={at === items.length - 1} aria-label={t('deck.view_stack_down')} onClick={() => onMove(at, at + 1)} data-testid={`${testId}-down`}>▼</button>
          <button type="button" className="deck-choice" aria-label={t('deck.view_stack_remove')} onClick={() => onRemove(at)} data-testid={`${testId}-remove`}>✕</button>
        </div>
      ))}
      {choices.length > 0 && (
        <select className="deck-stack-add" value="" onChange={(event) => event.target.value && onAdd(event.target.value)} data-testid={`${testId}-add`}>
          <option value="">{addLabel}</option>
          {choices.map((choice) => <option key={choice.id} value={choice.id}>{choice.label}</option>)}
        </select>
      )}
    </div>
  )
}
