// The sheet of a row (a goal, a project, a task or a subtask): its level, title and state, every field it has (empty ones as "none"), the way it came to be (its
// record) and an "Edit" that turns the fields into a form. The row is read from the board each time, so what a write or a tab changes shows in the open sheet. Used by `DeckSheet.jsx`.

import { useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { getSnapshot, subscribe } from './boardState.js'
import LevelTag from './LevelTag.jsx'
import SheetEdit from './SheetEdit.jsx'
import SheetFields from './SheetFields.jsx'
import SheetFrame from './SheetFrame.jsx'
import SheetRecord from './SheetRecord.jsx'
import { sheetFields } from './sheetFields.js'
import { hasSeveralAgents } from './tierId.js'

/** @param {{ book: string, id: number }} props the row to open */
export default function ItemSheet({ book, id }) {
  const t = useT()
  const { loaded, books, today } = useSyncExternalStore(subscribe, getSnapshot)
  const [isEditing, setIsEditing] = useState(false)
  const shown = books.find((entry) => entry.name === book)
  const byId = new Map((shown?.items ?? []).map((row) => [row.id, row]))
  const item = byId.get(id)
  const withAgent = hasSeveralAgents(books)

  if (!item) {
    return (
      <SheetFrame title={t('deck.sheet_title')} head={<strong>{t('deck.sheet_title')}</strong>} t={t}>
        <p className="dim" data-testid="deck-sheet-missing">{loaded ? t('deck.sheet_missing') : t('deck.loading')}</p>
      </SheetFrame>
    )
  }
  const context = { t, today, byId, links: shown.links, advice: shown.health_advice, withAgent }
  const titleOf = (otherId) => byId.get(otherId)?.title ?? null
  const head = (
    <>
      <LevelTag level={item.level} />
      <strong className="deck-sheet-title" data-testid="deck-sheet-title">{item.title}</strong>
      <span className="deck-sheet-state" data-testid="deck-sheet-state" data-state={item.state}>{t(`deck.state_${item.state}`)}</span>
    </>
  )
  return (
    <SheetFrame title={item.title} head={head} t={t}>
      {isEditing
        ? <SheetEdit key={`${item.book}:${item.id}`} item={item} rows={shown.items} t={t} onDone={() => setIsEditing(false)} />
        : (
          <>
            <button type="button" className="deck-choice deck-sheet-edit-open" onClick={() => setIsEditing(true)} data-testid="deck-sheet-edit-open">{t('deck.sheet_edit')}</button>
            <SheetFields fields={sheetFields(item, context)} t={t} />
          </>
        )}
      <SheetRecord item={item} titleOf={titleOf} t={t} />
    </SheetFrame>
  )
}
