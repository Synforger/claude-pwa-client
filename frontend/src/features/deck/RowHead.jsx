// The first cell of a row of "your turn": the way from the goal, one step inside the other, each under the line of its level's colour,
// and the subtask's own title innermost with the lines that explain it. The whole cell is one button that goes to the counterpart tab's
// conversation when there is a tab to go to.

import { selectTab } from '../../state/sessions.js'
import { setOverlay } from '../../state/ui.js'

/** Go to the conversation of a tab and leave the Deck screen (the answer is given there, in the usual talk screen). */
export function openConversation(sid) {
  selectTab(sid)
  setOverlay('deck', false)
}

/** The steps of the way, each inside the one before; `children` stand inside the last. */
function Way({ steps, children }) {
  if (steps.length === 0) return children
  const [step, ...inner] = steps
  return (
    <span className={`deck-turn-level deck-turn-level-${step.level}`}>
      <span className="deck-turn-step" data-testid="deck-row-way-step" data-level={step.level}>{step.title}</span>
      <Way steps={inner}>{children}</Way>
    </span>
  )
}

/** @param {{ row: object, counterpart: object | null, children?: import('react').ReactNode }} props `children` are the lines under the title */
export default function RowHead({ row, counterpart, children }) {
  const body = (
    <Way steps={row.way}>
      <span className="deck-turn-level deck-turn-level-subtask">
        <span className="deck-turn-title" data-testid="deck-row-title">{row.title}</span>
        {children}
      </span>
    </Way>
  )
  if (!counterpart || counterpart.kind === 'gone') return <span className="deck-turn-head" data-testid="deck-row-head">{body}</span>
  return (
    <button type="button" className="deck-turn-head deck-turn-head-tap" onClick={() => openConversation(counterpart.id)} data-testid="deck-row-head">
      {body}
    </button>
  )
}
