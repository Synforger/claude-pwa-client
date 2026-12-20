// The switch of the your-turn screen: the four groups of what the operator does here (questions to answer, things to do, proposals to decide, and things to look at), each with its count.

import { TURN_VIEWS } from './seatState.js'

const VIEWS = TURN_VIEWS

/** @param {{ view: string, onChange: (view: string) => void, counts: Record<string, number>, t: Function }} props */
export default function YourTurnSwitch({ view, onChange, counts, t }) {
  return (
    <div className="deck-turn-switch" role="tablist" aria-label={t('deck.turn_switch')} data-testid="deck-turn-switch">
      {VIEWS.map((name) => (
        <button
          key={name} type="button" role="tab" aria-selected={view === name} className={`deck-turn-switch-tab${view === name ? ' deck-turn-switch-on' : ''}`}
          onClick={() => onChange(name)} data-testid={`deck-switch-${name}`}
        >
          {t(`deck.turn_switch_${name}`)} <span className="deck-turn-switch-count" data-testid={`deck-switch-count-${name}`}>{counts[name]}</span>
        </button>
      ))}
    </div>
  )
}
