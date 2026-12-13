// Moving a card of the kanban between the columns of its band: the drop asks the backend to move the task as the operator; when the
// backend refuses, the window that asks for what is missing opens; typed values are written to the task before the move is asked again.
// A drop on another project's band moves nothing and says so. The board is read again by the deck channel when a write goes through.

import { useCallback, useState } from 'react'
import { patchItem, postState } from './deckApi.js'
import { dropOutcome } from './kanbanMove.js'

/**
 * @param {{ reload: () => void }} options `reload` reads the board again (the channel does it too, but a write that fails changes nothing to wait for)
 * @returns {{
 *   dialog: { kind: 'refused', card: object, to: string, codes: string[] } | { kind: 'elsewhere', card: object, band: string } | null,
 *   problem: string | null, busy: boolean,
 *   drop: (card: object, target: { band: string, state: string }) => void,
 *   submit: (request: { changes: Record<string, number>, evidence?: string }) => Promise<void>,
 *   close: () => void, clearProblem: () => void }}
 */
export function useCardMove({ reload }) {
  const [dialog, setDialog] = useState(null)
  const [problem, setProblem] = useState(null)
  const [isMoving, setIsMoving] = useState(false)

  const attempt = useCallback(async (card, to, request) => {
    setIsMoving(true)
    try {
      if (request && Object.keys(request.changes).length > 0) await patchItem({ book: card.book, id: card.item.id, changes: request.changes })
      await postState({ book: card.book, id: card.item.id, to, evidence: request?.evidence })
      setDialog(null)
      setProblem(null)
      reload()
    } catch (error) {
      if (error?.code === 'deck_refused' && error.codes?.length > 0) {
        setDialog({ kind: 'refused', card, to, codes: error.codes })
        setProblem(null)
      } else {
        setDialog(null)
        setProblem(error?.code || 'unknown')
      }
    } finally {
      setIsMoving(false)
    }
  }, [reload])

  const drop = useCallback((card, target) => {
    const outcome = dropOutcome(card, target)
    if (outcome === 'elsewhere') setDialog({ kind: 'elsewhere', card, band: target.band })
    else if (outcome === 'move') attempt(card, target.state, null)
  }, [attempt])

  const submit = useCallback((request) => (dialog?.kind === 'refused' ? attempt(dialog.card, dialog.to, request) : Promise.resolve()), [dialog, attempt])
  const close = useCallback(() => setDialog(null), [])
  const clearProblem = useCallback(() => setProblem(null), [])
  return { dialog, problem, busy: isMoving, drop, submit, close, clearProblem }
}
