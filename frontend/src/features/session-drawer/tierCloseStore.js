// The state of closing a tier from the list: the tab whose menu was used, what the backend said closing it would do
// (the confirmation card), and the close itself. The steps are the backend's (`backend/tier_close/`); this only asks
// first (`dry_run`), shows the answer and, once the operator confirms, asks again for real.
import { apiFetch } from '../../_common/api.js'

// The guard's script moves a folder with a long history: the real close gets more than a normal request.
const CLOSE_TIMEOUT_MS = 180_000
const EVIDENCE = 'operator-door'

const IDLE = { phase: 'idle', session: null, card: null, error: null }
let state = IDLE
const listeners = new Set()

function set(next) {
  state = next
  listeners.forEach(l => l())
}

export function subscribe(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function getSnapshot() {
  return state
}

async function ask(tab, dryRun) {
  const body = new URLSearchParams({ tab, evidence: EVIDENCE, dry_run: String(dryRun) })
  const res = await apiFetch('/tiers/close', { method: 'POST', body, timeoutMs: dryRun ? undefined : CLOSE_TIMEOUT_MS })
  const answer = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(answer?.detail?.message || `HTTP ${res.status}`)
  return answer
}

/** Open the card for the tier whose tab is `session`: ask what closing it would do, and show it. */
export async function openTierClose(session) {
  set({ phase: 'looking', session, card: null, error: null })
  try {
    const card = await ask(session.id, true)
    if (state.session !== session) return
    set({ phase: 'ready', session, card, error: null })
  } catch (e) {
    if (state.session !== session) return
    set({ phase: 'error', session, card: null, error: e.message })
  }
}

/** Close the card without closing the tier. */
export function cancelTierClose() {
  set(IDLE)
}

/** The operator confirmed: close the tier for real. The list follows by the overview snapshot the backend sends. */
export async function confirmTierClose() {
  const { session, card } = state
  if (state.phase !== 'ready' || !session) return
  set({ phase: 'closing', session, card, error: null })
  try {
    await ask(session.id, false)
    set(IDLE)
  } catch (e) {
    set({ phase: 'error', session, card: null, error: e.message })
  }
}
