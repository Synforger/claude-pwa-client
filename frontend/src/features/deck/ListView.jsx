// The list view: every book's rows from the goals down in the hand's order (Things 3's form), under the 7-day outlook. One screen
// for all books, each under its name. A row is dragged among its brothers to put it in a new place.

import { useCallback, useState } from 'react'
import { useT } from '../../i18n/t.js'
import BookSection from './BookSection.jsx'
import { isOpen, rowKey } from './boardData.js'
import OutlookBand from './OutlookBand.jsx'
import { useBoard } from './useBoard.js'
import './Board.css'

export default function ListView() {
  const t = useT()
  const { loaded, books, outlook, outlookFailed, readFailure, reload } = useBoard()
  const [showClosed, setShowClosed] = useState(false)
  const [pressed, setPressed] = useState(() => new Map())
  const [problem, setProblem] = useState(null)

  const toggle = useCallback((book, row) => {
    const key = rowKey(row.item)
    setPressed((was) => new Map(was).set(key, !isOpen(row.item, was)))
  }, [])
  const clearProblem = useCallback(() => setProblem(null), [])
  const hasRows = books.some((book) => book.items.length > 0)

  return (
    <div className="deck-pane deck-pane-board deck-list" data-testid="deck-list">
      <OutlookBand outlook={outlook} failed={loaded && outlookFailed} t={t} />
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {problem && (
        <div className="deck-read-failure" role="alert" data-testid="deck-reorder-failed">
          <span>{t('deck.reorder_failed', { code: problem })}</span>
          <button type="button" className="deck-choice" onClick={clearProblem}>{t('common.close')}</button>
        </div>
      )}
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {loaded && !hasRows && <p className="dim" data-testid="deck-list-empty">{t('deck.list_empty')}</p>}
      {hasRows && (
        <label className="deck-list-closed">
          <input type="checkbox" checked={showClosed} onChange={(event) => setShowClosed(event.target.checked)} data-testid="deck-list-closed" />
          {t('deck.list_show_closed')}
        </label>
      )}
      {books.map((book) => (
        <BookSection
          key={book.name}
          book={book}
          showClosed={showClosed}
          pressed={pressed}
          onToggle={toggle}
          onProblem={setProblem}
          onRefused={reload}
          t={t}
        />
      ))}
    </div>
  )
}
