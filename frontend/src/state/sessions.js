// session-level 真値 store (= state-trace.md § 5)。 sessions list + activeId + agents + status +
// sessionActivity + unreadDone。 backend SSE / GET の結果を流す入口でもある。
//
// 識別キーは `id` で統一 (= 2026-06-29 Phase J-1、 ADR-026 末尾「将来 task」 1 件目)。
// backend response の Session shape は `.id` を持つ (= SessionDrawer / domain consumer 全件と
// 一致)。 旧実装は `.sid` で内部 filter していたため `removeSession` / `patchSession` の
// 直呼出が事実上 no-op で dead code 化していた。 本 file の setter は全て `.id` を真値とする。

import { createStore } from './_store.js'
import { clearPromptState } from './promptState.js'
import { setOverlay } from './ui.js'

// Phase J-12 (= 2026-06-29、 audit-w2-residue B sweep): accounts / status を retire。
// 真値は SessionDrawer 内 useState (= accounts、 OAuth 切替の未配線機能用) と useStatus 経由の
// transport singleton (= status、 backend SSE)。 store 側に持っていた field は誰も subscribe
// しておらず、 setter (setAccounts / setStatusFor / applyStatusSnapshot) も誰も import してない
// 完全 orphan 状態だった。
const INITIAL = {
  sessions: [],          // SessionDef[] (= domain/Session.ts に準拠、 runtime は `.id` キー)
  activeId: null,        // string | null
  agents: [],            // Agent[] (= 起動時 1 回 GET /agents)
  sessionActivity: {},   // { [id]: { length, ts } } sort 用
  unreadDone: {},        // { [id]: boolean }
  waitingInput: {},      // { [id]: boolean } backend detector 由来の入力待ち (= overview SSE)
}

const store = createStore(INITIAL, { name: 'sessions' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

export function setSessions(sessions) {
  store.setState(prev => ({ ...prev, sessions }))
}
export function appendSession(session) {
  store.setState(prev => ({ ...prev, sessions: [session, ...prev.sessions] }))
}
export function removeSession(id) {
  store.setState(prev => {
    const next = prev.sessions.filter(s => s.id !== id)
    if (next.length === prev.sessions.length) return prev
    const activity = { ...prev.sessionActivity }; delete activity[id]
    const unread = { ...prev.unreadDone }; delete unread[id]
    return { ...prev, sessions: next, sessionActivity: activity, unreadDone: unread }
  })
  // 該当 tab が消えたら prompt_state chip も掃除する (= 消えた session の chip が残ると
  // 表示が古びる。 state store 間の副作用連鎖は本 site が唯一)。
  clearPromptState(id)
}
export function patchSession(id, patch) {
  store.setState(prev => {
    const idx = prev.sessions.findIndex(s => s.id === id)
    if (idx < 0) return prev
    const next = prev.sessions.slice()
    next[idx] = { ...prev.sessions[idx], ...patch }
    return { ...prev, sessions: next }
  })
}

/** overview payload の tier (= そのタブのエージェントが起動した階層) を一覧の行へ反映する (= 変化なしなら no-op)。 */
export function setSessionTiers(payload) {
  store.setState(prev => {
    let changed = false
    const sessions = prev.sessions.map(s => {
      const info = payload[s.id]
      if (!info || !('tier' in info)) return s
      const tier = info.tier ?? null
      if ((s.tier ?? null) === tier) return s
      changed = true
      return { ...s, tier }
    })
    return changed ? { ...prev, sessions } : prev
  })
}

export function setActiveId(id) {
  store.setState(prev => prev.activeId === id ? prev : { ...prev, activeId: id })
}

export function setAgents(agents) {
  store.setState(prev => ({ ...prev, agents }))
}

export function setSessionActivity(id, value) {
  store.setState(prev => ({ ...prev, sessionActivity: { ...prev.sessionActivity, [id]: value } }))
}

/** overview payload の waiting_input を一括反映 (= 変化なしなら no-op で再描画を抑える)。 */
export function setWaitingInputMap(map) {
  store.setState(prev => {
    const keys = Object.keys(map)
    const prevW = prev.waitingInput
    const same = keys.length === Object.keys(prevW).length && keys.every(k => !!prevW[k] === !!map[k])
    if (same) return prev
    return { ...prev, waitingInput: { ...map } }
  })
}

export function setUnreadDone(id, value) {
  store.setState(prev => ({ ...prev, unreadDone: { ...prev.unreadDone, [id]: value } }))
}
export function clearUnreadDone(id) {
  store.setState(prev => {
    if (!(id in prev.unreadDone)) return prev
    const next = { ...prev.unreadDone }; delete next[id]
    return { ...prev, unreadDone: next }
  })
}

export function hydrate(partial) {
  if (!partial || typeof partial !== 'object') return
  store.setState(prev => ({ ...prev, ...partial }))
}

// The operator chose a tab to look at: it becomes the active one and its unread dot goes at once
// (= ahead of the 150 ms debounce of useSessionBadges). Choosing another tab also closes the Deck screen
// (it sits over the conversation); the page of an extension stays, as it belongs to each tab.
export function selectTab(sid) {
  if (getSnapshot().activeId !== sid) setOverlay('deck', false)
  setActiveId(sid)
  if (getSnapshot().unreadDone[sid]) clearUnreadDone(sid)
}
