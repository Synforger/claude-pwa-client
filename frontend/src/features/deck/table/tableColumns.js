// The columns of the table by the kind of row it lists, in the order they are drawn, and the ones the face has hidden taken out. The title is always there. No screen, no request.

/** The columns of each kind of row: the goals carry the chips of their projects, the projects their estimate, the tasks their requests' progress. */
const COLUMNS_OF = {
  goal: ['name', 'pj', 'assignee', 'due', 'state', 'progress'],
  project: ['name', 'assignee', 'progress', 'estimate', 'state'],
  task: ['name', 'assignee', 'due', 'state', 'progress'],
  subtask: ['name', 'assignee', 'due', 'state'],
}

/**
 * @param {'goal' | 'project' | 'task' | 'subtask'} level the kind of row the table lists
 * @param {{ across: boolean, hidden: string[] }} options `across`: the tasks of several goals or projects stand in one table, so each carries the chips of where it is
 * @returns {string[]} the columns, `name` first
 */
export function columnsOf(level, { across, hidden }) {
  const all = across ? ['name', 'pj', ...COLUMNS_OF.task.slice(1)] : COLUMNS_OF[level] || COLUMNS_OF.task
  return all.filter((column) => column === 'name' || !hidden.includes(column))
}
