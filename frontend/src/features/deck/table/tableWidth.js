// How wide the columns of the table are: each has the least width it is drawn at (px) and a share of what is left (0 for a column of a fixed width). The grid of a row is made of them and so is the width from which the
// cells stand in columns (below it a row is a card), so the two cannot disagree. No screen, no request.

import { laneWidthPx } from './laneRows.js'

const COLUMN_WIDTH = {
  name: { least: 220, share: 2 },
  theme: { least: 140, share: 1.6 },
  milestone: { least: 140, share: 1.6 },
  project: { least: 110, share: 1.2 },
  task: { least: 96, share: 0.8 },
  assignee: { least: 104, share: 0 },
  due: { least: 96, share: 0 },
  deadline: { least: 88, share: 0 },
  state: { least: 140, share: 0 },
  progress: { least: 140, share: 0 },
  estimate: { least: 104, share: 0 },
  marks: { least: 96, share: 0 },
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

/** The least width a row has for its cells to stand in columns (640 px), the same line the bars of the screens use to tell a card from a line. */
export const COLUMNS_FROM_PX = 640

/**
 * What a table needs for its title at its least and the columns of a fixed width (the columns that share what is left, the places of a row, are not counted): from a frame this wide the title has its least and every fixed column is in view,
 * and the places that do not fit go sideways inside the frame. A frame that holds less than this gives the title its least with the fixed columns sideways out of sight, a long title falling to many lines: a card shows them all with the title as wide as the frame.
 */
export function fixedColumnsFromPx(columns, widths = COLUMN_WIDTH, laneCount = 0) {
  const counted = ['name', ...columns].filter((column) => column === 'name' || widths[column].share === 0)
  return laneWidthPx(laneCount) + MARK_PX + PAD_PX + GAP_PX * counted.length + counted.reduce((sum, column) => sum + widths[column].least, 0)
}

/**
 * The width of the frame from which the cells stand in columns: where it holds the title at its least and the fixed columns of every table the screen draws (`needs`, one `fixedColumnsFromPx` for each), and never from less than `COLUMNS_FROM_PX`.
 * The rows are drawn at the zoom, so their own width is the frame's over the zoom: drawn smaller, the same frame holds a wider row, and a card turns into a table at a zoom.
 * @param {number} zoom the zoom of the frame
 * @param {number[]} needs the width each table of the screen needs (`fixedColumnsFromPx`)
 */
export const columnsSwitchPx = (zoom = 1, needs = []) => Math.max(COLUMNS_FROM_PX, ...needs) * zoom
