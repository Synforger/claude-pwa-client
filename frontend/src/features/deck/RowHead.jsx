// The title cell of a row of "your turn": the row's own title (a task that asks, or a request made for the operator) under the line of its level's colour, with the lines that explain it. Where the row
// belongs (its theme, milestone, PJ and task) is in the cells of the columns after it. The whole cell is one button that goes to the counterpart tab's conversation when there is a tab to go to (`onGo`).

/** @param {{ row: object, onGo: (() => void) | null, lock?: string, children?: import('react').ReactNode }} props
 *  `lock` is the words of the mark put before the title of a row only a human can finish; `children` are the lines under the title. */
export default function RowHead({ row, onGo, lock, children }) {
  const body = (
    <span className={`deck-turn-level deck-turn-level-${row.level ?? 'subtask'}`}>
      <span className="deck-turn-titleline">
        {lock && <span className="deck-turn-lock" role="img" aria-label={lock} title={lock} data-testid="deck-row-lock">🔒</span>}
        <span className="deck-turn-title" data-testid="deck-row-title">{row.title}</span>
      </span>
      {children}
    </span>
  )
  return (
    <div className="deck-table-cell deck-table-name deck-turn-name" data-column="name">
      {onGo
        ? <button type="button" className="deck-turn-head deck-turn-head-tap" onClick={onGo} data-testid="deck-row-head">{body}</button>
        : <span className="deck-turn-head" data-testid="deck-row-head">{body}</span>}
    </div>
  )
}
