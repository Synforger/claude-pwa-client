// overlayRegistry を走査して open 中 overlay を lazy + Suspense + LazyBoundary で 1 経路 render する
// 中央 host。 Layout.jsx は本 component を 1 行配置するだけで、 個別 overlay の
// `lazy(() => import(...))` / Suspense / LazyBoundary / props 渡しを持たない (= ADR-010 中央非依存)。
// 全 overlay が Component spec 登録済み (= E-2 完了、 旧 AppShell.jsx は物理削除済み)。
//
// 各 overlay は **props 自己解決契約**で、 OverlayHost は props 渡しを一切しない。 各 component が
// 内部で state/ui.js を subscribe して own state を pull、 close は setOverlay 直呼出。
//
// LazyBoundary は chunk fetch 失敗時に該当 modal だけ閉じる (= F-60 互換)。

import { lazy, Suspense, useMemo, useSyncExternalStore } from 'react'
import { list, describe } from '../core/overlayRegistry.js'
import { subscribe as subscribeUi, getSnapshot as getUiSnapshot } from '../state/ui.js'
import LazyBoundary from './LazyBoundary.jsx'

// registry の Component spec を React.lazy で wrap した結果を name→Lazy で cache。
// React.lazy は同 import factory を毎回 new Lazy する設計上避けるべきなので module-level cache 必須。
// describe(name) は features/*/index.js が起動時 self-register した結果を返すので、 module load
// 順 (= App.jsx → '../features/*/index.js' import → register call) で確定する。
const LAZIES = new Map()
function getLazy(name) {
  if (!LAZIES.has(name)) {
    const entry = describe(name)
    LAZIES.set(name, entry?.Component ? lazy(entry.Component) : null)
  }
  return LAZIES.get(name)
}

export default function OverlayHost() {
  // ui.overlays.* を subscribe して open 中の overlay を判定。 single subscribe で全 overlay の
  // open 状態を見るので、 上流の setOverlay 1 件で本 host 1 回再 render (= 個別 subscribe より軽い)。
  const ui = useSyncExternalStore(subscribeUi, getUiSnapshot)
  // overlayRegistry の登録名は起動時 self-register で確定、 module load 後は不変なので mount 時固定。
  const names = useMemo(() => list(), [])
  return (
    <>
      {names.map(name => {
        const Lazy = getLazy(name)
        if (!Lazy) return null  // Component spec 未登録 entry は render しない (= 全 entry 登録済みが正)
        const open = ui.overlays[name]
        if (!open) return null  // truthy check で十分 (= string / boolean / null/false で網羅)
        return (
          <LazyBoundary key={name}>
            <Suspense fallback={null}>
              <Lazy />
            </Suspense>
          </LazyBoundary>
        )
      })}
    </>
  )
}
