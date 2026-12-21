// What "your turn" does with its views: put a preset of the screen back (the split and the choices of the table), keep the view in force now as a preset, and open with the preset chosen as the screen's default
// (once in a window, so that a seat opened again keeps what was chosen in it). The presets are the machine's (table/presetState.js); this is the screen `turn` of them.

import { chooseDisplay, getSnapshot as getDisplay } from '../displayState.js'
import { NO_SPLIT } from '../splitScope.js'
import { chooseSplit, getSnapshot as getSplit } from '../splitState.js'
import { savePreset } from '../table/presetState.js'
import { useDefaultPreset } from '../table/useViewPage.js'
import { SCREEN_TURN, appliedOfTurnPreset, turnPresetOf } from './turnShape.js'

/** Put a preset of the screen back. Nothing happens for a view that is not one of this table's. */
export function applyTurnPreset(preset) {
  const applied = appliedOfTurnPreset(preset.view)
  if (!applied) return
  chooseSplit({ ...NO_SPLIT, ...applied.split })
  chooseDisplay(applied.display)
}

/** Keep the view in force as a preset of the screen under `name`. Throws `DeckApiError` when the backend refuses or does not answer. */
export const saveTurnAs = (screen, name) => savePreset(screen, name, turnPresetOf({ split: getSplit(), display: getDisplay() }))

/** Open the screen with the preset it chose as its default. */
export const useDefaultTurnPreset = () => useDefaultPreset(SCREEN_TURN, { once: true, apply: applyTurnPreset })
