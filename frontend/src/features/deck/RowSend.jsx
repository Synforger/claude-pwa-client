// The one line that writes the tab holding a row: the words go to it as the operator's own (`sheetSend.js`), with what came of it said under the line (sent, kept for a tab that cannot take it yet, or the
// words of the refusal). Used by the foot of the open sheet of a row (`SheetTalk.jsx`) and by the row of a question of "your turn", which says it in the same words.

import { useState } from 'react'
import { DeckApiError } from './deckApi.js'
import { labelOr } from './labelOr.js'
import { postRowMessage } from './sheetSend.js'
import './Sheet.css'

/** @param {{ item: { book: string, id: number }, t: Function, testId: string }} props `testId` is the head of the names the parts take for the tests (`<testId>-input`, `-send`, `-sent`, `-failed`) */
export default function RowSend({ item, t, testId }) {
  const [text, setText] = useState('')
  const [isSending, setIsSending] = useState(false)
  const [outcome, setOutcome] = useState(null)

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
    <>
      <form className="deck-sheet-talk-form deck-row-send-form" onSubmit={send}>
        <input type="text" value={text} onChange={(event) => setText(event.target.value)} placeholder={t('deck.sheet_talk_placeholder')} aria-label={t('deck.sheet_talk_placeholder')} data-testid={`${testId}-input`} />
        <button type="submit" className="deck-choice deck-row-submit" disabled={isSending || !text.trim()} data-testid={`${testId}-send`}>{t('deck.sheet_talk_send')}</button>
      </form>
      {outcome?.ok && <p className="dim deck-row-send-note" role="status" data-testid={`${testId}-sent`}>{t(outcome.kept ? 'deck.sheet_talk_kept' : 'deck.sheet_talk_sent')}</p>}
      {outcome && !outcome.ok && <p className="deck-sheet-failed deck-row-send-note" role="alert" data-testid={`${testId}-failed`}>{labelOr(t, `deck.sheet_talk_refusal_${outcome.code}`, t('deck.sheet_talk_failed'))}</p>}
    </>
  )
}
