// The foot of the open sheet of a row: "Talk ›" (to the conversation of the tab that holds the row, with the field of that conversation already naming the row) and a field to write in and send,
// which the tab that holds the row is given as the operator's words (`sheetSend.js`). Only an open sheet has it; the row in a list or a card is as it was. Used by `ItemSheet.jsx`.

import { useState } from 'react'
import { labelOr } from './labelOr.js'
import { DeckApiError } from './deckApi.js'
import { postRowMessage } from './sheetSend.js'
import { useGoToConversation } from './useGoToConversation.js'

/** @param {{ item: { book: string, id: number, title: string }, t: Function }} props */
export default function SheetTalk({ item, t }) {
  const [text, setText] = useState('')
  const [isSending, setIsSending] = useState(false)
  const [outcome, setOutcome] = useState(null)
  const { go, opening, error } = useGoToConversation(null, { book: item.book, id: item.id }, null, t('deck.talk_prefill_row', { title: item.title }))

  async function send(event) {
    event.preventDefault()
    if (!text.trim()) return
    setIsSending(true)
    try {
      const sent = await postRowMessage({ book: item.book, id: item.id, text })
      setText('')
      setOutcome({ ok: true, kept: sent.kept })
    } catch (caught) {
      setOutcome({ ok: false, code: caught instanceof DeckApiError ? caught.code : 'network' })
    } finally {
      setIsSending(false)
    }
  }

  return (
    <footer className="deck-sheet-talk" data-testid="deck-sheet-talk">
      <div className="deck-sheet-talk-head">
        <button type="button" className="deck-choice" onClick={go ?? undefined} disabled={!go || opening} data-testid="deck-sheet-talk-go">{t('deck.sheet_talk_go')}</button>
        <span className="dim">{t('deck.sheet_talk_note')}</span>
      </div>
      <form className="deck-sheet-talk-form" onSubmit={send}>
        <input type="text" value={text} onChange={(event) => setText(event.target.value)} placeholder={t('deck.sheet_talk_placeholder')} aria-label={t('deck.sheet_talk_placeholder')} data-testid="deck-sheet-talk-input" />
        <button type="submit" className="deck-choice deck-row-submit" disabled={isSending || !text.trim()} data-testid="deck-sheet-talk-send">{t('deck.sheet_talk_send')}</button>
      </form>
      {outcome?.ok && <p className="dim" role="status" data-testid="deck-sheet-talk-sent">{t(outcome.kept ? 'deck.sheet_talk_kept' : 'deck.sheet_talk_sent')}</p>}
      {outcome && !outcome.ok && <p className="deck-sheet-failed" role="alert" data-testid="deck-sheet-talk-failed">{labelOr(t, `deck.sheet_talk_refusal_${outcome.code}`, t('deck.sheet_talk_failed'))}</p>}
      {error && <p className="deck-sheet-failed" role="alert" data-testid="deck-sheet-talk-go-failed">{labelOr(t, `deck.sheet_talk_refusal_${error.code}`, t('deck.sheet_talk_go_failed'))}</p>}
    </footer>
  )
}
