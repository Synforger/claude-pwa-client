import { useT } from '../../i18n/t.js'
import { setOverlay } from '../../state/ui.js'
import MessageRenderer from '../chat/MessageRenderer.jsx'
import { openLinkedPath } from '../file-preview/openPath.js'

// What a ticket says first, kept in place above its lines so that it is read without scrolling: the question and the
// recommendation while it waits for the operator, where the work is (the first paragraph of the newest line that opened or
// added to it; left out, with `hideNow`, when a decision's frame under the head stands for that very line), and, once closed, the time and cost. The words are the backend's (`head` of the ticket).

const openFile = (path) => openLinkedPath(path, { onLeave: () => setOverlay('ticket', null) })

/** The tally names its holders by id: put the name the screen knows in place of each. */
export function withTabNames(text, names) {
  return Object.entries(names).reduce((out, [id, name]) => (name ? out.replaceAll(`- ${id} ・`, `- ${name} ・`) : out), text)
}

export function Part({ label, text, testid }) {
  if (!text) return null
  return (
    <div className="ticket-head-part" data-testid={testid}>
      <span className="ticket-head-label">{label}</span>
      <div className="md-preview"><MessageRenderer text={text} onOpenFile={openFile} asWritten /></div>
    </div>
  )
}

export default function TicketHead({ head, names, hideNow = false }) {
  const t = useT()
  if (!head) return null
  return (
    <>
      <Part label={t('ticket.question')} text={head.ask?.text} testid="ticket-head-ask" />
      <Part label={t('ticket.recommend')} text={head.ask?.recommend} testid="ticket-head-recommend" />
      <Part label={t('ticket.now')} text={hideNow ? '' : head.now} testid="ticket-head-now" />
      <Part label={t('ticket.tally')} text={head.tally && withTabNames(head.tally, names)} testid="ticket-head-tally" />
    </>
  )
}
