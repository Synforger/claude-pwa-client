// What the split every screen shares comes to for a screen that reads the rows of "your turn": the choice, the machines it may name, the tier the third step cuts to (found
// among the tiers of the rows the first two steps let through, as the bar offers them), and the kinds of the books. Read by YourTurn.jsx and Inbox.jsx.

import { useMemo, useSyncExternalStore } from 'react'
import { getSnapshot as getDeckSnapshot, subscribe as subscribeDeck } from './deckState.js'
import { agentChoices, flatBooks, machineNames, resolveScope, splitBooks } from './splitScope.js'
import { useSplit } from './splitState.js'
import { useBoard } from './useBoard.js'

export function useSplitScope() {
  const { books, machines, peers } = useBoard()
  const { kinds } = useSyncExternalStore(subscribeDeck, getDeckSnapshot)
  const { split } = useSplit()
  const names = machineNames(peers)
  const scope = useMemo(
    () => resolveScope(split, flatBooks(splitBooks(books, machines, split, names.length > 0 ? names : machines.map((block) => block.machine))), agentChoices(books, machines)),
    [books, machines, split, names],
  )
  return { split, names, scope, kinds }
}
