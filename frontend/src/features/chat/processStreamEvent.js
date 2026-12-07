import { generateId } from '../../_common/id.js'
import { formatTool } from '../../_common/format.js'
import { stripToolResultImages, capToolResultText } from '../../_common/toolResult.js'
import { TOOL_RESULT_PREVIEW_CHARS } from '../../_common/constants.js'
import { getEntry as getMessageEntry } from '../../core/messageRegistry.js'
import { ingestPromptStateEvent } from '../../state/promptState.js'
import { earlierPos } from './messagePos.js'

// SSE イベント (1 行 JSON) を受け取って、buffer / messages state に反映する純粋関数。
// 副作用は deps 経由で渡された setter / ref で行う (テスト時に差し替え可能)。
//
// 第 2 引数 `sid` = session_id (UI 上のタブ ID)。
//
// 扱うイベント種別:
//   system / compact_boundary — 会話圧縮の系統バナー
//   result              — ターン完了 meta 埋め込み
//   ask_user_question   — AskUserQuestion バブル
//   user (tool_result)  — 既存 tool_use に結果を紐付ける
//   assistant           — text / thinking / tool_use → buffer に積む

// 共通 system message append helper (= F-04 / F-05)。
//
// 旧実装は 6 ブロック (compact / api_error / hook_error / system_note / attachment / task) で
// `cancelAndFlush → uuid 既知判定 → setMessages` のパターンを手書き重複していた。 ここに集約。
//
// The number of messages a conversation keeps is held at one place, where `useChatStorage` hands out
// `setMessages` (= clampMessages.js), so an append here does not cut.
// AskUserQuestion の tool_result から回答本文だけを抜く。 harness は回答を
// `Your questions have been answered: "<質問全文>"="<回答>". You can now continue ...`
// の包装で返すため、 生のまま selectedAnswer に入れると chat の Q&A ログに質問が
// 二重再掲されて散らかる (= 2026-07-06 実機 feedback)。 包装が見つからない形式は
// そのまま返す (= 後方互換 + 将来の形式変更に安全側)。
export function extractAskAnswer(raw) {
  if (typeof raw !== 'string' || !raw) return null
  let s = raw.trim().replace(/\.?\s*You can now continue with these answers in mind\.?\s*$/, '')
  const idx = s.lastIndexOf('"="')
  if (idx === -1) return raw
  const ans = s.slice(idx + 3).replace(/"\s*\.?\s*$/, '').trim()
  return ans || raw
}


function appendSystemMessage(setMessages, sid, kind, extra) {
  setMessages(prev => {
    const arr = prev[sid] || []
    const uuid = extra.uuid || null
    if (uuid && arr.some(m => m.role === 'system' && m.kind === kind && m.uuid === uuid)) {
      return prev
    }
    // ts は必ず持たせる (= 2026-07-27)。 表示は ts で時系列ソートしてから末尾
    // DISPLAY_LIMIT 件を採るので、 ts 無しの bubble は直前要素の実効キーを継ぎ、 配列順が
    // 時系列とズレている場面 (= 履歴 replay 直後) で過去に沈んで表示窓の外へ落ちうる。
    // backend が ts を載せない system 系 event (= compact / api_error / hook_error /
    // system_note / attachment) は、 **配列上の直前 message の ts を継ぐ**。 live でも
    // replay でも直前 = 時系列上の隣なので、 これが最も正しい位置になる。
    const prevTs = (() => {
      for (let i = arr.length - 1; i >= 0; i--) {
        if (typeof arr[i]?.ts === 'number') return arr[i].ts
      }
      return null
    })()
    // fallback は「直前 message の server ts」 まで。 端末 Date.now() は使わない (= clock
    // domain 統一、 sort キーは server 時刻のみ)。 どちらも無ければ ts 無し = sortByTs の
    // carry が最新位置に置く。
    const ts = typeof extra.ts === 'number' ? extra.ts : prevTs
    const msg = { id: generateId(), role: 'system', kind, uuid, ...extra, ...(ts != null ? { ts } : {}) }
    return { ...prev, [sid]: [...arr, msg] }
  })
}

export function processStreamEvent(deps, sid, event) {
  const {
    setMessages,
    cancelAndFlush,
    scheduleFlush,
    bufFor,
  } = deps

  // compact_boundary: 会話圧縮タイミング。 メタを system バブルとして差し込む。
  if (event.type === 'system' && event.subtype === 'compact_boundary') {
    cancelAndFlush(sid)
    const entry = getMessageEntry('compact')
    appendSystemMessage(setMessages, sid, 'compact', { uuid: event.uuid || null, pos: event.pos, ...entry.fromEvent(event) })
    return
  }

  // system_error: Anthropic API のエラー (= 529 overloaded / 401 / network down 等)。
  // ブラックボックス化させずに赤い inline カードで見せる (= 2026-06-12、 Fable 5 で多発)。
  if (event.type === 'system_error') {
    cancelAndFlush(sid)
    const entry = getMessageEntry('api_error')
    appendSystemMessage(setMessages, sid, 'api_error', { uuid: event.uuid || null, pos: event.pos, ...entry.fromEvent(event) })
    return
  }

  // turn_duration: 1 ターンの処理時間。 既存 MetaLine が meta.duration_ms を表示するので、
  // 直近 agent bubble (= parentUuid と uuid が一致) の meta.duration_ms に書き込む。
  // Fable 5 で result event の duration_ms が来なくなった分の代替経路。
  if (event.type === 'turn_duration') {
    const parentUuid = event.parentUuid
    const durationMs = event.durationMs
    if (typeof durationMs !== 'number') return
    setMessages(prev => {
      const cur = prev[sid] || []
      // parentUuid 指定があればそれを優先、 なければ最後の agent に当てる
      let targetIdx = -1
      if (parentUuid) {
        for (let i = cur.length - 1; i >= 0; i--) {
          if (cur[i].role === 'agent' && cur[i].uuid === parentUuid) { targetIdx = i; break }
        }
      }
      if (targetIdx < 0) {
        for (let i = cur.length - 1; i >= 0; i--) {
          if (cur[i].role === 'agent') { targetIdx = i; break }
        }
      }
      if (targetIdx < 0) return prev
      const t = cur[targetIdx]
      const meta = { ...(t.meta || {}), duration_ms: durationMs }
      if (t.meta?.duration_ms === durationMs) return prev
      const msgs = cur.slice()
      msgs[targetIdx] = { ...t, meta }
      return { ...prev, [sid]: msgs }
    })
    return
  }

  // hook_error: hooks 実行が non-blocking で失敗した記録。 黄色 inline 警告で必ず見せる
  // (= ブラックボックス NG、 backend hooks が落ちてる時は気付かないと困る)。
  if (event.type === 'hook_error') {
    cancelAndFlush(sid)
    const entry = getMessageEntry('hook_error')
    appendSystemMessage(setMessages, sid, 'hook_error', { uuid: event.uuid || null, pos: event.pos, ...entry.fromEvent(event) })
    return
  }

  // system_note: local_command (/model 等) / scheduled_task_fire (/loop wakeup) の発火記録。
  // 折りたたみで静かに記録。
  if (event.type === 'system_note') {
    cancelAndFlush(sid)
    const entry = getMessageEntry('system_note')
    appendSystemMessage(setMessages, sid, 'system_note', { uuid: event.uuid || null, pos: event.pos, ...entry.fromEvent(event) })
    return
  }

  // budget は session-level (= status payload に流れる) なので process では何もしない。
  if (event.type === 'budget') return

  // attachment: queued_command / task_reminder / skill_listing 他を折りたたみカードで表示。
  if (event.type === 'attachment') {
    cancelAndFlush(sid)
    const entry = getMessageEntry('attachment')
    appendSystemMessage(setMessages, sid, 'attachment', { uuid: event.uuid || null, pos: event.pos, ...entry.fromEvent(event) })
    return
  }

  // mode / permission_mode は session-level (= sessions_overview SSE で配信) なので
  // processStreamEvent では何もしない。 ここに来たら念のため捨てる。
  if (event.type === 'mode' || event.type === 'permission_mode') {
    return
  }

  // prompt_state: tmux pane が入力待ちに落ちた (= subprocess prompt / TUI / bypass 下の
  // 停滞) を PWA に告げる。 conversation messages には積まず、 StatusBar chip 用の
  // 独立 store に流し込む (= 表示中 tab の chip 更新)。
  if (event.type === 'prompt_state') {
    ingestPromptStateEvent({ ...event, sid })
    return
  }

  // task_notification: background task (= Monitor / バックグラウンド Bash) の完了通知。
  // user バブルでなく中央寄せの system カードとして差し込む (= 「自分が送った」 風の誤表示を解消)。
  if (event.type === 'task_notification') {
    cancelAndFlush(sid)
    const entry = getMessageEntry('task')
    appendSystemMessage(setMessages, sid, 'task', { uuid: event.uuid || null, pos: event.pos, ...entry.fromEvent(event) })
    return
  }

  // result: 直近 agent バブルに meta 埋め込み + 送信ボタン解放
  if (event.type === 'result') {
    const meta = {
      cost_usd: typeof event.total_cost_usd === 'number' ? event.total_cost_usd : null,
      num_turns: typeof event.num_turns === 'number' ? event.num_turns : null,
      duration_ms: typeof event.duration_ms === 'number' ? event.duration_ms : null,
      modelUsage: event.modelUsage || null,
      usage: event.usage || null,
      stop_reason: typeof event.stop_reason === 'string' ? event.stop_reason : null,
      is_error: !!event.is_error,
      stop_details: event.stop_details || null,
    }
    cancelAndFlush(sid)
    setMessages(prev => {
      const cur = prev[sid] || []
      // 表示は ts ソートだが配列は挿入順のまま (= GET 履歴 replay が古い行を末尾に積む) なので、
      // 「配列末尾 = 今の turn」 仮定は成立しない。 末尾が agent でないと meta を捨てて
      // streaming が落ちず「推論中が止まらない」。 streaming 中の agent を後方走査で狙い、
      // 居なければ最後の agent に落とす (= turn_duration handler と同型)。
      let targetIdx = -1
      for (let i = cur.length - 1; i >= 0; i--) {
        if (cur[i].role === 'agent' && cur[i].streaming) { targetIdx = i; break }
      }
      if (targetIdx < 0) {
        for (let i = cur.length - 1; i >= 0; i--) {
          if (cur[i].role === 'agent') { targetIdx = i; break }
        }
      }
      if (targetIdx < 0) return prev
      const msgs = [...cur]
      // turn 完了: meta 反映 + streaming flag を落とす (= tool-pending「…」 / 推論中バブルを止める)
      msgs[targetIdx] = { ...msgs[targetIdx], meta, streaming: false }
      return { ...prev, [sid]: msgs }
    })
    return
  }

  // AskUserQuestion バブル。 reconnect 時に同じ event が replay されても
  // 過去の (= 既に回答済の) AskUserQuestion を最新 agent message に上書きで
  // 復活させないよう、 全履歴で tool_use_id を検査して既知ならスキップする。
  // (旧実装は last だけ見ていたので、 回答済 → 新 agent message が来た後で
  // 同じ event が replay されると last に answered:false で graft され、
  // 「1 個前の?がアクティブに戻る / 会話タブ ? バッジが消えない」 を招いていた)
  if (event.type === 'ask_user_question') {
    const tool_use_id = event.tool_use_id
    const questions = event.input?.questions || []
    cancelAndFlush(sid)
    setMessages(prev => {
      const cur = prev[sid] || []
      // 履歴全体で同じ tool_use_id が既に存在するなら何もしない (replay 防衛)
      if (cur.some(m => m.askUserQuestion?.tool_use_id === tool_use_id)) return prev
      const msgs = [...cur]
      const last = msgs[msgs.length - 1]
      const aq = { tool_use_id, questions, answered: false, selectedAnswer: null }
      // 質問が出た時点で推論は止まり、 ユーザの回答待ちになる。 AskUserQuestion 行の
      // stop_reason は tool_use なので result event が来ず streaming が落ちない。
      // ここで明示的に streaming:false にして「推論中…」 インジケータを止める
      // (= turn は止まっているのに回り続ける誤表示を防ぐ)。
      // last が「まだ AskUserQuestion を持ってない agent message」 なら同居、
      // それ以外 (= user / 既に別の question を持ってる) は新 bubble で push
      if (last?.role === 'agent' && !last.askUserQuestion) {
        msgs[msgs.length - 1] = { ...last, askUserQuestion: aq, streaming: false }
      } else {
        msgs.push({
          id: generateId(),
          role: 'agent',
          text: '',
          tools: [],
          askUserQuestion: aq,
          streaming: false,
          pos: event.pos,
        })
      }
      return { ...prev, [sid]: msgs }
    })
    return
  }

  // user の tool_result を既存 tool_use に紐付ける
  if (event.type === 'user' && event.message?.content && !event.parent_tool_use_id) {
    const results = Array.isArray(event.message.content)
      ? event.message.content.filter(b => b?.type === 'tool_result')
      : []
    if (results.length === 0) return
    cancelAndFlush(sid)
    setMessages(prev => {
      const msgs = prev[sid] || []
      let mutated = false
      const updated = msgs.map(m => {
        // AskUserQuestion バブルへの回答が tool_result で返ってきたら answered 化する。
        // ターミナル側で回答した場合 (= チャットの sendAnswer を通らない) でも、 tool_use_id
        // 一致で回答済みに畳んで「？ バブルがアクティブに居座る」 を解消する。 同時に
        // streaming も落とす (= 質問バブルが推論中扱いで残らないように)。
        // チャット回答由来の楽観 selectedAnswer は保持し、 未設定時のみ tool_result から復元。
        if (m.askUserQuestion && !m.askUserQuestion.answered) {
          const r = results.find(x => x.tool_use_id === m.askUserQuestion.tool_use_id)
          if (r) {
            mutated = true
            const rawAns = typeof r.content === 'string'
              ? r.content
              : Array.isArray(r.content)
                ? r.content.filter(b => b?.type === 'text').map(b => b.text).join('')
                : null
            const ans = extractAskAnswer(rawAns)
            return {
              ...m,
              streaming: false,
              askUserQuestion: {
                ...m.askUserQuestion,
                answered: true,
                selectedAnswer: m.askUserQuestion.selectedAnswer || ans || null,
              },
            }
          }
        }
        if (m.role !== 'agent' || !m.tools?.length) return m
        let toolMutated = false
        const newTools = m.tools.map(t => {
          const r = results.find(x => x.tool_use_id === t.id)
          if (!r) return t
          toolMutated = true
          // full_chars は履歴 GET が本文を preview に切り詰めた時だけ付く元の文字数
          // (= backend の TOOL_RESULT_PREVIEW_CHARS、 2026-07-27 転送量削減)。 表示は元々
          // 冒頭 800 文字だけなので中身は同一に見えるが、 文字数ラベルだけは元の値が要る。
          // The live stream delivers a result whole, so cutting it is up to the side that receives it: the image
          // bodies and the text beyond TOOL_RESULT_PREVIEW_CHARS, as the history GET does (backend/jsonl/routes.py).
          // A length the backend already recorded (`full_chars`) is kept.
          const { content, fullChars: cutFrom } = capToolResultText(stripToolResultImages(r.content), TOOL_RESULT_PREVIEW_CHARS)
          const fullChars = typeof r.full_chars === 'number' ? r.full_chars : cutFrom
          return {
            ...t,
            result: {
              content,
              is_error: !!r.is_error,
              ...(fullChars != null ? { full_chars: fullChars } : {}),
              // 終わりの時刻 = tool_result を載せた行の ts
              ...(typeof event.ts === 'number' ? { ts: event.ts } : {}),
            },
          }
        })
        if (!toolMutated) return m
        mutated = true
        return { ...m, tools: newTools }
      })
      return mutated ? { ...prev, [sid]: updated } : prev
    })
    return
  }

  if (event.type !== 'assistant' || !event.message?.content) return
  if (event.parent_tool_use_id) return

  const textContent = event.message.content
    .filter(b => b.type === 'text')
    .map(b => b.text)
    .join('')
  const thinkingContent = event.message.content
    .filter(b => b.type === 'thinking')
    .map(b => b.thinking)
    .join('\n')
  // held_text = 設定した言語でない地の文 (= backend が text から分けた物)。 本文には混ぜず畳んで出す
  const heldContent = event.message.content
    .filter(b => b.type === 'held_text')
    .map(b => b.text)
    .join('')
  const newTools = event.message.content
    .filter(b => b.type === 'tool_use' && b.name !== 'Agent' && b.name !== 'AskUserQuestion' && b.name !== 'TodoWrite')
    // 呼び出しの時刻 = この tool_use を載せた行の ts。 tool ごとに持たせ、 同 message.id の後の frame で
    // bubble の ts が決まっても上書きされない (= 並列の呼び出しも各自の行の時刻)。
    .map(b => ({ ...formatTool(b), ...(typeof event.ts === 'number' ? { ts: event.ts } : {}) }))

  // 通常受信も replay も同じロジックで処理し、 バブル単位の重複は uuid で flush 時に dedup する。
  // (event.uuid = AssistantMessage の uuid。 同じものを 2 回 replay しても 1 つの bubble に収束)
  const buf = bufFor(sid)
  const eventUuid = event.uuid || null
  // 同 message.id の追加 frame か (= JSONL は 1 AssistantMessage を複数行に分割し、
  // 各行は 1 block の delta — thinking 行 / text 行 / tool_use 行が別々に来る)。
  const sameUuid = buf.dirty && buf.uuid && eventUuid && buf.uuid === eventUuid
  // 異なる AssistantMessage uuid が来たら、 buf に居る前の AM を rAF 待たず先に flush する。
  // (replay で連続して別 uuid が back-to-back に来た時、 同 rAF 窓内で上書きされて
  // 中間 AssistantMessage が render されない regression を防ぐ。 同 uuid 連打 = 同じ
  // bubble への streaming 更新は coalesce で OK)
  if (buf.dirty && buf.uuid && eventUuid && buf.uuid !== eventUuid) {
    cancelAndFlush(sid)
  }
  buf.needsNewBubble = true
  if (sameUuid) {
    // 同 AM の delta frame を rAF 窓内で coalesce する時、 後続の tool_use 行 (= text 空)
    // で直前の text / thinking 行を空上書きしない。 非空なら新値、 空なら既存維持、
    // tools は id で union。 flush 側マージと同じ `||` 意味論なので replay 二重配信にも冪等。
    buf.text = textContent || buf.text
    buf.thinking = thinkingContent || buf.thinking
    buf.held = heldContent || buf.held
    const seen = new Set((buf.newTools || []).map(t => t.id))
    buf.newTools = [...(buf.newTools || []), ...newTools.filter(t => !seen.has(t.id))]
  } else {
    buf.text = textContent
    buf.thinking = thinkingContent || null
    buf.held = heldContent || null
    buf.newTools = newTools
  }
  buf.uuid = eventUuid
  buf.pos = earlierPos(buf.pos, event.pos)
  // ts = 時系列表示ソートのキー (= epoch ms)。 同 AM の delta frame では最初の非 null を維持。
  if (event.ts != null && buf.ts == null) buf.ts = event.ts
  buf.dirty = true
  scheduleFlush(sid)
}
