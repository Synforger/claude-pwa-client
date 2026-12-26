// 入力欄 + 会話のボタン (= 声を持つタブだけ) + 送信ボタン + 停止ボタン (条件出現)。 App.jsx から切り出した
// プレゼンテーショナルコンポーネント (= 状態とハンドラは props で受ける)。
// terminal 表示中は App 側で描画しない (= activeViewMode のガードは呼び出し側)。
//
// 2026-07-02: ⋯ アクションメニューを Topbar (= TopbarMoreMenu) に物理移設。 排他 toggle を
// やめて「Send 常時表示 + Stop は showStopButton の時のみ隣接 slot に出現」 の配置に純化。
// hidden <input type="file"> と onFileSelect は ChatPanel 側に引き上げ、 添付起動は Topbar →
// ephemeral(attachmentPickerBump) → ChatPanel の疎結合経路になった。
//
// 打鍵中の text は親 App の input dict に毎打鍵書き戻さず、 ChatInput 内部 (= textRef +
// localText state) で抱える (= 1 文字打つたびに App 全体が再 render する jank を解消、
// 2026-06-04 改修)。 親への flush は (a) タブ切替 (= activeSid 変化) と (b) 送信時 のみ。
// 永続化 (localStorage) と sendMessage 経路は flush 後の input dict を参照するので、 ユーザ
// 体感では従来と同じ。 強制リロード時に未 flush の打鍵途中文字は失われる、 これは draft 保存
// しない明示挙動。
import React, { useEffect, useRef, useState } from 'react'
import { useT } from '../../i18n/t.js'
import { setDraftSource } from './draftSource.js'
import { subscribe as subscribePrefill, takePrefill } from '../../state/inputPrefill.js'
import { endComposition } from './endComposition.js'
import { useSpokenText } from './useSpokenText.js'
import { isDraftVoice, unmarkDraftVoice } from '../../state/draftVoice.js'
import { sendSwLog } from '../app-effects/swLog.js'
import { keyboardHistory } from '../app-effects/keyboardHistory.js'
import { useInputSizing } from './useInputSizing.js'
import VoiceButtons from '../voice/VoiceButtons.jsx'

// streaming flush で App が再 render しても、 ChatInput の props が参照同値なら shallow
// equal で skip させる (= 打鍵 jank 対策、 2026-06-22)。 App 側で callback を useCallback、
// 空の currentAttachments を共通 sentinel に揃えてあるので memo が効く。
function ChatInputInner({
  activeSid,
  activeSession,
  input,
  setInput,
  inputDisabled,
  showStopButton,
  onStop,
  onSend,
  currentAttachments,
  sendFailedText,
  onSendFailedConsumed,
  stopUnavailable,
  onStopRecovered,
  answerMode = false,
}) {
  const t = useT()
  // 表示は controlled、 親 input dict ではなく内部 state で更新する。
  const [localText, setLocalText] = useState('')
  // 「ここまでに親に flush 済の sid」 を覚えておき、 activeSid が切り替わった時に前タブの
  // localText を親に書き戻す (= 別タブで戻ってきても draft が残る)。
  const prevSidRef = useRef(null)
  // 親 input dict 最新値の ref。 useEffect の deps で input を持つと打鍵中に effect が走るので、
  // ref で読みつつ deps は activeSid だけにする。
  // F-37: render 中の直接代入は React の純粋 render 規約違反 (= StrictMode 二重 render や
  // 将来の concurrent 機能で挙動が壊れうる)。 input が変わった時の effect で同期する。
  const inputRef = useRef(input)
  useEffect(() => { inputRef.current = input }, [input])

  // 打ちかけの文を、 頁を離れる時の保存から読めるようにする (= 読み込み直しで消さない)。
  // 親へ毎打鍵書き戻す代わりに、 保存の側が要る時にだけ最新を読みに来る。
  const draftRef = useRef({ sid: null, text: '' })
  useEffect(() => { draftRef.current = { sid: activeSid || null, text: localText } })
  useEffect(() => {
    setDraftSource(() => draftRef.current)
    return () => setDraftSource(null)
  }, [])

  // 入力欄の大きさ: 打った分だけ伸び、 畳んだ時は 3 行、 広げた時は 6 行で止まる。 畳んだ時の上限を
  // 超えると上端に開閉のボタンが出る (= 普段は上のメッセージを読みながら打てる高さに留める)。
  const inputAreaRef = useRef(null)
  const textareaRef = useRef(null)
  // Whether a conversion of the keyboard (Japanese input) is open in the field now.
  const composingRef = useRef(false)
  const sizing = useInputSizing({ text: localText, textareaRef })
  const collapseInput = sizing.collapse

  useEffect(() => {
    const prevSid = prevSidRef.current
    if (prevSid && prevSid !== activeSid) {
      // 別タブへ移る前に、 今まで内部で持ってた打鍵途中を親 input dict に書き戻す。
      const text = localText
      setInput(prev => (prev[prevSid] === text ? prev : { ...prev, [prevSid]: text }))
    }
    // 新タブの初期値を親から取り直す。 Deck が書いておいた文 (= 「会話へ ›」の行き先の話題) は、 打ちかけの文が無い時だけ入れる
    // (= 打ちかけを上書きしない。 どちらでも預かった文は手放す)。
    const prefill = takePrefill(activeSid)
    const nextText = (activeSid ? (inputRef.current[activeSid] || '') : '') || prefill
    // 下書きが空になっていたタブに、 「声で入れた」 の印は残さない
    if (!nextText) unmarkDraftVoice(activeSid)
    if (prevSid && prevSid !== activeSid) keyboardHistory.noteTabSwitch(textareaRef.current)
    keyboardHistory.noteReplacedText('tabSwitch', textareaRef.current, nextText, composingRef.current)
    setLocalText(nextText)
    // 広げた状態は、 書いていたそのタブの物 (= 別のタブへは持ち込まない)
    collapseInput()
    prevSidRef.current = activeSid
    // localText は依存に入れない (= 打鍵のたびに effect が走るのを避ける)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeSid, setInput, collapseInput])

  // Deck が、 今開いているタブの入力欄へ文を書いておく時 (= 同じタブへ「会話へ ›」で来た時)。 打ちかけの文があれば触らない。
  useEffect(() => subscribePrefill(() => {
    if (!activeSid || textareaRef.current?.value) return
    const text = takePrefill(activeSid)
    if (text) setLocalText(text)
  }), [activeSid])

  // 入力だけの聞き取りが文字にした文を、 下書きの後ろに足す (= 変換が開いている間は、 閉じてから)
  const applySpokenLater = useSpokenText({ activeSid, textareaRef, composingRef, setText: setLocalText, setInput })

  // F-36: useChatStream から「送信失敗で text を返す」 通知を受けたら localText に戻す。
  // 親が sendFailedText を null に戻すまで 1 回だけ apply (= 同 text で連続失敗の race 回避)。
  useEffect(() => {
    if (typeof sendFailedText === 'string') {
      // Text typed since the send stays, so the field changes only when it is empty.
      if (!textareaRef.current?.value) {
        keyboardHistory.noteReplacedText('sendFailed', textareaRef.current, sendFailedText, composingRef.current)
      }
      setLocalText(prev => (prev ? prev : sendFailedText))
      onSendFailedConsumed?.()
    }
  }, [sendFailedText, onSendFailedConsumed])

  // F-16: stop が WS 切断で届かなかった時、 useChatStream が背後で復活 polling して
  // 再送を試みる。 ChatInput 側は disable + tooltip で「接続待ち」 を可視化。 復活したら
  // 親が stopUnavailable を false に戻す。
  useEffect(() => {
    if (stopUnavailable && !showStopButton) onStopRecovered?.()
  }, [stopUnavailable, showStopButton, onStopRecovered])

  const handleSend = () => {
    if (!activeSid) return
    // 送信時は textOverride を渡して App→useChatStream の sendMessage に直接届ける。
    // 同時に親 input dict もクリアして次の永続化 (= 500ms debounce) で空になる。
    const text = localText
    // A conversion still open when the text is replaced leaves the page's keyboard without candidates (WebKit).
    if (endComposition(textareaRef.current, composingRef.current)) {
      composingRef.current = false
      sendSwLog({ stage: 'keyboard:send-while-composing', name: 'chat-input' })
    }
    keyboardHistory.noteReplacedText('send', textareaRef.current, '', composingRef.current)
    const byVoice = isDraftVoice(activeSid)
    unmarkDraftVoice(activeSid)
    setLocalText('')
    setInput(prev => (prev[activeSid] ? { ...prev, [activeSid]: '' } : prev))
    collapseInput()
    if (byVoice) onSend(text, { voice: 'input' })
    else onSend(text)
  }

  // A press on the bar around the field (its buttons, the gaps between them, the frame) leaves the focus in the field: on the iPhone the focus
  // would go to the page, which closes an open conversion as kana with no candidates and lowers the keyboard. The field itself and the voice
  // buttons (the microphone, the volume slider) take the press as usual.
  // Taken at `mousedown` too: iOS Safari sends it after a prevented `pointerdown` all the same, and moves the focus there
  // (https://bugs.webkit.org/show_bug.cgi?id=313688).
  const keepFieldFocus = (event) => {
    if (event.target.closest?.('textarea, .voice-buttons')) return
    event.preventDefault()
  }

  const toggleSize = () => {
    if (sizing.expanded) sizing.collapse()
    else sizing.expand()
    // ボタンを押しても書いている途中の場所を手放さない (= 画面キーボードを出したままにする)
    textareaRef.current?.focus()
  }

  // 流れの中で占めている実高さを CSS variable に流す: FilePreviewModal の overlay が下端を
  // ChatInput 上端で止めるのに使う (= 固定 80px だと送信ボタン + safe-area で足りずプレビューが
  // 被る、 実測値で確実に避ける)。 textarea の伸び / safe-area 変化に追従するため ResizeObserver。
  // 広げた時も入力欄は流れの中に居るので、 overlay の下端も一緒に上がる。
  useEffect(() => {
    const el = inputAreaRef.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const set = () => {
      document.documentElement.style.setProperty('--chat-input-h', `${el.offsetHeight}px`)
    }
    set()
    const ro = new ResizeObserver(set)
    ro.observe(el)
    return () => { ro.disconnect() }
  }, [])

  return (
    <div
      className={`inputarea${answerMode ? ' answer-mode' : ''}`}
      ref={inputAreaRef}
      onPointerDown={keepFieldFocus}
      onMouseDown={keepFieldFocus}
    >
      {sizing.showToggle && (
        <div className="inputarea-edge">
          <button
            type="button"
            className="input-size-toggle"
            onClick={toggleSize}
            aria-expanded={sizing.expanded}
            aria-label={sizing.expanded ? t('chat.input.collapse') : t('chat.input.expand')}
            title={sizing.expanded ? t('chat.input.collapse') : t('chat.input.expand')}
            data-testid="chat-input-size-toggle"
          >
            <svg viewBox="0 0 16 10" width="10" height="6" aria-hidden="true">
              <path
                d={sizing.expanded ? 'M2 2l6 6 6-6' : 'M2 8l6-6 6 6'}
                fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
              />
            </svg>
          </button>
        </div>
      )}
      <div className="inputarea-row">
        <textarea
          ref={textareaRef}
          value={localText}
          onChange={e => {
            setLocalText(e.target.value)
            if (!e.target.value) unmarkDraftVoice(activeSid)
          }}
          onCompositionStart={() => { composingRef.current = true }}
          onCompositionEnd={() => { composingRef.current = false; applySpokenLater() }}
          onKeyDown={(e) => {
            // デスクトップ (= 物理キーボード + マウス) のみ Enter を送信に倒す。
            // モバイル (タッチ専用) は Enter = 改行のまま、 送信は明示ボタンのみ
            // (= 音声入力 / IME 変換中の暴発を避ける)。 判定は `pointer: fine` メディア
            // クエリで物理ポインタの有無を見る (UA 文字列より頑健、 iPad Magic Keyboard 等の
            // 例外ケースも自然に拾える)。 Shift+Enter / 日本語 IME 変換中は常に改行。
            if (e.key !== 'Enter') return
            if (e.shiftKey || e.nativeEvent.isComposing) return
            if (!window.matchMedia || !window.matchMedia('(pointer: fine)').matches) return
            if (inputDisabled || !activeSid) return
            e.preventDefault()
            handleSend()
          }}
          placeholder={
            !activeSession ? t('chat.input.placeholder_no_session')
              // 未回答の AskUserQuestion がある間は「この欄がそのまま回答になる」 誘導に切替
              // (= Type something 選択後は banner が消えるので、 誘導は入力欄自身に出す)
              : answerMode ? t('chat.input.answer_placeholder')
              : t('chat.input.placeholder')
          }
          rows={2}
          disabled={inputDisabled}
          data-testid="chat-input"
        />
        {/* 声のボタン (= 🎙 と 🔊) は声を持つ agent のタブにだけ出る。 聞き取った文は、 打っている途中の文に触れずに送る。 */}
        <VoiceButtons sid={activeSid} />
        <div className="buttons">
          <button
            onClick={handleSend}
            disabled={!activeSession || (!localText.trim() && currentAttachments.length === 0)}
            className="send"
            aria-label={t('chat.send')}
            data-testid="chat-send-button"
          >
            {t('chat.send')}
          </button>
          {/* 停止ボタンは常時配置、 現在の推論を止められない状態 (= !showStopButton) では disabled。
              消えて再登場すると位置ズレでユーザが押し損ねる懸念があるため、 常時同じ場所に固定。 */}
          <button
            onClick={onStop}
            disabled={!showStopButton || stopUnavailable}
            title={stopUnavailable ? t('chat.stop_pending') : t('chat.stop')}
            className={`stop ${stopUnavailable ? 'pending' : ''}`}
            aria-label={t('chat.stop')}
            data-testid="chat-stop-button"
          >■</button>
        </div>
      </div>
    </div>
  )
}

const ChatInput = React.memo(ChatInputInner)
export default ChatInput
