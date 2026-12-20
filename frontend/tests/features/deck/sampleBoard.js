// What `GET /deck/operator/items` and `/deck/operator/outlook` answer for the sample notebook of the backend (backend/deck/sample/sample_deck.py),
// as the tests and the screens' pictures use it. Written by hand from that file, in the shape of the contract; `rank` is what the
// backend's one order gives (0 first) to the rows that are open.

export const TODAY = '2026-12-12'

// The ids of two tiers of the agent `agent_a`, as the backend keeps them in `owner` and `assignee`.
export const TIER_DECK = 'agent_a:tiers/AP/tiers/Deck'
export const TIER_CLIENT = 'agent_a:tiers/AP/tiers/Client'

const fields = {
  description: null, purpose: null, owner: null, assignee: null, counterpart_tab: null, waiting_on: null, wait_condition: null,
  deliverable: null, done_condition: null, done_evidence: null, cancel_reason: null, next_step: null, start_planned: null, start_actual: null,
  due: null, deadline: null, deadline_with: null, health: null, estimate_head_pct: null, estimate_children_pct: null, estimate_hours: null,
  actual_head_pct: null, actual_children_pct: null, actual_hours: null, needs_human: false, conclusion: null, recommendation: null,
  candidates: [], answer: null, permanent_key: null, source_name: null, source_id: null, labels: [], marks: [], rank: null,
  created_at: '2026-12-10T09:00:00+09:00', updated_at: '2026-12-10T09:00:00+09:00', state: 'todo', book: 'personal',
}

export const row = (id, level, parentId, position, title, extra = {}) => ({ ...fields, id, level, parent_id: parentId, position, title, ...extra })

export const PERSONAL_ITEMS = [
  row(1, 'goal', null, 1, 'Ship Deck', { deadline: '2026-12-31', due: '2026-12-28', health: 'on_track' }),
  row(20, 'goal', null, 2, 'Standing: deck tab'),
  row(2, 'project', 1, 1, 'Deck core', { due: '2026-12-20', health: 'on_track', owner: TIER_DECK }),
  row(3, 'project', 1, 2, 'Deploy', { health: 'on_track', owner: TIER_CLIENT }),
  row(21, 'project', 20, 1, 'Questions to the operator'),
  row(4, 'task', 2, 1, 'Write the plan', { state: 'done', assignee: TIER_DECK }),
  row(5, 'task', 2, 2, 'Tables and rules', { due: '2026-12-13', assignee: TIER_DECK, labels: ['backend'], rank: 0, marks: ['date_soon'] }),
  row(6, 'task', 2, 3, 'Doors for the tabs', { due: '2026-12-14', deadline: '2026-12-14', assignee: TIER_CLIENT, labels: ['backend'], rank: 3, marks: ['date_soon'] }),
  row(7, 'task', 2, 4, 'Maybe a map screen', { state: 'provisional' }),
  row(8, 'task', 2, 5, 'Own calendar widget', { state: 'cancelled', assignee: TIER_DECK }),
  row(16, 'task', 2, 6, 'Check the sample', { assignee: TIER_DECK }),
  row(9, 'task', 3, 1, 'Phone signing', { state: 'waiting', assignee: TIER_CLIENT, wait_condition: 'the phone is on the desk', marks: ['wait_has_condition'] }),
  row(10, 'task', 3, 2, 'Widget on the lock screen', { state: 'someday', assignee: TIER_CLIENT }),
  row(11, 'task', 3, 3, 'Release notes', { due: '2026-12-20', assignee: TIER_CLIENT, rank: 5 }),
  row(15, 'task', 3, 4, 'Mirror of an outside row', { assignee: TIER_CLIENT, rank: 6 }),
  row(12, 'subtask', 5, 1, 'Write the migration', { state: 'doing', assignee: TIER_DECK, rank: 1 }),
  row(13, 'subtask', 5, 2, 'Where do the books live?', { assignee: 'operator', counterpart_tab: 'tab-deck', due: '2026-12-13', needs_human: true, rank: 2 }),
  row(14, 'subtask', 5, 3, 'Name of the table', { state: 'done', assignee: 'operator' }),
  row(19, 'subtask', 21, 1, 'Spend on the extra seat?', { assignee: 'operator', due: '2026-12-15', needs_human: true, rank: 4 }),
]

// The names the sample's agent ids are written as (the table the backend gives with every picture, `agents`): the screens never write an id.
export const AGENT_NAMES = { agent_a: 'Alpha', agent_b: 'Beta', company_agent: 'Gamma' }

export const ITEMS_RESPONSE = {
  ok: true,
  machine: 'work',
  agents: AGENT_NAMES,
  peer_agents: {},
  today: TODAY,
  books: [{ name: 'personal', items: PERSONAL_ITEMS, links: [], health_advice: { 3: 'at_risk' } }],
}

const block = (head, children, hours) => ({ head_pct: head, children_pct: children, hours, pct: head + children })

export const OUTLOOK_RESPONSE = {
  ok: true,
  today: TODAY,
  accounts: [
    {
      account: 'personal', window_start: null, window_end: new Date(2026, 11, 16, 18, 0).toISOString(), used_pct: 38, remaining_pct: 62,
      planned: block(0.5, 0.75, 12), planned_open: block(0.25, 0.5, 8), actual: block(0.1, 0.15, 3.5), over: false, rows: 3,
    },
    {
      // An account whose usage is not known: no remaining, and nothing to say whether the plan is over.
      account: 'company', window_start: null, window_end: new Date(2026, 11, 17, 19, 0).toISOString(), used_pct: null, remaining_pct: null,
      planned: block(0.2, 0.6, 5), planned_open: block(0.2, 0.6, 5), actual: block(0, 0, 0), over: null, rows: 1,
    },
  ],
}

export const OVER_OUTLOOK = {
  ...OUTLOOK_RESPONSE,
  accounts: [{ ...OUTLOOK_RESPONSE.accounts[0], remaining_pct: 0.5, planned_open: block(4, 8, 30), over: true }],
}

export const CALENDAR_RESPONSE = {
  events: [
    { id: 'e1', book: 'personal', color: '#9fe1e7', title: 'Review', start: '2026-12-14T10:00:00+09:00', end: '2026-12-14T11:00:00+09:00', all_day: false },
    { id: 'e2', book: 'personal', color: null, title: '', start: '2026-12-15', end: '2026-12-16', all_day: true },
  ],
  unread_calendars: 0,
  books: [{ book: 'personal', unread_calendars: 0, error: null }],
}
