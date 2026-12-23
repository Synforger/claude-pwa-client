import { useState, useRef, useEffect, useCallback } from 'react'
import LZString from 'lz-string'
import { LEGACY_AGENT_TO_SESSION, LS_MESSAGES, LS_INPUT, MAX_MESSAGES, TOOL_RESULT_DISPLAY_CHARS } from '../../_common/constants.js'
import { generateId } from '../../_common/id.js'
import { stripMessageToolResultImages, capMessageToolResults } from '../../_common/toolResult.js'
import { setMessagesFor, removeMessagesFor } from '../../state/messages.js'
import { currentDraft } from './draftSource.js'
import { saveDraftVoice } from '../../state/draftVoice.js'
import { chatTransport } from '../../transport/select.ts'
import { clampMessageDict } from './clampMessages.js'

const { compressToUTF16, decompressFromUTF16 } = LZString

// sid 別キー prefix (v2)。 旧 LS_MESSAGES (= 全 sid を 1 keyに詰めた lz-string 圧縮) を
// 置き換える。 これにより推論中の sid 1 つだけ書き込む差分書込が可能になり、
// 全セッション分の JSON.stringify + 圧縮を毎回回さなくて済む。 旧 key は migration 後も
// しばらく残す (= rollback 安全弁)。
const LS_MESSAGES_V2_PREFIX = `${LS_MESSAGES}_v2_`
function v2Key(sid) { return LS_MESSAGES_V2_PREFIX + sid }

// メッセージ保存成功に結合して JSONL offset を永続化する (= offset を「描画・永続化した位置」
// に一致させる)。 transport は受信フレームで in-memory offset を前進させるが localStorage には
// 書かない (= 中抜け根治): ここで保存とセットで永続化することで、 リロード/復帰の replay が
// 必ずキャッシュの続きから始まり、 受信済み未保存区間が消える中抜けが原理的に起きない。
function persistJsonlOffset() {
  try { chatTransport.flushOffsets() } catch { /* transport 未初期化 / offset 無し等は無視 */ }
}

// 2026-06-24 server-of-truth 純化: localStorage 永続化境界の唯一の真値。 load (cleanArr) と
// save (runMsgSave) の両端で同関数を通すことで「user message は uuid 付き確定のみ persist」
// という制約を構造的に守る。 user 以外の role (agent / system) は通常通り通す。
// 詳細設計 = reconcileUserMessage.js 冒頭コメント参照。
export function isPersistableMessage(m) {
  if (!m) return false
  if (m.role === 'user') return !!m.uuid && !m.optimistic && !m.sendFailed
  return true
}

// 旧 agent_a / agent_b キーは「履歴を引き継がない方針」 になったので、 検出したら
// そのまま削除する (引き継ぎはしない)。
function dropLegacyKeys(obj) {
  if (!obj || typeof obj !== 'object') return obj
  const out = { ...obj }
  for (const legacyKey of Object.keys(LEGACY_AGENT_TO_SESSION)) {
    if (legacyKey in out) delete out[legacyKey]
  }
  return out
}

// 「セッション終了」 マーカー (= kind: 'session_end' の system メッセージ) を境界にして、
// 「現在進行中の会話 + 直前に終了した 1 セッションぶん」 だけ残す。
// マーカーが N 個以上あれば、 末尾から (KEEP_PREV_SESSIONS) 個目のマーカーより前を全部捨てる。
const KEEP_PREV_SESSIONS = 1 // 「1 個前の終了済みセッション」 まで保持

// quota 超過時に各 session の messages 先頭を切る割合 (= 10%)。 小さすぎると 10 回 retry で
// 解消せず、 大きすぎると保持メッセージが急減する。 10 回 × 10% = 累計 ~65% カット限度。
const QUOTA_RETRY_TRIM_RATIO = 0.1
const QUOTA_RETRY_MAX = 10

// 各 sid の「直近 session_end マーカー数」 を ref 保持して、 数が KEEP_PREV_SESSIONS + 1
// 未満なら線形走査をスキップする (= F-27)。 旧実装は save の度に sid 毎の全配列を走査
// していて非効率だった。 マーカーが少ない sid (= 大多数) は走査自体が空振り。
function countSessionEnds(arr) {
  if (!Array.isArray(arr)) return 0
  let n = 0
  for (let i = 0; i < arr.length; i++) {
    if (arr[i]?.role === 'system' && arr[i]?.kind === 'session_end') n++
  }
  return n
}

// localStorage 永続化境界の唯一の projection。 save (書込) と load (復元) の両端で同関数を
// 通し、 「どの形で disk に載るか」 を 1 箇所で決める。 返り値 null = 永続化しない。
//
//   - streaming flag は保存形から外す (= 表示用の印であって永続化する状態ではない)。
//     「いま伸びている 1 件を保存しない」 判定は配列を見る toStorableArray が持つ。
//   - confirmed user (= uuid 付き) はそのまま。
//   - 送信済み未確定 user (= send_id 付き optimistic bubble) は 「確定待ち (pending)」 として
//     保存する。 optimistic フラグと ObjectURL (= リロードで失効する imageUrls) を落とし、
//     send_id / imageRefs (= IndexedDB key) は残す。 復元後 SSE の user_message が send_id 一致
//     (reconcileUserMessage 2b) or 同文 uuid 未確定 (3.5) で uuid を焼いて確定へ引き継ぐ。
//     これで 「送信 → SSE 確定が返る前に繋ぎ直す」 窓で自分の送信が消える構造ギャップを塞ぐ
//     (= send_id identity 導入前は同文別 uuid の二重表示 root cause だったが、 現行は
//     send_id 経路が二重を構造的に潰すので pending 保存が安全になった)。
//   - sendFailed / uuid も send_id も無い user は落とす (= ghost 防止)。
//   - user 以外 (agent / system) は streaming flag を外してそのまま通す。
export function toStorableForm(m) {
  if (!m) return null
  if (m.role === 'user') {
    if (m.sendFailed) return null
    if (m.uuid) return m
    if (!m.send_id) return null
    const { optimistic: _optimistic, imageUrls: _imageUrls, ...pending } = m
    return pending
  }
  // streaming flag は「いま伸びている bubble か」 を表す表示用の印なので、 保存形には持ち
  // 込まない。 残すと復元後も MessageItem が tool-pending の「…」 を出し続け、
  // MessageRenderer が path のリンク化を skip したままになる (= どちらも streaming 直結)。
  let settled = m
  if (m.streaming) {
    const { streaming: _streaming, ...rest } = m
    settled = rest
  }
  // tool_result の画像本体は表示に使われないので保存形から落とす (= _common/toolResult.js)。
  // 受信経路 (processStreamEvent) でも落としているが、 ここを通すことで **修正前に受信して
  // state に載ったままの巨大メッセージ**も次の save で軽い形に置き換わる。
  // A tool result is saved only as far as the screen draws it (TOOL_RESULT_DISPLAY_CHARS, with its full length in
  // `full_chars`): the saved form is restored to be drawn again, and the history GET holds the rest. A result is
  // up to a megabyte, and each save sends up to MAX_MESSAGES messages to the compression worker.
  return capMessageToolResults(stripMessageToolResultImages(settled), TOOL_RESULT_DISPLAY_CHARS, { plain: true })
}

// 会話 1 本を永続化形へ射影する (= localStorage へ書く配列の唯一の作り手)。
//
// 落とすのは **配列末尾が streaming の時、 その 1 件だけ**。 末尾 = いま文字が伸びている
// bubble なので、 これを除けば「1 トークンごとに保存内容が変わる」 ことは起きず、
// persistSig が不変に保たれて再圧縮が走らない (= 2026-07-21 発熱根治の目的はここで達成)。
//
// 末尾以外の streaming は落とさない。 claude は 1 ターンを複数の assistant message に
// 分けて書き、 tool を呼んだ message の stop_reason は `tool_use` になる。 backend は
// その行では result event を出さないので (= backend/jsonl/events.py)、 中間の bubble は
// streaming flag が立ったまま確定する。 「streaming = 未確定」 とみなして全部落とすと、
// ツール実行の間に挟まる説明テキストが 1 件も保存されず、 履歴 GET の replay 窓
// から外れた過去が、 次に開いた時に画面から消える。
export function toStorableArray(arr) {
  if (!Array.isArray(arr) || arr.length === 0) return []
  const tailIdx = arr.length - 1
  const out = []
  for (let i = 0; i < arr.length; i++) {
    if (i === tailIdx && arr[i]?.streaming) continue
    const storable = toStorableForm(arr[i])
    if (storable) out.push(storable)
  }
  return out
}

// localStorage へ実際に書く対象か (= toStorableForm が保存形を返すか)。 badge / store mirror
// 側は isPersistableMessage をそのまま使う (= 表示・検出には別の判定が要る)。
export function isStorablePersistedMessage(m) {
  return toStorableForm(m) !== null
}

// 永続化対象 (= toStorableArray + prune 後) の内容署名。 いま伸びている末尾 1 件は
// toStorableArray が除いているので、 1 トークンごとに配列参照が変わっても署名は不変 →
// 圧縮を打たない (= 発熱の主因だった「毎 250ms 全履歴再圧縮」 の停止)。 assistant message が
// 1 つ確定して次が始まった時だけ署名が変わり 1 回だけ保存する。 確定メッセージは immutable
// なので length + 末尾 id + 末尾 content 長で取り違えは起きない。
export function persistSig(arr) {
  const n = arr.length
  if (n === 0) return '0'
  const last = arr[n - 1] || {}
  const key = last.id || last.uuid || ''
  const clen = typeof last.text === 'string' ? last.text.length : (last.message ? 1 : 0)
  return `${n}:${key}:${clen}`
}

function pruneOldSessions(arr, knownEndCount) {
  if (!Array.isArray(arr) || arr.length === 0) return arr
  // マーカーが KEEP+1 未満なら削るものは無いので即 return (= F-27、 線形走査回避)
  const endCount = typeof knownEndCount === 'number' ? knownEndCount : countSessionEnds(arr)
  if (endCount < KEEP_PREV_SESSIONS + 1) return arr
  // 末尾から走査して N+1 個目のマーカーの位置を探す (= そこ以前を捨てる)
  // 例: KEEP_PREV_SESSIONS=1 なら、 末尾から 2 個目の session_end マーカーより前を捨てる
  const targetMarkerIndex = KEEP_PREV_SESSIONS + 1
  let found = 0
  let cutAt = -1
  for (let i = arr.length - 1; i >= 0; i--) {
    if (arr[i]?.role === 'system' && arr[i]?.kind === 'session_end') {
      found += 1
      if (found === targetMarkerIndex) {
        cutAt = i
        break
      }
    }
  }
  if (cutAt < 0) return arr // マーカーがそこまで無い = まだ削るほど履歴が無い
  return arr.slice(cutAt + 1)
}

// session_id をキーとして messages / input を localStorage と同期する。
// セッションが動的に増減するため、 dict は lazy init: 知らない session_id にアクセス
// した側 (useChatStream など) は空配列 / 空文字列を期待してよい。
export function useChatStorage(sessions) {
  const [messages, setMessagesState] = useState(() => {
    const cleanArr = (arr) => arr
      .map(toStorableForm)
      .filter(Boolean)
      .map(m => {
        const base = m.id ? m : { ...m, id: generateId() }
        if (base.askUserQuestion && !base.askUserQuestion.answered) {
          const { askUserQuestion: _drop, ...rest } = base
          return rest
        }
        return base
      })
    const result = {}
    // v2 (sid 別キー) を優先的に読む。 旧 LS_MESSAGES に居て v2 に居ない sid は migration として
    // result に取り込む (= 旧キーは消さない、 rollback 安全弁)。
    try {
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i)
        if (!k || !k.startsWith(LS_MESSAGES_V2_PREFIX)) continue
        const sid = k.slice(LS_MESSAGES_V2_PREFIX.length)
        try {
          const raw = localStorage.getItem(k)
          if (!raw) continue
          const decompressed = decompressFromUTF16(raw)
          const arr = decompressed ? JSON.parse(decompressed) : null
          if (Array.isArray(arr)) {
            result[sid] = pruneOldSessions(cleanArr(arr))
          }
        } catch { /* skip corrupt sid */ }
      }
    } catch { /* localStorage 不能環境 */ }
    // 旧 LS_MESSAGES からの migration (v2 にない sid のみ取り込み)
    try {
      const raw = localStorage.getItem(LS_MESSAGES)
      if (raw) {
        const decompressed = decompressFromUTF16(raw)
        let parsed = decompressed ? JSON.parse(decompressed) : JSON.parse(raw)
        parsed = dropLegacyKeys(parsed)
        if (parsed && typeof parsed === 'object') {
          for (const [sid, arr] of Object.entries(parsed)) {
            if (sid in result) continue // v2 が優先
            if (!Array.isArray(arr)) continue
            result[sid] = pruneOldSessions(cleanArr(arr))
          }
        }
      }
    } catch { /* ignored */ }
    return result
  })

  // The setter every caller gets. Whatever it is asked to store, a conversation never holds more than
  // MAX_MESSAGES (clampMessages.js): the lists stay bounded however many paths add to them.
  const setMessages = useCallback((update) => {
    setMessagesState(prev => clampMessageDict(prev, typeof update === 'function' ? update(prev) : update))
  }, [])

  const [input, setInput] = useState(() => {
    try {
      const saved = localStorage.getItem(LS_INPUT)
      if (saved) {
        const parsed = dropLegacyKeys(JSON.parse(saved))
        if (parsed && typeof parsed === 'object') return parsed
      }
    } catch { /* ignore */ }
    return {}
  })

  // sessions が変わったタイミングで、 知らない session_id 用の空エントリを補う
  // (ない場合の `messages[sid]` アクセスを `[]` で安全に受けるため)
  //
  // F-28: 起動後に backend sessions list が初めて入ってきた時 (= sessions 初回非空)、
  // localStorage v2 key の中で backend に無い sid を即時 remove する。 旧実装は
  // 起動時に全 v2 key を decompress してメモリ展開していたので、 退役 session のデータが
  // 残り続けると起動コストが線形に膨らんでいた。 backend を真値として一度合流させれば
  // 起動時メモリも以後の save 対象もスリムになる。 1 度だけ実行 (= cleanupDoneRef)。
  useEffect(() => {
    setMessages(prev => {
      let changed = false
      const next = { ...prev }
      for (const s of sessions) {
        if (!(s.id in next)) { next[s.id] = []; changed = true }
      }
      // 削除されたセッションのキーは保持してもメモリ的に問題ない (永続化時に絞る)
      return changed ? next : prev
    })
    setInput(prev => {
      let changed = false
      const next = { ...prev }
      for (const s of sessions) {
        if (!(s.id in next)) { next[s.id] = ''; changed = true }
      }
      return changed ? next : prev
    })
    // backend list 突合 cleanup (= F-28、 1 回だけ)
    if (sessions.length > 0 && !cleanupDoneRef.current) {
      cleanupDoneRef.current = true
      const live = new Set(sessions.map(s => s.id))
      try {
        const toRemove = []
        for (let i = 0; i < localStorage.length; i++) {
          const k = localStorage.key(i)
          if (!k || !k.startsWith(LS_MESSAGES_V2_PREFIX)) continue
          const sid = k.slice(LS_MESSAGES_V2_PREFIX.length)
          if (!live.has(sid)) toRemove.push(k)
        }
        for (const k of toRemove) {
          try { localStorage.removeItem(k) } catch { /* ignore */ }
        }
        // 同時にメモリ側 messages からも消す (= save loop で残骸を見ない)
        if (toRemove.length > 0) {
          setMessages(prev => {
            const next = { ...prev }
            let changed = false
            for (const k of toRemove) {
              const sid = k.slice(LS_MESSAGES_V2_PREFIX.length)
              if (sid in next) { delete next[sid]; changed = true }
            }
            return changed ? next : prev
          })
        }
      } catch { /* localStorage 不能環境 */ }
    }
  }, [sessions, setMessages])

  const msgSaveTimer = useRef(null)
  const inputSaveTimer = useRef(null)
  // sid → 前回 save した messages 参照 (== 同一参照なら dirty じゃない)。 React state の
  // setMessages(prev => ...) は変更のあった sid だけ新オブジェクトを返す設計 (= 既存) なので、
  // 参照比較で diff を取れる。
  const lastSavedRef = useRef({})
  // sid → 直近 save した永続化内容の署名 (= persistSig)。 streaming 中の in-flight 更新で
  // 参照は変わるが署名は不変 → 圧縮スキップ判定に使う。
  const lastSavedSigRef = useRef({})
  // sid → 直近の session_end count (= F-27 の線形走査回避用キャッシュ)
  const endCountRef = useRef({})

  // --- 圧縮 offload worker (= 2026-07-06 perf fix) ---
  // JSON 化 + lz-string 圧縮は message が積もると main thread を 100-300ms 塞ぐ
  // (= streaming の切れ目ごとに発火して打鍵 / タップ無反応の実害)。 通常経路は worker に
  // 逃がし、 main に残るのは structured clone (数 ms) + setItem (圧縮後 ~17KB) だけにする。
  // pagehide / freeze の「死ぬ直前 flush」 だけは従来の同期経路 (= runMsgSave) を使う
  // (= worker の往復を待てない、 jank は見えない相手なので許容)。
  const msgSaveWorkerRef = useRef(null)     // Worker | null
  const workerBrokenRef = useRef(false)     // 構築失敗 / error 後は同期経路に恒久 fallback
  const saveSeqRef = useRef(0)              // 単調増加、 古い worker 応答の破棄用
  // sid → { seq, toSave, cur, attempts } (= in-flight。 後発 save は seq を進めて上書き、
  // 応答側は seq 一致時のみ setItem = 後勝ち)
  const pendingSaveRef = useRef(new Map())

  const ensureMsgSaveWorker = () => {
    if (workerBrokenRef.current) return null
    if (msgSaveWorkerRef.current) return msgSaveWorkerRef.current
    try {
      const w = new Worker(new URL('./storage.worker.js', import.meta.url), { type: 'module' })
      w.onmessage = (e) => {
        const { sid, seq, compressed } = e.data || {}
        const pending = pendingSaveRef.current.get(sid)
        if (!pending || pending.seq !== seq) return  // 古い応答 or flush 側が先に確定済み
        try {
          localStorage.setItem(v2Key(sid), compressed)
          lastSavedRef.current[sid] = pending.cur
          lastSavedSigRef.current[sid] = pending.sig
          pendingSaveRef.current.delete(sid)
          // メッセージ保存成功時に永続 offset を「描画・永続化した位置」 へ合わせる
          // (= 受信時保存を廃止し、 保存に結合。 reload replay が中抜けしない、 offset⇄cache 整合)。
          persistJsonlOffset()
        } catch {
          // quota 超過: 同期経路と同じく古い方から刻んで再圧縮 (= worker 往復で retry)
          if (pending.toSave.length === 0 || pending.attempts >= QUOTA_RETRY_MAX) {
            pendingSaveRef.current.delete(sid)
            console.warn(`[chat-storage] quota exceeded for ${sid} after retries (worker)`)
            return
          }
          const cut = Math.max(1, Math.floor(pending.toSave.length * QUOTA_RETRY_TRIM_RATIO))
          pending.toSave = pending.toSave.slice(cut)
          pending.attempts += 1
          w.postMessage({ sid, seq, messages: pending.toSave })
        }
      }
      w.onerror = () => {
        // worker 死亡 = 以降は同期経路。 in-flight は同期側の dirty 判定が拾い直す
        // (= lastSavedRef 未更新のままなので次の save で再対象になる)。
        workerBrokenRef.current = true
        pendingSaveRef.current.clear()
        try { w.terminate() } catch { /* ignore */ }
        msgSaveWorkerRef.current = null
      }
      msgSaveWorkerRef.current = w
      return w
    } catch {
      workerBrokenRef.current = true
      return null
    }
  }
  useEffect(() => () => {
    // unmount 時の後始末 (= App 生存中は張りっぱなし)
    try { msgSaveWorkerRef.current?.terminate() } catch { /* ignore */ }
    msgSaveWorkerRef.current = null
  }, [])
  // backend sessions list との 1 回 cleanup 済みフラグ (= F-28)
  const cleanupDoneRef = useRef(false)

  // messages / input 保存ロジックを ref に逃がして、 debounce 経路 + pagehide / hidden 経路の
  // 両方から呼べるようにする (= 2026-06-22)。 旧実装は setTimeout 1s + requestIdleCallback の
  // 二段遅延 → iOS PWA をバックグラウンドにすると JS suspend で save が走らず、 戻った時に
  // 古いキャッシュが表示される事故源だった。
  const messagesRef = useRef(messages)
  const sessionsRef = useRef(sessions)
  const inputRef2 = useRef(input)
  useEffect(() => { messagesRef.current = messages }, [messages])
  useEffect(() => { sessionsRef.current = sessions }, [sessions])
  useEffect(() => { inputRef2.current = input }, [input])

  // Phase J-12 (= 2026-06-29、 audit-w2-residue B sweep): messages dict を state/messages.js
  // singleton にミラー。 SessionDrawer / deriveSessionBadges が messages store を subscribe して
  // pending question / agent reply 検出に使う (= ADR-026 server-of-truth は localStorage、
  // store は cross-component subscribe 経路)。 setMessagesFor は uuid 付き persistable のみ
  // 通す (= ephemeral な optimistic user bubble は除外、 badge 判定は agent.askUserQuestion
  // 主体なので影響なし)。 lastMirrored は sid 単位の ref 比較で dirty 検知 (= save loop と同方針)。
  const lastMirroredRef = useRef({})
  useEffect(() => {
    const liveSids = new Set(sessions.map(s => s.id))
    // 新規 / 更新分を dispatch
    for (const sid of Object.keys(messages)) {
      if (lastMirroredRef.current[sid] === messages[sid]) continue
      setMessagesFor(sid, messages[sid] || [])
      lastMirroredRef.current[sid] = messages[sid]
    }
    // 削除分 (= 前回ミラーしたが messages dict に無い、 または backend list から落ちた)
    for (const sid of Object.keys(lastMirroredRef.current)) {
      if (sid in messages && liveSids.has(sid)) continue
      removeMessagesFor(sid)
      delete lastMirroredRef.current[sid]
    }
  }, [messages, sessions])

  // dirty sid の列挙 + 掃除 + prune までの共通前処理 (= 同期 / worker 両経路で共有)。
  // 返り値: [{ sid, cur, pruned }]
  const collectDirtySaves = () => {
    const sids = sessionsRef.current.map(s => s.id)
    const liveSids = new Set(sids)
    const cur_messages = messagesRef.current
    // 削除済 sid の localStorage key を掃除 (= 永続化時に絞る、 元コメント通り)
    for (const sid of Object.keys(lastSavedRef.current)) {
      if (!liveSids.has(sid)) {
        try { localStorage.removeItem(v2Key(sid)) } catch { /* ignore */ }
        delete lastSavedRef.current[sid]
        delete lastSavedSigRef.current[sid]
        pendingSaveRef.current.delete(sid)
      }
    }
    const out = []
    for (const sid of sids) {
      const cur = cur_messages[sid] || []
      // 参照比較で dirty 判定 (= sid に変更がなければ何もしない)
      if (lastSavedRef.current[sid] === cur) continue
      // 永続化形へ射影 (= 末尾の in-flight 1 件だけ除外 + 送信済み未確定 user を pending 化、
      // toStorableArray 参照)。
      const persistable = toStorableArray(cur)
      // F-27: マーカー数を再計算 (= dirty な sid のみ)、 これを pruneOldSessions に渡す
      const endCount = countSessionEnds(persistable)
      endCountRef.current[sid] = endCount
      const pruned = pruneOldSessions(persistable, endCount).slice(-MAX_MESSAGES)
      // 永続化内容が前回保存と同一 (= streaming 中の in-flight 更新だけ) なら圧縮を打たない。
      // cur 参照は進めておき、 次 tick で同じ配列なら fast-path skip、 新配列でも再 filter は
      // O(200) で圧縮より桁違いに軽い。
      const sig = persistSig(pruned)
      if (lastSavedSigRef.current[sid] === sig) {
        lastSavedRef.current[sid] = cur
        continue
      }
      out.push({ sid, cur, pruned, sig })
    }
    return out
  }

  // 同期 save (= pagehide / freeze の死ぬ直前 flush + worker 不能時 fallback 専用。
  // 通常経路は runMsgSaveViaWorker)。
  const runMsgSave = useRef(() => {
    for (const { sid, cur, pruned, sig } of collectDirtySaves()) {
      // 同期で確定させるので、 同 sid の in-flight worker 応答は破棄対象にする
      pendingSaveRef.current.delete(sid)
      // quota 超過時は古い方から N% ずつ削って再試行
      let toSave = pruned
      let saved = false
      for (let attempt = 0; attempt < QUOTA_RETRY_MAX; attempt++) {
        try {
          localStorage.setItem(v2Key(sid), compressToUTF16(JSON.stringify(toSave)))
          saved = true
          break
        } catch {
          if (toSave.length === 0) break
          const cut = Math.max(1, Math.floor(toSave.length * QUOTA_RETRY_TRIM_RATIO))
          toSave = toSave.slice(cut)
        }
      }
      if (saved) {
        lastSavedRef.current[sid] = cur
        lastSavedSigRef.current[sid] = sig
        persistJsonlOffset()  // 保存に結合して永続 offset を描画位置へ合わせる (= 中抜け根治)
      } else {
        console.warn(`[chat-storage] quota exceeded for ${sid} after retries`)
      }
    }
  })

  // 通常経路: 圧縮を worker に投げる (= main thread は clone + 応答時 setItem のみ)。
  // 同 sid の連続 save は seq を進めて後勝ち (= in-flight の古い応答は捨てられる)。
  const runMsgSaveViaWorker = useRef(() => {
    const dirty = collectDirtySaves()
    if (dirty.length === 0) return
    const w = ensureMsgSaveWorker()
    if (!w) {
      runMsgSave.current()
      return
    }
    for (const { sid, cur, pruned, sig } of dirty) {
      const seq = ++saveSeqRef.current
      pendingSaveRef.current.set(sid, { seq, toSave: pruned, cur, attempts: 0, sig })
      w.postMessage({ sid, seq, messages: pruned })
    }
  })

  const runInputSave = useRef(() => {
    const toSave = {}
    for (const s of sessionsRef.current) {
      toSave[s.id] = inputRef2.current[s.id] || ''
    }
    // 入力欄が今持っている打ちかけ (= 親へまだ書き戻していない分) を重ねる。 これが無いと、
    // 打っている最中に頁が読み込み直された時 (= 新しい build への移行など) に文が消える。
    const draft = currentDraft()
    if (draft && draft.sid && draft.sid in toSave) toSave[draft.sid] = draft.text || ''
    try { localStorage.setItem(LS_INPUT, JSON.stringify(toSave)) } catch { /* ignore */ }
    // 下書きの「声で入れた」 の印は、 下書きと同じ時に書く (= 読み込み直しで一緒に残る)
    saveDraftVoice(toSave)
  })

  // 通常経路 = setTimeout + requestIdleCallback で描画と競合させない遅延 save。
  // F-XX (= 2026-06-23): debounce を 1000ms → 250ms に短縮。 1s だと iOS PWA が bg に入った
  // タイミングで pending save を抱えたまま suspend / kill されることが頻発し、 復帰時に
  // 最大 1s 分の最新メッセージが失われていた。 250ms なら描画と競合しない範囲で
  // ほぼ即時 save、 失われ得る最大幅も 0.25s に圧縮できる (= 1 turn 分は確実に守れる)。
  useEffect(() => {
    if (msgSaveTimer.current) clearTimeout(msgSaveTimer.current)
    msgSaveTimer.current = setTimeout(() => {
      if (typeof window.requestIdleCallback === 'function') {
        window.requestIdleCallback(() => runMsgSaveViaWorker.current(), { timeout: 1000 })
      } else {
        runMsgSaveViaWorker.current()
      }
    }, 250)
  }, [messages, sessions])

  useEffect(() => {
    if (inputSaveTimer.current) clearTimeout(inputSaveTimer.current)
    const ric = window.requestIdleCallback
    inputSaveTimer.current = setTimeout(() => {
      if (ric) ric(() => runInputSave.current(), { timeout: 1500 })
      else runInputSave.current()
    }, 250)
  }, [input, sessions])

  // pagehide / freeze / visibilitychange-hidden で即時 flush (= 2026-06-23 iOS PWA bg 対策、
  // 旧 2026-06-22 修正の不足分):
  // - pagehide / beforeunload : 旧来からの suspend 直前イベント
  // - freeze                  : iOS 16+ で pagehide の前に / 代わりに発火するケースがあり
  //                              ここを取りこぼすと kill 時に最新キャッシュが落ちる
  // - visibilitychange→hidden : 確実な早期 trigger (= bg ボタンタップで即発火、 pagehide は
  //                              実際に画面が消えるまで待たれる場合がある)
  useEffect(() => {
    const flushAll = () => {
      if (msgSaveTimer.current) { clearTimeout(msgSaveTimer.current); msgSaveTimer.current = null }
      if (inputSaveTimer.current) { clearTimeout(inputSaveTimer.current); inputSaveTimer.current = null }
      try { runMsgSave.current() } catch { /* ignore */ }
      try { runInputSave.current() } catch { /* ignore */ }
    }
    const onVis = () => { if (document.visibilityState === 'hidden') flushAll() }
    window.addEventListener('pagehide', flushAll)
    window.addEventListener('beforeunload', flushAll)
    window.addEventListener('freeze', flushAll)
    document.addEventListener('visibilitychange', onVis)
    return () => {
      window.removeEventListener('pagehide', flushAll)
      window.removeEventListener('beforeunload', flushAll)
      window.removeEventListener('freeze', flushAll)
      document.removeEventListener('visibilitychange', onVis)
    }
  }, [])

  return { messages, setMessages, input, setInput }
}
