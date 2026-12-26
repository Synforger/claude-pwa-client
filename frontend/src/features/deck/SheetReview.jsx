// The part of an open sheet a row has only while it is in review: the two answers of the operator ("Pass", "Send back" with a line), whoever the reviewer is.
// Who reviews it and what to look at are fields of the sheet (`sheetFields.js`). Used by `ItemSheet.jsx`.

import { applyDone } from './deckState.js'
import ReviewActions from './ReviewActions.jsx'
import { useRowWrite } from './rowWrites.js'
import { errorText } from './YourTurnRow.jsx'

/** @param {{ item: { book: string, id: number }, t: Function }} props */
export default function SheetReview({ item, t }) {
  const { error } = useRowWrite({ book: item.book, id: item.id })
  return (
    <div className="deck-do-actions deck-sheet-review" data-testid="deck-sheet-review">
      <ReviewActions item={{ book: item.book, id: item.id }} onDone={applyDone} t={t} />
      {error && <p className="deck-turn-error" role="alert" data-testid="deck-sheet-review-failed">{errorText(error, t)}</p>}
    </div>
  )
}
