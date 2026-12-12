// The list view: every book's rows as one tree, goals down to subtasks, under the 7-day outlook. A goal is a band, a project a card
// with its tasks inside, a task a row with its subtasks folded under it; the tier that holds a row is a tag at its right, and a switch
// narrows the list to the open tab's tier and the tiers below it. A row is dragged among its brothers to put it in a new place.

import { useCallback, useMemo, useState } from 'react'
import { useT } from '../../i18n/t.js'
import BookSection from './BookSection.jsx'
import { foldKey, isOpen } from './boardData.js'
import ListScope from './ListScope.jsx'
import { bookFacts } from './listStats.js'
import { listTree } from './listTree.js'
import OutlookBand from './OutlookBand.jsx'
import { hasSeveralAgents } from './tierId.js'
import { useOpenTier } from './useOpenTier.js'
import { useBoard } from './useBoard.js'
import './Board.css'

export default function ListView() {
  const t = useT()
  const { loaded, today, books, outlook, outlookFailed, readFailure, reload } = useBoard()
  const open = useOpenTier()
  const withAgent = useMemo(() => hasSeveralAgents(books), [books])
  const [showClosed, setShowClosed] = useState(false)
  const [scopeAll, setScopeAll] = useState(false)
  const [pressed, setPressed] = useState(() => new Map())
  const [problem, setProblem] = useState(null)

  const toggle = useCallback((item) => {
    setPressed((was) => new Map(was).set(foldKey(item), !isOpen(item, was)))
  }, [])
  const clearProblem = useCallback(() => setProblem(null), [])
  const scope = open && !scopeAll ? open : null
  const sections = useMemo(
    () => books.map((book) => ({ book, facts: bookFacts(book), nodes: listTree(book.items, { scope, showClosed, pressed }) })),
    [books, scope, showClosed, pressed],
  )
  const hasRows = books.some((book) => book.items.length > 0)
  const hasShown = sections.some(({ nodes }) => nodes.length > 0)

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
        <ListScope open={open} withAgent={withAgent} scopeAll={scopeAll} onScope={setScopeAll} showClosed={showClosed} onShowClosed={setShowClosed} t={t} />
      )}
      {hasRows && !hasShown && <p className="dim" data-testid="deck-list-none-shown">{t('deck.list_none_shown')}</p>}
      {sections.map(({ book, facts, nodes }) => (
        <BookSection
          key={book.name}
          book={book}
          facts={facts}
          nodes={nodes}
          today={today}
          withAgent={withAgent}
          toggle={toggle}
          onProblem={setProblem}
          onRefused={reload}
          t={t}
        />
      ))}
    </div>
  )
}
