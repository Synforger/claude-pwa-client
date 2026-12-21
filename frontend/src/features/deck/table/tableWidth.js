// How wide the columns of the table are: each has the least width it is drawn at (px) and a share of what is left (0 for a column of a fixed width). The grid of a row is made of them and so is the width from which the
// cells stand in columns (below it a row is a card), so the two cannot disagree. No screen, no request.

const COLUMN_WIDTH = {
  name: { least: 190, share: 2 },
  theme: { least: 120, share: 1.2 },
  milestone: { least: 120, share: 1.2 },
  project: { least: 120, share: 1.2 },
  task: { least: 120, share: 1.2 },
  assignee: { least: 88, share: 0 },
  due: { least: 100, share: 0 },
  state: { least: 124, share: 0 },
  progress: { least: 116, share: 0 },
  estimate: { least: 112, share: 0 },
  // the columns "your turn" has besides these: the day of a ⚑ deadline, the tab that asks, and the way to its conversation (with what a do or a look is pressed by)
  deadline: { least: 84, share: 0 },
  tab: { least: 104, share: 0 },
  go: { least: 120, share: 0 },
}
const MARK_PX = 24
const GAP_PX = 12
const PAD_PX = 24

/** The `grid-template-columns` of a row: the mark, the title and the columns after it. */
export function templateOf(columns) {
  const parts = ['name', ...columns].map((column) => {
    const { least, share } = COLUMN_WIDTH[column]
    return share > 0 ? `minmax(${least}px, ${share}fr)` : `${least}px`
  })
  return `${MARK_PX}px ${parts.join(' ')}`
}

/** The width of the table below which its cells no longer fit in columns. */
export function columnsFromPx(columns) {
  const all = ['name', ...columns]
  return MARK_PX + PAD_PX + GAP_PX * all.length + all.reduce((sum, column) => sum + COLUMN_WIDTH[column].least, 0)
}
