// The face the "Display ▾" button opens under the bar of a page that shows rows: the four filters, the order, the headings, the hidden columns, how done rows show, whether requests are rows, provisional
// and cancelled rows, which kinds of row are open at first, and at its foot "save this view for this page" and "back to the first form". The parts the kind of the page has stand in it (the headings and
// the columns are the table's). What is chosen is kept on the device and reaches the views (displayState.js); the page keeps the view it saved in the backend (viewStorage.js).

import { useState } from 'react'
import { useDisplay } from '../displayState.js'
import '../Display.css'
import { ClosedPart, GroupPart, HiddenColumnsPart, KeptPart, OpenPart, RequestsPart, SortPart, SplitPart } from './ViewFaceParts.jsx'
import { resetView, saveView } from './useViewPage.js'
import { TABLE } from './viewShape.js'

/** @param {{ t: Function, faceRef: import('react').RefObject<HTMLElement>, kind: string, pageKey: string | null }} props `kind` is the kind of view the page shows now, `pageKey` the page the view is saved for (null while there is none to save for) */
export default function ViewFace({ t, faceRef, kind, pageKey }) {
  const display = useDisplay()
  // what the save came to: nothing yet, `saved`, or `failed`
  const [saving, setSaving] = useState(null)
  const save = () => {
    setSaving(null)
    saveView(pageKey).then(() => setSaving('saved'), () => setSaving('failed'))
  }
  const isTable = kind === TABLE
  return (
    <section className="deck-display-face deck-view-face" ref={faceRef} aria-label={t('deck.display')} data-testid="deck-display-face">
      <SplitPart t={t} />
      <SortPart isTable={isTable} display={display} t={t} />
      {isTable && <GroupPart display={display} t={t} />}
      {isTable && <HiddenColumnsPart display={display} t={t} />}
      <ClosedPart display={display} t={t} />
      {isTable && <RequestsPart display={display} t={t} />}
      <KeptPart display={display} t={t} />
      <OpenPart t={t} />
      <div className="deck-view-foot">
        <button type="button" className="deck-choice deck-view-save" disabled={!pageKey} onClick={save} data-testid="deck-view-save">{t('deck.view_save')}</button>
        <button type="button" className="deck-choice" onClick={() => { resetView(); setSaving(null) }} data-testid="deck-view-reset">{t('deck.view_reset')}</button>
        <span className="deck-display-note" role={saving === 'failed' ? 'alert' : undefined} data-testid="deck-view-save-note">{t({ saved: 'deck.view_saved', failed: 'deck.view_save_failed' }[saving] ?? 'deck.view_save_note')}</span>
      </div>
    </section>
  )
}
