// The face the "Display ▾" button opens under the bar of a page that shows rows: the four filters, for the table the kind of row, the headings, the order and the columns, how done rows show, whether requests
// are rows, provisional and cancelled rows, whether a PJ's tasks are cut by label, which kinds of row are open at first, the presets of the screen, and at its foot "back to the first form". What is chosen is kept
// on the device and reaches the views (displayState.js); the presets are kept by this machine's backend (presetState.js). `part` is the part of the face a tag of the band asked for: the face goes to it.

import { useEffect } from 'react'
import { useDisplay } from '../displayState.js'
import '../Display.css'
import PresetPart from './PresetPart.jsx'
import { ColumnsPart, GroupPart, RowKindPart, TableSortPart } from './TableChoiceParts.jsx'
import { ClosedPart, KeptPart, LabelSplitPart, OpenPart, RequestsPart, SortPart, SplitPart } from './ViewFaceParts.jsx'
import { resetView } from './useViewPage.js'
import { TABLE } from './viewShape.js'

/** @param {{ t: Function, faceRef: import('react').RefObject<HTMLElement>, kind: string, screen: string, part?: string | null }} props `kind` is the kind of view the page shows now, `screen` the screen the presets are for */
export default function ViewFace({ t, faceRef, kind, screen, part = null }) {
  const display = useDisplay()
  const isTable = kind === TABLE
  useEffect(() => {
    const target = part ? faceRef.current?.querySelector(`[data-part="${part}"]`) : null
    if (!target) return
    target.scrollIntoView?.({ block: 'nearest' })
    target.classList.add('deck-display-part-called')
    const timer = setTimeout(() => target.classList.remove('deck-display-part-called'), 1600)
    return () => clearTimeout(timer)
  }, [part, faceRef])
  return (
    <section className="deck-display-face deck-view-face" ref={faceRef} aria-label={t('deck.display')} data-testid="deck-display-face">
      <SplitPart t={t} />
      {isTable && <RowKindPart display={display} t={t} />}
      {isTable && <GroupPart display={display} t={t} />}
      <SortPart isTable={isTable} display={display} t={t} />
      {isTable && <ColumnsPart display={display} t={t} />}
      <ClosedPart display={display} t={t} />
      {isTable && <RequestsPart display={display} t={t} />}
      <KeptPart display={display} t={t} />
      <LabelSplitPart display={display} t={t} />
      <OpenPart t={t} />
      <PresetPart screen={screen} t={t} />
      <div className="deck-view-foot">
        <button type="button" className="deck-choice" onClick={resetView} data-testid="deck-view-reset">{t('deck.view_reset')}</button>
      </div>
    </section>
  )
}
