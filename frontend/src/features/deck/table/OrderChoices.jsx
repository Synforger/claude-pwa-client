// The choices of the face for what the table used to fix: what stands first inside a heading, how the boxes of a cell stand, how the small headings of labels stand, how the done column of the kanban runs, which machine's rows
// stand first, and whether a table of PJs lists the tasks that belong to no PJ. Each stands inside the part of the face it is about, with words that say what it orders and where it works, and reaches the views by the display state.

import { chooseDisplay } from '../displayState.js'
import { Check, Radio } from './FaceInputs.jsx'
import { DONE_ORDERS, INSIDE_ORDERS, LABEL_ORDERS, MACHINE_ORDERS, PLACE_ORDERS } from './viewShape.js'
import { isSaidByHeadings, isSaidByPage } from './viewShape.js'
import { PROJECT } from './rowRelations.js'

/** What stands first inside a heading: the headings under it, or the rows tied to it directly. */
export function InsideOrderChoice({ display, t }) {
  return (
    <div className="deck-display-choice" data-testid="deck-view-inside-order-part">
      <b>{t('deck.view_inside_order')}</b>
      {INSIDE_ORDERS.map((order) => <Radio key={order} name="deck-view-inside-order" value={order} checked={display.insideOrder === order} onChange={(insideOrder) => chooseDisplay({ insideOrder })} testId={`deck-view-inside-order-${order}`}>{t(`deck.view_inside_order_${order}`)}</Radio>)}
    </div>
  )
}

/** How the boxes of one cell stand, for the theme column and the milestone column (a column the headings or the page say is not in the table, which the note says). */
export function PlaceOrderChoice({ display, groups, pageKind, t }) {
  const choose = (kind, order) => chooseDisplay({ placeOrder: { ...display.placeOrder, [kind]: order } })
  return (
    <div className="deck-display-choice" data-testid="deck-view-place-order-part">
      <b>{t('deck.view_place_order')}</b>
      {['milestone', 'theme'].map((kind) => (
        <label key={kind} className="deck-display-choice-row">
          <span>{t(`deck.view_place_order_${kind}`)}</span>
          <select value={display.placeOrder[kind]} onChange={(event) => choose(kind, event.target.value)} data-testid={`deck-view-place-order-${kind}`}>
            {PLACE_ORDERS.map((order) => <option key={order} value={order}>{t(`deck.view_place_order_${order}`)}</option>)}
          </select>
        </label>
      ))}
      {['milestone', 'theme'].filter((kind) => isSaidByHeadings(kind, groups) || isSaidByPage(kind, pageKind) || display.rowKind === kind).map((kind) => (
        <span key={kind} className="deck-display-note">{t('deck.view_place_order_absent', { column: t(`deck.view_column_${kind}`) })}</span>
      ))}
    </div>
  )
}

/** How the small headings of labels stand (the table, the kanban and the gantt cut a PJ's tasks by label). */
export function LabelOrderChoice({ display, t }) {
  return (
    <div className="deck-display-choice" data-testid="deck-view-label-order-part">
      <b>{t('deck.view_label_order')}</b>
      <select value={display.labelOrder} onChange={(event) => chooseDisplay({ labelOrder: event.target.value })} data-testid="deck-view-label-order">
        {LABEL_ORDERS.map((order) => <option key={order} value={order}>{t(`deck.view_label_order_${order}`)}</option>)}
      </select>
      <span className="deck-display-note">{t('deck.view_label_order_note')}</span>
    </div>
  )
}

/** How the done column of the kanban runs (it does nothing for the table and the gantt). */
export function DoneOrderChoice({ display, t }) {
  return (
    <div className="deck-display-choice" data-testid="deck-view-done-order-part">
      <b>{t('deck.view_done_order')}</b>
      <select value={display.doneOrder} onChange={(event) => chooseDisplay({ doneOrder: event.target.value })} data-testid="deck-view-done-order">
        {DONE_ORDERS.map((order) => <option key={order} value={order}>{t(`deck.view_done_order_${order}`)}</option>)}
      </select>
      <span className="deck-display-note">{t('deck.view_done_order_note')}</span>
    </div>
  )
}

/** Which machine's rows stand first when the rows of the machines stand apart (the machine step of the split is "all"). */
export function MachineOrderChoice({ display, t }) {
  return (
    <div className="deck-display-choice" data-testid="deck-view-machine-order-part">
      <b>{t('deck.view_machine_order')}</b>
      {MACHINE_ORDERS.map((order) => <Radio key={order} name="deck-view-machine-order" value={order} checked={display.machineOrder === order} onChange={(machineOrder) => chooseDisplay({ machineOrder })} testId={`deck-view-machine-order-${order}`}>{t(`deck.view_machine_order_${order}`)}</Radio>)}
    </div>
  )
}

/** Whether a table of PJs lists the tasks that belong to no PJ, after the PJs, so that the rows leave no task out. */
export function LooseChoice({ display, t }) {
  return (
    <div className="deck-display-choice" data-testid="deck-view-loose-part">
      <Check checked={display.showLoose} onChange={(showLoose) => chooseDisplay({ showLoose })} testId="deck-view-loose">{t('deck.view_loose')}</Check>
      <span className="deck-display-note">{t(display.rowKind === PROJECT ? 'deck.view_loose_note' : 'deck.view_loose_note_other')}</span>
    </div>
  )
}
