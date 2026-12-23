// chat 経路の自己完結 owner (= W2 Phase F-1)。 旧 AppShell.jsx に詰まっていた chat slice 群
// (= useChatStorage / useChatStream / useAttachments / useAutoScroll / useViewsWs + 派生 hook +
// handler + JSX) を物理移送、 ロジック改変ゼロ。 ChatPanel が mount/unmount すると chat 状態
// (= messages / input / loading 等) が失われるため、 AppShell は viewMode に関わらず本 component
// を常時 mount し、 表示制御は内部 hidden ラッパで display:none する (= 旧 AppShell の chat 領域
// inline style と同等)。
//
// AppShell 側からの遷移ロジックで触れる必要のあるもの (= confirmDelete dialog + handleDeleteSession)
// は AppShell に残置 (= drawer から開く dialog が terminal 表示時にも見える必要があるため、 hidden な
// ChatPanel 配下に置けない)。 詳細は AppShell.jsx 末尾の F-1 注釈参照。
import { useEffect, useRef, useMemo, useCallback, useState, useSyncExternalStore } from 'react'
import { openLinkedPath } from '../features/file-preview/openPath.js'
import { ReplyTabContext } from '../features/chat/writtenPath.js'
import {
  subscribe as subscribeUi,
  getSnapshot as getUiSnapshot,
  setOverlay,
} from '../state/ui.js'
import {
  subscribe as subscribeEphemeral,
  getSnapshot as getEphemeralSnapshot,
  setSendFailedText as storeSetSendFailedText,
  setStopUnavailableSid as storeSetStopUnavailableSid,
} from '../state/ephemeral.js'
import { apiFetch } from '../_common/api.js'
import { useSessions } from '../features/session-drawer/useSessions.js'
import { useSessionsOverview } from '../features/session-drawer/useSessionsOverview.js'
import { useSessionActivity } from '../features/session-drawer/useSessionActivity.js'
import { useViewsWs } from '../features/session-drawer/useViewsWs.js'
import { useChatStorage } from '../features/chat/useChatStorage.js'
import { useAutoScroll } from '../features/chat/useAutoScroll.js'
import { useChatStream } from '../features/chat/useChatStream.js'
import { useAttachments } from '../features/attachments/useAttachments.js'
import { gcImages } from '../features/attachments/imageStore.js'
import { DISPLAY_LIMIT } from '../_common/displayLimit.js'
import { useStatus } from '../features/status-bar/useStatus.js'
import { useSessionBadges } from '../features/push-notify/useSessionBadges.js'
import { setBadge } from '../features/push-notify/badge.js'
import ActivityBar from '../features/tasks/ActivityBar.jsx'
import { PromptStateBanner } from '../features/status-bar/PromptStateBanner.jsx'
import ChatInput from '../features/chat/ChatInput.jsx'
import { setVoiceSender, adoptAppCall } from '../features/voice/index.js'
import MessageList from '../features/chat/MessageList.jsx'
import { sortByTs } from '../features/chat/sortByTs.js'
import { useReadingBack } from '../features/chat/useReadingBack.js'
import AttachmentsBar from '../features/chat/AttachmentsBar.jsx'
import IdePlaceChip from '../features/ide/IdePlaceChip.jsx'
import PlanApprovalBubble from '../features/plan-approval/PlanApprovalBubble.jsx'
import PermissionWindowDialog from '../features/permission-window/PermissionWindowDialog.jsx'
import { usePageOpen } from './usePageOpen.js'
import { isApiTab } from '../_common/apiTab.js'
import { useT } from '../i18n/t.js'

// 起動時の初回 GC 遅延 (= localStorage 復元 + 初期 fetch の messages 確定を待つ)。
const IMAGE_GC_INITIAL_MS = 5000

// The image ids the IndexedDB GC must keep: those of every message, and those waiting in an attachment bar to be
// sent (held by no message yet, but not orphans).
function collectActiveImageIds(msgDict, attachmentDict) {
  const active = new Set()
  for (const sid of Object.keys(msgDict)) {
    for (const m of msgDict[sid] || []) {
      if (m.imageRefs && Array.isArray(m.imageRefs)) {
        for (const id of m.imageRefs) active.add(id)
      }
    }
  }
  for (const sid of Object.keys(attachmentDict || {})) {
    for (const item of attachmentDict[sid] || []) {
      if (item.imageId) active.add(item.imageId)
    }
  }
  return active
}

// ChatInput.currentAttachments の安定 sentinel。 attachments[sid] が空の時に毎 render で
// 新しい `[]` を作ると ChatInput が memo を抜けるので、 共通参照を返す。
const EMPTY_ARR = []

// The key a message is known by in the list: its id, else its uuid.
export function messageKey(message) {
  return message?.id ?? message?.uuid ?? null
}

// Where the chat window starts in `ordered` (= the messages in the order they are drawn). At the bottom
// (`frozenFirstKey` null) it is the last `limit` messages. While the user reads above the bottom the window is
// frozen so that what is being read does not shift: it starts at the message that was its first when it froze,
// wherever that message is now, and so only grows toward the newest. The conversation is held at MAX_MESSAGES
// (clampMessages.js), so a message is dropped off the top as new ones come: remembering the message and not its
// number keeps the start on the same bubble. When that message itself has been dropped the window starts at the
// oldest one that is left. Pure, for the contract test.
export function displayWindowStart(ordered, frozenFirstKey, limit = DISPLAY_LIMIT) {
  const tail = Math.max(0, ordered.length - limit)
  if (frozenFirstKey === null || frozenFirstKey === undefined) return tail
  const at = ordered.findIndex(message => messageKey(message) === frozenFirstKey)
  if (at < 0) return 0
  return Math.min(at, tail)
}

export default function ChatPanel({ sid }) {
  const ui = useSyncExternalStore(subscribeUi, getUiSnapshot)
  const { sessions, setActiveId, forkSession } = useSessions()

  const activeSession = useMemo(
    () => sessions.find(s => s.id === sid) || null,
    [sessions, sid],
  )
  const activeSid = activeSession?.id || null
  const t = useT()
  // An API tab (no Claude Code behind it, `backend/api_tabs/`) is only shown: no input, no terminal, no stop, no
  // attachments, no fork, no plan approval. Its conversation is drawn as any other.
  const isApi = isApiTab(activeSession)

  // タブごとの表示モード ('chat' | 'terminal')。 hidden ラッパは viewMode 派生で gate する。 API のタブに端末は無い。
  const activeViewMode = useMemo(
    () => (activeSid && !isApi ? (ui.viewModes[activeSid] || 'chat') : 'chat'),
    [activeSid, isApi, ui.viewModes],
  )
  const hidden = activeViewMode === 'terminal'
  // 頁として開く拡張か Deck の画面が出ている間、 メッセージの一覧はその場所を譲る (= 入力欄は残る)。 一覧と自動
  // スクロールには 'chat' でも 'terminal' でもない表示として渡す (= 閉じた時は、 端末から戻った時と
  // 同じ経路で最新へ寄せ直される)。
  const pageOpen = usePageOpen()
  const listMode = pageOpen ? 'page' : activeViewMode

  const { messages, setMessages, input, setInput } = useChatStorage(sessions)
  const { attachments, fileInputRef, handleFileSelect, removeAttachment, clearAttachments } = useAttachments(activeSession)
  const status = useStatus(activeSession)
  const {
    scrollerDomRef,
    isAtBottomRef,
    showScrollBtn,
    hasNew,
    scrollToBottom,
    holdPosition,
    onScroll,
  } = useAutoScroll({ messages, activeSession, viewMode: listMode })
  // 「今この sid を見てる」 + Stop 意思を WebSocket で backend に通知。
  const { sendStopIntent } = useViewsWs(activeSid)
  // F-36: 送信失敗時に localText を ChatInput 内部 state に戻すための buffer。
  // F-16: stop が WS 切断で届かない時の UI 通知用 flag。
  // Phase J-12 (= 2026-06-29): 旧 useState を state/ephemeral.js singleton に統合
  // (= audit B sweep)。 write は active sid 限定 / consume で null クリア (one-shot)、
  // semantics は旧来通り。 ChatPanel は always-mount で 1 instance なので singleton で安全。
  const ephem = useSyncExternalStore(subscribeEphemeral, getEphemeralSnapshot)
  const sendFailedText = ephem.sendFailedText
  const stopUnavailableSid = ephem.stopUnavailableSid
  // W2 Phase F-4 残 (= 2026-06-29): endSession / stopMessage は features/dialogs/ConfirmEndDialog +
  // ConfirmStopDialog が useChatStream の module-level export 経由で直接呼ぶ経路に移行済。 ChatPanel
  // 内では参照しないので destructure しない (= 同 hook の mount で module-level impl が wire される)。
  const { loading, setLoading, sendMessage, fetchLatest, optimisticRef } = useChatStream({
    activeSession,
    setMessages,
    input, setInput,
    attachments, clearAttachments,
    scrollToBottom, isAtBottomRef,
    sendStopIntent,
    onSendFailed: (s2, text) => { if (s2 === activeSid) storeSetSendFailedText(text) },
    onStopUnavailable: (s2) => storeSetStopUnavailableSid(s2),
  })
  // loading (= 停止ボタンの真値) の唯一のソース。 backend 権威 busy を 1 本の SSE で受け、
  // 全タブの停止/送信ボタン + 青丸/赤丸を駆動する (= dual-driver 排除、 単一権威)。
  const overviewPayloadRef = useRef(null)
  useSessionsOverview({ setLoading, optimisticRef, onPayloadRef: overviewPayloadRef })

  // session 活動時刻の追跡 (= sessionActivity を state/sessions.js store に書込む副作用)。
  useSessionActivity(messages, sessions)

  // planOpen は state/ui.js.overlays.planOpen に統合 (= W2 Phase F-1、 旧 AppShell の useState 退役、
  // topbar の 📑 ボタンが setOverlay('planOpen', true) で開き、 ChatPanel が auto-close を担う)。
  // pending_plan が消えたら自動でダイアログも閉じる (= 承認後に手動で X するのを省く)。
  useEffect(() => {
    if (!status?.pending_plan && ui.overlays.planOpen) setOverlay('planOpen', false)
  }, [status?.pending_plan, ui.overlays.planOpen])

  // The permission window's dialog closes by itself when the window is gone, as the plan's does.
  useEffect(() => {
    if (!status?.pending_permission && ui.overlays.permissionOpen) setOverlay('permissionOpen', false)
  }, [status?.pending_permission, ui.overlays.permissionOpen])

  // Topbar ⋯ メニューの「ファイル添付」 が bump した時 hidden <input type="file"> を発火する。
  // Topbar は fileInputRef を持たない (= 疎結合)、 ephemeral の counter 変化を検知して click。
  const attachmentPickerBump = ephem.attachmentPickerBump
  const prevAttachmentPickerBumpRef = useRef(attachmentPickerBump)
  useEffect(() => {
    if (prevAttachmentPickerBumpRef.current !== attachmentPickerBump) {
      prevAttachmentPickerBumpRef.current = attachmentPickerBump
      fileInputRef.current?.click()
    }
  }, [attachmentPickerBump, fileInputRef])

  // backend 再起動検知: status.backend_start_time が変化したら backend が再起動された
  // (= LaunchAgent KeepAlive で自動復活 or 手動 kickstart)。 中断された turn が
  // 「永遠に推論中」 のまま見えないように、 全 session の最後の streaming bubble を
  // 強制的に停止扱いに固定 + loading state を全 reset する。
  const lastBackendStartRef = useRef(null)
  useEffect(() => {
    if (!status?.backend_start_time) return
    const prev = lastBackendStartRef.current
    lastBackendStartRef.current = status.backend_start_time
    const sameAsLast = prev === status.backend_start_time
    if (sameAsLast) return
    if (prev !== null) {
      setLoading({})
      optimisticRef.current = {}
      setMessages(p => {
        const next = {}
        for (const sidKey of Object.keys(p)) {
          const arr = p[sidKey] || []
          if (arr.length === 0) { next[sidKey] = arr; continue }
          const last = arr[arr.length - 1]
          if (last?.streaming) {
            next[sidKey] = [...arr.slice(0, -1), { ...last, streaming: false }]
          } else {
            next[sidKey] = arr
          }
        }
        return next
      })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status?.backend_start_time, setLoading, setMessages])

  // F-01 (= 2026-06-21): dep を `messages` (= 全 sid 入り dict) → `activeMsgs` (= activeSid の
  // slice) に絞り、 他 sid の flush で displayMessages が recompute されないようにする。
  const activeMsgs = activeSid ? (messages[activeSid] || null) : null
  // 未回答の AskUserQuestion がある間、 チャット入力欄を「回答モード」 表示に切り替える
  // (= Type something 選択後は選択肢 banner が消えるので、 誘導は入力欄の placeholder で出す)。
  const answerMode = !!activeMsgs?.some(m => m.askUserQuestion && !m.askUserQuestion.answered)

  // 停止ボタンの表示判定 = backend 権威 loading の派生 (= 旧 AppShell)。
  // pending_plan (= ExitPlanMode 承認待ち) も止められる状態として拾う (2026-07-02)。
  // 質問待ちは Phase 2 (= 2026-07-06) 以降 status.pending_question でなく SSE 由来の
  // messages (= answerMode) で判定する。
  const showStopButton = !!(
    activeSid
    && (loading[activeSid] || answerMode || status?.pending_plan)
  )

  // SW からの「push-received」 メッセージで即座に fetchLatest を発火させる。
  useEffect(() => {
    if (!('serviceWorker' in navigator)) return
    const onMessage = (event) => {
      const d = event.data
      if (d?.type === 'push-received') {
        fetchLatest()
      } else if (d?.type === 'open-session' && d.sid) {
        setActiveId(d.sid)
      }
    }
    navigator.serviceWorker.addEventListener('message', onMessage)
    return () => navigator.serviceWorker.removeEventListener('message', onMessage)
  }, [fetchLatest, setActiveId])

  const handleOpenPath = useCallback((path) => openLinkedPath(path), [])

  const handleStopClick = useCallback(() => setOverlay('confirmStop', true), [])
  // `voice` = 入力だけの聞き取りで文を足した下書きの送信 (= 'input')
  const handleSendClick = useCallback(
    (text, { voice } = {}) => sendMessage(text, undefined, { answersChoice: answerMode, voice }),
    [sendMessage, answerMode],
  )
  // 声の会話が聞き取った文の送り先 (= 🔊 のタブ。 見ているタブが変わっても、 そのタブへ送る)。
  const sendRef = useRef(sendMessage)
  useEffect(() => { sendRef.current = sendMessage }, [sendMessage])
  useEffect(() => {
    setVoiceSender((voiceSid, text) => sendRef.current(text, voiceSid, { voice: 'conversation' }))
    // 通話の途中で画面が読み込み直された時は、 app が持っている通話を引き取る
    adoptAppCall()
    return () => setVoiceSender(null)
  }, [])
  const handleSendFailedConsumed = useCallback(() => storeSetSendFailedText(null), [])
  const handleStopRecovered = useCallback(() => storeSetStopUnavailableSid(null), [])

  const handleFork = useCallback((uuid) => {
    if (!activeSid) return
    forkSession(activeSid, uuid)
  }, [activeSid, forkSession])

  const sids = useMemo(() => sessions.map(s => s.id), [sessions])
  const currentAttachments = (activeSid && attachments[activeSid]) || EMPTY_ARR

  const { unreadCount, onOverviewPayload } = useSessionBadges({ sids, activeSid, messages, loading })
  useEffect(() => { overviewPayloadRef.current = onOverviewPayload }, [onOverviewPayload])

  useEffect(() => {
    setBadge(unreadCount)
  }, [unreadCount])

  // 過去閲覧中 (= ↓ボタンが出ている = 底に居ない) は表示 window の先頭を凍結する。
  // 凍結しないと、 新着で総数が DISPLAY_LIMIT を超えた瞬間に slice(-LIMIT) の先頭 (= 今
  // 読んでいる上方) の DOM が削られて表示位置が上にジャンプする。 底へ戻ったら解除して
  // 通常の末尾 window に収束 (= 凍結中に伸びた DOM も回収)。
  // What is remembered is the key of the window's first message (displayWindowStart), not its number.
  const scrolledUp = ui.scroll.showScrollBtn
  const [frozenFirstKey, setFrozenFirstKey] = useState(null)
  useEffect(() => {
    if (!activeSid || !scrolledUp) {
      setFrozenFirstKey(null)
      return
    }
    // Fixed at the first change only (= later messages do not move it); the updater does not look at the list again.
    setFrozenFirstKey(prev => {
      if (prev !== null) return prev
      const ordered = sortByTs(activeMsgs || [])
      return messageKey(ordered[displayWindowStart(ordered, null)])
    })
  }, [activeSid, scrolledUp, activeMsgs])

  const displayMessages = useMemo(() => {
    if (!activeSid) return []
    // **window を切る前に時系列へ整える** (= 2026-07-27 中抜け根治)。
    // messages 配列は末尾 append で溜まるので配列位置 ≠ 時系列。 特に「cache 復元 (= 直近の
    // 会話) が先頭 → GET 履歴取り込みで古い行が末尾に積まれる」 形になるため、 配列位置で
    // 末尾 DISPLAY_LIMIT 件を採ると、 位置の先頭に居る**新しい** cache 由来メッセージが
    // 窓外に落ちて画面から消える (= 実機報告「更新すると履歴が中抜けする」「最新が反映
    // されない」 の直接原因。 state には居るのに描画されない、 を実機で確認)。
    // ソートしてから採れば「時間の最新 N 件」 になり、 中抜けが原理的に起きない。
    const allMsgs = sortByTs(activeMsgs || [])
    const start = displayWindowStart(allMsgs, scrolledUp ? frozenFirstKey : null)
    const msgs = start > 0 ? allMsgs.slice(start) : allMsgs
    // Phase 2 (= 2026-07-06): 旧 pending_question 合成 bubble は退役。 質問の真値は
    // SSE `ask_user_question` event → messages の askUserQuestion field、 ライブ回答 UI は
    // prompt detector banner。 「回答待ちで loading placeholder を出さない」 は answerMode で判定。
    // 「もう画面に進行中の bubble が居るか」 は **末尾 1 件だけ**で判定する。 配列の
    // どこかに streaming が居るか、 で見ると必ず true になってしまう: tool を呼んだ
    // assistant message の stop_reason は tool_use で、 backend はその行に result event を
    // 出さないので中間 bubble の flag は永久に落ちない。 その結果この placeholder は
    // 一度ツールを使った会話では二度と出なくなっていた。
    const liveTail = !!msgs[msgs.length - 1]?.streaming
    return (loading[activeSid] && !liveTail && !answerMode)
      ? [...msgs, { id: '__loading__', role: '__loading__' }]
      : msgs
  }, [activeMsgs, loading, activeSid, answerMode, scrolledUp, frozenFirstKey])

  // Reading back past the top of the list.
  const { noteScroll } = useReadingBack({
    sid: activeSid, messages: activeMsgs, setMessages, shown: displayMessages, scrolledUp,
    frozenFirstKey, setFrozenFirstKey, windowStart: displayWindowStart, keyOf: messageKey,
    scrollerDomRef, holdPosition,
  })

  // W2 Phase F-4 残 (= 2026-06-29): handleEndSession は features/dialogs/ConfirmEndDialog.jsx に
  // 物理移送、 ChatPanel からは参照ゼロ化。 confirmEnd / confirmStop ダイアログ本体も同様に
  // OverlayHost 経由 render へ移行 (= 末尾 ConfirmDialog 2 件退役)。

  // IndexedDB 画像の orphan GC: 起動時 1 回 + セッション削除トリガで増分掃除。
  // dep は [] でよい (= 起動時 1 回しか走らせない、 起動から 5 秒待って messages 確定後に実行)。
  const messagesRefForGc = useRef(messages)
  useEffect(() => { messagesRefForGc.current = messages }, [messages])
  const attachmentsRefForGc = useRef(attachments)
  useEffect(() => { attachmentsRefForGc.current = attachments }, [attachments])
  useEffect(() => {
    const id = setTimeout(() => {
      gcImages([...collectActiveImageIds(messagesRefForGc.current, attachmentsRefForGc.current)]).catch(() => {})
    }, IMAGE_GC_INITIAL_MS)
    return () => clearTimeout(id)
  }, [])

  // 入力欄は active session が無い時だけ disabled。
  const inputDisabled = !activeSid

  return (
    <div
      className="cpc-chat-panel"
      data-sid={activeSid || ''}
      style={hidden ? { display: 'none' } : { display: 'contents' }}
    >

      {/* メッセージ一覧 + ↓ 最新へ。 旧 AppShell の `<div className="messages-container">` 配下を
        F-1 で features/chat/MessageList.jsx に移送 (= ロジック改変ゼロ)。 messages-container CSS
        class は drop (= App.css に該当 rule 無し、 layout 影響なし)。 */}
      <ReplyTabContext.Provider value={activeSid}>
        <MessageList
          scrollerDomRef={scrollerDomRef}
          onScroll={onScroll}
          viewMode={listMode}
          displayMessages={displayMessages}
          onOpenFile={handleOpenPath}
          onFork={activeSid && !isApi ? handleFork : null}
          showScrollBtn={showScrollBtn}
          hasNew={hasNew}
          scrollToBottom={scrollToBottom}
          onTopChange={noteScroll}
        />
      </ReplyTabContext.Provider>

      <AttachmentsBar
        activeSid={activeSid}
        currentAttachments={currentAttachments}
        removeAttachment={removeAttachment}
      />

      {/* tmux pane 入力待ち banner (= 2026-07-05 StatusBar chip から移設)。 待ち系
          state の時だけ出現、 excerpt + quick-reply button を入力欄の直上に出す。 */}
      {/* A permission window is answered through its dialog, which shows the whole input: no quick replies for it. */}
      <PromptStateBanner sid={isApi || status?.pending_permission ? null : activeSid} />

      <ActivityBar status={isApi ? null : status} />

      {/* ChatInput は常時 mount。 terminal view では CSS hide で消すだけにする
          (= 2026-06-22)。 旧実装は条件レンダで unmount していたので、 chat → terminal →
          chat と戻ると ChatInput 内部 state (= localText) が消えて書きかけが失われていた。 */}
      {isApi ? (
        <div className="api-tab-note" role="note" data-testid="api-tab-readonly">{t('chat.api_tab_readonly')}</div>
      ) : (
      <div style={{ display: activeViewMode === 'terminal' ? 'none' : undefined }}>
        {/* 2026-07-02: ⋯ メニュー Topbar 移設で、 hidden <input type="file"> を ChatPanel に
            引き上げ。 添付起動は Topbar → ephemeral(attachmentPickerBump) → ChatPanel effect が
            fileInputRef.click() を発火する経路 (= ChatInput が picker を知らずに済む疎結合)。 */}
        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/gif,image/webp,text/*,.py,.js,.ts,.jsx,.tsx,.md,.json,.css,.html,.yaml,.yml,.toml,.sh"
          multiple
          style={{ display: 'none' }}
          onChange={handleFileSelect}
        />
        {/* VS Code の横の欄で開いた時だけ、 エディタで見ている場所を入力欄のすぐ上に出す */}
        <IdePlaceChip />
        <ChatInput
          activeSid={activeSid}
          activeSession={activeSession}
          input={input}
          setInput={setInput}
          inputDisabled={inputDisabled}
          showStopButton={showStopButton}
          onStop={handleStopClick}
          onSend={handleSendClick}
          currentAttachments={currentAttachments}
          sendFailedText={sendFailedText}
          onSendFailedConsumed={handleSendFailedConsumed}
          stopUnavailable={stopUnavailableSid === activeSid}
          onStopRecovered={handleStopRecovered}
          answerMode={answerMode}
        />
      </div>
      )}

      {/* ExitPlanMode 承認プロンプト。 topbar の 📑 ボタンタップで開く明示 open 制御
          (= setOverlay('planOpen', true))。 pending_plan が消えたら ChatPanel 内 effect が
          自動 close。 */}
      {ui.overlays.planOpen && !isApi && status?.pending_plan && (
        <PlanApprovalBubble
          pendingPlan={status.pending_plan}
          onClose={() => setOverlay('planOpen', false)}
          onChoose={async (key) => {
            if (!activeSid) return
            await apiFetch(`/pty/${encodeURIComponent(activeSid)}/send`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ text: key, enter: true, answers_choice: true }),
            }).catch(() => {})
            setOverlay('planOpen', false)
          }}
        />
      )}

      {/* Claude Code の承認の窓。 topbar の 🔐 ボタンで開き、 窓が消えたら上の effect が閉じる。 */}
      {ui.overlays.permissionOpen && !isApi && status?.pending_permission && (
        <PermissionWindowDialog
          sid={activeSid}
          pending={status.pending_permission}
          onClose={() => setOverlay('permissionOpen', false)}
        />
      )}

      {/* W2 Phase F-4 残 (= 2026-06-29): confirmEnd / confirmStop ダイアログは
          features/dialogs/ConfirmEndDialog.jsx + ConfirmStopDialog.jsx + OverlayHost 経由
          に物理移送、 ChatPanel からは render ゼロ。 useChatStream の module-level export
          (= endSession / stopMessage) を hook mount 時に wire することで、 dialog 側から直呼出可能。 */}
    </div>
  )
}
