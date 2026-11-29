// The one-line marks the chat draws among its messages: the rollovers above the first message shown (a press reads
// back to the latest of them), and where the unread messages begin. Framed and coloured like the bubble of a rollover
// (`.message.user.relayed .bubble` in MessageItem.css).
import { useT } from '../../i18n/t.js'
import './HistoryLines.css'

const clockTime = (seconds) =>
  new Date(seconds * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })

/** `reading` = the reader is above the bottom: the line then stays at the top of the list, where it can be pressed
 *  while the list reads further back by itself. */
export function RolloverLine({ count, at, onPress, reading }) {
  const t = useT()
  return (
    <button type="button" className={reading ? 'history-line history-line-reading' : 'history-line'}
      data-testid="history-rollovers" onClick={onPress}>
      {Number.isFinite(at)
        ? t('chat.history_rollovers', { count, time: clockTime(at) })
        : t('chat.history_rollovers_untimed', { count })}
    </button>
  )
}

/** `earlier` = the unread messages begin above the first one shown; otherwise they begin right below the line. */
export function UnreadLine({ earlier = false }) {
  const t = useT()
  return (
    <div className="history-line" data-testid={earlier ? 'history-unread-earlier' : 'history-unread'}>
      {t(earlier ? 'chat.history_unread_earlier' : 'chat.history_unread')}
    </div>
  )
}
