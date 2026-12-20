// The entries of a tab's ⋯ menu that pin it to the top of its folder in the conversation list, move its pin one place
// up or down, or take it off (`landingOrder.js`). Only a tab with no parent has them: a fork or child tab goes where
// its parent is.
import { useT } from '../../i18n/t.js'

/** The entries, with the separator above them. `pinned`, `pinFirst` and `pinLast` say where the list shows the tab among the pins of its folder. */
export function PinMenuItems({ session, folderKey, pinned, pinFirst, pinLast, onChange }) {
  const t = useT()
  const entry = (action, label, testId) => (
    <button onClick={() => onChange(session.id, action, folderKey)} data-testid={testId}>{label}</button>
  )
  return (
    <>
      <div className="drawer-popup-sep" />
      {!pinned && entry('pin', t('drawer.pin.add'), 'session-pin-add')}
      {pinned && !pinFirst && entry('up', t('drawer.pin.up'), 'session-pin-up')}
      {pinned && !pinLast && entry('down', t('drawer.pin.down'), 'session-pin-down')}
      {pinned && entry('unpin', t('drawer.pin.remove'), 'session-pin-remove')}
    </>
  )
}
