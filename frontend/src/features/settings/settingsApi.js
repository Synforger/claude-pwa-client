// 設定の画面が backend に頼む 5 つの口 (= GET /settings、 PUT /settings、 PUT /settings/api-sources/{元}、
// POST /settings/tier-accounts/hierarchy、 POST /accounts/{口座}/continue)。
// 失敗は例外にせず { ok: false, status, reasons } で返す (= 画面が欄の下に理由を出す)。
import { apiFetch } from '../../_common/api.js'
import { reasonsOf } from './settingsDraft.js'

async function bodyOf(response) {
  try {
    return await response.json()
  } catch {
    return null
  }
}

/** 設定の画面が出す値を読む。 失敗したら例外。 */
export async function fetchSettings(signal) {
  const response = await apiFetch('/settings', signal ? { signal } : undefined)
  if (!response.ok) throw new Error(`HTTP ${response.status}`)
  return response.json()
}

/** 各口座 → 同じ口座でログインしている別の口座の id (= GET /accounts の same_login_as)。 読めなければ空 (= 警告を出さないだけで、
 *  画面は開く)。 */
export async function fetchSameLogins(signal) {
  try {
    const response = await apiFetch('/accounts', signal ? { signal } : undefined)
    if (!response.ok) return {}
    const accounts = await response.json()
    if (!Array.isArray(accounts)) return {}
    return Object.fromEntries(accounts.map((a) => [a.id, Array.isArray(a.same_login_as) ? a.same_login_as : []]))
  } catch {
    return {}
  }
}

/** 変える欄だけを送る。 → { ok: true, view } か { ok: false, status, reasons }。 */
export async function updateSettings(patch) {
  const response = await apiFetch('/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  })
  const body = await bodyOf(response)
  if (response.ok) return { ok: true, view: body }
  return { ok: false, status: response.status, reasons: reasonsOf(body) }
}

/** API のタブを並べるプログラムの設定を書く (= そのプログラムが宣言した欄だけ)。 → { ok: true, view } か { ok: false, status, reasons }。 */
export async function updateApiSourceSettings(source, values) {
  const response = await apiFetch(`/settings/api-sources/${encodeURIComponent(source)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ values }),
  })
  const body = await bodyOf(response)
  if (response.ok) return { ok: true, view: body }
  return { ok: false, status: response.status, reasons: reasonsOf(body) }
}

/** 階層 (か default) の親と子の口座を、中の個別の行を消して一括で書く。 → { ok: true, answer } か { ok: false, status, reasons }。
 *  answer = { hierarchy, label, parent, child, removed_rows, applied }。 */
export async function updateTierHierarchy(body) {
  const response = await apiFetch('/settings/tier-accounts/hierarchy', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const answer = await bodyOf(response)
  if (response.ok) return { ok: true, answer }
  return { ok: false, status: response.status, reasons: reasonsOf(answer) }
}

/** 線で止まっているタブを続ける。 → { ok: true, continued, failed } か { ok: false, status, reasons, linePct }。 */
export async function continueAccount(account) {
  const response = await apiFetch(`/accounts/${encodeURIComponent(account)}/continue`, { method: 'POST' })
  const body = await bodyOf(response)
  if (response.ok) return { ok: true, continued: body.continued, failed: body.failed }
  return { ok: false, status: response.status, reasons: reasonsOf(body), linePct: body?.detail?.params?.line_pct ?? null }
}
