// The parts of the face of the "Display ▾" button of a page that shows rows (ViewFace.jsx), each a block with its heading: the four filters, the order (the stack of columns for the table; the order of the
// brothers for the kanban and the gantt), how done rows show, whether requests are rows, provisional and cancelled rows, whether a PJ's tasks are cut by label, and which kinds of row are open at first. The parts only
// the table has are TableChoiceParts.jsx.

import { DEFAULT_OPEN_LEVELS } from '../boardData.js'
import { chooseDisplay, chooseOpen, useDisplay } from '../displayState.js'
import { ORDERS, LIST } from '../sortData.js'
import { chooseTreeOrder, useSortState } from '../sortState.js'
import SplitBar from '../SplitBar.jsx'
import { useSplit } from '../splitState.js'
import { Check, Radio } from './FaceInputs.jsx'
import { DoneOrderChoice, LabelOrderChoice, MachineOrderChoice } from './OrderChoices.jsx'
import { TableSortPart } from './TableChoiceParts.jsx'
import { CLOSED_MODES } from './viewShape.js'

const OPEN_KINDS = Object.keys(DEFAULT_OPEN_LEVELS)

export function SplitPart({ display, t }) {
  const { offers } = useSplit()
  // the agent and the tier choices always stand, the machine and the books ones when there is something to choose
  const count = 2 + Number(Boolean(offers?.machine)) + Number(Boolean(offers?.kind))
  return (
    <div className="deck-display-part deck-view-split" data-testid="deck-view-split-part">
      <strong>{t('deck.view_split', { count })}</strong>
      <SplitBar t={t} testId="deck-task-split" />
      {offers?.machine && <MachineOrderChoice display={display} t={t} />}
    </div>
  )
}

/** The order the three other views draw their brothers by (one choice, as the bar of the kanban and the gantt had). */
function TreeOrderPart({ t }) {
  const { list_tree: tree } = useSortState()
  return (
    <select value={tree.order} onChange={(event) => chooseTreeOrder(event.target.value)} data-testid="deck-task-order">
      {ORDERS[LIST].map((value) => <option key={value} value={value}>{t(`deck.sort_order_${value}`)}</option>)}
    </select>
  )
}

export function SortPart({ isTable, display, pageKind, t }) {
  return (
    <div className="deck-display-part" data-part="sort" data-testid="deck-view-sort-part">
      <strong>{t(isTable ? 'deck.view_sort' : 'deck.task_order')}</strong>
      {isTable ? <TableSortPart display={display} pageKind={pageKind} t={t} /> : <TreeOrderPart t={t} />}
    </div>
  )
}

export function ClosedPart({ display, t }) {
  return (
    <div className="deck-display-part" data-testid="deck-view-closed-part">
      <strong>{t('deck.view_closed')}</strong>
      {CLOSED_MODES.map((mode) => <Radio key={mode} name="deck-view-closed" value={mode} checked={display.closedMode === mode} onChange={(closedMode) => chooseDisplay({ closedMode })} testId={`deck-view-closed-${mode}`}>{t(`deck.view_closed_${mode}`)}</Radio>)}
      <span className="deck-display-note">{t('deck.view_closed_note')}</span>
      <DoneOrderChoice display={display} t={t} />
    </div>
  )
}

export function RequestsPart({ display, t }) {
  return (
    <div className="deck-display-part" data-testid="deck-view-requests-part">
      <strong>{t('deck.view_requests')}</strong>
      <Check checked={display.showRequests} onChange={(showRequests) => chooseDisplay({ showRequests })} testId="deck-view-requests">{t('deck.view_requests_rows')}</Check>
    </div>
  )
}

/** Whether the tasks of a PJ are cut under a small heading for each label (the table, the kanban and the gantt read it). */
export function LabelSplitPart({ display, t }) {
  return (
    <div className="deck-display-part" data-testid="deck-view-label-part">
      <strong>{t('deck.view_label_split')}</strong>
      <Check checked={display.labelSplit} onChange={(labelSplit) => chooseDisplay({ labelSplit })} testId="deck-view-label-split">{t('deck.view_label_split_check')}</Check>
      <LabelOrderChoice display={display} t={t} />
    </div>
  )
}

export function KeptPart({ display, t }) {
  return (
    <div className="deck-display-part" data-testid="deck-view-kept-part">
      <strong>{t('deck.view_kept')}</strong>
      <Check checked={display.showProvisional} onChange={(showProvisional) => chooseDisplay({ showProvisional })} testId="deck-task-provisional">{t('deck.view_show_provisional')}</Check>
      <Check checked={display.showCancelled} onChange={(showCancelled) => chooseDisplay({ showCancelled })} testId="deck-view-cancelled">{t('deck.view_show_cancelled')}</Check>
    </div>
  )
}

export function OpenPart({ t }) {
  const { openLevels, showSubtasks } = useDisplay()
  return (
    <div className="deck-display-part" data-testid="deck-view-open-part">
      <strong>{t('deck.display_open')}</strong>
      {OPEN_KINDS.map((kind) => <Check key={kind} checked={openLevels[kind]} onChange={(checked) => chooseOpen(kind, checked)} testId={`deck-open-${kind}`}>{t(`deck.display_open_${kind}`)}</Check>)}
      <span className="deck-display-note">{t('deck.view_kanban_only')}</span>
      <Check checked={showSubtasks} onChange={(checked) => chooseDisplay({ showSubtasks: checked })} testId="deck-task-subtasks">{t('deck.kanban_show_subtasks')}</Check>
    </div>
  )
}
