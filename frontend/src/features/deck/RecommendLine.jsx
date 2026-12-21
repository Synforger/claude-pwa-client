// The recommendation of a question under its title, in one line: cut at the end with "…" when it is long, and a press opens it whole (and shuts it again). The words are the tab's own; the button that decides by
// them and the line that answers them are beside "Talk ›" (`YourTurnRow.jsx`). Used by the row of a question of "your turn".

import { useState } from 'react'

/** @param {{ text: string, t: Function }} props */
export default function RecommendLine({ text, t }) {
  const [open, setOpen] = useState(false)
  return (
    <span className={`deck-turn-line deck-turn-recommend${open ? ' deck-turn-recommend-open' : ''}`}>
      <button type="button" className="deck-turn-recommend-button" aria-expanded={open} title={t(open ? 'deck.turn_recommend_shut' : 'deck.turn_recommend_open')} onClick={(event) => { event.stopPropagation(); setOpen((was) => !was) }} data-testid="deck-row-recommend">
        {t('deck.turn_recommends', { text })}
      </button>
    </span>
  )
}
