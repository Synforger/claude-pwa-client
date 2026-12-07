import { useMemo, useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { setOverlay, subscribe as subscribeUi, getSnapshot as getUiSnapshot } from '../../state/ui.js'
import { subscribe as subscribeSessions, getSnapshot as getSessionsSnapshot } from '../../state/sessions.js'
import { subscribe as subscribeTickets, getSnapshot as getTicketsSnapshot } from '../../state/tickets.js'
import { isApiTab } from '../../_common/apiTab.js'
import { useEscape } from '../../_common/useEscape.js'
import '../../_common/Modal.css'
import './Tickets.css'
import TicketDecided from './TicketDecided.jsx'
import TicketEntries from './TicketEntries.jsx'
import TicketHead from './TicketHead.jsx'
import TicketLower from './TicketLower.jsx'
import { decisionsOf, splitDecisions } from './ticketDecided.js'
import { factsOf, splitEntries, ticketLabel } from './ticketGroups.js'
import { useFollowLatest } from './useFollowLatest.js'
import { useTicketDetail } from './useTicketDetail.js'

// The ticket screen, opened from the 🎫 list, the line in the chat or a notification. The state, the due date, what the
// ticket says first (TicketHead) and the decisions a tab went on with (TicketDecided) stay at the top; the lines follow by time, those before the newest opening or added line
// folded; the bottom changes with the ticket (TicketLower). It opens on the newest line (useFollowLatest). A ticket of the
// other machine is not opened here (the backend refuses it: `ticket_elsewhere`).

const NO_SENT = new Map()

// The head line of the ticket screen: its state, who asked for it (only when it is the operator) and the due date (when there is one).
function TicketFacts({ facts, t }) {
  return (
    <div className="ticket-facts" data-testid="ticket-facts">
      <span className="ticket-fact-status" data-testid="ticket-status">{t(`ticket.status_${facts.status}`)}</span>
      {facts.fromOperator && <span className="ticket-fact-origin" data-testid="ticket-origin">{t('ticket.origin_operator')}</span>}
      {facts.due && <span data-testid="ticket-due">{t('tickets.due', { date: facts.due })}</span>}
    </div>
  )
}

export default function TicketView() {
  const t = useT()
  const ticketId = useSyncExternalStore(subscribeUi, getUiSnapshot).overlays.ticket
  const { sessions } = useSyncExternalStore(subscribeSessions, getSessionsSnapshot)
  const { tickets } = useSyncExternalStore(subscribeTickets, getTicketsSnapshot)
  const summary = useMemo(() => tickets.find((ticket) => ticket.id === ticketId) || null, [tickets, ticketId])
  const { detail, error, reload } = useTicketDetail(ticketId, summary)
  const { scrollerRef, onScroll } = useFollowLatest(ticketId, detail)

  const tabNames = useMemo(() => Object.fromEntries(sessions.map((s) => [s.id, s.title])), [sessions])
  const candidates = useMemo(() => sessions.filter((s) => !isApiTab(s)).map((s) => ({ id: s.id, title: s.title })), [sessions])
  const onClose = () => setOverlay('ticket', null)
  useEscape(onClose)

  const operatorLine = detail?.entries.find((entry) => entry.kind === 'operator') || null
  const { earlier, latest } = splitEntries(detail ? detail.entries : [])
  const [openedEarlier, setOpenedEarlier] = useState(null)
  // The decisions the operator asked to undo on this screen stay in their frames until the ticket is opened again.
  const [sentState, setSentState] = useState({ ticketId: null, times: new Map() })
  const sent = sentState.ticketId === ticketId ? sentState.times : NO_SENT
  const onSent = (at) => setSentState((was) => ({ ticketId, times: new Map(was.ticketId === ticketId ? was.times : []).set(at, new Date().toISOString()) }))
  const { shown, past } = useMemo(() => splitDecisions(decisionsOf(detail?.entries), sent), [detail, sent])
  const showEarlier = openedEarlier === ticketId
  const names = useMemo(() => ({
    ...Object.fromEntries((detail?.entries || []).filter((entry) => entry.tab).map((entry) => [entry.tab, entry.tab_title])),
    ...tabNames,
  }), [detail, tabNames])
  const original = operatorLine && (
    <blockquote className="ticket-original" data-testid="ticket-original">
      <span className="ticket-original-label">{t('ticket.original')}</span>
      <div className="ticket-original-text">{operatorLine.text}</div>
    </blockquote>
  )
  const heading = summary ? ticketLabel(summary) : (detail?.entries.find((entry) => entry.title)?.title || ticketId)

  return (
    <div className="modal-overlay modal-overlay-preview ticket-overlay" onClick={onClose} data-testid="ticket-view">
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <span className="modal-path ticket-heading" data-testid="ticket-heading">🎫 {heading}</span>
          <div className="modal-actions">
            <button className="modal-close" onClick={onClose} aria-label={t('common.close')} data-testid="ticket-close">✕</button>
          </div>
        </div>
        {(summary || detail) && (
          <div className="ticket-head" data-testid="ticket-head">
            {summary && <TicketFacts facts={factsOf(summary)} t={t} />}
            <TicketHead head={detail?.head} names={names} hideNow={shown.some((decision) => decision.at === detail?.head?.now_at)} />
            {detail && <TicketDecided key={ticketId} ticketId={ticketId} detail={detail} reload={reload} shown={shown} past={past} sent={sent} onSent={onSent} />}
          </div>
        )}
        <div className="modal-body ticket-body" ref={scrollerRef} onScroll={onScroll}>
          {error && <span className="error" data-testid="ticket-load-error">{error.message || t('ticket.load_error')}</span>}
          {!detail && !error && <span className="dim">{t('ticket.loading')}</span>}
          {earlier.length > 0 && (
            <button type="button" className="ticket-group-title ticket-group-toggle" onClick={() => setOpenedEarlier(showEarlier ? null : ticketId)} data-testid="ticket-earlier">
              {showEarlier ? '▾' : '▸'} {t('ticket.earlier', { count: earlier.length })}
            </button>
          )}
          {(earlier.length === 0 || showEarlier) && original}
          {showEarlier && <TicketEntries entries={earlier} tabNames={tabNames} />}
          {detail && <TicketEntries entries={latest} tabNames={tabNames} />}
        </div>
        {detail && <TicketLower ticketId={ticketId} detail={detail} candidates={candidates} reload={reload} />}
      </div>
    </div>
  )
}
