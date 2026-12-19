// The tab a window has open, kept for that window (`windowGet` / `windowSet`): a window that is read again comes back to
// its own tab, and a window opened new starts from the device's last one. Read and written by useSessions.js.

import { LS_ACTIVE_SESSION } from '../../_common/constants.js'
import { lsSet, windowGet, windowSet } from '../../_common/storage.js'

const isJson = (raw) => {
  try {
    JSON.parse(raw)
    return true
  } catch {
    return false
  }
}

// A build that kept the device's value as the id itself (not as JSON) left it so: `windowGet` cannot read that, so it is
// written once more as JSON before the first read. A window of such a build that is still open may write it bare again,
// which the next read of a new window puts right the same way.
function rewriteBareDeviceValue() {
  let raw = null
  try { raw = localStorage.getItem(LS_ACTIVE_SESSION) } catch { return }
  if (raw == null || raw === '' || isJson(raw)) return
  lsSet(LS_ACTIVE_SESSION, raw)
}

/** → the id of the tab this window has open, or null when it and the device have none. */
export function loadActiveId() {
  rewriteBareDeviceValue()
  const id = windowGet(LS_ACTIVE_SESSION, null)
  return typeof id === 'string' && id ? id : null
}

/** Keep `id` as this window's open tab, and as the device's last one for the next new window. */
export function saveActiveId(id) {
  windowSet(LS_ACTIVE_SESSION, id)
}
