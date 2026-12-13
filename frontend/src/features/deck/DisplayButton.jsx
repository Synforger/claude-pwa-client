// The "Display ▾" button at the right of the bar of the task seat and the calendar seat, which opens and shuts the face of the choices
// (DisplayFace.jsx) under the bar.

import './Display.css'

/** @param {{ t: Function, open: boolean, onToggle: () => void, buttonRef: import('react').RefObject<HTMLButtonElement>, testId: string }} props */
export default function DisplayButton({ t, open, onToggle, buttonRef, testId }) {
  return (
    <button type="button" ref={buttonRef} className="deck-choice deck-display-button" aria-expanded={open} aria-haspopup="true" onClick={onToggle} data-testid={testId}>
      {t('deck.display')} ▾
    </button>
  )
}
