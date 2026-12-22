// The face the "Display ▾" button opens under the bar of a page that shows rows: the four filters, for the table and the gantt the kind of row, the headings and the order (and for the table the columns), how done rows show, whether requests
// are rows, provisional and cancelled rows, whether a PJ's tasks are cut by label, which kinds of row are open at first, the presets of the screen, and at its foot "back to the first form". What is chosen is kept
// on the device and reaches the views (displayState.js); the presets are kept by this machine's backend (presetState.js). `part` is the part of the face a tag of the band asked for: the face goes to it.

import { useDisplay } from '../displayState.js'
import '../Display.css'
import PresetPart from './PresetPart.jsx'
import { usePartCall } from './usePartCall.js'
import { ColumnsPart, GroupPart, RowKindPart } from './TableChoiceParts.jsx'
import { ClosedPart, KeptPart, LabelSplitPart, OpenPart, RequestsPart, SortPart, SplitPart } from './ViewFaceParts.jsx'
import { resetView } from './useViewPage.js'
import { GANTT, TABLE, viewForKind } from './viewShape.js'

/** @param {{ t: Function, faceRef: import('react').RefObject<HTMLElement>, kind: string, screen: string, part?: string | null }} props `kind` is the kind of view the page shows now, `screen` the screen the presets are for, `pageKind` the kind of the row the page stands in (null for the seat) */
export default function ViewFace({ t, faceRef, kind, screen, pageKind = null, part = null }) {
  const display = viewForKind(useDisplay(), kind)
  const isTable = kind === TABLE
  // the gantt draws the table's rows, so the kind of row, the headings, the order and the requests are the table's choices for it too; only the columns are the table's alone
  const hasRows = isTable || kind === GANTT
  usePartCall(faceRef, part)
  return (
    <section className="deck-display-face deck-view-face" ref={faceRef} aria-label={t('deck.display')} data-testid="deck-display-face">
      <SplitPart display={display} t={t} />
      {hasRows && <RowKindPart display={display} t={t} />}
      {hasRows && <GroupPart display={display} t={t} />}
      <SortPart isTable={hasRows} display={display} pageKind={pageKind} t={t} />
      {isTable && <ColumnsPart display={display} pageKind={pageKind} t={t} />}
      <ClosedPart display={display} t={t} />
      {hasRows && <RequestsPart display={display} t={t} />}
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
