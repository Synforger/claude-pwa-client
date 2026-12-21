// The lines at the left of a line of the gantt, as the table's colours say them (the line of a level is its colour, `--deck-table-line` of table/Table.css): one for each heading above the line and the line's own at the end, each a step
// further in than the one before, so that a theme's yellow line and a PJ's blue line run down through all that stands under them. The style gives the CSS the colour of each (`--guide-0`, `--guide-1` …) and how many steps in the title stands
// (`--gantt-depth`). No screen, no request.

/** The most lines at the left a line has: a theme, a milestone, a PJ, a label and its own. */
export const MAX_GUIDES = 5

const COLOURS = {
  goal: 'var(--deck-level-goal)',
  milestone: 'var(--deck-level-milestone)',
  project: 'var(--deck-level-project)',
  task: 'var(--deck-level-task)',
  subtask: 'var(--deck-level-subtask)',
  label: 'var(--accent)',
  plain: 'var(--dim, #8a8f98)',
}

/**
 * @param {string[]} guides the levels of the headings above the line, outermost first
 * @param {string | null} own the level of the line itself (null for a line that has none: a machine's name)
 * @returns {Record<string, string | number>} the style of the line's title cell
 */
export function guideStyle(guides, own) {
  const all = own ? [...guides, own] : guides
  const style = { '--gantt-depth': guides.length }
  all.slice(0, MAX_GUIDES).forEach((level, at) => { style[`--guide-${at}`] = COLOURS[level] ?? COLOURS.plain })
  return style
}
