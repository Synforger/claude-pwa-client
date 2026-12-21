// The rows of the help of each screen: every screen lists rows, each row has its title and body in both languages, the same id is not listed
// twice on a screen, and a row two screens share is one pair of words.
import { describe, it, expect } from 'vitest'
import en from '../../../src/i18n/en.json'
import ja from '../../../src/i18n/ja.json'
import { HELP_ROWS, helpRows } from '../../../src/features/deck/helpRows.js'

const SCREENS = ['turn', 'list', 'kanban', 'gantt', 'calendar']
const words = (dictionary) => (key) => dictionary[key] ?? `MISSING ${key}`

describe('the rows of the help', () => {
  it('are listed for the seven screens of Deck: your turn, the list, the kanban, the gantt and the calendar seat (today, week, month)', () => {
    expect(Object.keys(HELP_ROWS)).toEqual(SCREENS)
  })

  it('give every row a title and a body in Japanese and in English, and list an id once on a screen', () => {
    for (const lang of [ja, en]) {
      for (const screen of SCREENS) {
        const rows = helpRows(words(lang), screen)
        expect(rows.length).toBeGreaterThan(0)
        expect(new Set(rows.map((row) => row.id)).size).toBe(rows.length)
        for (const row of rows) {
          expect(row.title, `${screen}/${row.id} title`).not.toMatch(/^MISSING/)
          expect(row.body, `${screen}/${row.id} body`).not.toMatch(/^MISSING/)
        }
      }
    }
  })

  it('teach the name tags and the colour of the levels on every screen that draws a tag, from one pair of words', () => {
    for (const screen of ['turn', 'list', 'kanban', 'gantt', 'calendar']) {
      const levels = helpRows(words(en), screen).find((row) => row.id === 'levels')
      expect(levels.tags).toBe(true)
      expect(levels.body).toContain('theme yellow, project blue, task green, request grey-violet')
    }
  })

  it('define the four levels and who closes each, in words and in tags, on every screen of Deck, with the request named as a request', () => {
    for (const screen of SCREENS) {
      for (const [lang, closer, request] of [[ja, '済にするのは', '依頼'], [en, 'Closed by', 'Request']]) {
        const defs = helpRows(words(lang), screen).find((row) => row.id === 'level_defs')
        expect(defs.lines, `${screen} lines`).toHaveLength(5)
        expect(defs.lines.slice(0, 4).every((line) => line.includes(closer))).toBe(true)
        expect(defs.lines[3]).toContain(request)
        expect(defs.body).not.toMatch(/サブ|[Ss]ubtask/)
      }
    }
  })

  it('tell the list what its columns, marks and folds are, and the gantt what its bars, red and two kinds of dependence are', () => {
    expect(helpRows(words(ja), 'list').map((row) => row.id)).toEqual(expect.arrayContaining(['list_columns', 'list_marks', 'list_fold']))
    const gantt = Object.fromEntries(helpRows(words(ja), 'gantt').map((row) => [row.id, row.body]))
    expect(gantt.gantt_red).toContain('赤は遅れと ⚑ 締切だけ')
    expect(gantt.gantt_links).toContain('灰色の実線')
    expect(gantt.gantt_links).toContain('白の太い破線と「!」')
    expect(gantt.gantt_width).toContain('1 年')
  })

  it('tell your turn what the proposals and the changed column are, and the bars of the tasks and the calendar what "show provisional too" does', () => {
    const turn = Object.fromEntries(helpRows(words(ja), 'turn').map((row) => [row.id, row.body]))
    expect(turn.turn_proposals).toContain('この提案を通す')
    expect(turn.turn_changed).toContain('戻す')
    for (const screen of ['list', 'kanban', 'gantt']) {
      expect(helpRows(words(ja), screen).find((row) => row.id === 'task_bar').body).toContain('仮も出す')
      expect(helpRows(words(en), screen).find((row) => row.id === 'task_bar').body).toContain('Show provisional too')
    }
    expect(helpRows(words(ja), 'calendar').find((row) => row.id === 'calendar_bar').body).toContain('仮も出す')
  })
})
