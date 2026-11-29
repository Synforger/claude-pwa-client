// Reads the text of a ```chart block into the values to draw. Called by the figure block of a reply.
//
//   bar Open items per week      <- type (`bar`, `stack` or `line`), then an optional title
//   week, open, closed           <- the name of the x column, then one name per series
//   W1, 3, 1                     <- one row per x; an empty cell or `-` is a missing value
//
// Cells are separated by commas, or by tabs when the header line holds a tab. A cell in double quotes may hold the
// separator. A block that cannot be read answers with a reason instead of drawing part of it.

export const CHART_TYPES = ['bar', 'stack', 'line']
export const MAX_SERIES = 8          // the number of series colours
export const MAX_BAR_VALUES = 120    // bar values drawn at once (= rows × series); more is a table, not a picture
export const MAX_LINE_ROWS = 500     // points of one line; a phone is a few hundred pixels wide

const NUMBER = /^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?%?$/
const MISSING = ['', '-']

function splitCells(line, separator) {
  const cells = []
  let cell = ''
  let quoted = false
  for (let i = 0; i < line.length; i++) {
    const ch = line[i]
    if (quoted) {
      if (ch !== '"') cell += ch
      else if (line[i + 1] === '"') { cell += '"'; i++ }
      else quoted = false
    } else if (ch === '"' && cell.trim() === '') {
      cell = ''
      quoted = true
    } else if (ch === separator) {
      cells.push(cell.trim())
      cell = ''
    } else {
      cell += ch
    }
  }
  cells.push(cell.trim())
  return cells
}

// -> { chart: { type, title, xName, series, labels, values, texts, percent } } or { error: { code, line?, value? } }.
// `values[row][series]` is a number or null, `texts` the same cell as written. `line` counts from the block's first line.
export function parseChart(source) {
  const lines = source.split('\n')
    .map((text, i) => ({ text: text.replace(/\r$/, ''), number: i + 1 }))
    .filter((line) => line.text.trim() !== '')
  const fail = (code, extra) => ({ error: { code, ...extra } })

  const [first, header, ...rows] = lines
  const [, type = '', title = ''] = /^\s*(\S+)\s*(.*?)\s*$/.exec(first?.text ?? '') ?? []
  if (!CHART_TYPES.includes(type)) return fail('type', { value: type })
  if (!header) return fail('rows')
  const separator = header.text.includes('\t') ? '\t' : ','
  const [xName, ...series] = splitCells(header.text, separator)
  if (series.length === 0) return fail('series')
  // A single series whose name is a number is a data row standing where the header belongs.
  if (series.length === 1 && NUMBER.test(series[0])) return fail('header', { line: header.number })
  if (series.length > MAX_SERIES) return fail('too_many_series', { value: MAX_SERIES })
  if (rows.length === 0) return fail('rows')

  const labels = []
  const values = []
  const texts = []
  for (const row of rows) {
    const [label, ...cells] = splitCells(row.text, separator)
    if (cells.length !== series.length) return fail('cells', { line: row.number })
    const numbers = []
    for (const cell of cells) {
      if (MISSING.includes(cell)) { numbers.push(null); continue }
      const number = NUMBER.test(cell) ? Number(cell.replace(/%$/, '')) : NaN
      if (!Number.isFinite(number)) return fail('number', { line: row.number, value: cell })
      // The parts of a stacked bar add up from zero, so none of them can be below it.
      if (type === 'stack' && number < 0) return fail('negative', { line: row.number, value: cell })
      numbers.push(number)
    }
    labels.push(label)
    values.push(numbers)
    texts.push(cells.map((cell) => (MISSING.includes(cell) ? null : cell)))
  }

  if (type !== 'line' && rows.length * series.length > MAX_BAR_VALUES) return fail('too_many_values', { value: MAX_BAR_VALUES })
  if (type === 'line' && rows.length > MAX_LINE_ROWS) return fail('too_many_values', { value: MAX_LINE_ROWS })
  const written = texts.flat().filter((text) => text != null)
  if (written.length === 0) return fail('no_values')
  const percent = written.every((text) => text.endsWith('%'))
  return { chart: { type, title, xName, series, labels, values, texts, percent } }
}
