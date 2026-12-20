// What the screen's doors answer when another machine (`home`) gives its Deck: rows of the books that have no boundary, each with `machine`
// and `open_url`, an `order_key` that ends with the machine, and the fields that name the machines. Made from the samples of this machine's
// own rows, in the shape of the contract.

import { DECISION, QUESTION, SAMPLE_RESPONSE } from './sampleYourTurn.js'
import { ITEMS_RESPONSE, TIER_DECK, row } from './sampleBoard.js'

export const MACHINE = 'home'
export const PEER_URL = 'http://home.test:8765'
const pageOf = (id) => `${PEER_URL}/?deck=item&book=personal&id=${id}`
export const talkPageOf = (id, title = '') => `${PEER_URL}/?deck=talk&book=personal&id=${id}${title ? `&title=${encodeURIComponent(title)}` : ''}`

/** An entry of "your turn" as the other machine's row: its own id, marked with its machine, its tab one of that machine. */
export const peerEntry = (entry, id, title) => ({
  ...entry,
  item: { ...entry.item, id, title, machine: MACHINE, open_url: pageOf(id), talk_url: talkPageOf(id, title), counterpart_tab: 'tab-of-home' },
  order_key: [...entry.order_key.slice(0, 5), id, MACHINE],
})

export const PEER_QUESTION = peerEntry(QUESTION, 77, 'Which seat does home buy?')
export const PEER_DECISION = peerEntry(DECISION, 78, 'Home asks about the phone')

export const NO_PEERS = { peer_machines: [], peer_unreachable: [], peer_down: {} }
export const PEERS_ANSWER = { peer_machines: [MACHINE], peer_unreachable: [], peer_down: {} }

/** The answer of "your turn" with the other machine's two rows among this machine's own. */
export const TURN_WITH_PEER = { ...SAMPLE_RESPONSE, open: [QUESTION, PEER_QUESTION, DECISION, PEER_DECISION], ...PEERS_ANSWER }

/** The same answer when the other machine sleeps: its rows are not in it, and it says why. */
export const TURN_PEER_ASLEEP = {
  ...SAMPLE_RESPONSE, peer_machines: [MACHINE], peer_unreachable: [MACHINE], peer_down: { [MACHINE]: { reason: 'asleep', last_seen: '2026-12-20T03:12:00' } },
}
export const TURN_PEER_STOPPED = {
  ...SAMPLE_RESPONSE, peer_machines: [MACHINE], peer_unreachable: [MACHINE], peer_down: { [MACHINE]: { reason: 'backend_stopped', last_seen: null } },
}

const peerRow = (id, level, parentId, position, title, extra = {}) => row(id, level, parentId, position, title, { machine: MACHINE, open_url: pageOf(id), talk_url: talkPageOf(id, title), ...extra })

/** The list's answer with a block for the other machine: one goal, one project and one task, which the machine's own tier holds. */
export const ITEMS_WITH_PEER = {
  ...ITEMS_RESPONSE,
  machines: [{
    machine: MACHINE,
    books: [{
      name: 'personal', machine: MACHINE, links: [], health_advice: {}, obstacles: {}, working_children: {},
      items: [
        peerRow(501, 'goal', null, 1, 'Home goal'),
        peerRow(502, 'project', 501, 1, 'Home project', { owner: TIER_DECK }),
        peerRow(503, 'task', 502, 1, 'Home task', { assignee: TIER_DECK, due: '2026-12-14' }),
      ],
    }],
  }],
  ...PEERS_ANSWER,
}
export const ITEMS_PEER_ASLEEP = { ...ITEMS_RESPONSE, machines: [], ...TURN_PEER_ASLEEP, open: undefined, answered: undefined, proposals: undefined, count: undefined, ok: true }
