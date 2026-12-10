import { useCallback, useEffect, useSyncExternalStore } from 'react'
import {
  LS_ACTIVE_SESSION,
  LS_LEGACY_ACTIVE_AGENT,
  LS_SESSIONS_META,
} from '../../_common/constants.js'
import { apiFetch } from '../../_common/api.js'
import { lsGet, lsSet } from '../../_common/storage.js'
import { tRaw } from '../../i18n/t.js'
import { translateHttpErrorDetail } from '../../_common/httpError.js'
import {
  subscribe,
  getSnapshot,
  setSessions,
  appendSession,
  removeSession as storeRemoveSession,
  patchSession as storePatchSession,
  setActiveId as storeSetActiveId,
  setAgents,
} from '../../state/sessions.js'
import { sameSessionIds } from './sessionIds.js'
import { sendTreeReportOfState } from './treeReport.js'

// セッション (= UI 上の 1 タブ = 1 議題) のリストと、 現在 active な session_id を管理する。
// backend `/sessions` を真値とし、 起動時に GET でローカルの localStorage と同期する。
// ローカル先読みでオフライン時の表示を維持しつつ、 ネットワーク復帰時に backend を信頼する。
//
// W2 Phase E-2 (= 2026-06-29): 旧 useState 3 本を state/sessions.js singleton store へ集約。
// 複数 component (= AppShell / SessionDrawer 等) から本 hook が呼ばれる前提で、 副作用は
// module-level guard で 1 回限定 + 永続化 useEffect は副作用が冪等 (= 同値書込は無害) なので
// 各 instance で走らせて差し支えない。 mutation API は export 関数として直呼出も可。

let lsHydrated = false
let backendInitRequested = false
// False until a backend answer has replaced the local copy of the list. While it is false the rows are only what this
// device remembered (= they can lack fields the backend added since), so every chance to ask again is taken.
let serverRowsApplied = false

function hydrateFromLocalStorage() {
  if (lsHydrated) return
  lsHydrated = true
  // sessions list 先読み (= オフラインでもとりあえず描画)
  const parsed = lsGet(LS_SESSIONS_META)
  if (Array.isArray(parsed) && parsed.length > 0) setSessions(parsed)
  // activeId 先読み (+ 旧 legacy key 掃除)
  try {
    const id = localStorage.getItem(LS_ACTIVE_SESSION)
    if (id) storeSetActiveId(id)
    if (localStorage.getItem(LS_LEGACY_ACTIVE_AGENT)) {
      localStorage.removeItem(LS_LEGACY_ACTIVE_AGENT)
    }
  } catch { /* ignore */ }
}

// 初回 useSessions 呼出時に同期で hydrate (= useState 初期化と同様、 1 frame 目から store
// に lsGet 結果を反映)。 module load 時にやらないのは lsGet 失敗時の例外が App 全体を
// 巻き込まないようにする保険 (= 旧 useState lazy 初期化と同方針)。
hydrateFromLocalStorage()

// Asks the backend for the list and the agents and takes what comes. One request at a time: a call made while one is
// in flight waits for that one. Returns once both answers (or their failures) are in; a failed answer changes nothing.
let inflight = null
export function refetchFromBackend() {
  if (inflight) return inflight
  inflight = (async () => {
    const [serverSessions, serverAgents] = await Promise.all([
      apiFetch(`/sessions`).then(r => r.json()).catch(() => null),
      apiFetch(`/agents`).then(r => r.json()).catch(() => null),
    ])
    if (Array.isArray(serverAgents)) setAgents(serverAgents)
    if (Array.isArray(serverSessions)) applyServerSessions(serverSessions)
  })().finally(() => { inflight = null })
  return inflight
}

async function fetchBackendInitial() {
  if (backendInitRequested) return
  backendInitRequested = true
  // A failed first fetch (= the network is not back yet when the page wakes) leaves the local copy on screen; the next
  // foreground or overview snapshot asks again while `serverRowsApplied` is false.
  await refetchFromBackend()
}

// The page came back to the front (= from the background, or restored by the browser): the rows on screen may be
// older than the backend's, and no snapshot says so when the set of tabs is the same. Ask for the list again.
let foregroundInstalled = false
function installForegroundRefetch() {
  if (foregroundInstalled || typeof window === 'undefined') return
  foregroundInstalled = true
  // The record goes first: it shows the rows the page woke up with, before the answer replaces them.
  window.addEventListener('cpc:fg', () => {
    sendTreeReportOfState({ serverAnswered: serverRowsApplied, trigger: 'foreground' })
    refetchFromBackend()
  })
}

// backend の一覧を手元の真値にする。
function applyServerSessions(serverSessions) {
  // 並び順: created_at 降順 (新しい順) で固定。 ChatGPT と同じく新規作成が一番上
  const sorted = [...serverSessions].sort((a, b) => (b.created_at || 0) - (a.created_at || 0))
  setSessions(sorted)
  serverRowsApplied = true
  // active が backend に居ない or 未設定なら先頭 (= 一番新しい) に寄せる
  const cur = getSnapshot().activeId
  if (!(cur && sorted.some(s => s.id === cur))) {
    storeSetActiveId(sorted.length > 0 ? sorted[0].id : null)
  }
}

// 一覧の概要の snapshot (= 全部のタブの状態) のタブの集まりが手元の一覧と食い違ったら、 backend の一覧を
// 取り直す (= 別の端末・子のタブ・エージェントが立てたタブと、 backend が消したタブ)。 取り直しは 1 本ずつ
// にし、 その間に届いた snapshot は、 終わった後に最後の 1 つで突き合わせ直す。
let refetching = false
let latestSnapshotIds = null

export async function reconcileSessionIds(snapshotIds) {
  latestSnapshotIds = snapshotIds
  if (refetching || (serverRowsApplied && sameSessionIds(snapshotIds, getSnapshot().sessions))) return
  refetching = true
  try {
    await refetchFromBackend()
  } finally {
    refetching = false
  }
  if (latestSnapshotIds !== snapshotIds) reconcileSessionIds(latestSnapshotIds)
}

// Whether a backend answer has replaced the local copy of the list yet (= for the record of how the tree came out).
export function hasServerRows() {
  return serverRowsApplied
}

// 以下、 mutation API は module-level の純関数 (= component instance に依存しない)。
// hook から useCallback でラップして返すが、 import して直呼出する path も許可する。

export async function createSession(agentId, accountId, title) {
  const body = { agent_id: agentId }
  if (accountId) body.account_id = accountId
  if (title) body.title = title
  let meta
  try {
    const res = await apiFetch(`/sessions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    if (!res.ok) {
      let detail = `HTTP ${res.status}`
      try { detail = translateHttpErrorDetail((await res.json())?.detail, detail) } catch { /* ignore */ }
      throw new Error(detail)
    }
    meta = await res.json()
  } catch (e) {
    // backend 不到達 / エラー: UI に通知して終了 (ローカルだけ作ると整合性崩れる)
    alert(tRaw('alert.create_session_failed', { detail: e?.message || e }))
    return null
  }
  // 新しい順で並べたいので先頭に挿す
  appendSession(meta)
  storeSetActiveId(meta.id)
  return meta
}

// 会話を任意メッセージから分岐する (= フォーク)。 backend が lineage を新 jsonl に
// 書き出して子 SessionDef を返す → 先頭に挿して active を新タブへ。 元タブは無傷。
export async function forkSession(sourceId, fromUuid) {
  let meta
  try {
    const res = await apiFetch(`/sessions/${sourceId}/fork`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ from_uuid: fromUuid }),
    })
    if (!res.ok) {
      let detail = `HTTP ${res.status}`
      try { detail = translateHttpErrorDetail((await res.json())?.detail, detail) } catch { /* ignore */ }
      throw new Error(detail)
    }
    meta = await res.json()
  } catch (e) {
    alert(tRaw('alert.fork_failed', { detail: e?.message || e }))
    return null
  }
  appendSession(meta)
  storeSetActiveId(meta.id)
  return meta
}

// Moves a tab to another account in place: the same tab, with its name, continues its conversation there
// (the backend carries the conversation up to its latest clean point and starts the tab again). Only the
// row's account changes; no tab is added.
export async function moveToAccount(sessionId, accountId) {
  let meta
  try {
    const res = await apiFetch(`/sessions/${sessionId}/account`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ account_id: accountId }),
    })
    if (!res.ok) {
      let detail = `HTTP ${res.status}`
      try { detail = translateHttpErrorDetail((await res.json())?.detail, detail) } catch { /* ignore */ }
      throw new Error(detail)
    }
    meta = await res.json()
  } catch (e) {
    alert(tRaw('alert.account_move_failed', { detail: e?.message || e }))
    return null
  }
  storePatchSession(sessionId, meta)
  return meta
}

export async function removeSession(id) {
  try {
    const r = await apiFetch(`/sessions/${id}`, { method: 'DELETE' })
    if (!r || !r.ok) {
      // backend に届かなかった or 拒否された場合は UI 上は消えても backend 側に session が
      // 残る (= 次回 /sessions GET で復活する「ゴーストタブ」)。 silent でなく console に
      // 残して、 ユーザは「消したのに戻ってきた」 を見て初めて気付くしかなかった状況を
      // 解消する (= 2026-06-22 silent-failure sweep)。

      console.warn('[sessions] delete failed:', id, r?.status)
    }
  } catch (e) {

    console.warn('[sessions] delete request errored:', id, e)
  }
  // 旧実装は setSessions / setActiveId の updater 内で同 tick 計算していた (= F-42)。
  // Phase J-1 (= 2026-06-29) で store の `removeSession(id)` 直呼出に置換 (= 旧 Phase E-2 は
  // store 内部が `.sid` filter で no-op だったため `setSessions(...filter)` で回避していた)。
  // 削除後の activeId fallback だけ呼出側で算出する (= store は activeId を触らない設計)。
  const cur = getSnapshot()
  if (!cur.sessions.some(s => s.id === id)) {
    // backend は 404 等で消えてるかもしれないが store 側に居ない → no-op
    return
  }
  storeRemoveSession(id)
  if (cur.activeId === id) {
    const remaining = cur.sessions.filter(s => s.id !== id)
    storeSetActiveId(remaining.length > 0 ? remaining[0].id : null)
  }
}

export async function renameSession(id, title) {
  const trimmed = (title || '').trim()
  if (!trimmed) return
  // 楽観更新 (= Phase J-1 で store の patchSession(id, patch) 直呼出に置換)
  storePatchSession(id, { title: trimmed })
  try {
    const r = await apiFetch(`/sessions/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: trimmed }),
    })
    if (!r || !r.ok) {

      console.warn('[sessions] rename failed:', id, r?.status)
    }
  } catch (e) {

    console.warn('[sessions] rename request errored:', id, e)
  }
}

export async function setNotifyMode(id, mode) {
  // 楽観更新 (= ⋯ メニューの選択を即反映、 Phase J-1 で patchSession 直呼出に置換)
  storePatchSession(id, { notify_mode: mode })
  try {
    const r = await apiFetch(`/sessions/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ notify_mode: mode }),
    })
    if (!r || !r.ok) {

      console.warn('[sessions] notify_mode set failed:', id, mode, r?.status)
    }
  } catch (e) {

    console.warn('[sessions] notify_mode set errored:', id, mode, e)
  }
}

// Writes one field of a tab, shown at once and taken back if the backend does not accept it.
// Returns the answer that refused it, null otherwise (accepted, or the backend could not be reached).
async function patchFieldOrTakeBack(id, field, value, before) {
  storePatchSession(id, { [field]: value })
  try {
    const r = await apiFetch(`/sessions/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ [field]: value }),
    })
    if (!r || !r.ok) {
      console.warn(`[sessions] ${field} set failed:`, id, value, r?.status)
      storePatchSession(id, { [field]: before })
      return r ?? null
    }
  } catch (e) {
    console.warn(`[sessions] ${field} set errored:`, id, value, e)
    storePatchSession(id, { [field]: before })
  }
  return null
}

// Tells the operator why the backend refused a setting of a tab's accounts (e.g. a patrol is moving the tab right now,
// so pressing again later works). Without it the mark just flips back.
async function tellAccountRefusal(response) {
  if (!response) return
  let detail = `HTTP ${response.status}`
  try { detail = translateHttpErrorDetail((await response.json())?.detail, detail) } catch { /* no body */ }
  globalThis.alert?.(tRaw('alert.account_setting_failed', { detail }))
}

export async function setAccountPinned(id, pinned) {
  // 固定の印は口座の移し替えに効くので、 backend が受けなかった時は元に戻す。
  const before = getSnapshot().sessions.find((s) => s.id === id)?.account_pinned === true
  await tellAccountRefusal(await patchFieldOrTakeBack(id, 'account_pinned', pinned, before))
}

/** Chooses the account the child tabs this tab opens start on; null follows the table of accounts by tier. */
export async function setChildAccount(id, accountId) {
  const before = getSnapshot().sessions.find((s) => s.id === id)?.child_account ?? null
  await tellAccountRefusal(await patchFieldOrTakeBack(id, 'child_account', accountId, before))
}

/** Puts the tab in the list's folder "Other" (true) or above it (false). */
export async function setListInOther(id, inOther) {
  const before = getSnapshot().sessions.find((s) => s.id === id)?.list_in_other ?? null
  await patchFieldOrTakeBack(id, 'list_in_other', inOther, before)
}

/**
 * Pins the tab to the top of its folder in the list, moves its pin one place up or down, or takes it off (`action` is
 * `pin`, `up`, `down` or `unpin`; `folderKey` is the key of the folder the list shows the tab in). The tab's row takes
 * what the backend answers, and the list is fetched again because the pins of the other tabs of the folder moved too.
 * Returns whether the backend accepted it.
 */
export async function changePin(id, action, folderKey) {
  try {
    const r = await apiFetch(`/sessions/${id}/pin`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action, folder: folderKey }),
    })
    if (!r || !r.ok) {
      console.warn('[sessions] pin change failed:', id, action, r?.status)
      return false
    }
    const { pin, pin_folder: pinFolder } = await r.json()
    storePatchSession(id, { pin, pin_folder: pinFolder })
    await refetchFromBackend()
    return true
  } catch (e) {
    console.warn('[sessions] pin change errored:', id, action, e)
    return false
  }
}

export function setActiveId(sid) {
  storeSetActiveId(sid)
}

export function useSessions() {
  // store 直接 hydrate を hook 呼出側でも保証 (= module load 順に依存しない)
  hydrateFromLocalStorage()
  const snap = useSyncExternalStore(subscribe, getSnapshot)
  const { sessions, activeId, agents } = snap

  // localStorage 同期 (sessions / activeId が変わるたび)。 複数 instance で走っても無害
  // (= 同値書込で lsSet が同 string を上書き)。
  useEffect(() => {
    lsSet(LS_SESSIONS_META, sessions)
  }, [sessions])
  useEffect(() => {
    // 注: activeId が null になっても removeItem しない (= 次回起動で復元できるよう保持)。
    // 起動直後に sessions 取得前で一瞬 null になる経路があり、 そこで消すと次回 top fallback に落ちる。
    if (!activeId) return
    try { localStorage.setItem(LS_ACTIVE_SESSION, activeId) } catch { /* ignore */ }
  }, [activeId])

  // 起動時に backend の真値を取得して同期 (= module-level guard で 1 回限定)
  // The refetch when the page returns to the front is wired here too.
  useEffect(() => {
    fetchBackendInitial()
    installForegroundRefetch()
  }, [])

  // 戻り値の関数は安定 identity で返す (= 旧 useCallback 互換、 ChatInput / MessageItem 等
  // の React.memo skip を維持)。
  const setActiveIdCb = useCallback((sid) => storeSetActiveId(sid), [])
  const createSessionCb = useCallback((agentId, accountId, title) => createSession(agentId, accountId, title), [])
  const forkSessionCb = useCallback((sourceId, fromUuid) => forkSession(sourceId, fromUuid), [])
  const removeSessionCb = useCallback((id) => removeSession(id), [])
  const renameSessionCb = useCallback((id, title) => renameSession(id, title), [])
  const setNotifyModeCb = useCallback((id, mode) => setNotifyMode(id, mode), [])

  return {
    sessions,
    activeId,
    setActiveId: setActiveIdCb,
    agents,
    createSession: createSessionCb,
    forkSession: forkSessionCb,
    removeSession: removeSessionCb,
    renameSession: renameSessionCb,
    setNotifyMode: setNotifyModeCb,
  }
}
