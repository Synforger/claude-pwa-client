// The writes the operator makes from a list of rows (each goes to the book of the row it is about): the window that is open (closing a goal, or moving a deadline), the write it asks of the
// backend, and what a refusal said. The board is read again when a write goes through; a refused write leaves the window open with its reasons.

import { useCallback, useMemo, useState } from 'react'
import { patchItem, postState } from './deckApi.js'
import { DEADLINE_OFF, failureCodes } from './rowWrite.js'

const GOAL = 'goal'
const DEADLINE = 'deadline'

/**
 * @param {{ reload: () => void }} options `reload` reads the board again (the channel does it too, but a write that fails changes nothing to wait for)
 * @returns {{
 *   dialog: { kind: 'goal' | 'deadline', item: object } | null, codes: string[], busy: boolean,
 *   ask: { closeGoal: (item: object) => void, moveDeadline: (item: object) => void },
 *   closeGoal: (request: { to: string, reason?: string }) => Promise<void>,
 *   saveDeadline: (fields: { deadline: string | null, deadline_with: string | null }) => Promise<void>,
 *   removeDeadline: () => Promise<void>, close: () => void }}
 */
export function useRowWrite({ reload }) {
  const [dialog, setDialog] = useState(null)
  const [codes, setCodes] = useState([])
  const [isWriting, setIsWriting] = useState(false)

  const open = useCallback((kind) => (item) => {
    setCodes([])
    setDialog({ kind, item })
  }, [])
  const ask = useMemo(() => ({ closeGoal: open(GOAL), moveDeadline: open(DEADLINE) }), [open])

  const attempt = useCallback(async (write) => {
    setIsWriting(true)
    try {
      await write()
      setDialog(null)
      setCodes([])
      reload()
    } catch (error) {
      setCodes(failureCodes(error))
    } finally {
      setIsWriting(false)
    }
  }, [reload])

  const closeGoal = useCallback((request) => attempt(() => postState({ book: dialog.item.book, id: dialog.item.id, ...request })), [attempt, dialog])
  const saveDeadline = useCallback((changes) => attempt(() => patchItem({ book: dialog.item.book, id: dialog.item.id, changes })), [attempt, dialog])
  const removeDeadline = useCallback(() => saveDeadline(DEADLINE_OFF), [saveDeadline])
  const close = useCallback(() => setDialog(null), [])
  return { dialog, codes, busy: isWriting, ask, closeGoal, saveDeadline, removeDeadline, close }
}
