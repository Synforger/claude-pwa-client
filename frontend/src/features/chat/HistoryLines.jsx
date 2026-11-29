// The one-line marks the chat draws among its messages (called by MessageList): where the unread messages begin, or,
// at the head of the list, that they begin further up (a press reads back to there). Framed and coloured like the
// bubble of a rollover (`.message.user.relayed .bubble` in MessageItem.css).
import { useT } from '../../i18n/t.js'
import './HistoryLines.css'

/** The line right above the first unread message. */
export function UnreadLine() {
  const t = useT()
  return <div className="history-line history-line-unread" data-testid="history-unread">{t('chat.history_unread')}</div>
}

/** The line at the head when the unread messages begin above the first one shown. `reading` = the reader is above the
 *  bottom: the line then stays at the top of the list, where it can be pressed while the list reads further back by
 *  itself. */
export function UnreadAboveLine({ onPress, reading }) {
  const t = useT()
  return (
    <button type="button" className={reading ? 'history-line history-line-reading' : 'history-line'}
      data-testid="history-unread-earlier" onClick={onPress}>
      {t('chat.history_unread_earlier')}
    </button>
  )
}
