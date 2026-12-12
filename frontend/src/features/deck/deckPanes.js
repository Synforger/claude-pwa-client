// The seats of the Deck screen, in the order the side column (wide) and the bottom band (narrow) show them. A seat is open
// when paneViews.js has a view for it; the others stand there dim until their screen is added.

export const PANES = [
  { id: 'your_turn', glyph: '👤' },
  { id: 'list', glyph: '📃' },
  { id: 'kanban', glyph: '🗂️' },
  { id: 'gantt', glyph: '📊' },
  { id: 'week', glyph: '🗓️' },
  { id: 'month', glyph: '📅' },
]

export const FIRST_PANE = PANES[0].id
