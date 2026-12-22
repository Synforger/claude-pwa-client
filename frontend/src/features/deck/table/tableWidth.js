// How wide the columns of the table are: each has the least width it is drawn at (px) and a share of what is left (0 for a column of a fixed width). The grid of a row is made of them and so is the width from which the
// cells stand in columns (below it a row is a card), so the two cannot disagree. No screen, no request.

import { laneWidthPx } from './laneRows.js'

const COLUMN_WIDTH = {
  name: { least: 170, share: 2 },
  theme: { least: 150, share: 1.6 },
  milestone: { least: 150, share: 1.6 },
  project: { least: 110, share: 1.2 },
  task: { least: 96, share: 0.8 },
  assignee: { least: 104, share: 0 },
  due: { least: 84, share: 0 },
  deadline: { least: 88, share: 0 },
  state: { least: 152, share: 0 },
  progress: { least: 150, share: 0 },
  estimate: { least: 104, share: 0 },
  marks: { least: 104, share: 0 },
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

/** The width of the table below which its cells no longer fit in columns (`laneCount` lanes of headings stand at its left). */
export function columnsFromPx(columns, widths = COLUMN_WIDTH, laneCount = 0) {
  const all = ['name', ...columns]
  return laneWidthPx(laneCount) + MARK_PX + PAD_PX + GAP_PX * all.length + all.reduce((sum, column) => sum + widths[column].least, 0)
}

/** The width a row has after the zoom from which its cells stand in columns, the same line the bars of the screens use to tell a card from a line (640 px). The columns the table draws need more than this (`columnsFromPx`), so what does not fit goes sideways inside the frame. */
export const COLUMNS_FROM_PX = 640

/**
 * The width of the frame from which the cells stand in columns. The rows are drawn at the zoom, so their own width is the frame's over the zoom: drawn smaller, the same frame holds a wider row, and a card turns into a table at a zoom.
 * @param {number} zoom the zoom of the frame
 */
export const columnsSwitchPx = (zoom = 1) => COLUMNS_FROM_PX * zoom
