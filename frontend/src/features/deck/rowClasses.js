// The class names that every kind of row of the list takes alike: the level, the way (faint), a done or cancelled row (`deck-list-closed`: only its title and what it says next go grey, in `DoneRow.css`), the drag in progress and the mark of where a drag lands.

/** @param {string} base the class of the kind of row */
export function rowClasses(base, node, { drag, dropAt }) {
  const classes = [base]
  if (node.isWay) classes.push('deck-list-way')
  if (node.item.state === 'done' || node.item.state === 'cancelled') classes.push('deck-list-closed')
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
