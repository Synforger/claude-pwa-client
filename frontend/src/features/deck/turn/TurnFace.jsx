// The face the "Display ▾" button of "your turn" opens under its bar: the headings, the order and the columns of the table, and the presets of the screen (the views this machine keeps under a name, one of
// which the screen opens with). The split every screen shares stands in the bar over the rows.

import { useDisplay } from '../displayState.js'
import '../Display.css'
import PresetPart from '../table/PresetPart.jsx'
import { TurnColumnsPart, TurnGroupPart, TurnSortPart } from './TurnChoiceParts.jsx'
import { SCREEN_TURN } from './turnShape.js'
import { applyTurnPreset, saveTurnAs } from './useTurnPresets.js'

/** @param {{ t: Function, faceRef: import('react').RefObject<HTMLElement> }} props */
export default function TurnFace({ t, faceRef }) {
  const display = useDisplay()
  return (
    <section className="deck-display-face deck-view-face" ref={faceRef} aria-label={t('deck.display')} data-testid="deck-turn-face">
      <TurnGroupPart display={display} t={t} />
      <TurnSortPart display={display} t={t} />
      <TurnColumnsPart display={display} t={t} />
      <PresetPart screen={SCREEN_TURN} t={t} apply={applyTurnPreset} save={saveTurnAs} />
    </section>
  )
}
