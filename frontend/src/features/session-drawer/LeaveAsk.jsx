// What the screen shows and hears when the iPhone app is about to leave it for another backend's: the question of
// leaveScreen.js, and the app's `leave` event (a link that opened the app is for another server). Always mounted (the
// layout), as the tab list is not there while it is shut.

import { useEffect, useSyncExternalStore } from 'react'

import ConfirmDialog from '../../_common/ConfirmDialog.jsx'
import { useT } from '../../i18n/t.js'
import { serversPlugin } from './appServers.js'
import { answerQuestion, getSnapshot, leaveFor, subscribe, takeBack } from './leaveScreen.js'

// A move the app does not start (another one is running, or the server does not answer) is told by the app itself.
const toldByTheApp = (error) => console.warn('[servers] could not move:', error)

export function LeaveAsk() {
  const t = useT()
  const { key } = useSyncExternalStore(subscribe, getSnapshot)

  useEffect(() => {
    const plugin = serversPlugin()
    if (!plugin?.addListener) return undefined
    // { index }: a link is for that server. {}: no link waits any more.
    const handle = plugin.addListener('leave', ({ index } = {}) => {
      if (!Number.isInteger(index)) { takeBack(); return }
      leaveFor({
        go: () => plugin.open({ index }).catch(toldByTheApp),
        stay: () => plugin.stay().catch(toldByTheApp),
      })
    })
    return () => { Promise.resolve(handle).then((h) => h?.remove?.()).catch(() => {}) }
  }, [])

  return (
    <ConfirmDialog
      open={key !== null}
      text={key ? t(key) : ''}
      onCancel={() => answerQuestion(false)}
      onConfirm={() => answerQuestion(true)}
    />
  )
}
