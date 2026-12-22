// The switch at the heading of a list of times: "Newest first ⇅" (or "Oldest first ⇅"), which turns the list round. Which end a list reads first is kept on the device for each list (listOrderState.js).

import { turnListOrder, useListOrder } from './listOrderState.js'

/** @param {{ list: string, t: Function }} props `list` is the name of the list in `FIRST_ORDER` */
export default function OrderToggle({ list, t }) {
  const order = useListOrder(list)
  return (
    <button type="button" className="deck-order-toggle" title={t('deck.order_turn')} onClick={() => turnListOrder(list)} data-testid="deck-order-toggle" data-list={list} data-order={order}>
      {t(`deck.order_${order}`)} ⇅
    </button>
  )
}
