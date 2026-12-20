// Which rows of a conversation fold into one line (called by MessageList).
//
// A message another tab sent, and the replies of the turn it started that call a tool, are not the operator's
// conversation: they stand as one line, so the answer to the operator stays at the bottom of the screen. Messages of
// that kind that follow one another share one line. A message that arrives in the middle of another turn folds alone,
// since what the tab writes after it still belongs to that turn.
//
// The reply that ends the turn is what the tab writes to the operator, so it stands under the line as an ordinary
// reply; the next message from another tab then starts a new line.
//
// Never folded: what the operator typed and the replies to it, the client's own rows (rollover, notices, interrupt),
// system cards, the reply that ends a turn a message started, and a reply that asks the operator a question (with what
// follows it in that turn). A conversation the operator never typed in (a child tab working for its parent) folds
// nothing.
import { isClientMessage, parseAgentMessage } from './agentMessage.js'

const isOperatorMessage = (message) => message.role === 'user' && !isClientMessage(message.text)

const hasText = (message) => typeof message.text === 'string' && message.text.trim() !== ''

// The reply that ends a turn carries how it stopped (`result`) or how long it took (`turn_duration`); the replies
// before it, each of which called a tool, carry neither.
function endsTurn({ meta }) {
  if (!meta) return false
  return !!meta.is_error || meta.duration_ms != null || (!!meta.stop_reason && meta.stop_reason !== 'tool_use')
}

// A system row after which an idle tab starts a turn nobody typed: a background task ended, or a wake-up fired.
const wakesTab = (message) =>
  message.kind === 'task' || (message.kind === 'system_note' && message.subtype === 'scheduled_task_fire')

/**
 * @param {Array<object>} messages  one tab's messages in the order shown
 * @returns {Map<number, { ids: string[], senders: string[], replyCount: number }>}  from the index of each folded row
 *   to its fold. Rows of one fold share the object: `ids` are theirs in order, `senders` has one name per message from
 *   another tab, `replyCount` is how many of the turns those messages started have a written reply inside the fold
 *   (the reply that ends a turn stands outside it and is not counted).
 */
export function tabMessageFolds(messages) {
  const folds = new Map()
  if (!messages.some(isOperatorMessage)) return folds
  let running = false      // a turn has started and not ended
  let relayedTurn = false  // that turn, or the last one, was started by a message from another tab
  let replied = false      // its reply is already counted
  let fold = null          // the fold the next folded row joins

  const join = (message, index) => {
    fold ??= { ids: [], senders: [], replyCount: 0 }
    fold.ids.push(message.id)
    folds.set(index, fold)
  }
  const leaveRelayedTurn = () => {
    relayedTurn = false
    fold = null
  }

  messages.forEach((message, index) => {
    if (message.role === 'user') {
      const relayed = parseAgentMessage(message.text)
      if (!relayed) {
        leaveRelayedTurn()
      } else {
        if (!running) {
          relayedTurn = true
          replied = false
        }
        join(message, index)
        fold.senders.push(relayed.from)
      }
      running = true
    } else if (message.role === 'agent') {
      // A question waits for the operator, and what follows acts on the operator's answer.
      if (message.askUserQuestion) relayedTurn = false
      if (relayedTurn && endsTurn(message) && hasText(message)) {
        leaveRelayedTurn()
      } else if (relayedTurn) {
        join(message, index)
        if (!replied && hasText(message)) {
          fold.replyCount += 1
          replied = true
        }
      } else {
        fold = null
      }
      running = !endsTurn(message)
    } else if (message.role === 'system') {
      if (message.kind === 'session_end') {
        leaveRelayedTurn()
        running = false
      } else if (!running && wakesTab(message)) {
        leaveRelayedTurn()
        running = true
      }
    }
  })
  return folds
}
