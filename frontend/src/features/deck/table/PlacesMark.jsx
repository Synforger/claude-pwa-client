// The small mark beside the title of a row that stands in more than one place ("2 places"): only a mark, it is not pressed and goes nowhere. The row is one, so each place shows it whole and what is written to it shows in all.

import { useT } from '../../../i18n/t.js'

/** @param {{ count?: number, compact?: boolean }} props `count` is how many places the row stands in; the mark is drawn for two or more; `compact` is the short "×N" for a title column with no room (the gantt's) */
export default function PlacesMark({ count = 1, compact = false }) {
  const t = useT()
  if (count < 2) return null
  return <span className="deck-places-mark" title={t('deck.places_mark_hint', { count })} data-testid="deck-places-mark" data-count={count}>{t(compact ? 'deck.places_mark_short' : 'deck.places_mark', { count })}</span>
}
