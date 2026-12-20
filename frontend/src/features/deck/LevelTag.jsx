// The name tag of a row's level (goal, PJ, task, sub): each level has its own colour and shape.

import { useT } from '../../i18n/t.js'

export default function LevelTag({ level }) {
  const t = useT()
  return <span className={`deck-level deck-level-${level}`} data-testid="deck-list-level">{t(`deck.list_level_${level}`)}</span>
}
