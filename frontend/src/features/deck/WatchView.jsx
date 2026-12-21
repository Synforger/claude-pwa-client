// The "look" group of your turn: what the operator only looks at, and a press of "Seen" takes away. The changes a tab already wrote (a card for each tab and day, `ChangedCard.jsx`: the one place they are shown)
// and the rows the operator asked for that someone else did (a table of `NewsRow.jsx` rows, for the days the backend keeps them). The count of the group is what is left to look at.

import { cardKey, cardsOf } from './changesTree.js'
import ChangedCard from './ChangedCard.jsx'

function Column({ name, title, count, children }) {
  return (
    <section className="deck-group" data-testid={`deck-watch-${name}`}>
      <div className="deck-group-title">{title} ({count})</div>
      {children}
    </section>
  )
}

/** @param {{ newsTable: import('react').ReactNode, newsCount: number, changes: object[], tabOf: (id: string | null) => object | null, loaded: boolean, t: Function }} props `changes` are the lines of the record the backend gave; `newsTable` is the table of the rows done for the operator (null when there are none) */
export default function WatchView({ newsTable, newsCount, changes, tabOf, loaded, t }) {
  const cards = cardsOf(changes)
  return (
    <div className="deck-inbox" data-testid="deck-watch">
      {newsTable ?? (
        <Column name="news" title={t('deck.watch_news')} count={newsCount}>
          {loaded && <p className="dim" data-testid="deck-news-empty">{t('deck.watch_news_empty')}</p>}
        </Column>
      )}
      <Column name="changed" title={t('deck.inbox_changed')} count={cards.length}>
        {loaded && cards.length === 0 && <p className="dim" data-testid="deck-changed-empty">{t('deck.changed_empty')}</p>}
        <div className="deck-group-rows">
          {cards.map((card) => <ChangedCard key={cardKey(card)} card={card} tab={tabOf(card.tab)} t={t} />)}
        </div>
      </Column>
    </div>
  )
}
