// One book in the list: its name over the trees of its tiers (the open tab's tier and the tiers below it first, "no tier" last).

import { useMemo } from 'react'
import { visibleRows } from './boardData.js'
import { tierSections } from './listTiers.js'
import { tierLabel } from './tierId.js'
import TierSection from './TierSection.jsx'
import { labelOr } from './labelOr.js'

export default function BookSection({ book, open, withAgent, showClosed, pressed, onToggle, onProblem, onRefused, t }) {
  const shown = useMemo(
    () => tierSections(book.items, open)
      .map((section) => ({ section, rows: visibleRows(section.items, { showClosed, pressed, scope: section.tier?.id ?? '' }) }))
      .filter(({ rows }) => rows.length > 0),
    [book.items, open, showClosed, pressed],
  )

  if (shown.length === 0) return null
  return (
    <section className="deck-group deck-list-book" data-testid="deck-list-book" data-book={book.name}>
      <div className="deck-group-title" data-testid="deck-list-book-name">{labelOr(t, `deck.book_${book.name}`, book.name)}</div>
      {shown.map(({ section, rows }) => (
        <TierSection
          key={section.tier?.id ?? ''}
          book={book}
          section={section}
          rows={rows}
          name={section.tier ? tierLabel(section.tier, { withAgent }) : t('deck.tier_none')}
          advice={book.health_advice}
          onToggle={onToggle}
          onProblem={onProblem}
          onRefused={onRefused}
          t={t}
        />
      ))}
    </section>
  )
}
