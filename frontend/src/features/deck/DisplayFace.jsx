// The face the "Display ▾" button opens under the bar of the calendar seat: the check of provisional rows (one value for the task seat's face and this one, displayState.js). The face of the task
// seat is table/ViewFace.jsx.

import { useDisplay } from './displayState.js'
import './Display.css'

/** @param {{ t: Function, faceRef: import('react').RefObject<HTMLElement> }} props */
export default function DisplayFace({ t, faceRef }) {
  const { showProvisional, choose } = useDisplay()
  return (
    <section className="deck-display-face" ref={faceRef} aria-label={t('deck.display')} data-testid="deck-display-face">
      <div className="deck-display-part">
        <strong>{t('deck.display_shown')}</strong>
        <label className="deck-display-check">
          <input type="checkbox" checked={showProvisional} onChange={(event) => choose({ showProvisional: event.target.checked })} data-testid="deck-task-provisional" />
          {t('deck.show_provisional')}
        </label>
      </div>
    </section>
  )
}
