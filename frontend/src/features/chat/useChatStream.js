import { useRef, useEffect, useLayoutEffect, useCallback, useSyncExternalStore } from 'react'
import { apiFetch } from '../../_common/api.js'
import { generateId } from '../../_common/id.js'
import { useStreamBuffer } from './useStreamBuffer.js'
import { processStreamEvent } from './processStreamEvent.js'
import { observeVoiceEvent, subscribeVoice, voiceMicSids, voiceOnSids, voiceSpeakerSids } from '../voice/index.js'
import { reconcileUserEvent } from './reconcileUserMessage.js'
import { createCacheWarmFilter } from './cacheWarm.js'
import { holdUserBubble } from './holdUserBubble.js'
import { failUserBubble } from './failUserBubble.js'
import { logSendFailed } from './sendFailedLog.js'
import { postSend } from './postSend.js'
import { currentDraft } from './draftSource.js'
import { markDraftVoice } from '../../state/draftVoice.js'
import { ideWindow } from '../ide/index.js'
import { fetchHistory, ingestHistory, removeSavedMessages } from './historyCatchUp.js'
import { noteRecord } from './historyState.js'
import { releaseOlder } from './clampMessages.js'
import { useConnectionStatus } from '../../transport/connectionStatus.js'
import { chatTransport } from '../../transport/select.ts'
import {
  subscribe as subscribeEphemeral,
  getSnapshot as getEphemeralSnapshot,
  setLoading as storeSetLoading,
  clearLoading as storeClearLoading,
} from '../../state/ephemeral.js'
import { tRaw } from '../../i18n/t.js'
import { translateHttpErrorDetail } from '../../_common/httpError.js'

// session_id → JSONL byte offset は transport (= transport/unified.ts, sse.ts) が持ち、 タブ切替 /
// リロードを跨いで「ここまで読んだ」 を保持して接続時に `?from=<sid>:<offset>,...` で渡す
// (= F-15)。 backend は offset 以降の完全行だけ流すので、 初回 replay の重さがほぼゼロになる。
// 本 file は subscribe するだけで offset を持たない (= 旧 v1 保持は 2026-07-27 撤去)。
//
// F-15 以前は 1 sid あたり 1 EventSource を張り、 activeSid 切替で接続を張り直していた
// (= 1-3s 待ち)。 F-15 で `/jsonl/stream/all` に統合し、 接続自体を活性 sid 切替で**閉じない**
// ので、 タブ切替時に活性 sid の最新 message が即時表示される。

// The text of a send that failed goes back into an empty draft. The mark "filled by voice" goes back with it, unless
// something was typed into the field since the send.
function withTextPutBack(input, sid, text, byVoice) {
  const draft = currentDraft()
  if (byVoice && !input[sid] && !(draft?.sid === sid && draft.text)) markDraftVoice(sid)
  return { ...input, [sid]: input[sid] || text }
}

// W2 Phase F-4 (= 2026-06-29): ChatPanel.jsx 内 useChatStream の戻り値 (= endSession /
// stopMessage 関数) を、 features/dialogs/ConfirmEndDialog.jsx / ConfirmStopDialog.jsx から
// 直接呼べる経路として module-level に export する。 hook 内部 closure (= sid / setMessages 等)
// に access するため、 useChatStream mount 時に下記 ref を実装で wire し、
// unmount で nullify する (= 旧 endSession / stopMessage の useCallback 戻り値そのものを再利用、
// ロジック改変ゼロ)。
//
// Phase J-4 (= 2026-06-29): single-writer 前提を runtime warn で検知する future-proof を追加。
// ChatPanel.jsx は always-mount で 1 instance のみ呼ぶ前提 (= ADR-026)、 引数 sid で任意 session
// に対して動くため ref 配列化は overkill。 ただし将来 ChatPanel 多重 mount に変えた瞬間、 各
// instance が module-level ref を上書きし、 unmount 順で wire / nullify が race するので、
// `_activeMountCount > 1` の窓で console.warn を出して気づける機構にする。 多重 mount 自体は
// 動作 (= 最後の mount が勝つ)、 ただし任意 instance の view から見ると undefined behaviour 区間。
let _endSessionImpl = null
let _stopMessageImpl = null
let _refetchChatImpl = null
let _activeMountCount = 0  // Phase J-4: single-writer 前提違反検知用
export function endSession() { return _endSessionImpl?.() }
export function stopMessage() { return _stopMessageImpl?.() }
export function refetchChat() { return _refetchChatImpl?.() }

// (= 旧 buildFromQuery / apiUrl 直書きは transport/sse.ts singleton に移管済、 v2 では本 file は
//   subscribe するだけで offset / ?from query 組立を持たない)。

// chat 1 セッションの送受信・状態管理を束ねる公開フック (= TUI / JSONL 版)。
//
// 旧 SDK + proxy 版を置き換えたもの。 App.jsx 側のインターフェース
// (loading / sendMessage / stopMessage / sendAnswer / fetchLatest /
//  endSession / setLoading / optimisticRef) は維持し、 App.jsx はほぼ無改修で動く。
//
// 受信: 常時 /jsonl/stream を EventSource で購読 (= claude が書く JSONL を backend が tail)。
//       event は processStreamEvent + useStreamBuffer で旧 chat と同じ message state に組む。
// 送信: POST /pty/{sid}/send (= tmux send-keys、 text+Enter / Escape)。
// 表示資産 (MessageItem / scroll / localStorage) は App.jsx 側のものをそのまま使う。
export function useChatStream({
  activeSession,
  setMessages,
  input, setInput,
  attachments, clearAttachments,
  scrollToBottom, isAtBottomRef,
  sendStopIntent,
  // F-36: 送信失敗時に呼ばれる callback (= ChatInput.localText 復元用、 ChatInput が内部
  // state で打鍵を抱えるようになって setInput dict 経由では届かないケースの保険)。
  // 旧来の setInput 経路は二重保険として残す。
  onSendFailed,
  // F-16: stopMessage が WS 切断中 (= sendStopIntent silent fail) で発火した時の通知。
  // ChatInput 側 (= W2-D) で disabled + tooltip 表示に使う。 backend に HTTP POST stop
  // endpoint が無い (= overview.py で「HTTP POST 経由は廃止」) ので fallback として
  // WS 再接続を待ってリトライする必要があるが、 frontend 側だけでは完遂困難なため、
  // ここでは通知 + 楽観的に再試行スケジュールだけ立てる (= partial 対応、 backend 側
  // endpoint 追加は別途)。
  onStopUnavailable,
}) {
  const sid = activeSession?.id || null

  // Phase J-9 (= 2026-06-29): loading state を state/ephemeral.js singleton に統合 (= 旧 useState
  // 内部 dict、 ChatPanel のみ見えてた → 統一で SessionDrawer の sessionBadges も同 loading を読める)。
  // setLoading wrapper は (a) updater function (= setLoading(prev => next))、 (b) 全クリア (= setLoading({}))、
  // (c) per-sid dict 直渡し の 3 形態を support して既存呼出 (= useSessionsOverview / 内部 setLoading 呼出群)
  // を無修正で通す。 内部で store の setLoading(sid, value) / clearLoading() に dispatch する。
  const ephem = useSyncExternalStore(subscribeEphemeral, getEphemeralSnapshot)
  const loading = ephem.loading
  const setLoading = useCallback((arg) => {
    if (typeof arg === 'function') {
      const prev = getEphemeralSnapshot().loading
      const next = arg(prev)
      if (!next || typeof next !== 'object') return
      const sids = new Set([...Object.keys(prev), ...Object.keys(next)])
      for (const s of sids) {
        if (prev[s] !== next[s]) storeSetLoading(s, !!next[s])
      }
    } else if (arg && typeof arg === 'object') {
      if (Object.keys(arg).length === 0) {
        storeClearLoading()
      } else {
        const prev = getEphemeralSnapshot().loading
        for (const [s, v] of Object.entries(arg)) {
          if (prev[s] !== v) storeSetLoading(s, !!v)
        }
      }
    }
  }, [])

  // 送信/停止 直後の楽観意図。 `{[sid]: {want:'busy'|'idle', seen}}`。
  //   - 送信時 want='busy' (停止ボタンを出す)、 停止時 want='idle' (送信ボタンを出す)。
  // backend 権威 busy がこの意図に追いつくまで、 逆向きの古い snapshot による上書きを保留する
  // (= applyOverviewSnapshot が確定的にクリア)。 送信/停止を対称に扱い、 どちらも 1 操作で
  // ボタンが確実に切り替わる。 旧来の 1500ms タイマー窓は撤去済。
  const optimisticRef = useRef({})
  // 旧 v1 の offset 保持 (= offsetRef / offsetPersistTimerRef / cpc_jsonl_offset) は 2026-07-27 に
  // 撤去した。 実 offset は transport 側 (= cpc_v2_jsonl_offsets) が唯一の持ち主で、 ここに
  // 居たものは代入経路が既に無く「localStorage から読んで同じ値を書き戻すだけ」 だった。
  // 旧 reconnectKey (= EventSource 再接続トリガ state) は 2026-07-27 退役: bump する
  // 呼び手が全て撤去済みで常に 0 だった。 再接続は unifiedTransport.bumpReconnect() が担う。

  const buffer = useStreamBuffer({ setMessages })

  const eventDeps = {
    setMessages,
    cancelAndFlush: buffer.cancelAndFlush,
    scheduleFlush: buffer.scheduleFlush,
    bufFor: buffer.bufFor,
  }

  // F-45 / 自分が backend と疎通可能か (= 全 SSE / WS 集約)。 stop 押下時の fallback 判定に
  // 使う (F-16)。 1 本でも open ならオンライン。 不明 (= 起動直後) は true 扱い。
  const isOnline = useConnectionStatus()
  const isOnlineRef = useRef(isOnline)

  // event ハンドラを ref に逃がして、 EventSource は sid 変更時だけ張り直す。
  // F-07: ref 同期は paint 前に確定させたいので useLayoutEffect。 ref 代入の useEffect は
  // commit 後に走る = 「最初の paint 直後に届いた event」 で 1 frame 前の closure を読む
  // 微小窓があった。 useLayoutEffect なら commit と同 frame で必ず最新が入る。
  const handleEventRef = useRef(null)
  // Per tab: the filter that keeps the client's warm of the cache off the conversation (= cacheWarm.js).
  const warmFiltersRef = useRef(new Map())
  // loading は backend busy 追随で高頻度更新される。 sendMessage の deps に直入れすると毎回
  // コールバックが再生成されて ChatInput 等が再 render するため、 ref 経由で読む。
  const loadingRef = useRef(loading)
  useLayoutEffect(() => { loadingRef.current = loading }, [loading])
  useLayoutEffect(() => { isOnlineRef.current = isOnline }, [isOnline])
  // その sid の画面の cache (= メッセージと localStorage に保存した分) を捨てる。 履歴の窓が画面の位置まで
  // 届かなかった時に、 古い cache と窓の間の穴を残さないため (= historyCatchUp.js)。
  const dropSidCache = useCallback((targetSid) => {
    releaseOlder(targetSid)
    buffer.resetBuf(targetSid)
    chatTransport.forgetConfirmed(targetSid)
    setMessages(prev => ({ ...prev, [targetSid]: [] }))
    removeSavedMessages(targetSid)
  }, [setMessages]) // eslint-disable-line react-hooks/exhaustive-deps

  // stream の流し直しが画面の位置まで届かなかった印 (= history_refetch) を受けた時の取り直し。 印の後ろに
  // 続く frame が空にした cache へ載るよう、 捨てるのは同期で行い、 履歴の取得はその後に待つ。
  const refetchHistoryAfterMark = useCallback(async (targetSid) => {
    dropSidCache(targetSid)
    const data = await fetchHistory(targetSid, null)
    if (!data) return
    ingestHistory(data, {
      sid: targetSid,
      dropCache: dropSidCache,
      dropWhenNotReached: false,
      ingest: ev => handleEventRef.current?.(targetSid, ev, true),
    })
    noteRecord(targetSid, data)
    chatTransport.advanceOffset(targetSid, data.pos)
  }, [dropSidCache])

  useLayoutEffect(() => {
    // fromHistory = 履歴の読み込み (= GET) で届いた event か。 声は stream で新しく届いた物だけを鳴らす。
    handleEventRef.current = (curSid, event, fromHistory = false) => {
      if (event.type === 'history_refetch') {
        refetchHistoryAfterMark(curSid)
        return
      }
      // A message the backend held and typed later was not taken (backend/terminal/first_message.py). Its send was
      // answered "held", so the bubble is marked here and the text goes back into the input. The text is only in the
      // bubble, so the input is restored from inside the update, later (an update run twice puts the same value).
      if (event.type === 'send_failed') {
        if (fromHistory || !event.send_id) return
        setMessages(prev => {
          const failed = failUserBubble(prev[curSid] || [], m => m.send_id === event.send_id)
          if (!failed) return prev
          queueMicrotask(() => {
            setInput(cur => withTextPutBack(cur, curSid, failed.text, failed.voiceInput))
            try { onSendFailed?.(curSid, failed.text) } catch { /* ignore consumer error */ }
            logSendFailed(curSid, { path: 'held', send_id: event.send_id, textLen: failed.text.length })
          })
          return { ...prev, [curSid]: failed.next }
        })
        setLoading(prev => ({ ...prev, [curSid]: false }))
        optimisticRef.current[curSid] = null
        return
      }
      let keepsWarm = warmFiltersRef.current.get(curSid)
      if (!keepsWarm) {
        keepsWarm = createCacheWarmFilter()
        warmFiltersRef.current.set(curSid, keepsWarm)
      }
      if (!keepsWarm(event)) return
      observeVoiceEvent(curSid, event, { history: fromHistory })
      if (event.type === 'user_message') {
        buffer.cancelAndFlush(curSid)
        setMessages(prev => {
          const cur = prev[curSid] || []
          const next = reconcileUserEvent(cur, event)
          return next === cur ? prev : { ...prev, [curSid]: next }
        })
        return
      }
      // 注: ここでは loading (= 停止ボタンの真値) を一切触らない。 loading は backend 権威 busy
      // を overview SSE で受ける useSessionsOverview の**単一ソース**で駆動する。 チャット SSE は
      // メッセージ描画専用 (= assistant/result の取りこぼし・replay で停止ボタンが stuck する
      // dual-driver 構造を根本的に排除)。 result event は processStreamEvent 内で streaming
      // フラグ (=「推論中…」 表示) を落とすのには引き続き使う (ボタン状態とは別軸)。
      try {
        processStreamEvent(eventDeps, curSid, event)
      } catch (e) {
        // 1 event の失敗で stream は落とさないが、 silent skip だと「表示が壊れた」
        // のに grep する手がかりが無くなる。 console.warn で event type + error を残す
        // (= 2026-06-22 silent-failure sweep)。
         
        console.warn('[chat] event handler threw, dropping this event:', event?.type, e)
      }
    }
  })

  // F-15: 全 sid を 1 接続で受ける統合 EventSource。 activeSid 変化では再接続しない
  // (= 接続コスト + 1-3s 待ち を消す)。 接続再構築は明示 trigger (= endSession→reconnectKey
  // 経由) のみ。 event 振分は event.sid を真値とし、 setMessages は event.sid 別キーに対して
  // 行う (= activeSession 以外の sid も backend が publish 次第 frontend に反映される、
  // useStreamBuffer も Map 化済で sid 並走 OK)。
  // F-15 統合 SSE は v2 では transport/sse.ts (= sseTransport singleton) が所有する。
  // offset 管理 + EventSource 再接続 + sid 別 dispatch は本 transport が担当、 ここは
  // subscribe するだけ (= ADR-010 ports/transport 経由、 ADR-012 corr_id envelope global required).
  // offset の唯一の持ち主は transport (= cpc_v2_jsonl_offsets)。 旧 v1 の cpc_jsonl_offset と
  // その保持コードは 2026-07-27 に撤去済 (= 代入経路が無く同じ値を書き戻すだけだった)。
  useEffect(() => {
    const unsub = chatTransport.subscribe(event => {
      const evSid = event.sid || sid
      if (!evSid) return
      handleEventRef.current?.(evSid, event)
    })
    return () => { unsub() }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // 状態は GET で取る、 stream は差分だけ (= client=射影)。 sid 表示時に GET /jsonl/history で
  // **直近の窓 (= 権威的な最新)** を取り込む。 画面の offset は `since` として渡す: 窓は広がらず、 backend は
  // 窓が since の直後の行まで届いたか (= `reached`) を返すだけ。 届かなかった時は、 取り込む前にその sid の cache を
  // 捨てて、 返った event だけで並べ直す (= historyCatchUp.js)。 抜けた分と窓より前は、 画面が上へ遡った時に
  // 読む (= useReadingBack.js)。 offset 起点の `from` は付けない: offset は streaming 中の in-flight を含まず先行
  // し得るので、 offset 起点にすると「作業中エージェントのツール履歴」 が更新のたび飛び越されて消える
  // (= 実機報告の中抜け)。 取り込み終えたら offset を GET の pos まで進める (= 次に開いた時の since)。 localStorage へは
  // メッセージの保存と一緒に書く (= 永続 offset は useChatStorage の保存に結合)。 GET の event は SSE と
  // 同じ pipeline (handleEventRef → processStreamEvent / reconcile) を通すので uuid dedup で cache とも
  // stream replay とも重複せず、 MessageList の ts ソートで時系列に並ぶ。
  //
  // 取り込み終えた位置は confirmed として memory にだけ残す。 stream の流し直しはその後ろから始まり (= GET と
  // 同じ行を 2 回運ばない)、 この画面で同じタブを次に開く時の GET は `after` でその後ろだけを取る。 stream の frame
  // では進めないので、 見ている間に届き損ねた行が在っても次の GET が埋める。 画面が立ち直った時の表示は
  // localStorage から来る (= 末尾の書きかけが無い) ので、 mount で全部忘れて直近の窓を取り直す。
  //
  // 購読宣言 (= setSubscribedSids) は unified の電力設計: 宣言した sid だけ wire に乗る
  // (2026-07-14)。 legacy は no-op (= 全 sid 配信)。
  //
  // 会話 (= 🔊 か 🎙) がオンのタブも購読に入れる (= 見ているタブが変わっても、 そのタブの返事を鳴らし続ける。
  // features/voice)。 backend へは、 🔊 の点いたタブと 🎙 の点いたタブを分けて宣言する (= どこかの画面で 🔊 が
  // 点いている間、 人が送った文に backend が `[aloud]` を付ける。 backend/terminal/routes.py の pty_send_from_person)。
  const subscribedRef = useRef({ shown: null, voice: [] })
  const declareSubscribed = useCallback(() => {
    const { shown, voice } = subscribedRef.current
    chatTransport.setSubscribedSids([...new Set([...(shown ? [shown] : []), ...voice])])
  }, [])
  useEffect(() => { chatTransport.forgetConfirmed() }, [])
  const voiceSids = useSyncExternalStore(subscribeVoice, voiceOnSids)
  useEffect(() => {
    subscribedRef.current.voice = voiceSids ? voiceSids.split(' ') : []
    declareSubscribed()
  }, [voiceSids, declareSubscribed])
  const speakerSids = useSyncExternalStore(subscribeVoice, voiceSpeakerSids)
  const micSids = useSyncExternalStore(subscribeVoice, voiceMicSids)
  useEffect(() => {
    chatTransport.setVoiceSids(speakerSids ? speakerSids.split(' ') : [], micSids ? micSids.split(' ') : [])
  }, [speakerSids, micSids])
  useEffect(() => {
    if (!sid) { subscribedRef.current.shown = null; declareSubscribed(); return undefined }
    let cancelled = false
    ;(async () => {
      const since = chatTransport.getOffset(sid)
      const after = chatTransport.getConfirmed(sid)
      const data = await fetchHistory(sid, since, after)  // 取れない時は stream の replay が埋める
      if (data && !cancelled) {
        ingestHistory(data, {
          sid,
          dropCache: dropSidCache,
          // 画面の位置が無い時は、 cache と窓の間に穴があるかが分からないので捨てない (= cache に重ねる)
          dropWhenNotReached: since !== null || after !== null,
          ingest: ev => handleEventRef.current?.(sid, ev, true),
          isCancelled: () => cancelled,
        })
        if (!cancelled) {
          noteRecord(sid, data)
          chatTransport.advanceOffset(sid, data.pos)
          chatTransport.confirmHistory(sid, data.pos)
        }
      }
      if (!cancelled) { subscribedRef.current.shown = sid; declareSubscribed() }
    })()
    return () => { cancelled = true }
  }, [sid, declareSubscribed, dropSidCache])

  // iOS bg 復帰時の再接続は transport/lifecycle.ts の unifiedTransport.bumpReconnect() が
  // 一手に担う (= 旧 reconnectKey 駆動の visibilitychange effect は 2026-07-27 退役)。

  // activeSid 切替時の buffer reset。 接続自体は閉じない (= F-15 で /all 経路に統合)、
  // ただし activeSid の useStreamBuffer の表示 buffer は新しいタブ用に初期化する。
  useEffect(() => {
    if (!sid) return undefined
    buffer.cancelAndFlush(sid)  // what waited to be drawn is drawn, not thrown away: no GET brings it again
    buffer.resetBuf(sid)
    return () => {
      buffer.cancelAndFlush(sid)
    }
  }, [sid]) // eslint-disable-line react-hooks/exhaustive-deps

  // chat UI の操作 → tmux session にキー送信 (= 出力 SSE と分離)。
  const sendToPty = useCallback(async (targetSid, body) => {
    try {
      await apiFetch(`/pty/${encodeURIComponent(targetSid)}/send`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
    } catch { /* 送信失敗は握りつぶす (= 次操作で復帰) */ }
  }, [])

  // Sends of one tab go to the backend one after another, in the order they were made. The bubble of each appears at
  // once; only the POST waits for the earlier ones (which wait up to 4 s for the backend to see the text in the
  // conversation), so the texts reach the conversation in order. A send made while an earlier one was in flight used
  // to be dropped with the input already cleared, and the text was lost.
  const sendChainRef = useRef({})
  // The attachments an earlier send of the tab is still carrying (= cleared only when its upload ends): a later send
  // made meanwhile does not send them again.
  const carriedFilesRef = useRef({})

  // targetSid = 送り先のタブ (= 省くと今見ているタブ)。 声の会話は、 見ているタブが変わっても 🔊 のタブへ送る
  // (= features/voice/voice.js の setVoiceSender)。
  // `answersChoice`: the text is the person's answer to a question on the tab's screen, which the backend lets through
  // while it keeps other texts for the window.
  // `voice`: how the words were put in by voice (`conversation` = a spoken turn, which stops the running turn; `input`
  // = a draft filled by voice), absent for typed words.
  const sendMessage = useCallback(async (textOverride, targetSid, { answersChoice = false, voice } = {}) => {
    const to = targetSid || sid
    if (!to) return
    const earlier = sendChainRef.current[to] || Promise.resolve()
    let release
    const done = new Promise(resolve => { release = resolve })
    sendChainRef.current[to] = earlier.then(() => done)
    let carrying = []
    try {
    // ChatInput が内部 state で打鍵を抱えるようになったので、 送信時には override (= 直近の
    // localText) を優先する。 タブ切替で flush 済の draft を後追い送信するケース等は引数なしで
    // 呼ばれて従来通り input dict を読む。
    const text = (typeof textOverride === 'string' ? textOverride : (input[to] || '')).trim()
    const carried = carriedFilesRef.current[to] || []
    const files = (attachments[to] || []).filter(f => !carried.includes(f))
    if (!text && files.length === 0) return
    if (files.length > 0) {
      carrying = files
      carriedFilesRef.current[to] = [...carried, ...files]
    }
    // 2026-07-02: 連続送信 (queue mode) 対応で loading 中 alert block を撤去。 busy 中でも POST
    // を通す。 tmux は keystroke を Claude の入力欄に積んで、 Claude Code v2 の queue mode が
    // 現 turn 完了後に順次処理する。 PWA 側に queue state 管理は持たない。
    // 印 (= `[voice]` `[aloud]`) は backend が付ける (= backend/terminal/routes.py の pty_send_from_person)。 楽観 bubble は印の無い文で出し、 確定の時に記録の文 (= 印つき) へ置き換わる (= 照合は
    // send_id。 文だけで照合する時は印を外して比べる。 reconcileUserMessage.js)。
    setInput(prev => ({ ...prev, [to]: '' }))
    setLoading(prev => ({ ...prev, [to]: true }))
    optimisticRef.current[to] = { want: 'busy', startedAt: Date.now() }
    // 送信 1 単位の identity (= Idempotency-Key ヘッダで backend へ送る + 楽観 bubble に焼く +
    // SSE `user_message` event との厳密対応付け)。 全経路で 1 identity で串刺し、 局所
    // ヒューリスティック (時間窓 idempotency / 近傍 optimistic pop) から identity 経路に格上げ。
    const send_id = generateId()
    // 楽観 bubble の id は固定して保持。 HTTP fail 経路が同じ bubble を狙い撃ちで sendFailed
    // 化 / pop できるようにする (= reconcileUserMessage 側で confirm 時に id を popped から
    // 継承する設計と整合)。
    const optimisticUserId = generateId()
    // emptyAgent id を updater 外で確定する (= React updater pure 契約の回復)。 updater 内で
    // generateId() を呼ぶと concurrent mode / StrictMode の updater 再 invoke で毎回別 id が
    // 生えて「推論中…」 bubble が複製される潜在 race を根絶。
    const emptyAgentId = generateId()
    // 楽観 user bubble + 空 streaming agent bubble を即挿入。 添付があれば user bubble に
    // 表示用の imageUrls / fileNames を載せる (= MessageItem の user-block 経路で render)。
    // imageUrls は ObjectURL なのでアプリリロード後は消えるが、 当該セッション中は見える。
    setMessages(prev => {
      const cur = prev[to] || []
      // updater idempotent: 同一 send_id の楽観 bubble が既に居るなら no-op。 React updater が
      // 再 invoke されても bubble を複製しない (= 「送信」 identity で updater 冪等化)。
      if (cur.some(m => m.send_id === send_id)) return prev
      const imageUrls = files.filter(f => f.url).map(f => f.url)
      const imageRefs = files.filter(f => f.imageId).map(f => f.imageId)
      const fileNames = files.map(f => f.file.name)
      // 連続送信 (queue mode) 時、 tail が既に空 streaming agent bubble ならこれから続く turn の
      // 描画枠として再利用可、 追加しない。 追加すると 3 発連投で「推論中…」 3 個スタック →
      // turn 1 の assistant 埋め込み先が末尾になり順序破綻を招く (2026-07-02 予防)。
      const lastMsg = cur[cur.length - 1]
      const tailIsEmptyStreamingAgent = !!(
        lastMsg && lastMsg.role === 'agent' && lastMsg.streaming
        && !lastMsg.text && !lastMsg.thinking && (!lastMsg.tools || lastMsg.tools.length === 0)
      )
      const userBubble = {
        id: optimisticUserId,
        send_id,
        role: 'user',
        text,
        optimistic: true,
        // sort 用 ts は**刻印しない** (= 2026-07-27 clock domain 統一)。 端末時計を sort キーに
        // 混ぜると server ts (= jsonl 時刻) との相対順が時計ズレで狂う。 ts 無しは sortByTs の
        // carry (= 単調最大継承) が常に最新位置へ置き、 SSE 確定時に server ts が入る。
        // createdAt は staleness guard 専用 (= 古い replay event に確定させない判定、 sort 不参加)。
        createdAt: Date.now(),
        // imageUrls = ObjectURL (= 一時表示用、 リロードで失効)、
        // imageRefs = IndexedDB key (= 永続、 リロード後 AttachedImages が復元)
        imageUrls: imageUrls.length > 0 ? imageUrls : undefined,
        imageRefs: imageRefs.length > 0 ? imageRefs : undefined,
        fileNames: fileNames.length > 0 ? fileNames : undefined,
        // read back when the backend says a held message was not taken, so the draft gets its mark again
        ...(voice === 'input' ? { voiceInput: true } : {}),
      }
      // ts は**刻印しない** (= 2026-07-27 「推論中が自分の発話の上に浮く」 根治)。 user バブルは
      // server 確定時に jsonl ts へ貼り替わるが、 この placeholder は最初の assistant frame が
      // 届くまで無情報。 端末時刻を刻むと server ts (= 必ず後ろ) に負けて sort 上で user の
      // 上に浮く。 ts 無しは sortByTs の carry (= 単調最大継承) が常に最新位置へ置き、 実 frame
      // 到着時に server ts が入って正しい席に着く。 createdAt は staleness guard 専用
      // (= 古い replay で placeholder を埋めない判定、 sort には使わない)。
      const emptyAgent = { id: emptyAgentId, role: 'agent', text: '', tools: [], streaming: true, createdAt: Date.now() }
      return {
        ...prev,
        [to]: tailIsEmptyStreamingAgent
          ? [...cur, userBubble]
          : [...cur, userBubble, emptyAgent],
      }
    })
    if (to === sid) {
      if (isAtBottomRef) isAtBottomRef.current = true
      scrollToBottom()
    }
    // 配信成功判定は backend `/pty/{sid}/send` の自前 JSONL 監視 (= terminal/confirm.py
    // `_confirm_after_send`) に一本化。 ok:False (= HTTP / 添付失敗) 時のみ failBubble を発火し、
    // ok:True なら SSE 経由の reconcile を信じる (= 旧 SEND_TIMEOUT 15s timer は backend 確認と
    // 二重で session-end 直後の SSE publish race を踏むと誤発火する false positive 経路だった、
    // 2026-06-30 撤去)。
    const startedAt = Date.now()
    // why = what the send answered (path, HTTP status or error, backend reason); written with the time it took
    const failBubble = (extraInput, why) => {
      logSendFailed(to, { ...why, send_id, textLen: text.length, files: files.length, elapsedMs: Date.now() - startedAt })
      setMessages(prev => {
        const failed = failUserBubble(prev[to] || [], m => m.id === optimisticUserId)
        return failed ? { ...prev, [to]: failed.next } : prev
      })
      setLoading(prev => ({ ...prev, [to]: false }))
      optimisticRef.current[to] = null
      if (extraInput) setInput(prev => withTextPutBack(prev, to, text, voice === 'input'))
      try { onSendFailed?.(to, text) } catch { /* ignore consumer error */ }
    }
    // The backend keeps the text until the window of the tab closes: the bubble says so, and no turn is awaited.
    const holdBubble = () => {
      setMessages(prev => {
        const held = holdUserBubble(prev[to] || [], m => m.id === optimisticUserId)
        return held ? { ...prev, [to]: held } : prev
      })
      setLoading(prev => ({ ...prev, [to]: false }))
      optimisticRef.current[to] = null
    }
    await earlier
    // A message sent from the side panel of VS Code names its window. An answer to a question does not: the backend
    // leaves the window of the tab as it was for an answer.
    const ideWindowId = ideWindow()?.id
    if (files.length > 0) {
      // multipart: backend がファイルを uploads/tmp に保存して path を本文に追記して
      // tmux に送る (= claude が Read tool で読む)。
      const form = new FormData()
      form.append('text', text)
      // this door has no field for an answer, so what goes through it is always a message
      if (ideWindowId) form.append('ide_window', ideWindowId)
      if (voice) form.append('voice', voice)
      for (const item of files) {
        form.append('files', item.file)
      }
      let uploadOk = true
      let uploadErrDetail = ''
      let tries = 0
      try {
        const r = await postSend(`/pty/${encodeURIComponent(to)}/send-with-files`, {
          headers: { 'Idempotency-Key': send_id },
          body: form,
        }, { onTry: n => { tries = n } })
        if (!r || !r.ok) {
          uploadOk = false
          uploadErrDetail = `HTTP ${r?.status ?? '???'}`
          try { uploadErrDetail = translateHttpErrorDetail((await r.json())?.detail, uploadErrDetail) } catch { /* ignore parse */ }
        } else {
          // HTTP 200 でも本文が届かなかったことがある (= claude 起動中で打鍵を断られた等)。
          // status だけ見ていると成功に見えて、 送ったつもりの本文が消える。
          const body = await r.json().catch(() => null)
          if (body && body.ok === false) {
            uploadOk = false
            uploadErrDetail = translateHttpErrorDetail(
              { code: body.reason }, body.reason || '',
            )
          } else if (body?.held) {
            holdBubble()
          }
        }
      } catch (e) {
        uploadOk = false
        uploadErrDetail = e?.message || String(e)
      }
      if (uploadOk) {
        clearAttachments(to)
      } else {
        // 添付送信失敗時の UI 復旧 (= 2026-06-22 lifecycle sweep + 2026-06-24 共通化):
        // 旧実装は alert だけで楽観 user bubble + 空 streaming agent bubble + loading=true が
        // 残ったまま → 「…」 永続表示 + 送信ボタン無効化 stuck で reload しないと回復不能だった。
        // 共通 failBubble へ集約 (= 2026-06-24)。
        failBubble(true, { path: 'files', reason: uploadErrDetail, tries })
        alert(tRaw('alert.attach_failed', { detail: uploadErrDetail }))
      }
    } else {
      // 送信本文 (text + Enter): backend が JSONL に user 行が +1 されるかを最大 2s 監視 →
      // なければ 1 回自動再送 → さらに 1.5s 待つ → ok/ng を返す。 ng (= claude TUI に届かなかった)
      // 時は input に text を戻して再送可能にし、 楽観 user bubble に「届かなかった」 マークを付ける。
      let result
      let status = null
      let error = null
      let tries = 0
      try {
        const r = await postSend(`/pty/${encodeURIComponent(to)}/send`, {
          headers: { 'Content-Type': 'application/json', 'Idempotency-Key': send_id },
          body: JSON.stringify({
            text,
            enter: true,
            ...(answersChoice ? { answers_choice: true } : ideWindowId ? { ide_window: ideWindowId } : {}),
            ...(voice ? { voice } : {}),
          }),
        }, { onTry: n => { tries = n } })
        status = r ? r.status : null
        result = r ? await r.json().catch(() => ({ ok: false })) : { ok: false }
      } catch (e) {
        error = `${e?.name || 'Error'}: ${e?.message || String(e)}`
        result = { ok: false }
      }
      if (!result.ok) {
        // HTTP 即時 fail = 共通 failBubble へ集約 (= 2026-06-24)。
        // 旧来の setInput 経路は failBubble 内に内包済 (= F-36 ChatInput.localText の onSendFailed
        // callback も同関数内で呼ぶ)。
        failBubble(true, { path: 'text', status, error, reason: result.reason || null, tries })
      } else if (result.held) {
        holdBubble()
      }
    }
    } finally {
      if (carrying.length > 0) {
        carriedFilesRef.current[to] = (carriedFilesRef.current[to] || []).filter(f => !carrying.includes(f))
      }
      release()
    }
  }, [sid, input, attachments, setInput, setMessages, clearAttachments, scrollToBottom, isAtBottomRef, setLoading, onSendFailed])

  // F-16: WS 切断中に押された stopMessage を最大 N 回 / 一定 backoff で再試行する。
  // backend に HTTP POST stop fallback endpoint が無い (= overview.py で「HTTP POST 経由は
  // 廃止」 と明記) ため、 WS 復活を polling で待つしかない。 復活した瞬間に sendStopIntent
  // を再送 + onStopUnavailable を解除する形 (= partial 対応、 endpoint 追加は backend 課題)。
  const stopRetryTimerRef = useRef(null)
  const scheduleStopRetry = useCallback((targetSid) => {
    if (stopRetryTimerRef.current) clearTimeout(stopRetryTimerRef.current)
    let attempts = 0
    const tick = () => {
      stopRetryTimerRef.current = null
      attempts += 1
      if (isOnlineRef.current && sendStopIntent) {
        try { sendStopIntent(targetSid) } catch { /* ignore */ }
        return
      }
      if (attempts >= 10) return // 約 30s (= 3s * 10) で諦め、 ユーザ操作待ち
      stopRetryTimerRef.current = setTimeout(tick, 3000)
    }
    stopRetryTimerRef.current = setTimeout(tick, 3000)
  }, [sendStopIntent])

  // unmount 時にタイマー解放
  useEffect(() => () => {
    if (stopRetryTimerRef.current) clearTimeout(stopRetryTimerRef.current)
  }, [])

  const stopMessageCb = useCallback(async () => {
    if (!sid) return
    // 並行で 2 つ:
    //   (a) PTY に Esc を送る = claude TUI の中断 (= 物理停止)
    //   (b) /views/ws で Stop 意思を backend に送る = StreamState.user_stopped=true で
    //       busy 強制 false。 WS 経由で TCP 保証付き (= 旧 HTTP POST 経路の到達失敗 race を
    //       根本治療)。 全 client が overview SSE で即時に「停止」 を観測。
    // F-16: WS 切断中なら sendStopIntent は silent fail する (= useViewsWs 内で readyState !==
    // OPEN なら何もしない設計)。 全接続が落ちているならユーザに「stop 反映できなかった」 を
    // 通知 + WS 復活を待って再送するスケジュールを立てる。 (a) の PTY Esc は HTTP なので
    // online なら届くため、 物理停止だけは成功する可能性が高い。
    sendToPty(sid, { key: 'Escape' }).catch(() => {})
    sendStopIntent?.(sid)
    if (!isOnlineRef.current) {
      try { onStopUnavailable?.(sid) } catch { /* ignore consumer error */ }
      scheduleStopRetry(sid)
    }
    setLoading(prev => ({ ...prev, [sid]: false }))
    // 停止意図を楽観保持 (= want:'idle')。 backend が user_stopped→busy=false を返すまで、
    // 古い busy=true snapshot に上書きされて停止ボタンへ戻るのを防ぐ (= 1 押下で送信へ)。
    optimisticRef.current[sid] = { want: 'idle', startedAt: Date.now() }
    // 末尾の streaming bubble (= 「推論中…」 表示の元) を停止扱いに固定。
    setMessages(prev => {
      const arr = prev[sid] || []
      if (arr.length === 0) return prev
      const last = arr[arr.length - 1]
      if (!last?.streaming) return prev
      return { ...prev, [sid]: [...arr.slice(0, -1), { ...last, streaming: false }] }
    })
  }, [sid, sendToPty, sendStopIntent, setMessages, setLoading, onStopUnavailable, scheduleStopRetry])

  const sendAnswer = useCallback(async (targetSid, tool_use_id, answer, isFree = false, optionCount = 0) => {
    // AskUserQuestion の回答を tmux 経由で claude TUI に送る。
    // 回答 = turn 再開の合図なので、 送信 (sendMessage) と同じく loading を立てて
    // 送信ボタン → 停止ボタンに切り替える (= 楽観フラグも置く、 backend busy が追いつくまで保留)。
    setLoading(prev => ({ ...prev, [targetSid]: true }))
    optimisticRef.current[targetSid] = { want: 'busy', startedAt: Date.now() }
    if (isFree) {
      // 自由記述: claude TUI は選択肢リストの末尾に "Type something"(自由入力) を持つ。
      // フォーカスは先頭選択肢にあるので、 素のテキストを送ると先頭が選ばれてしまう
      // (= 自由記述が届かない原因)。 先に "Type something"(= 選択肢数+1 番) を選んで
      // 自由入力モードに入れてから、 テキスト + Enter を送る。
      const typeNum = String((optionCount || 0) + 1)
      await sendToPty(targetSid, { text: typeNum, enter: false, answers_choice: true })
      await new Promise(r => setTimeout(r, 150))
      await sendToPty(targetSid, { text: answer, enter: true, answers_choice: true })
    } else {
      await sendToPty(targetSid, { text: answer, enter: true, answers_choice: true })
    }
    setMessages(prev => {
      const cur = prev[targetSid] || []
      const msgs = cur.map(m =>
        m.askUserQuestion?.tool_use_id === tool_use_id
          ? { ...m, askUserQuestion: { ...m.askUserQuestion, answered: true, selectedAnswer: answer } }
          : m,
      )
      return { ...prev, [targetSid]: msgs }
    })
  }, [sendToPty, setMessages, setLoading])

  const endSessionCb = useCallback(async () => {
    if (!sid) return
    // セッション終了 = claude プロセスを kill + 新規 spawn する (= /clear と違って
    // プロセスメモリも完全解放、 ターミナル描画の重さ / CPU 高負荷の根本対策)。
    // 新 claude_sid に切り替わるが backend の SessionStart hook で bindings が更新されるので
    // PWA タブはそのまま続けて使える。 旧 JSONL は disk に残るので --resume で復元可能。
    try {
      const r = await apiFetch(`/sessions/${encodeURIComponent(sid)}/restart`, { method: 'POST' })
      if (!r || !r.ok) {
        // セッション終了は backend の kill + spawn 経路、 ここが落ちると claude プロセスが
        // 残ったまま UI だけ「終わったつもり」 になる事故源。 ユーザに見せる
        // (= 2026-06-22 silent-failure sweep)。
        let detail = `HTTP ${r?.status ?? '???'}`
        try { detail = translateHttpErrorDetail((await r.json())?.detail, detail) } catch { /* ignore parse */ }
        alert(tRaw('alert.end_session_failed', { detail }))
      } else {
        const result = await r.json().catch(() => null)
        // The claude runs on in the same conversation: no divider may say that it ended.
        if (result?.reason === 'tab_not_stopped') {
          alert(tRaw('alert.end_session_failed', { detail: translateHttpErrorDetail({ code: result.reason }, result.reason) }))
          return
        }
      }
    } catch (e) {
      alert(tRaw('alert.end_session_failed', { detail: e?.message || e }))
    }
    // 停止フラグを解除 (= 新プロセスで turn を再開できる状態にする)
    // UI 上のセッション区切りを messages に挿入 (= MessageItem の system/kind=session_end 経路)
    setMessages(prev => ({
      ...prev,
      [sid]: [
        ...(prev[sid] || []),
        // ts 無し (= carry が最新位置に置く。 端末時計を sort に混ぜない)
        { id: generateId(), role: 'system', kind: 'session_end' },
      ],
    }))
    // EventSource は切らない (= 2026-06-29 fix、 真因解析後)。
    //
    // 旧設計: `setTimeout(2000ms)` → setReconnectKey bump → useEffect cleanup で
    // sseTransport.handlers.size===0 → stop() で EventSource close → 再 subscribe で
    // 新 EventSource 開始、 backend が `?from=<旧 offset>` 受信 → 新 jsonl size と
    // 比較で「別 file」 判定 → 先頭 replay → 2s 間に書かれた
    // 全行 (= system init + alias + 初回応答) を **batch で 1 度に yield**。 結果、
    // chat が「最後にまとめて出る」 観測症状になっていた (= 2026-06-29 真因確定)。
    //
    // 新設計: EventSource は維持。 backend の monitor (= `monitor_all_sessions_loop`)
    // が SessionStart hook 後の `_latest_jsonl(sid)` で新 jsonl path を取得し、
    // `_tick_sid` 内の path 切替検出 (= `tstate.path != path`) で `_initialize_sid_tail`
    // を呼んで `tstate.offset = path.stat().st_size` (= 新 file の末尾) にする。
    // 過去行は意図的に skip、 以降書かれる新行のみ `_process_new_lines` →
    // `jsonl_event_broadcaster.publish` で broadcaster Queue に流れる → 既存
    // EventSource subscriber に 1 行ずつ streaming で届く。
    //
    // setReconnectKey は撤去済 (= EventSource 切断 trigger を踏まなくなるので reconnect 不要)。
  }, [sid, setMessages])

  // 常時 tail + EventSource 自動再接続なので明示 fetch は不要。 scroll だけ最新へ寄せる。
  const fetchLatest = useCallback(() => {
    scrollToBottom()
  }, [scrollToBottom])

  // チャット再取得 (= サーバ真値からの再構築)。 SSE event の取りこぼし / offset ズレで表示が
  // 実 JSONL と食い違った時の手動復旧経路。
  //
  // **先にサーバから取り、 取れた物で作り直す** (= タブを開いた時と同じ「状態は GET で取る」)。
  // 旧実装は表示を先に空にして、 SSE の流し直しが届くのを待っていた。 サーバがそのタブの記録を
  // 引けない間 (= backend 再起動の直後など) は何も流れて来ないので、 画面は空のまま戻らず、
  // 端末に保存していた履歴まで空で上書きされた (= 2026-10-06 実機)。
  // 取れなかった時は表示に触らず、 その事を伝える。
  //
  // 作り直した後は offset を破棄して繋ぎ直す (= stream 側も直近の窓を流し直させ、 以後の
  // 差分を取りこぼさない)。 他 sid の offset は保持されるので巻き添え replay は起きない。
  const refetchChatCb = useCallback(async () => {
    if (!sid) return
    const data = await fetchHistory(sid)  // null = 取れなかった (= 下で伝える)
    if (!data || data.events.length === 0) {
      alert(tRaw('alert.refetch_unavailable'))
      return
    }
    releaseOlder(sid)
    buffer.resetBuf(sid)
    setMessages(prev => ({ ...prev, [sid]: [] }))
    optimisticRef.current[sid] = null
    for (const ev of data.events) handleEventRef.current?.(sid, ev, true)
    noteRecord(sid, data)
    chatTransport.resetOffset(sid)
    chatTransport.bumpReconnect()
    scrollToBottom()
  }, [sid, setMessages, scrollToBottom]) // eslint-disable-line react-hooks/exhaustive-deps

  // W2 Phase F-4 + J-4 (= 2026-06-29): module-level endSession / stopMessage 経路 (= features/dialogs
  // 経由の onConfirm) に最新の hook closure 実装を wire する。 ChatPanel.jsx は本 hook を 1 経路
  // のみ mount するので、 single-writer 前提で wire/unwire を素朴に行う。 unmount で nullify、
  // call 側は `?.()` で no-op に。
  // Phase J-4: `_activeMountCount` で多重 mount を検知して runtime warn (= 設計違反気づき)。
  useEffect(() => {
    _activeMountCount += 1
    if (_activeMountCount > 1) {
      console.warn(
        `[useChatStream] multiple mount instances detected (count=${_activeMountCount}). ` +
        `module-level endSession/stopMessage will wire to the latest mount only; ` +
        `older instances see undefined behaviour until they unmount. ` +
        `If ChatPanel is intentionally rendered multiple times, switch _endSessionImpl/_stopMessageImpl to a ref-list.`
      )
    }
    _endSessionImpl = endSessionCb
    _stopMessageImpl = stopMessageCb
    _refetchChatImpl = refetchChatCb
    return () => {
      _activeMountCount -= 1
      if (_endSessionImpl === endSessionCb) _endSessionImpl = null
      if (_stopMessageImpl === stopMessageCb) _stopMessageImpl = null
      if (_refetchChatImpl === refetchChatCb) _refetchChatImpl = null
    }
  }, [endSessionCb, stopMessageCb, refetchChatCb])

  return {
    loading,
    setLoading,
    sendMessage,
    sendAnswer,
    stopMessage: stopMessageCb,
    fetchLatest,
    endSession: endSessionCb,
    optimisticRef,
  }
}
