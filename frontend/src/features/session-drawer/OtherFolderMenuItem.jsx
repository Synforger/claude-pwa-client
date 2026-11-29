// The entry of a tab's ⋯ menu that moves the tab into the list's folder "Other" or back above it
// (`folderTree.js`). Its wording says where the tab would go from where it is now.
import { useT } from '../../i18n/t.js'

/** The menu entry, with the separator above it. `inOther` is where the list shows the tab now. */
export function OtherFolderMenuItem({ session, inOther, onSetInOther }) {
  const t = useT()
  return (
    <>
      <div className="drawer-popup-sep" />
      <button onClick={() => onSetInOther(session.id, !inOther)} data-testid="session-list-other-toggle">
        {inOther ? t('drawer.other.move_out') : t('drawer.other.move_in')}
      </button>
    </>
  )
}
