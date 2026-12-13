// The sample notebooks in the SHAPE of the operator's real ones (sampleBoard.js is the small, tidy one): every working row stands under a
// standing goal that is first in the hand's order, the names of the tiers are long Japanese names three levels deep, two notebooks, more
// than twenty questions of the operator (open, only a human can finish them, answered), a bundle of provisional rows and rows that wait
// for each other. The rows are made here, not read from a file, so that a test can say what it counts.

import { TODAY, row } from './sampleBoard.js'

export { TODAY }

export const LONG_TIER = 'agent_a:tiers/AP/tiers/クライアントアプリ/tiers/iPhone の署名と配備の長い名前の段'
export const SHORT_TIER = 'agent_a:tiers/AP/tiers/Deck'
export const WORK_TIER = 'agent_b:tiers/チーム/tiers/単発の仕事を受ける段'

export const STANDING_GOAL = '単発の用事'
export const STANDING_PROJECT = '単発の用事と判断待ち'
export const WAITING = '判断待ち'
export const REAL_GOAL = '器を公開の製品にする'
export const PROVISIONAL_GOAL = 'Deck で目標からサブまで 1 か所で回す'
export const QUESTION_COUNT = 24
// Of the questions of a tab, the first ones are open, the next ones only a human can finish, the last ones are answered.
const OPEN_QUESTIONS = 6
const ANSWERED_FROM = 10

/** The standing goal, the standing project of a tab and its "waiting for a decision" task, then the work and the questions of the tab. */
function standing(book, ids, tier, short, position) {
  const at = { book }
  const project = row(ids.project, 'project', ids.goal, position, STANDING_PROJECT, { ...at, owner: tier, permanent_key: `project:daily:${short}` })
  const waiting = row(ids.waiting, 'task', ids.project, 1, WAITING, { ...at, assignee: tier, state: 'doing', permanent_key: `task:waiting:${short}` })
  return [project, waiting]
}

const questions = (book, parentId, firstId, tier, count) => Array.from({ length: count }, (_, at) => {
  const answered = at >= ANSWERED_FROM
  return row(firstId + at, 'subtask', parentId, at + 1, `${tier.split('/').at(-1)}: 方針の選択 ${at + 1} をどうしますか`, {
    book, assignee: 'operator', counterpart_tab: 'tab-deck', due: `2026-12-${String(13 + (at % 5)).padStart(2, '0')}`,
    needs_human: at >= OPEN_QUESTIONS && !answered, state: answered ? 'done' : 'todo', answer: answered ? '案 A' : null, rank: answered ? null : at,
    conclusion: `案 ${at + 1} で進めてよいか`, recommendation: '案 A', candidates: ['案 A', '案 B'], parent_id: parentId,
  })
})

const work = (book, projectId, firstId, tier, count) => Array.from({ length: count }, (_, at) => row(firstId + at, 'task', projectId, at + 2, `用事 ${at + 1}: 長い題の例として画面の幅を試す作業`, {
  book, assignee: tier, due: `2026-12-${String(14 + at).padStart(2, '0')}`,
}))

const GOALS = [
  // The standing goal is the first in the hand's order, as in the real notebook (the backend puts it last in the one order of what to do).
  row(1, 'goal', null, 1, STANDING_GOAL, { permanent_key: 'goal:daily' }),
  row(2, 'goal', null, 2, REAL_GOAL, { deadline: '2026-12-31', due: '2026-12-28', health: 'on_track' }),
  row(3, 'project', 2, 1, 'AP の計画と配備', { owner: SHORT_TIER, due: '2026-12-30' }),
  row(4, 'task', 3, 1, '器の README を書く', { assignee: SHORT_TIER, due: '2026-12-20', start_planned: '2026-12-15' }),
  row(5, 'task', 3, 2, '配備の手順を確かめる', { assignee: SHORT_TIER, due: '2026-12-18', start_planned: '2026-12-14' }),
]

const PERSONAL_STANDING = [
  ...standing('personal', { goal: 1, project: 10, waiting: 11 }, SHORT_TIER, 'agent_a AP/Deck', 1),
  ...standing('personal', { goal: 1, project: 12, waiting: 13 }, LONG_TIER, `agent_a AP/クライアントアプリ/iPhone の署名と配備の長い名前の段`, 2),
]

const PROVISIONAL = [
  row(60, 'goal', null, 3, PROVISIONAL_GOAL, { state: 'provisional' }),
  row(61, 'project', 60, 1, 'Deck を作る', { state: 'provisional', owner: SHORT_TIER }),
  ...[62, 63, 64].map((id) => row(id, 'task', 61, id - 61, `仮のタスク ${id - 61}`, { state: 'provisional', assignee: SHORT_TIER })),
]

export const PERSONAL_BOOK_ITEMS = [
  ...GOALS,
  ...PERSONAL_STANDING,
  // the work of the tabs stands under their standing projects, the first one with rows that wait for each other (see LINKS)
  ...work('personal', 10, 20, SHORT_TIER, 5),
  ...work('personal', 12, 30, LONG_TIER, 4),
  ...questions('personal', 11, 100, SHORT_TIER, QUESTION_COUNT / 2),
  ...questions('personal', 13, 200, LONG_TIER, QUESTION_COUNT / 2),
  ...PROVISIONAL,
]

export const WORK_BOOK_ITEMS = [
  row(1, 'goal', null, 1, STANDING_GOAL, { book: 'work', permanent_key: 'goal:daily' }),
  ...standing('work', { goal: 1, project: 2, waiting: 3 }, WORK_TIER, 'agent_b チーム/単発の仕事を受ける段', 1),
  ...work('work', 2, 10, WORK_TIER, 2),
  ...questions('work', 3, 100, WORK_TIER, 2),
]

/** The links of the first notebook: the rows 21, 22 and 23 each wait for the one before them. Their days differ in what the rows say of themselves. */
export const LINKS = [
  { id: 1, kind: 'depends', item_id: 21, other_id: 20 },
  { id: 2, kind: 'depends', item_id: 22, other_id: 21 },
  { id: 3, kind: 'depends', item_id: 23, other_id: 22 },
]

export const REAL_BOOKS = [
  { name: 'personal', items: PERSONAL_BOOK_ITEMS, links: LINKS, health_advice: {} },
  { name: 'work', items: WORK_BOOK_ITEMS, links: [], health_advice: {} },
]

export const REAL_ITEMS_RESPONSE = { ok: true, today: TODAY, books: REAL_BOOKS }

const pathOf = (item, byId) => {
  const above = []
  for (let parent = byId.get(item.parent_id); parent; parent = byId.get(parent.parent_id)) above.unshift({ id: parent.id, level: parent.level, title: parent.title, permanent_key: parent.permanent_key })
  return above
}

/** What `GET /deck/operator/your-turn` answers for the notebooks: the open questions and, apart, the answered ones, each with its way from the goal. */
export function realYourTurn(books = REAL_BOOKS) {
  const open = []
  const answered = []
  for (const book of books) {
    const byId = new Map(book.items.map((item) => [item.id, item]))
    for (const item of book.items) {
      if (item.level !== 'subtask' || item.assignee !== 'operator') continue
      const entry = { item, path: pathOf(item, byId) }
      if (item.state === 'done') answered.push(entry)
      else open.push({ ...entry, order_key: [0, 1, item.rank ?? 0, item.due, book.name, item.id] })
    }
  }
  return { ok: true, open, answered, proposals: [] }
}
