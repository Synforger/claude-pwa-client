// The window that closes a theme or a milestone: done (a theme is "put away"), or cancelled with the reason in a line. The state the row has to reach to be done is read out above, since it
// is what the operator judges by. Only the operator closes a theme or a milestone.

import { useState } from 'react'
import RowDialog from './RowDialog.jsx'
import { CLOSE_CANCELLED, CLOSE_CHOICES, CLOSE_DONE, closeRequest } from './rowWrite.js'

/**
 * @param {{ item: object, codes: string[], busy: boolean, onSubmit: (request: { to: string, reason?: string }) => void, onClose: () => void, t: Function }} props
 */
export default function GoalCloseDialog({ item, codes, busy, onSubmit, onClose, t }) {
  const [to, setTo] = useState(CLOSE_DONE)
  const [reason, setReason] = useState('')
  const request = closeRequest({ to, reason })
  const isTheme = item.level === 'goal'
  const wordOf = (name) => t(isTheme && name === CLOSE_DONE ? `deck.goal_close_${name}_theme` : `deck.goal_close_${name}`)
  const submit = <button type="button" className="deck-choice deck-row-submit" disabled={!request || busy} onClick={() => request && onSubmit(request)} data-testid="deck-goal-close-submit">{isTheme && to === CLOSE_DONE ? t('deck.goal_close_submit_done_theme') : t(`deck.goal_close_submit_${to}`)}</button>

  return (
    <RowDialog title={t('deck.goal_close_title', { title: item.title })} testId="deck-goal-close" codes={codes} onClose={onClose} t={t} foot={submit}>
      {item.done_condition && <p className="deck-row-fact" data-testid="deck-goal-close-condition">{t('deck.list_goal_condition', { text: item.done_condition })}</p>}
      <fieldset className="deck-row-choices">
        {CLOSE_CHOICES.map((choice) => (
          <label key={choice}>
            <input type="radio" name="deck-goal-close" value={choice} checked={to === choice} onChange={() => setTo(choice)} data-testid={`deck-goal-close-${choice}`} />
            {wordOf(choice)}
          </label>
        ))}
      </fieldset>
      <label className="deck-row-field">
        <span>{t(to === CLOSE_CANCELLED ? 'deck.goal_close_reason_needed' : 'deck.goal_close_reason')}</span>
        <input type="text" value={reason} disabled={to !== CLOSE_CANCELLED} placeholder={t('deck.goal_close_reason_hint')} onChange={(event) => setReason(event.target.value)} data-testid="deck-goal-close-reason" />
      </label>
    </RowDialog>
  )
}
