// The rows of the help of each screen: every screen lists rows, each row has its title and body in both languages, the same id is not listed
// twice on a screen, and a row two screens share is one pair of words.
import { describe, it, expect } from 'vitest'
import en from '../../../src/i18n/en.json'
import ja from '../../../src/i18n/ja.json'
import { HELP_ROWS, helpRows } from '../../../src/features/deck/helpRows.js'

const SCREENS = ['turn', 'table', 'kanban', 'gantt', 'calendar']
const words = (dictionary) => (key) => dictionary[key] ?? `MISSING ${key}`

describe('the rows of the help', () => {
  it('are listed for the screens of Deck: your turn, the table, the kanban, the gantt and the calendar seat (today, week, month)', () => {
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
    for (const screen of SCREENS) {
      const levels = helpRows(words(en), screen).find((row) => row.id === 'levels')
      expect(levels.tags).toBe(true)
      expect(levels.body).toContain('theme yellow, milestone pink, project blue, task green, request grey-violet')
    }
  })

  it('define the six levels (theme, milestone, PJ, task, request, label) in a table of the level, what it is and who closes it, on every screen of Deck, with the request named as a request', () => {
    for (const screen of SCREENS) {
      for (const [lang, request] of [[ja, '依頼'], [en, 'Request']]) {
        const defs = helpRows(words(lang), screen).find((row) => row.id === 'level_defs')
        expect(defs.table.head, `${screen} head`).toHaveLength(3)
        expect(defs.table.lines, `${screen} lines`).toHaveLength(6)
        expect(defs.table.lines.every((line) => line.length === 3)).toBe(true)
        expect(defs.table.lines[4][0]).toBe(request)
        expect(defs.body).not.toMatch(/サブ|[Ss]ubtask/)
      }
    }
    expect(helpRows(words(ja), 'table').find((row) => row.id === 'level_defs').table.lines.map((line) => line[0])).toEqual(['テーマ', 'マイルストーン', 'PJ', 'タスク', '依頼', 'ラベル'])
    expect(helpRows(words(ja), 'table').find((row) => row.id === 'level_defs').table.lines.map((line) => line[2])).toEqual(['操作者 (しまう)', '操作者', '持ち主', '担当', '受けたタブ', '―'])
  })

  it('tell the table what its columns, headings, order, done rows and writes are, and the gantt what its bars, red and two kinds of dependence are', () => {
    expect(helpRows(words(ja), 'table').map((row) => row.id)).toEqual(expect.arrayContaining(['table_columns', 'table_sort', 'table_group', 'table_closed', 'table_write']))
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
    for (const screen of ['table', 'kanban', 'gantt']) {
      expect(helpRows(words(ja), screen).find((row) => row.id === 'task_bar').body).toContain('仮の行も出す')
      expect(helpRows(words(en), screen).find((row) => row.id === 'task_bar').body).toContain('Show provisional rows')
    }
    expect(helpRows(words(ja), 'calendar').find((row) => row.id === 'calendar_bar').body).toContain('仮も出す')
  })

  it('teach the pages and the sheet on the three views of the tasks, and no words of what the views no longer have (a flat list, the standing theme, the kanban handle)', () => {
    for (const screen of ['table', 'kanban', 'gantt']) {
      expect(helpRows(words(ja), screen).map((row) => row.id)).toContain('pages')
      expect(helpRows(words(ja), screen).find((row) => row.id === 'pages').body).toContain('会話へ ›')
    }
    for (const lang of [ja, en]) {
      const everything = Object.entries(lang).filter(([key]) => key.startsWith('deck.help_')).map(([, value]) => value).join('\n')
      expect(everything).not.toMatch(/平ら|常設のテーマ|目標|[Ff]lat list|standing theme/)
    }
    expect(Object.keys(ja).filter((key) => /^deck\.help_kanban_(handle|refused)/.test(key))).toEqual([])
  })
})
