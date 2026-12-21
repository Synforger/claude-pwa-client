// The rows of the book `personal` as `GET /deck/operator/items` answers while the proposal `PROPOSAL` of sampleYourTurn.js is open: the goal and the two
// projects it names, the tasks it puts forward, changes and cancels (the ids of its entries), and rows that are in the places it lands in now.

import { TIER_DECK, TODAY, row } from './sampleBoard.js'

const NEIGHBOURS = [30, 31, 32, 33, 34, 35].map((id, at) => row(id, 'task', 2, 10 + at, `Neighbour ${id - 29}`, { assignee: TIER_DECK }))

export const PROPOSAL_BOARD = {
  ok: true,
  today: TODAY,
  books: [{
    name: 'personal',
    items: [
      row(1, 'goal', null, 1, 'Ship Deck', { theme_counts: { open: 3, late: 1 }, deadline: '2026-12-31', due: '2026-12-28', health: 'on_track' }),
      row(2, 'project', 1, 1, 'Deck core', { due: '2026-12-20', health: 'on_track', owner: TIER_DECK }),
      row(3, 'project', 1, 2, 'Deck views', { health: 'on_track', owner: TIER_DECK }),
      row(5, 'task', 2, 2, 'Tables and rules', { due: '2026-12-13', assignee: TIER_DECK, done_condition: 'Tests pass', marks: ['date_soon'] }),
      row(6, 'task', 2, 3, 'Old idea', { assignee: TIER_DECK }),
      row(8, 'task', 2, 5, 'Week on a phone', { assignee: TIER_DECK }),
      row(9, 'task', 2, 4, 'Maybe a map screen', { state: 'provisional', assignee: TIER_DECK, done_condition: 'A map of the screens is in the plan' }),
      row(40, 'task', 3, 1, 'Views plan', { assignee: TIER_DECK }),
      ...NEIGHBOURS,
    ],
    links: [],
    health_advice: {},
  }],
}
