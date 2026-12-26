// The sheet of a row (a goal, a project, a task or a subtask), read as it opens: its level, state (a done row says the day and the time it was done), the way to it, the fields it holds (the empty ones are left out, those that say how it is done and how far it is first),
// the rows under it and the way it came to be (its record). A "✎" in its head turns the fields into a form, and only then are they written. At its foot are "Talk ›" and a field to write in and send to the tab that holds the
// row. The row is read from the board each time, so what a write or a tab changes shows in the open sheet. Used by `DeckSheet.jsx`.

import { useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { getSnapshot, subscribe } from './boardState.js'
import { clockOfTime, dayOfTime } from './doneDay.js'
import LevelTag from './LevelTag.jsx'
import SheetEdit from './SheetEdit.jsx'
import SheetFields from './SheetFields.jsx'
import SheetFrame from './SheetFrame.jsx'
import SheetPath from './SheetPath.jsx'
import SheetArtifacts from './SheetArtifacts.jsx'
import SheetQuestions from './SheetQuestions.jsx'
import SheetRecord from './SheetRecord.jsx'
import SheetRequests from './SheetRequests.jsx'
import SheetReview from './SheetReview.jsx'
import SheetTalk from './SheetTalk.jsx'
import { readFields } from './sheetRead.js'
import { sheetFields } from './sheetFields.js'
import { hasSeveralAgents } from './tierId.js'
import { useRecord } from './useRecord.js'

/** The words of the state in the head: a done row says when it was done (`✓ Done 12-21 12:01`, in Japan's time). */
function stateText(item, t) {
  if (item.state !== 'done' || !item.done_at) return t(`deck.state_${item.state}`)
  return t('deck.sheet_done_at', { day: dayOfTime(item.done_at), clock: clockOfTime(item.done_at) })
}

/** @param {{ book: string, id: number }} props the row to open */
export default function ItemSheet({ book, id }) {
  const t = useT()
  const { loaded, books, today } = useSyncExternalStore(subscribe, getSnapshot)
  const [isEditing, setIsEditing] = useState(false)
  const shown = books.find((entry) => entry.name === book)
  const byId = new Map((shown?.items ?? []).map((row) => [row.id, row]))
  const item = byId.get(id)
  const withAgent = hasSeveralAgents(books)
  const record = useRecord({ book, id }, item?.updated_at)

  if (!item) {
    return (
      <SheetFrame title={t('deck.sheet_title')} head={<strong>{t('deck.sheet_title')}</strong>} t={t}>
        <p className="dim" data-testid="deck-sheet-missing">{loaded ? t('deck.sheet_missing') : t('deck.loading')}</p>
      </SheetFrame>
    )
  }
  const context = { t, today, byId, links: shown.links, withAgent }
  const titleOf = (otherId) => byId.get(otherId)?.title ?? null
  const below = shown.items.filter((row) => row.parent_id === item.id).sort((a, b) => a.position - b.position || a.id - b.id)
  const head = (
    <>
      <LevelTag level={item.level} />
      <span className="deck-sheet-state" data-testid="deck-sheet-state" data-state={item.state}>{stateText(item, t)}</span>
      {isEditing
        ? <span className="deck-sheet-editing" data-testid="deck-sheet-editing">{t('deck.sheet_editing')}</span>
        : <button type="button" className="deck-choice deck-sheet-edit-open" onClick={() => setIsEditing(true)} data-testid="deck-sheet-edit-open">✎ {t('deck.sheet_edit')}</button>}
      <strong className="deck-sheet-title" data-testid="deck-sheet-title">{item.title}</strong>
    </>
  )
  return (
    <SheetFrame title={item.title} head={head} foot={isEditing ? null : <SheetTalk item={item} t={t} />} t={t}>
      <SheetPath item={item} byId={byId} t={t} />
      {isEditing
        ? <SheetEdit key={`${item.book}:${item.id}`} item={item} rows={shown.items} t={t} onDone={() => setIsEditing(false)} />
        : (
          <>
            <SheetFields fields={readFields(sheetFields(item, context).filter(({ key }) => key !== 'path'))} t={t} />
            {item.state === 'review' && !item.machine && <SheetReview item={item} t={t} />}
            <SheetRequests rows={below} today={today} t={t} />
          </>
        )}
      <SheetRecord item={item} record={record} titleOf={titleOf} t={t} />
      <SheetQuestions item={item} book={shown} t={t} />
      <SheetArtifacts item={item} record={record} t={t} />
    </SheetFrame>
  )
}
