// The face the "Display ▾" button opens under a bar: what rows to show (done and cancelled, provisional, and in the kanban the subtasks as
// cards), which kinds of row are open at first, and, for the kanban and the gantt, the order of the brothers (the list has its own "Order ▾", SortMenu.jsx). What is chosen is kept on the device (displayState.js) and reaches the views.
// A bar asks only for the parts its screen has: the calendar's face is the check of provisional rows alone.

import { DEFAULT_OPEN_LEVELS } from './boardData.js'
import { useDisplay } from './displayState.js'
import { LIST, ORDERS } from './sortData.js'
import { chooseTreeOrder, useSortState } from './sortState.js'
import './Display.css'

// The kinds of row listed as open at first, in the order of `DEFAULT_OPEN_LEVELS`; the words of a kind are `deck.display_open_<kind>`.
const OPEN_KINDS = Object.keys(DEFAULT_OPEN_LEVELS)

function Check({ checked, onChange, testId, children }) {
  return (
    <label className="deck-display-check">
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} data-testid={testId} />
      {children}
    </label>
  )
}

/**
 * @param {{ t: Function, faceRef: import('react').RefObject<HTMLElement>, parts: { closed?: boolean, subtasks?: boolean, open?: boolean, order?: boolean } }} props
 *   `parts` says which choices this screen has beside the check of provisional rows, which every face has
 */
export default function DisplayFace({ t, faceRef, parts }) {
  const { showClosed, showProvisional, showSubtasks, openLevels, choose, chooseOpen } = useDisplay()
  const { list_tree: tree } = useSortState()
  return (
    <section className="deck-display-face" ref={faceRef} aria-label={t('deck.display')} data-testid="deck-display-face">
      <div className="deck-display-part">
        <strong>{t('deck.display_shown')}</strong>
        {parts.closed && <Check checked={showClosed} onChange={(checked) => choose({ showClosed: checked })} testId="deck-task-closed">{t('deck.list_show_closed')}</Check>}
        <Check checked={showProvisional} onChange={(checked) => choose({ showProvisional: checked })} testId="deck-task-provisional">{t('deck.show_provisional')}</Check>
        {parts.subtasks && <Check checked={showSubtasks} onChange={(checked) => choose({ showSubtasks: checked })} testId="deck-task-subtasks">{t('deck.kanban_show_subtasks')}</Check>}
      </div>
      {parts.open && (
        <div className="deck-display-part">
          <strong>{t('deck.display_open')}</strong>
          {OPEN_KINDS.map((kind) => (
            <Check key={kind} checked={openLevels[kind]} onChange={(checked) => chooseOpen(kind, checked)} testId={`deck-open-${kind}`}>{t(`deck.display_open_${kind}`)}</Check>
          ))}
          <span className="deck-display-note">{t('deck.display_open_note')}</span>
        </div>
      )}
      {parts.order && (
        <div className="deck-display-part">
          <label className="deck-display-order">
            <strong>{t('deck.task_order')}</strong>
            <select value={tree.order} onChange={(event) => chooseTreeOrder(event.target.value)} data-testid="deck-task-order">
              {ORDERS[LIST].map((value) => <option key={value} value={value}>{t(`deck.sort_order_${value}`)}</option>)}
            </select>
          </label>
        </div>
      )}
    </section>
  )
}
