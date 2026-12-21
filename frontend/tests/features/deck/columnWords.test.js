// The words the screen takes from the language files for the columns it can show, the orders it can be put in and the headings it can be stacked by: each column, order and heading of the lists the code keeps has
// its word in Japanese and in English, so that a column added to a list cannot come out of the face as a bare key.
import { describe, it, expect } from 'vitest'
import en from '../../../src/i18n/en.json'
import ja from '../../../src/i18n/ja.json'
import { GO_COLUMN, TURN_COLUMNS, TURN_SORT_COLUMNS } from '../../../src/features/deck/turn/turnShape.js'
import { COLUMNS, GROUP_KINDS, ROW_KINDS, SORT_COLUMNS } from '../../../src/features/deck/table/viewShape.js'

const WORDS = [
  ...COLUMNS.flatMap((column) => [`deck.view_column_${column}`, `deck.table_column_${column}`]),
  ...SORT_COLUMNS.map((column) => `deck.view_column_${column}`),
  ...ROW_KINDS.flatMap((kind) => [`deck.view_row_kind_${kind}`, `deck.table_column_name_${kind}`]),
  ...GROUP_KINDS.map((group) => `deck.view_group_${group}`),
  ...TURN_COLUMNS.flatMap((column) => [`deck.turn_column_${column}`, `deck.table_column_${column}`]),
  ...TURN_SORT_COLUMNS.map((column) => `deck.turn_sort_${column}`),
  `deck.table_column_${GO_COLUMN}`,
  'deck.table_column_name_turn',
]

describe('the words of the columns, the orders and the headings', () => {
  it.each([['Japanese', ja], ['English', en]])('are all in the %s language file', (_name, words) => {
    const missing = [...new Set(WORDS)].filter((key) => typeof words[key] !== 'string' || words[key] === '')
    expect(missing).toEqual([])
  })
})
