// The "?" of the your-turn screen and the short explanation it opens: the name tags of the four levels, the drawer of a row, what a press on a row does, the 🔒 of a row only a human
// can finish, and the marks of the tab column.

import { useState } from 'react'
import LevelTag from './LevelTag.jsx'

const LEVELS = ['goal', 'project', 'task', 'subtask']
const NOTES = ['deck.turn_help_way', 'deck.turn_help_drawer', 'deck.turn_help_talk', 'deck.turn_help_proposals', 'deck.turn_help_human', 'deck.turn_help_tab']

export default function YourTurnHelp({ t }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" className="deck-task-help" aria-expanded={open} aria-label={t('deck.turn_help')} title={t('deck.turn_help')} onClick={() => setOpen((was) => !was)} data-testid="deck-turn-help">?</button>
      {open && (
        <div className="deck-turn-help" role="note" data-testid="deck-turn-help-body">
          <p className="deck-turn-help-tags">{t('deck.list_legend')}{LEVELS.map((level) => <LevelTag key={level} level={level} />)}</p>
          {NOTES.map((key) => <p key={key}>{t(key)}</p>)}
        </div>
      )}
    </>
  )
}
