// The window that moves a deadline: the day and whom it was promised to (a deadline is a promise, so it is never kept without a name), or takes the
// deadline off. It opens on the deadline the row has now.

import { useState } from 'react'
import RowDialog from './RowDialog.jsx'
import { deadlineRequest } from './rowWrite.js'

/**
 * @param {{ item: object, codes: string[], busy: boolean, onSave: (fields: object) => void, onRemove: () => void, onClose: () => void, t: Function }} props
 */
export default function DeadlineDialog({ item, codes, busy, onSave, onRemove, onClose, t }) {
  const [deadline, setDeadline] = useState(item.deadline || '')
  const [who, setWho] = useState(item.deadline_with || '')
  const request = deadlineRequest({ deadline, who })
  const foot = (
    <>
      <button type="button" className="deck-choice" disabled={busy} onClick={onRemove} data-testid="deck-deadline-remove">{t('deck.deadline_remove')}</button>
      <button type="button" className="deck-choice deck-row-submit" disabled={!request || busy} onClick={() => request && onSave(request)} data-testid="deck-deadline-save">{t('deck.deadline_save')}</button>
    </>
  )

  return (
    <RowDialog title={t('deck.deadline_title', { title: item.title })} testId="deck-deadline-edit" codes={codes} onClose={onClose} t={t} foot={foot}>
      <label className="deck-row-field">
        <span>{t('deck.deadline_day')}</span>
        <input type="date" value={deadline} onChange={(event) => setDeadline(event.target.value)} data-testid="deck-deadline-day" />
      </label>
      <label className="deck-row-field">
        <span>{t('deck.deadline_who')}</span>
        <input type="text" value={who} placeholder={t('deck.deadline_who_hint')} onChange={(event) => setWho(event.target.value)} data-testid="deck-deadline-who" />
      </label>
    </RowDialog>
  )
}
