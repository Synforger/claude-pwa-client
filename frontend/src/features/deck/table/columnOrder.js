// The order of the columns a table draws after its title: the list the face keeps is the order, left to right. The table of the tasks and "your turn" hold the same list in the same way, so what reads, adds, takes out and moves
// a column in it is here once. No screen, no request.

/** The columns a saved choice names, each once, in the order it names them (a column the table does not have is dropped); null when the choice is not a list ("the first columns"). */
export const readColumnList = (value, all) => (Array.isArray(value) ? [...new Set(value.filter((column) => all.includes(column)))] : null)

/** The list with `column` put last (a column that is already in it stays where it is), or taken out. */
export const toggleColumn = (wanted, column, checked) => {
  if (!checked) return wanted.filter((one) => one !== column)
  return wanted.includes(column) ? wanted : [...wanted, column]
}

/**
 * The list with the column drawn at place `from` put at place `to` of the drawn ones (`drawn` is the list without the columns that are not drawn, a place is a place in it). A column that is not drawn keeps its place next to the
 * ones it stood by.
 */
export function moveColumn(wanted, drawn, from, to) {
  if (from === to || !drawn[from] || !drawn[to]) return wanted
  const next = wanted.filter((column) => column !== drawn[from])
  next.splice(next.indexOf(drawn[to]) + (from < to ? 1 : 0), 0, drawn[from])
  return next
}
