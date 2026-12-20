// The choices of the order, the headings and (for the list) the tree or the flat form, beside the "Display ▾" button of a bar: "Order ▾" and "Group ▾" and the switch [tree | flat] on a wide
// bar, one "Order ▾" that holds the three in one face on a narrow one (an iPhone). Each opens its face under the bar (the face of DisplayFace.jsx: it closes with a press outside and with
// Escape). What is chosen is kept for each screen on the device (sortState.js) and the screen puts its rows in order by it (sortData.js). The orders and the headings offered are those that
// mean something on the screen; the headings need the flat list, since a tree stands under its goals.

import { FLAT, GROUPS, LIST, ORDERS, TREE } from './sortData.js'
import { useSort } from './sortState.js'
import { useDisplayMenu } from './useDisplayMenu.js'
import './Display.css'

function OrderPart({ screen, sort, t, testId }) {
  return (
    <label className="deck-display-order">
      <strong>{t('deck.sort')}</strong>
      <select value={sort.order} onChange={(event) => sort.choose({ order: event.target.value })} data-testid={`${testId}-order`}>
        {ORDERS[screen].map((value) => <option key={value} value={value}>{t(`deck.sort_order_${value}`)}</option>)}
      </select>
    </label>
  )
}

function GroupPart({ screen, sort, t, testId }) {
  // a tree stands under its goals, so the headings are for the flat list
  const off = screen === LIST && sort.shape !== FLAT
  return (
    <div className="deck-display-part">
      <label className="deck-display-order">
        <strong>{t('deck.sort_group')}</strong>
        <select value={sort.group} disabled={off} onChange={(event) => sort.choose({ group: event.target.value })} data-testid={`${testId}-group`}>
          {GROUPS[screen].map((value) => <option key={value} value={value}>{t(`deck.sort_group_${value}`)}</option>)}
        </select>
      </label>
      {off && <span className="deck-display-note" data-testid={`${testId}-group-note`}>{t('deck.sort_group_flat_only')}</span>}
    </div>
  )
}

function ShapePart({ sort, t, testId }) {
  return (
    <div className="deck-sort-shape" role="group" aria-label={t('deck.sort_shape')} data-testid={`${testId}-shape`}>
      {[TREE, FLAT].map((value) => (
        <button key={value} type="button" className="deck-choice deck-task-view" aria-pressed={sort.shape === value} onClick={() => sort.choose({ shape: value })} data-testid={`${testId}-shape-${value}`}>
          {t(`deck.sort_shape_${value}`)}
        </button>
      ))}
    </div>
  )
}

function MenuButton({ buttonRef, open, onToggle, label, testId }) {
  return (
    <button type="button" ref={buttonRef} className="deck-choice deck-display-button" aria-expanded={open} aria-haspopup="true" onClick={onToggle} data-testid={testId}>
      {label} ▾
    </button>
  )
}

function Face({ faceRef, label, testId, className = 'deck-display-face', children }) {
  return <section className={className} ref={faceRef} aria-label={label} data-testid={testId}>{children}</section>
}

/** @param {{ screen: 'list' | 'turn' | 'proposals', narrow: boolean, t: Function, testId?: string }} props `narrow` puts the three choices in the one face of one button */
export default function SortMenu({ screen, narrow, t, testId = 'deck-sort' }) {
  const sort = useSort(screen)
  const order = useDisplayMenu()
  const group = useDisplayMenu()
  const isList = screen === LIST
  if (narrow) {
    return (
      <>
        <MenuButton buttonRef={order.buttonRef} open={order.open} onToggle={order.toggle} label={t('deck.sort')} testId={`${testId}-button`} />
        {order.open && (
          <Face faceRef={order.faceRef} label={t('deck.sort')} testId={`${testId}-face`} className="deck-display-face deck-sort-face">
            {isList && <ShapePart sort={sort} t={t} testId={testId} />}
            <div className="deck-display-part"><OrderPart screen={screen} sort={sort} t={t} testId={testId} /></div>
            <GroupPart screen={screen} sort={sort} t={t} testId={testId} />
          </Face>
        )}
      </>
    )
  }
  return (
    <>
      <MenuButton buttonRef={order.buttonRef} open={order.open} onToggle={order.toggle} label={t('deck.sort')} testId={`${testId}-button`} />
      <MenuButton buttonRef={group.buttonRef} open={group.open} onToggle={group.toggle} label={t('deck.sort_group')} testId={`${testId}-group-button`} />
      {isList && <ShapePart sort={sort} t={t} testId={testId} />}
      {order.open && <Face faceRef={order.faceRef} label={t('deck.sort')} testId={`${testId}-face`}><div className="deck-display-part"><OrderPart screen={screen} sort={sort} t={t} testId={testId} /></div></Face>}
      {group.open && <Face faceRef={group.faceRef} label={t('deck.sort_group')} testId={`${testId}-group-face`}><GroupPart screen={screen} sort={sort} t={t} testId={testId} /></Face>}
    </>
  )
}
