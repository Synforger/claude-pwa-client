// The class names that every kind of row of the list takes alike: the level, the way (faint), the drag in progress and the mark of where a drag lands.

/** @param {string} base the class of the kind of row */
export function rowClasses(base, node, { drag, dropAt }) {
  const classes = [base]
  if (node.isWay) classes.push('deck-list-way')
  if (drag?.id === node.item.id) classes.push('deck-list-dragging')
  if (dropAt?.id === node.item.id) classes.push(`deck-list-drop-${dropAt.side}`)
  return classes.join(' ')
}

/** The attributes the drag reads from a row, and the tests. */
export const rowAttributes = (node) => ({
  'data-testid': 'deck-list-row',
  'data-row-id': node.item.id,
  'data-parent': node.parent,
  'data-level': node.item.level,
  'data-way': node.isWay ? 'true' : undefined,
})
