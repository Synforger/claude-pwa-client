// The button at the top of the tab list that moves the iPhone app to the next backend. It shows the name of the one
// the screen is on. Shown only in the app when it knows two or more (appServers.js).

import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'

import ConfirmDialog from '../../_common/ConfirmDialog.jsx'
import { useT } from '../../i18n/t.js'
import { listServers, serversPlugin } from './appServers.js'
import { readyToLeave } from './leaveScreen.js'

// How long the line of a failed move stays
export const FAILED_NOTICE_MS = 6000

export function ServerSwitch() {
  const t = useT()
  const [list, setList] = useState(null)
  const [moving, setMoving] = useState(false)
  const [question, setQuestion] = useState(null)   // { key, answer }
  const [failed, setFailed] = useState(null)       // the name of the server that did not answer

  useEffect(() => {
    let gone = false
    listServers().then((found) => { if (!gone) setList(found) })
    return () => { gone = true }
  }, [])

  useEffect(() => {
    if (!failed) return undefined
    const timer = setTimeout(() => setFailed(null), FAILED_NOTICE_MS)
    return () => clearTimeout(timer)
  }, [failed])

  if (!list || list.servers.length < 2) return null
  const next = (list.current + 1) % list.servers.length

  const ask = (key) => new Promise((resolve) => {
    setQuestion({ key, answer: (yes) => { setQuestion(null); resolve(yes) } })
  })

  const move = async () => {
    setMoving(true)
    setFailed(null)
    try {
      // once the app answers, it loads the other screen and this one goes away
      if (await readyToLeave(ask)) await serversPlugin().open({ index: next })
    } catch (error) {
      if (error?.code === 'unreachable') setFailed(list.servers[next].name)
      else console.warn('[servers] could not move:', error)
    }
    setMoving(false)
  }

  return (
    <>
      <button
        type="button"
        className="drawer-server"
        onClick={move}
        disabled={moving}
        aria-label={t('servers.switch_to', { name: list.servers[next].name })}
        title={t('servers.switch_to', { name: list.servers[next].name })}
        data-testid="drawer-server"
      >
        {list.servers[list.current].name}
      </button>
      {failed && (
        <span className="drawer-global-popup drawer-server-failed" role="alert" data-testid="drawer-server-failed">
          {t('servers.unreachable', { name: failed })}
        </span>
      )}
      {question && createPortal(
        <ConfirmDialog
          open
          text={t(question.key)}
          onCancel={() => question.answer(false)}
          onConfirm={() => question.answer(true)}
        />,
        document.body,
      )}
    </>
  )
}
