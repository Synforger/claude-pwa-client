// What `GET /deck/operator/your-turn` answers for the sample notebook of the backend (backend/deck/sample/sample_deck.py), as
// the tests and the screen's pictures use it. Written by hand from that file, in the shape of the contract.

const fields = {
  description: null, purpose: null, owner: null, waiting_on: null, wait_condition: null, deliverable: null, done_evidence: null,
  cancel_reason: null, start_planned: null, start_actual: null, deadline: null, deadline_with: null, health: null,
  estimate_head_pct: null, estimate_children_pct: null, estimate_hours: null, actual_head_pct: null, actual_children_pct: null,
  actual_hours: null, permanent_key: null, source_name: null, source_id: null, labels: [], rank: null,
  created_at: '2026-12-10T09:00:00+09:00', updated_at: '2026-12-10T09:00:00+09:00',
}

const subtask = (id, extra) => ({
  ...fields, id, book: 'personal', level: 'subtask', parent_id: 5, assignee: 'operator', counterpart_tab: 'tab-deck',
  state: 'todo', position: id, needs_human: false, conclusion: null, recommendation: null, candidates: [], answer: null, marks: [], due: null,
  ...extra,
})

const WAY_BLOCKING = [
  { id: 1, level: 'goal', title: 'Ship Deck' },
  { id: 2, level: 'project', title: 'Deck core' },
  { id: 5, level: 'task', title: 'Tables and rules' },
]
const WAY_STANDING = [
  { id: 20, level: 'goal', title: 'Standing: deck tab', permanent_key: 'goal:daily' },
  { id: 21, level: 'project', title: 'Questions to the operator', permanent_key: 'project:daily:deck' },
]

export const QUESTION = {
  item: subtask(13, {
    title: 'Where do the books live?', needs_human: true, due: '2026-12-13', marks: ['date_soon'],
    conclusion: 'One file for each boundary', recommendation: 'Under the boundary',
    candidates: ['Under the boundary', 'In the state folder'], done_condition: 'The place is decided',
    description: 'The books must live where the guard can read them', deadline: '2026-12-15', deadline_with: 'the operator',
  }),
  path: WAY_BLOCKING,
  order_key: [0, 1, 1, '2026-12-13', 'personal', 13],
}

// The form a question has now: a task that waits on the operator (the question is its `wait_condition`, its own day `question_due`; its `due` is the task's).
const task = (id, extra) => ({
  ...fields, id, book: 'personal', level: 'task', parent_id: 2, assignee: 'agent_a:tiers/AP/tiers/Deck', counterpart_tab: 'tab-deck',
  state: 'waiting', position: id, needs_human: false, conclusion: null, recommendation: null, candidates: [], answer: null, marks: [], due: '2026-12-20',
  question_due: null, ...extra,
})

export const TASK_QUESTION = {
  item: task(31, {
    title: 'Build the seat', waiting_on: 'operator', wait_condition: 'Which seat to buy?', question_due: '2026-12-14', conclusion: 'Two seats fit',
    recommendation: 'The small one', candidates: ['The small one', 'The large one'], needs_human: true,
  }),
  path: WAY_BLOCKING.slice(0, 2),
  order_key: [0, 1, 3, '2026-12-14', 'personal', 31],
}

export const DECISION = {
  item: subtask(19, {
    parent_id: 21, title: 'Spend on the extra seat?', needs_human: true, due: '2026-12-15',
    recommendation: 'Yes', candidates: ['Yes', 'No'], done_condition: 'A decision is written',
  }),
  path: WAY_STANDING,
  order_key: [0, 1, 2, '2026-12-15', 'personal', 19],
}

// An open row with no candidate: it is answered in the conversation.
export const OPEN_TALK = {
  item: subtask(23, { title: 'How should the week look on a phone?', counterpart_tab: 'tab-gone', due: '2026-12-09', marks: ['overdue'], state: 'waiting' }),
  path: WAY_BLOCKING,
  order_key: [0, 1, 0, '2026-12-09', 'personal', 23],
}

// A request open past its due day, which the tab that made it was asked about once (`recheck`): the card says the maker is checking.
export const RECHECKING = {
  item: subtask(26, { title: 'Stop the Windows VM', due: '2026-12-12', marks: ['overdue'], done_check: 'vm_stopped Windows11' }),
  path: WAY_BLOCKING,
  order_key: [0, 1, 5, '2026-12-12', 'personal', 26],
  recheck: true,
}

// An open row with no human-only mark, whose counterpart is a forked tab that sleeps, with a deadline.
export const FORK_TALK = {
  item: subtask(24, {
    title: 'How many colours?', counterpart_tab: 'tab-fork', due: '2026-12-13', deadline: '2026-12-15', conclusion: 'Three colours are enough?',
  }),
  path: WAY_BLOCKING,
  order_key: [0, 0, 3, '2026-12-13', 'personal', 24],
}

// An open row that waits for another task, with a tab that is open and awake.
export const WAITING_TALK = {
  item: subtask(25, { title: 'Where do the guards write?', state: 'waiting', waiting_on: 'guard line', wait_condition: 'the line for the guard is done', due: '2027-01-06' }),
  path: WAY_STANDING,
  order_key: [1, 1, 4, '2027-01-06', 'personal', 25],
}

export const ANSWERED = {
  item: subtask(14, {
    title: 'Name of the table', due: '2026-12-11', state: 'done', recommendation: 'items', candidates: ['items', 'rows'],
    answer: 'items', updated_at: '2026-12-11T10:00:00+09:00',
  }),
  path: WAY_BLOCKING,
}

export const PROVISIONAL = {
  item: { ...fields, id: 9, book: 'personal', level: 'task', parent_id: 2, title: 'Maybe a map screen', assignee: null, counterpart_tab: null,
    state: 'provisional', position: 9, needs_human: false, conclusion: null, recommendation: null, candidates: [], answer: null, marks: [], due: null },
  path: [WAY_BLOCKING[0], WAY_BLOCKING[1]],
}

const taskItem = (id, parentId, extra) => ({
  ...fields, id, book: 'personal', level: 'task', parent_id: parentId, assignee: null, counterpart_tab: null, state: 'todo', position: id,
  needs_human: false, conclusion: null, recommendation: null, candidates: [], answer: null, marks: [], due: null, ...extra,
})
const PROJECT_WAY = [WAY_BLOCKING[0], WAY_BLOCKING[1]]
const bundleEntry = (id, kind, item, path, changes = {}, cancel = null) => ({ id, kind, item, path, changes, cancel })

// What the tab `tab-deck` put forward in one bundle: a row to add (provisional), a change of a title and a deadline, a task that moves to
// another project, and a task to cancel. The book has two projects, so the move names the one it leaves and the one it goes to.
export const PROPOSAL = {
  id: 4, book: 'personal', name: 'map', tab: 'tab-deck', tab_alive: true, reason: 'The week needs a map of the screens', created_at: '2026-12-12T20:00:00+09:00',
  summary: 'Put a map screen under Deck core and tidy three of its tasks', context: 'operator: "the week has no map of the screens"\nthe tab saw three tasks that no longer fit',
  tier: 'agent_a:tiers/AP/tiers/Deck',
  entries: [
    bundleEntry(11, 'add', { ...PROVISIONAL.item, done_condition: 'A map of the screens is in the plan' }, PROJECT_WAY),
    bundleEntry(12, 'change', taskItem(5, 2, { title: 'Tables and rules', done_condition: 'Tests pass' }), PROJECT_WAY, {
      title: { from: 'Tables and rules', to: 'Tables' }, deadline: { from: null, to: '2026-12-20' }, deadline_with: { from: null, to: 'the client' },
    }),
    bundleEntry(13, 'change', taskItem(8, 2, { title: 'Week on a phone' }), PROJECT_WAY, {
      parent_id: { from: { id: 2, level: 'project', title: 'Deck core' }, to: { id: 3, level: 'project', title: 'Deck views' } },
    }),
    bundleEntry(14, 'change', taskItem(6, 2, { title: 'Old idea' }), PROJECT_WAY, {}, 'No longer needed'),
  ],
}

// A provisional row that is in no proposal (the operator's own, or one made before proposals): a bundle of no id, whose entry has none.
export const LOOSE = {
  id: null, book: 'personal', name: '', tab: null, tab_alive: false, reason: '', summary: '', context: '', tier: 'agent_a:tiers/AP/tiers/Deck', created_at: '2026-12-11T09:00:00+09:00',
  entries: [bundleEntry(null, 'add', taskItem(10, 2, { title: 'My own maybe', state: 'provisional' }), PROJECT_WAY)],
}

const line = (eventId, itemId, kind, payload, item, at = '2026-12-13T09:10:00+09:00') => ({
  book: 'personal', event_id: eventId, item_id: itemId, at, writer_id: 'tab-deck', writer_alive: true, kind, payload: { ...payload, review: true }, item,
})

// What `tab-deck` already wrote today that the operator has not looked at, newest line first: a title and a done condition of one task (two lines),
// a task cancelled with its reason, a project made, and a task moved up among its brothers; and a line another tab wrote the day before.
export const CHANGES = [
  line(35, 8, 'reordered', { from: 2, to: 0 }, taskItem(8, 2, { title: 'Week on a phone', position: 0 })),
  line(34, 40, 'created', {}, { ...taskItem(40, 1, { title: 'Phone app' }), level: 'project' }),
  line(33, 6, 'state_changed', { from: 'todo', to: 'cancelled', reason: 'Replaced by the board' }, taskItem(6, 2, { title: 'Old idea', state: 'cancelled' })),
  line(32, 5, 'fields_changed', { done_condition: { from: 'Tests pass', to: 'Tests pass and are listed' } }, taskItem(5, 2, { title: 'Tables' })),
  line(31, 5, 'fields_changed', { title: { from: 'Tables and rules', to: 'Tables' } }, taskItem(5, 2, { title: 'Tables' })),
  { ...line(20, 9, 'fields_changed', { title: { from: 'Map', to: 'Maps' } }, taskItem(9, 2, { title: 'Maps' }), '2026-12-12T20:00:00+09:00'), writer_id: 'tab-other', writer_alive: false },
]

export const SAMPLE_RESPONSE = {
  ok: true,
  machine: 'work',
  agents: { agent_a: 'Alpha', agent_b: 'Beta', company_agent: 'Gamma' },
  peer_agents: {},
  open: [QUESTION, DECISION],
  answered: [ANSWERED],
  proposals: [PROPOSAL],
  count: 2,
}

export const answeredVersionOf = (entry, answer) => ({
  ...entry.item, state: 'done', answer, updated_at: '2026-12-12T19:00:00+09:00',
})

// A question asked in the form the operator reads it in (`tabs deck ask` with its four parts), with what the operator last said about it.
export const FORM_QUESTION = {
  item: task(41, {
    title: 'Move the conversation records of the two accounts into one', waiting_on: 'operator', wait_condition: 'Join the two folders of conversation records now?',
    question_due: '2026-12-15', recommendation: 'Join them now', candidates: ['Join them now', 'Leave them apart'],
    since_last: 'You said yes on 12/07 and again on 11/22, but the folders were never joined, because the work folder was still a folder of its own.',
    now_state: 'The work folder is still a folder of its own, and the tabs of both accounts write into their own copy.',
    outcomes: ['The two folders become one and every tab sees every record.', 'Nothing changes; the two copies keep growing apart.'],
    conclusion: 'It is one command, and it keeps both copies until you have looked.',
  }),
  path: WAY_BLOCKING.slice(0, 2),
  order_key: [0, 1, 4, '2026-12-15', 'personal', 41],
  last_touch: { at: '2026-12-07T21:30:00+09:00', words: 'はい、それでやって。ただし両方のコピーは消さずに残しておいてください。確認してから消します。それまでは触らない。' },
}

// The same question when the operator has not touched it, and a question of the old form (none of the three sentences, no touch).
export const FORM_QUESTION_UNTOUCHED = { ...FORM_QUESTION, item: { ...FORM_QUESTION.item, id: 42, title: 'Rename the screen' }, last_touch: null }
export const OLD_FORM_QUESTION = {
  ...TASK_QUESTION, item: { ...TASK_QUESTION.item, id: 43, title: 'Old-form seat', since_last: null, now_state: null, outcomes: [] }, last_touch: null,
}

// A proposal put forward with its three sentences, with what the operator last said about the rows it holds.
export const FORM_PROPOSAL = {
  ...PROPOSAL, id: 6, name: 'form', summary: 'Put the map screen under Deck core', reason: 'The week needs a map of the screens',
  since_last: 'You asked for a map of the screens on 12/12; the tab drew the first version since then.',
  now_state: 'Deck core has no map screen, and three of its tasks name the screens in other words.',
  if_passed: 'A map screen appears under Deck core and the three tasks are renamed to match it.',
  last_touch: { at: '2026-12-12T20:10:00+09:00', words: 'the week has no map of the screens' },
}
