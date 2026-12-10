// The one line that stands for messages from other tabs and the replies to them (drawn by MessageList).
import { useT } from '../../i18n/t.js'

export default function TabMessageFold({ fold, open, onToggle }) {
  const t = useT()
  const { senders, replyCount } = fold
  const parts = [senders.length === 1
    ? t('chat.fold_from', { name: senders[0] })
    : t('chat.fold_messages', { count: senders.length })]
  if (replyCount > 0) parts.push(t('chat.fold_replies', { count: replyCount }))
  return (
    <div className="message user relayed">
      <div className="relayed-block">
        {/* the same shape and colour as the line of a handed ticket and of a folded message */}
        <button type="button" className="relayed-ticket-link relayed-toggle" aria-expanded={open} onClick={onToggle} data-testid="tab-message-fold">
          <span className="relayed-head">📨 {parts.join(' · ')}</span>
          <span className="relayed-mark" aria-hidden="true">{open ? '▾' : '▸'}</span>
        </button>
      </div>
    </div>
  )
}
