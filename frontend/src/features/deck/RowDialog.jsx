// The window the writes of the list open over the screen: a title, what it asks, the reasons of a refusal, and the buttons. The closing of a goal and the
// move of a deadline put their own fields in it (`GoalCloseDialog.jsx`, `DeadlineDialog.jsx`).

import { labelOr } from './labelOr.js'
import './RowDialog.css'
import { useDialogEscape } from './useDialogEscape.js'

/**
 * @param {{ title: string, testId: string, codes: string[], onClose: () => void, t: Function, children: import('react').ReactNode, foot: import('react').ReactNode }} props
 *   `codes` are the codes of the last refusal (none while nothing was refused); `foot` are the buttons at its bottom, after "Back".
 */
export default function RowDialog({ title, testId, codes, onClose, t, children, foot }) {
  useDialogEscape(onClose)
  return (
    <div className="deck-row-overlay" data-testid="deck-row-overlay">
      <div className="deck-row-dialog" role="dialog" aria-modal="true" aria-label={title} data-testid={testId}>
        <strong className="deck-row-dialog-title">{title}</strong>
        {children}
        {codes.length > 0 && (
          <ul className="deck-row-refused" role="alert" data-testid="deck-row-refused">
            {codes.map((code) => <li key={code}>{labelOr(t, `deck.refusal_${code}`, t('deck.refusal_other', { code }))}</li>)}
          </ul>
        )}
        <div className="deck-row-dialog-foot">
          <button type="button" className="deck-choice" onClick={onClose} data-testid="deck-row-back">{t('deck.write_back')}</button>
          {foot}
        </div>
      </div>
    </div>
  )
}
