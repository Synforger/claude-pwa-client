// The "look" group of your turn: what the operator only looks at, and a press of "Seen" takes away. The rows the operator asked for that someone else did (a table of `NewsRow.jsx` rows, for the days the backend
// keeps them) and the changes a tab already wrote (a table of `ChangedCard.jsx` rows, one for each tab and day: the one place they are shown). The count of the group is what is left to look at.
// Over both stands "Seen all" (`SeeAll.jsx`).

function Empty({ name, title, children }) {
  return (
    <section className="deck-group" data-testid={`deck-watch-${name}`}>
      <div className="deck-group-title">{title} (0)</div>
      {children}
    </section>
  )
}

/** @param {{ seeAll: import('react').ReactNode, newsTable: import('react').ReactNode, changedTable: import('react').ReactNode, loaded: boolean, t: Function }} props each table is null when it has no rows */
export default function WatchView({ seeAll, newsTable, changedTable, loaded, t }) {
  return (
    <div className="deck-inbox" data-testid="deck-watch">
      {seeAll}
      {newsTable ?? (
        <Empty name="news" title={t('deck.watch_news')}>
          {loaded && <p className="dim" data-testid="deck-news-empty">{t('deck.watch_news_empty')}</p>}
        </Empty>
      )}
      {changedTable ?? (
        <Empty name="changed" title={t('deck.inbox_changed')}>
          {loaded && <p className="dim" data-testid="deck-changed-empty">{t('deck.changed_empty')}</p>}
        </Empty>
      )}
    </div>
  )
}
