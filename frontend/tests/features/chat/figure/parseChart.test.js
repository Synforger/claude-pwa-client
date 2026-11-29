// What a ```chart block reads as, and what is refused instead of being drawn wrong.
import { describe, it, expect } from 'vitest'
import { parseChart, MAX_BAR_VALUES, MAX_LINE_ROWS, MAX_SERIES } from '../../../../src/features/chat/figure/parseChart.js'

describe('parseChart', () => {
  it('reads the type, the title, the series names and the values as written', () => {
    const { chart } = parseChart('bar Open items per week\nweek, open, closed\nW1, 3, 1\nW2, 7.50, -4\n')
    expect(chart).toEqual({
      type: 'bar', title: 'Open items per week', xName: 'week', series: ['open', 'closed'], labels: ['W1', 'W2'],
      values: [[3, 1], [7.5, -4]], texts: [['3', '1'], ['7.50', '-4']], percent: false,
    })
  })

  it('keeps a missing value missing, never zero', () => {
    const { chart } = parseChart('line\nday, a, b\nMon, , 2\nTue, 1, -')
    expect(chart.values).toEqual([[null, 2], [1, null]])
    expect(chart.texts).toEqual([[null, '2'], ['1', null]])
    expect(chart.title).toBe('')
  })

  it('reads quoted cells and tab separated rows', () => {
    expect(parseChart('bar\nname, n\n"a, b", 1\n"say ""x""", 2').chart.labels).toEqual(['a, b', 'say "x"'])
    expect(parseChart('bar\nname\tn\na, b\t1').chart.labels).toEqual(['a, b'])
  })

  it('reads a stacked bar as it reads a bar, with its missing values missing', () => {
    const { chart } = parseChart('stack Tasks\narea, done, left\nChat, 30, -\nFiles, 0, 4')
    expect(chart).toMatchObject({
      type: 'stack', title: 'Tasks', series: ['done', 'left'], values: [[30, null], [0, 4]], texts: [['30', null], ['0', '4']],
    })
  })

  it('marks a chart whose values are all percentages', () => {
    expect(parseChart('bar\nname, share\na, 40%\nb, 60%').chart).toMatchObject({ percent: true, values: [[40], [60]] })
    expect(parseChart('bar\nname, share\na, 40%\nb, 60').chart.percent).toBe(false)
  })

  it.each([
    ['', { code: 'type', value: '' }],
    ['pie\nname, n\na, 1', { code: 'type', value: 'pie' }],
    ['bar', { code: 'rows' }],
    ['bar\nname, n', { code: 'rows' }],
    ['bar\nname\na', { code: 'series' }],
    ['bar Title\nMon, 3\nTue, 7', { code: 'header', line: 2 }],
    ['bar\nname, n\n\na, 1, 2', { code: 'cells', line: 4 }],
    ['bar\nname, n\na, 12ms', { code: 'number', line: 3, value: '12ms' }],
    ['bar\nname, n\na, 0x10', { code: 'number', line: 3, value: '0x10' }],
    ['bar\nname, n\na, -\nb,', { code: 'no_values' }],
    ['stack\nname, done, left\na, 3, -1', { code: 'negative', line: 3, value: '-1' }],
  ])('refuses %j', (source, error) => {
    expect(parseChart(source)).toEqual({ error })
  })

  it('refuses a chart too large to read', () => {
    const header = (n) => ['x', ...Array.from({ length: n }, (_, i) => `s${i}`)].join(',')
    const rows = (n, cells = '1') => Array.from({ length: n }, (_, i) => `r${i},${cells}`).join('\n')
    expect(parseChart(`bar\n${header(MAX_SERIES + 1)}\n${rows(1, '1,'.repeat(MAX_SERIES) + '1')}`).error.code).toBe('too_many_series')
    expect(parseChart(`bar\n${header(1)}\n${rows(MAX_BAR_VALUES + 1)}`).error.code).toBe('too_many_values')
    expect(parseChart(`stack\n${header(1)}\n${rows(MAX_BAR_VALUES + 1)}`).error.code).toBe('too_many_values')
    expect(parseChart(`line\n${header(1)}\n${rows(MAX_LINE_ROWS + 1)}`).error.code).toBe('too_many_values')
    expect(parseChart(`line\n${header(1)}\n${rows(MAX_LINE_ROWS)}`).chart.labels).toHaveLength(MAX_LINE_ROWS)
  })
})
