// The rows of the help of each screen: which ids a screen's "?" lists, in the order they are read, and what a row is (its title and its body) from the
// words `deck.help_<id>_title` and `deck.help_<id>_body`. A screen hands the rows to HelpPanel and draws nothing of its own, so a row two
// screens share (the colours of the levels, the marks of a state) is written once. To teach a screen one more thing, add its id here and
// its two words to the i18n files.

/** The rows that open with the four name tags: the tags are drawn, not written. */
const TAGGED = new Set(['levels'])

export const HELP_ROWS = {
  turn: ['levels', 'turn_way', 'turn_drawer', 'turn_talk', 'turn_proposals', 'turn_changed', 'turn_human', 'turn_tab'],
  list: ['levels', 'states', 'list_columns', 'list_marks', 'list_fold', 'list_write', 'task_bar'],
  kanban: ['kanban_board', 'levels', 'states', 'kanban_handle', 'kanban_refused', 'kanban_marks', 'task_bar'],
  gantt: ['levels', 'gantt_title', 'gantt_bar', 'gantt_ends', 'gantt_red', 'gantt_links', 'gantt_width', 'task_bar'],
  calendar: ['levels', 'states', 'calendar_marks', 'calendar_grid', 'calendar_tasks', 'calendar_bar'],
}

/**
 * @typedef {object} HelpRow
 * @property {string} id
 * @property {string} title the thing the row is about
 * @property {string} body what it says
 * @property {boolean} tags whether the four name tags come before the body
 */

/**
 * @param {Function} t
 * @param {keyof HELP_ROWS} screen
 * @returns {HelpRow[]}
 */
export function helpRows(t, screen) {
  return HELP_ROWS[screen].map((id) => ({ id, title: t(`deck.help_${id}_title`), body: t(`deck.help_${id}_body`), tags: TAGGED.has(id) }))
}
