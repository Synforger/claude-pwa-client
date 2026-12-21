// The rows of the help of each screen: which ids a screen's "?" lists, in the order they are read, and what a row is (its title and its body) from the
// words `deck.help_<id>_title` and `deck.help_<id>_body`. A screen hands the rows to HelpPanel and draws nothing of its own, so a row two
// screens share (the colours of the levels, the marks of a state) is written once. To teach a screen one more thing, add its id here and
// its two words to the i18n files.

/** The rows that open with the four name tags: the tags are drawn, not written. */
const TAGGED = new Set(['levels'])
/** The rows whose body is one line for each level (goal, project, task, request): each line is drawn after its own name tag. */
const LEVEL_LINES = new Set(['level_defs'])

export const HELP_ROWS = {
  turn: ['levels', 'level_defs', 'turn_way', 'turn_drawer', 'turn_talk', 'turn_do', 'turn_proposals', 'turn_watch', 'turn_changed', 'turn_human', 'turn_tab', 'split'],
  table: ['levels', 'level_defs', 'states', 'table_columns', 'table_sort', 'table_group', 'table_closed', 'pages', 'task_bar', 'split'],
  list: ['levels', 'level_defs', 'states', 'list_columns', 'list_marks', 'list_fold', 'list_write', 'pages', 'task_bar', 'split'],
  kanban: ['kanban_board', 'levels', 'level_defs', 'states', 'kanban_marks', 'pages', 'task_bar', 'split'],
  gantt: ['levels', 'level_defs', 'gantt_title', 'gantt_bar', 'gantt_ends', 'gantt_red', 'gantt_links', 'gantt_width', 'pages', 'task_bar', 'split'],
  calendar: ['levels', 'level_defs', 'states', 'calendar_marks', 'calendar_grid', 'calendar_tasks', 'calendar_bar', 'split'],
}

/**
 * @typedef {object} HelpRow
 * @property {string} id
 * @property {string} title the thing the row is about
 * @property {string} body what it says
 * @property {boolean} tags whether the four name tags come before the body
 * @property {string[] | null} lines the body split in lines, one for each level, for a row that defines the levels (else null)
 */

/**
 * @param {Function} t
 * @param {keyof HELP_ROWS} screen
 * @returns {HelpRow[]}
 */
export function helpRows(t, screen) {
  return HELP_ROWS[screen].map((id) => ({ id, title: t(`deck.help_${id}_title`), body: t(`deck.help_${id}_body`), tags: TAGGED.has(id),
    lines: LEVEL_LINES.has(id) ? t(`deck.help_${id}_body`).split('\n') : null }))
}
