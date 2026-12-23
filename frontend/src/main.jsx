import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './layout/index.css'
import App from './App.jsx'
import Terminal from './features/terminal/Terminal.jsx'
import ErrorBoundary from './layout/ErrorBoundary.jsx'
import { hardRefreshAppShell } from './_common/appRefresh.js'
import { installListeners } from './transport/lifecycle.ts'
import { installUpdateChecks } from './_common/appUpdate.js'
import { getSnapshot as getVoiceSnapshot, subscribe as subscribeVoice } from './state/voice.js'
import { mayHoldWords, subscribe as subscribeVoiceInput } from './state/voiceInput.js'
import { subscribe as subscribeEphemeral, getSnapshot as getEphemeralSnapshot } from './state/ephemeral.js'

// transport lifecycle (= visibility / pagehide / pageshow / freeze) の配線。
// fg 復帰時の接続 bump + hidden 遷移時の offset flush はここが唯一の起点
// (= 2026-07-15 修正: 従来 installListeners はどこからも呼ばれない dead code で、
// fg 復帰の再接続は useChatStream の visibilitychange が肩代わりしていた。 unified
// transport 切替でその肩代わりを外した際、 起点ゼロになり「離席復帰でチャットが
// 凍る」 regression が出た)。
installListeners()

// deploy 後の旧 client 自己修復: lazy chunk の dynamic import 失敗 (= deploy で旧 hash の
// chunk がサーバから消えた) を Vite の vite:preloadError で受け、 「アプリを更新」 と同じ
// 刷新経路を自動発火する。 ユーザには全画面エラーの代わりに 1 回の自動 reload に見える。
// 60s 内の再発は素通し (= 刷新で直らない別問題を無限 reload loop にしない、 その場合は
// ErrorBoundary に落ちて可視化される)。
window.addEventListener('vite:preloadError', (event) => {
  const KEY = 'cpc_auto_refresh_at'
  let last = 0
  try { last = Number(sessionStorage.getItem(KEY) || 0) } catch { /* private mode 等 */ }
  if (Date.now() - last < 60_000) return
  try { sessionStorage.setItem(KEY, String(Date.now())) } catch { /* ignore */ }
  event.preventDefault()
  hardRefreshAppShell()
})

// Service Worker 登録 (Web Push 受信用)。
// iOS PWA は 16.4+ かつホーム画面追加済みでのみ Push を受け取れる。
// 未対応環境では何もしない。
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    // updateViaCache: 'none' で sw.js 自体を毎回 fresh fetch する。
    navigator.serviceWorker.register('/sw.js', { updateViaCache: 'none' })
      .catch(() => { /* noop */ })
  })
}

// 開いたままの画面を新しい build へ移す配線 (= 前面へ戻った時と一定の間隔で更新を確かめ、
// 新しい build が載っていたら 1 回だけ読み込み直す)。 service worker の無い iPhone の app の中でも
// 付ける (= 確かめ方は入れ物で変わる。 中身は _common/appUpdate.js)。
// 選んだだけで送っていない添付 (= どのタブの物でも) が在る間と、 声の会話を開いている間 (= 読み込み直すと
// マイクと声が止まる) と、 入力だけの聞き取りが声を受けている間 (= 起動中・話している途中・文字にしている途中) は、
// 読み込み直しを見送る。 入力だけが話を待っているだけの時は見送らない (= 点けたままにされるので、 待つと画面が古いまま残る)。
installUpdateChecks({
  unsent: {
    hasAny: () => (
      Object.values(getEphemeralSnapshot().attachments).some((items) => items && items.length > 0)
      || Object.keys(getVoiceSnapshot().phase).length > 0
      || mayHoldWords()
    ),
    subscribe: (listener) => {
      const stopAttachments = subscribeEphemeral(listener)
      const stopVoice = subscribeVoice(listener)
      const stopVoiceInput = subscribeVoiceInput(listener)
      return () => { stopAttachments(); stopVoice(); stopVoiceInput() }
    },
  },
})

// ルーティング:
//   `?terminal=<id>`      → xterm.js single-shot (= debug / 直リンク用)
//   それ以外              → App (= chat UI、 受信 JSONL / 送信 tmux send-keys。
//                            生 xterm はタブ単位に ⋯メニューの「ターミナルで表示」 で切替)
const params = new URLSearchParams(window.location.search)
const terminalSessionId = (() => {
  const sid = params.get('terminal')
  return sid && sid.trim() ? sid.trim() : null
})()

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ErrorBoundary>
      {terminalSessionId ? (
        <div style={{ position: 'fixed', inset: 0, background: '#0e0f12' }}>
          <Terminal sessionId={terminalSessionId} />
        </div>
      ) : (
        <App />
      )}
    </ErrorBoundary>
  </StrictMode>,
)
