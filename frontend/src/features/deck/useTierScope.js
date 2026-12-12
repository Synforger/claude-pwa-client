// The tier a screen of the rows is narrowed to: the open tab's tier and the tiers below it at first, every tier when the operator
// asks. The seats that show rows (the kanban, the gantt) hold it so; with no open tab there is no tier to cut by.

import { useMemo, useState } from 'react'
import { hasSeveralAgents } from './tierId.js'
import { useOpenTier } from './useOpenTier.js'

/**
 * @param {import('./boardData.js').Book[]} books
 * @returns {{ open: import('./tierId.js').Tier | null, scope: import('./tierId.js').Tier | null, scopeAll: boolean, setScopeAll: (all: boolean) => void, withAgent: boolean }}
 *   `scope` is the tier the rows are cut by, null for all
 */
export function useTierScope(books) {
  const open = useOpenTier()
  const [scopeAll, setScopeAll] = useState(false)
  const withAgent = useMemo(() => hasSeveralAgents(books), [books])
  return { open, scope: open && !scopeAll ? open : null, scopeAll, setScopeAll, withAgent }
}
