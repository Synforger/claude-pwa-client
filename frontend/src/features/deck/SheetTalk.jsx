// The foot of the open sheet of a row: "Talk ›" (to the conversation of the tab that holds the row, with the field of that conversation already naming the row) and a field to write in and send,
// which the tab that holds the row is given as the operator's words (`RowSend.jsx`). Only an open sheet has it; the row in a list or a card is as it was. Used by `ItemSheet.jsx`.

import { labelOr } from './labelOr.js'
import RowSend from './RowSend.jsx'
import { useGoToConversation } from './useGoToConversation.js'

/** @param {{ item: { book: string, id: number, title: string }, t: Function }} props */
export default function SheetTalk({ item, t }) {
  const { go, opening, error } = useGoToConversation(null, { book: item.book, id: item.id }, null, t('deck.talk_prefill_row', { title: item.title }))
  return (
    <footer className="deck-sheet-talk" data-testid="deck-sheet-talk">
      <div className="deck-sheet-talk-head">
        <button type="button" className="deck-choice" onClick={go ?? undefined} disabled={!go || opening} data-testid="deck-sheet-talk-go">{t('deck.sheet_talk_go')}</button>
        <span className="dim">{t('deck.sheet_talk_note')}</span>
      </div>
      <RowSend item={item} t={t} testId="deck-sheet-talk" />
      {error && <p className="deck-sheet-failed" role="alert" data-testid="deck-sheet-talk-go-failed">{labelOr(t, `deck.sheet_talk_refusal_${error.code}`, t('deck.sheet_talk_go_failed'))}</p>}
    </footer>
  )
}
