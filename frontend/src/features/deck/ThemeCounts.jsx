// What a theme says in place of a state and a progress (it has neither): how many of the rows under it are open and how many of those are late ("5 open · 1 late"), as Deck counts them (`theme_counts`).
// Nothing for a row that carries no counts (a machine that does not send them). Used by the theme of a proposal's tree and by the head of the page of a theme.

/** @param {{ item: { theme_counts?: { open: number, late: number } | null }, t: Function, testId?: string }} props */
export default function ThemeCounts({ item, t, testId = 'deck-theme-counts' }) {
  const counts = item.theme_counts
  if (!counts) return null
  return <span className="deck-theme-counts" data-testid={testId}>{t('deck.table_theme_counts', { open: counts.open, late: counts.late })}</span>
}
