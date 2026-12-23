// The title cell of a row of "your turn": the row's own title (a task that asks, a request made for the operator, a proposal, a card of changes) under the line of its level's colour, with the lines that explain it. Where the row
// belongs (its theme, milestone, PJ and task) is in the cells of the columns after it. The title is one button that goes to the counterpart tab's conversation when there is a tab to go to (`onGo`); the lines
// under it stand beside that button, not in it, because they may hold buttons of their own (the recommendation) and a button holds no button.

import PlacesMark from './table/PlacesMark.jsx'

/** @param {{ row: { title: import('react').ReactNode, level?: string }, onGo: (() => void) | null, lock?: string, places?: number, titleTestId?: string, children?: import('react').ReactNode }} props
 *  `lock` is the words of the mark put before the title of a row only a human can finish; `children` are the lines under the title; `titleTestId` names the title of a row that is not a row of a book. */
export default function RowHead({ row, onGo, lock, places = 1, titleTestId = 'deck-row-title', children }) {
  const titleLine = (
    <span className="deck-turn-titleline">
      {lock && <span className="deck-turn-lock" role="img" aria-label={lock} title={lock} data-testid="deck-row-lock">🔒</span>}
      <span className="deck-turn-title" data-testid={titleTestId}>{row.title}</span>
    </span>
  )
  return (
    <div className="deck-table-cell deck-table-name deck-turn-name" data-column="name">
      <span className={`deck-turn-level deck-turn-level-${row.level ?? 'subtask'}`}>
        {onGo
          ? <button type="button" className="deck-turn-head deck-turn-head-tap" onClick={onGo} data-testid="deck-row-head">{titleLine}</button>
          : <span className="deck-turn-head" data-testid="deck-row-head">{titleLine}</span>}
        <PlacesMark count={places} />
        {children}
      </span>
    </div>
  )
}
