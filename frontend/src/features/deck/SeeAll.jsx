// "Seen all" at the head of the look group of your turn: one press marks seen every news and every card of changes that the split shows now, with no question asked and no sentence. The rows of another machine's Deck
// are read only, so they are neither counted nor marked. Nothing is drawn when there is nothing to mark. Used by WatchView.jsx.

import { useState } from 'react'
import { markAllSeen } from './changedActions.js'
import { cardsOf } from './changesTree.js'
import { errorText } from './YourTurnRow.jsx'

/** @param {{ news: object[], changes: object[], t: Function }} props the news and the lines of changes the split shows */
export default function SeeAll({ news, changes, t }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const rows = news.filter((line) => !line.item.machine)
  const cards = cardsOf(changes.filter((line) => !line.item?.machine))
  const count = rows.length + cards.length
  if (count === 0) return null

  const seeAll = async () => {
    setBusy(true)
    setError(null)
    try {
      await markAllSeen([...rows.map((line) => ({ book: line.item.book, eventId: line.event_id })), ...cards.flatMap((card) => card.lines)])
    } catch (caught) {
      setError(caught)
    }
    setBusy(false)
  }

  return (
    <div className="deck-see-all">
      <button type="button" className="deck-turn-button" disabled={busy} onClick={seeAll} data-testid="deck-see-all">{t('deck.watch_seen_all', { count })}</button>
      {error && <p className="deck-turn-error" role="alert" data-testid="deck-see-all-error">{errorText(error, t)}</p>}
    </div>
  )
}
