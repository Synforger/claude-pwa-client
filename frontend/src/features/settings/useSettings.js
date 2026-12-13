// 設定の画面の値を持つ hook: 開いた時に読み、 変えた時と続けた時に読み直す。
import { useCallback, useEffect, useRef, useState } from 'react'
import {
  continueAccount, fetchSameLogins, fetchSettings, updateApiSourceSettings, updateSettings, updateTierHierarchy,
} from './settingsApi.js'

/** → { view, sameLogins, loadedAt, error, save(patch), saveApiSource(source, values), saveHierarchy(body), continueTabs(account), reload() }。
 *  view = null の間は読み込み中。 sameLogins = 口座の id → 同じ口座でログインしている別の口座の id (= 読めない間は空)。
 *  loadedAt = view を受け取った時刻 (epoch 秒。 戻る時刻が過ぎたかと今日の曜日を、 描くたびに時計を読まずに決める)。 */
export function useSettings() {
  const [view, setView] = useState(null)
  const [sameLogins, setSameLogins] = useState({})
  const [loadedAt, setLoadedAt] = useState(0)
  const [error, setError] = useState(false)
  const controller = useRef(null)

  const reload = useCallback(async () => {
    controller.current?.abort()
    controller.current = new AbortController()
    try {
      const { signal } = controller.current
      const [fresh, logins] = await Promise.all([fetchSettings(signal), fetchSameLogins(signal)])
      setView(fresh)
      setSameLogins(logins)
      setLoadedAt(Date.now() / 1000)
      setError(false)
    } catch (e) {
      if (e.name !== 'AbortError') setError(true)
    }
  }, [])

  useEffect(() => {
    reload()
    return () => controller.current?.abort()
  }, [reload])

  /** 差分を書く。 → { ok, reasons }。 通れば画面の値を新しい値にする。 */
  const save = useCallback(async (patch) => {
    const result = await updateSettings(patch)
    if (result.ok) {
      setView(result.view)
      setLoadedAt(Date.now() / 1000)
    }
    return result
  }, [])

  /** API のタブを並べるプログラムの設定を書く。 → { ok, reasons }。 通れば画面の値を新しい値にする。 */
  const saveApiSource = useCallback(async (source, values) => {
    const result = await updateApiSourceSettings(source, values)
    if (result.ok) {
      setView(result.view)
      setLoadedAt(Date.now() / 1000)
    }
    return result
  }, [])

  /** 階層 (か default) の口座を一括で書く。 → { ok, answer, view } か { ok: false, reasons }。 通れば画面の値を読み直した値にする。 */
  const saveHierarchy = useCallback(async (body) => {
    const result = await updateTierHierarchy(body)
    if (!result.ok) return result
    const fresh = await fetchSettings()
    setView(fresh)
    setLoadedAt(Date.now() / 1000)
    return { ...result, view: fresh }
  }, [])

  /** その口座の止まったタブを続ける。 → continueAccount の答え。 続けたら読み直す。 */
  const continueTabs = useCallback(async (account) => {
    const result = await continueAccount(account)
    await reload()
    return result
  }, [reload])

  return { view, sameLogins, loadedAt, error, save, saveApiSource, saveHierarchy, continueTabs, reload }
}
