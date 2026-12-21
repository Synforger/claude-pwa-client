// A book with the new kinds of rows as the backend gives them: themes inside themes (`theme_ids`), milestones inside milestones and under themes (`milestone_ids`), a PJ in two themes and under a milestone, a PJ under none,
// a task that stands in a theme with no PJ, labels on the tasks, and a request. Written by hand in the shape of `GET /deck/operator/items`; the ids say the kind (1x theme, 2x milestone, 3x PJ, 4x task, 5x request).

import { TIER_CLIENT, TIER_DECK, row } from '../sampleBoard.js'

export const TODAY = '2026-12-12'

const theme = (id, position, title, themeIds = [], extra = {}) => row(id, 'goal', themeIds[0] ?? null, position, title, { theme_ids: themeIds, milestone_ids: [], theme_counts: { open: 0, late: 0 }, ...extra })
const milestone = (id, position, title, due, themeIds, milestoneIds, extra = {}) => row(id, 'milestone', themeIds[0] ?? null, position, title, { due, theme_ids: themeIds, milestone_ids: milestoneIds, ...extra })
const project = (id, position, title, themeIds, milestoneIds, extra = {}) => row(id, 'project', themeIds[0] ?? null, position, title, { theme_ids: themeIds, milestone_ids: milestoneIds, ...extra })
const task = (id, parentId, position, title, extra = {}) => row(id, 'task', parentId, position, title, { theme_ids: [], milestone_ids: [], ...extra })

export const ENRICH = 11
export const PLATFORM = 12
export const UPKEEP = 13
export const RELEASE = 21
export const BETA = 22
export const DECK_TABLE = 31
export const CLIENT_APP = 32
export const LONELY = 33
export const WRITE_TABLE = 41
export const DOORS = 42
export const PLAIN = 43
export const SIGN = 44
export const KEEP_SERVERS = 45
export const MIGRATION = 51

export const KINDS_ITEMS = [
  theme(ENRICH, 1, 'Enrich life', [], { theme_counts: { open: 6, late: 1 } }),
  theme(PLATFORM, 2, 'Platform', [ENRICH], { theme_counts: { open: 5, late: 1 } }),
  theme(UPKEEP, 3, 'Upkeep', [], { theme_counts: { open: 2, late: 0 } }),
  milestone(RELEASE, 1, 'Release 1.0', '2026-12-28', [PLATFORM], []),
  milestone(BETA, 2, 'Beta', '2026-12-20', [], [RELEASE]),
  project(DECK_TABLE, 1, 'Deck table', [PLATFORM, UPKEEP], [BETA], { owner: TIER_DECK, derived_state: 'doing', progress: { done: 0, total: 3, doing: 1, waiting: 0, todo: 2, estimate_pct: 1, actual_pct: 0.5 } }),
  project(CLIENT_APP, 2, 'Client app', [PLATFORM], [], { owner: TIER_CLIENT, derived_state: 'todo', progress: { done: 1, total: 1, doing: 0, waiting: 0, todo: 0, estimate_pct: null, actual_pct: null } }),
  project(LONELY, 3, 'Lonely', [], []),
  task(WRITE_TABLE, DECK_TABLE, 1, 'Write the table', { assignee: TIER_DECK, due: '2026-12-13', labels: ['frontend'], next_step: 'Draw the rows of the table with their kinds and check them against the picture of the plan by hand' }),
  task(DOORS, DECK_TABLE, 2, 'Doors for the presets', { assignee: TIER_DECK, due: '2026-12-10', labels: ['backend', 'frontend'], state: 'doing' }),
  task(PLAIN, DECK_TABLE, 3, 'Plain task', { assignee: 'operator' }),
  task(SIGN, CLIENT_APP, 1, 'Sign the app', { assignee: TIER_CLIENT, state: 'done' }),
  task(KEEP_SERVERS, UPKEEP, 1, 'Keep the servers', { assignee: TIER_DECK, due: '2026-12-30' }),
  row(MIGRATION, 'subtask', WRITE_TABLE, 1, 'Write the migration', { assignee: TIER_DECK, state: 'doing' }),
]

export const KINDS_BOOK = { name: 'personal', items: KINDS_ITEMS, links: [], health_advice: {} }
export const KINDS_RESPONSE = { ok: true, machine: 'work', agents: { agent_a: 'Alpha' }, peer_agents: {}, today: TODAY, books: [KINDS_BOOK] }
