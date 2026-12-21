// How wide the columns of the table are: each has the least width it is drawn at (px) and a share of what is left (0 for a column of a fixed width). The grid of a row is made of them and so is the width from which the
// cells stand in columns (below it a row is a card), so the two cannot disagree. No screen, no request.

const COLUMN_WIDTH = {
  name: { least: 150, share: 2 },
  theme: { least: 92, share: 1.2 },
  milestone: { least: 92, share: 1.2 },
  project: { least: 92, share: 1.2 },
  task: { least: 92, share: 1.2 },
  assignee: { least: 80, share: 0 },
  due: { least: 80, share: 0 },
  state: { least: 100, share: 0 },
  progress: { least: 92, share: 0 },
  estimate: { least: 104, share: 0 },
  marks: { least: 84, share: 0 },
}
/** The widths "your turn" draws its columns at: its state, days, tab and way to the conversation are shorter words than the task table's, and it has the day of a ⚑ deadline, the tab that asks and the way to its conversation besides. */
export const TURN_COLUMN_WIDTH = {
  ...COLUMN_WIDTH,
  state: { least: 100, share: 0 },
  due: { least: 92, share: 0 },
  deadline: { least: 72, share: 0 },
  tab: { least: 96, share: 0 },
  go: { least: 84, share: 0 },
}
const MARK_PX = 24
const GAP_PX = 12
const PAD_PX = 24

/** The `grid-template-columns` of a row: the mark, the title and the columns after it (`widths` are the table's own unless the screen has its own). */
export function templateOf(columns, widths = COLUMN_WIDTH) {
  const parts = ['name', ...columns].map((column) => {
    const { least, share } = widths[column]
    return share > 0 ? `minmax(${least}px, ${share}fr)` : `${least}px`
  })
  return `${MARK_PX}px ${parts.join(' ')}`
}

/** The width of the table below which its cells no longer fit in columns. */
export function columnsFromPx(columns, widths = COLUMN_WIDTH) {
  const all = ['name', ...columns]
  return MARK_PX + PAD_PX + GAP_PX * all.length + all.reduce((sum, column) => sum + widths[column].least, 0)
}

/**
 * The width of the frame from which the cells stand in columns: the columns the table draws need `columnsFromPx(columns)`, but a table with more columns than it starts with does not ask for more than the ones it starts
 * with (`defaults`), so the rest is sent sideways inside the frame. The rows are drawn at the zoom, so their own width is the frame's over the zoom: drawn smaller, the same frame holds a wider row.
 * @param {string[]} columns the columns drawn after the title
 * @param {string[]} defaults the columns the table starts with
 * @param {number} zoom the zoom of the frame
 */
export const columnsSwitchPx = (columns, defaults, widths = COLUMN_WIDTH, zoom = 1) => Math.min(columnsFromPx(columns, widths), columnsFromPx(defaults, widths)) * zoom
