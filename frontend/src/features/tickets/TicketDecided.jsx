import { useMemo, useState } from 'react'
import { useT } from '../../i18n/t.js'
import { postOverturn } from './ticketApi.js'
import { decisionsOf } from './ticketDecided.js'
import { Part } from './TicketHead.jsx'
import { timeOf } from './TicketEntries.jsx'

// 票の頭の「今」 の下に出す、 タブが自分で決めて進めた物 (= 決め)。 覆していない決めを新しい順に、 3 行 (決めた事・なぜ・戻し方) の枠で
// 出し、 候補と経緯は畳む。 枠の「戻して」 は、 同じ枠の中に一言の欄を開き (ブラウザの確認の窓は使わない)、 送ると枠は「戻すよう
// 伝えました」 に変わる。 覆した決めは、 畳んだ「前の決め (N)」 に回す (= 今この画面で送った枠だけは、 開き直すまで元の場所に残す)。
// 真値は backend の件 (`decided` の `added` と `overturned`)。 ここは写しだけを持つ。

function Lines({ decision, t }) {
  return (
    <>
      <Part label={t('ticket.decided_what')} text={decision.what} testid="ticket-decided-what" />
      <Part label={t('ticket.decided_why')} text={decision.why} testid="ticket-decided-why" />
      <Part label={t('ticket.decided_undo')} text={decision.undo} testid="ticket-decided-undo" />
    </>
  )
}

/** 「候補と経緯 ▸」 の押す所 (= 2 段目から下が無い決めには出さない)。 開いた中身は `Rest`。 */
function MoreToggle({ decision, open, onToggle, t }) {
  if (!decision.rest) return <span />
  return (
    <button type="button" className="ticket-group-title ticket-group-toggle" onClick={onToggle} aria-expanded={open} data-testid="ticket-decided-more">
      {t('ticket.decided_more')} {open ? '▾' : '▸'}
    </button>
  )
}

const Rest = ({ decision, open }) => (open && decision.rest
  ? <div className="ticket-decided-rest" data-testid="ticket-decided-rest">{decision.rest}</div>
  : null)

const sentLine = (decision, sentAt, t) => (
  <>
    <div className="ticket-decided-sent" data-testid="ticket-overturn-sent">{t('ticket.overturn_sent', { time: timeOf(decision.overturn?.at ?? sentAt) })}</div>
    {decision.overturn?.text && <div className="ticket-decided-word" data-testid="ticket-overturn-word">{t('ticket.overturn_word', { text: decision.overturn.text })}</div>}
  </>
)

export default function TicketDecided({ ticketId, detail, reload }) {
  const t = useT()
  const decisions = useMemo(() => decisionsOf(detail.entries), [detail])
  const [sent, setSent] = useState(() => new Map())
  const [moreOpen, setMoreOpen] = useState(() => new Set())
  const [pastOpen, setPastOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [word, setWord] = useState('')
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState(null)
  const canOverturn = detail.status !== 'closed' && Boolean(detail.holder)

  const toggleMore = (at) => setMoreOpen((open) => {
    const next = new Set(open)
    if (!next.delete(at)) next.add(at)
    return next
  })
  const startEditing = (at) => { setEditing(at); setWord(''); setFailure(null) }
  const send = async (at) => {
    setBusy(true)
    setFailure(null)
    try {
      await postOverturn(ticketId, at, word.trim())
      setSent((was) => new Map(was).set(at, new Date().toISOString()))
      setEditing(null)
      setWord('')
    } catch (error) {
      setFailure({ at, text: error?.message || t('ticket.error_unknown') })
    } finally {
      setBusy(false)
      reload()
    }
  }

  const shown = decisions.filter((decision) => !decision.overturn || sent.has(decision.at))
  const past = decisions.filter((decision) => decision.overturn && !sent.has(decision.at))
  if (shown.length === 0 && past.length === 0) return null

  return (
    <div className="ticket-decided-list" data-testid="ticket-decided-list">
      {shown.map((decision) => {
        const asked = decision.overturn || sent.has(decision.at)
        return (
          <section key={decision.at} className="ticket-decided" data-testid="ticket-decided" data-at={decision.at}>
            <div className="ticket-head-label">{t('ticket.decided_title')}</div>
            <Lines decision={decision} t={t} />
            <div className="ticket-decided-bar">
              <MoreToggle decision={decision} open={moreOpen.has(decision.at)} onToggle={() => toggleMore(decision.at)} t={t} />
              {!asked && canOverturn && editing !== decision.at && (
                <button type="button" className="ticket-button" onClick={() => startEditing(decision.at)} data-testid="ticket-overturn">
                  {t('ticket.decided_overturn')}
                </button>
              )}
            </div>
            <Rest decision={decision} open={moreOpen.has(decision.at)} />
            {asked && sentLine(decision, sent.get(decision.at), t)}
            {!asked && editing === decision.at && (
              <div className="ticket-overturn-box" data-testid="ticket-overturn-box">
                <textarea
                  className="ticket-answer-field"
                  value={word}
                  onChange={(e) => setWord(e.target.value)}
                  placeholder={t('ticket.overturn_placeholder')}
                  rows={2}
                  disabled={busy}
                  data-testid="ticket-overturn-field"
                />
                <div className="ticket-answer-buttons">
                  <button type="button" className="ticket-button" onClick={() => setEditing(null)} disabled={busy} data-testid="ticket-overturn-cancel">
                    {t('ticket.overturn_cancel')}
                  </button>
                  <button type="button" className="ticket-button ticket-button-primary" onClick={() => send(decision.at)} disabled={busy} data-testid="ticket-overturn-send">
                    {t('ticket.overturn_send')}
                  </button>
                </div>
              </div>
            )}
            {failure?.at === decision.at && <div className="ticket-error" role="alert" data-testid="ticket-decided-error">{failure.text}</div>}
          </section>
        )
      })}
      {past.length > 0 && (
        <>
          <button type="button" className="ticket-group-title ticket-group-toggle" onClick={() => setPastOpen((open) => !open)} aria-expanded={pastOpen} data-testid="ticket-decided-past">
            {pastOpen ? '▾' : '▸'} {t('ticket.decided_past', { count: past.length })}
          </button>
          {pastOpen && past.map((decision) => (
            <section key={decision.at} className="ticket-decided ticket-decided-past" data-testid="ticket-decided-past-item" data-at={decision.at}>
              <Lines decision={decision} t={t} />
              <MoreToggle decision={decision} open={moreOpen.has(decision.at)} onToggle={() => toggleMore(decision.at)} t={t} />
              <Rest decision={decision} open={moreOpen.has(decision.at)} />
              {sentLine(decision, null, t)}
            </section>
          ))}
        </>
      )}
    </div>
  )
}
