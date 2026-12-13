// What a tab's ⋯ menu needs of the table of accounts by tier: the account its tier forces on the children it opens and
// the account it would belong to if its pin were taken off. Read from GET /settings when a menu opens, so the list
// itself carries nothing of the table.
import { useEffect, useState } from 'react'
import { apiFetch } from '../../_common/api.js'

/** → { child_forced, unpin_to } of the tab `sessionId` (null while it is not read, or when the table says nothing of the
 *  tab). `enabled` = whether to read at all (only where two or more accounts are configured). */
export function useTabTierAccounts(sessionId, enabled) {
  const [found, setFound] = useState({ id: null, accounts: null })
  useEffect(() => {
    if (!sessionId || !enabled) return undefined
    const controller = new AbortController()
    apiFetch('/settings', { signal: controller.signal })
      .then(response => (response.ok ? response.json() : null))
      .then(view => setFound({ id: sessionId, accounts: view?.tier_accounts?.tab_accounts?.[sessionId] ?? null }))
      .catch(() => {})
    return () => controller.abort()
  }, [sessionId, enabled])
  return found.id === sessionId ? found.accounts : null
}
