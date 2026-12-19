// The head cell of a row of "your turn": the way from the goal, one step inside the other, each under the line of its level's colour,
// and the row's own title innermost (a task that asks, or a request made for the operator) with the lines that explain it. The whole cell is one button that goes to the counterpart tab's
// conversation when there is a tab to go to (`onGo`).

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

/** @param {{ row: object, onGo: (() => void) | null, lock?: string, children?: import('react').ReactNode }} props
 *  `lock` is the words of the mark put before the title of a row only a human can finish; `children` are the lines under the title. */
export default function RowHead({ row, onGo, lock, children }) {
  const body = (
    <Way steps={row.way}>
      <span className={`deck-turn-level deck-turn-level-${row.level ?? 'subtask'}`}>
        <span className="deck-turn-titleline">
          {lock && <span className="deck-turn-lock" role="img" aria-label={lock} title={lock} data-testid="deck-row-lock">🔒</span>}
          <span className="deck-turn-title" data-testid="deck-row-title">{row.title}</span>
        </span>
        {children}
      </span>
    </Way>
  )
  if (!onGo) return <span className="deck-turn-head" data-testid="deck-row-head">{body}</span>
  return (
    <button type="button" className="deck-turn-head deck-turn-head-tap" onClick={onGo} data-testid="deck-row-head">
      {body}
    </button>
  )
}
