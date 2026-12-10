// メッセージ一覧 + 「↓ 最新へ」 ボタン。 W2 Phase F-1 で AppShell.jsx の `<div className="messages">`
// 経路をそのまま物理移送 (= ロジック改変ゼロ、 displayMessages / scroll ref / handler は ChatPanel
// が解決して props 注入)。
//
// 旧 AppShell では .messages を `<div className="messages-container">` が囲み、 同じ container 内に
// Terminal LRU mount が absolute 配置されていた。 F-1 では Terminal mount は AppShell に残置、
// .messages のみ ChatPanel 配下に独立。 viewMode='terminal' 時の display:none gate は ChatPanel
// 側の hidden wrapper で実現する (= 旧 inline style と同等)。 viewMode='page' (= 頁として開く拡張が
// 出ている間) は、 container ごと畳んで場所を譲る (= mount は保つ)。
import { useMemo, useState } from 'react'
import MessageItem from './MessageItem.jsx'
import TabMessageFold from './TabMessageFold.jsx'
import { tabMessageFolds } from './tabMessageFolds.js'
import { TOP_REACH_PX } from './useReadingBack.js'
import { AT_BOTTOM_THRESHOLD_PX } from './stickToBottom.js'
import { useVoiceMarks } from '../voice/index.js'
import { useT } from '../../i18n/t.js'
import { sortByTs } from './sortByTs.js'

export default function MessageList({
  scrollerDomRef,
  onScroll,
  viewMode,
  displayMessages,
  onOpenFile,
  onFork,
  showScrollBtn,
  hasNew,
  scrollToBottom,
  onTopChange,
}) {
  const t = useT()
  // 声を持つ agent のタブでは、 言い方の印 (= 文頭の `[名前]`) を吹き出しの表示から外す。
  const voiceMarks = useVoiceMarks()
  // 表示直前に時系列ソート (= 順序バグ根治)。 displayMessages 参照が変わった時だけ再計算。
  const orderedMessages = useMemo(() => sortByTs(displayMessages || []), [displayMessages])
  // Messages from other tabs and the replies to them stand as one line until pressed. Which ones are open is kept by
  // the ids of their rows and not saved: a reload shows them folded again.
  const folds = useMemo(() => tabMessageFolds(orderedMessages), [orderedMessages])
  const [openIds, setOpenIds] = useState(() => new Set())
  const isOpen = (fold) => fold.ids.some((id) => openIds.has(id))
  const toggleFold = (fold) => {
    const open = isOpen(fold)
    setOpenIds((prev) => {
      const next = new Set(prev)
      for (const id of fold.ids) {
        if (open) next.delete(id)
        else next.add(id)
      }
      return next
    })
  }
  const handleScroll = (event) => {
    onScroll?.(event)
    const list = event.currentTarget
    const fromBottom = list.scrollHeight - list.scrollTop - list.clientHeight
    // a list too short to leave its bottom is not at its top by being short
    onTopChange?.(list.scrollTop <= TOP_REACH_PX && fromBottom > AT_BOTTOM_THRESHOLD_PX)
  }
  // .messages-container は scroll-btn (= position: absolute) の基準点 (= position: relative)。
  // 旧 AppShell では Terminal LRU mount もここに同居していたが、 F-1 で .messages + scroll-btn
  // だけが本 component 配下に残った。 wrapper を外すと scroll-btn が祖先 (= .app or body) を
  // 基準にして画面外 / 右下端に飛ぶ regression が出るので、 .messages-container は必ず維持する。
  return (
    <div className="messages-container" style={viewMode === 'page' ? { display: 'none' } : undefined}>
      {/* chat も Terminal と対称に mount しっぱなしで display 切替する。
          terminal モードへ行っても DOM が unmount されないので、 戻った時に
          scroll 位置 / 画像 / プレビューの内部状態がそのまま残る (= 2026-06-16)。 */}
      <div
        ref={scrollerDomRef}
        className="messages"
        onScroll={handleScroll}
        style={viewMode !== 'chat' ? { display: 'none' } : undefined}
      >
        {orderedMessages.flatMap((msg, i) => {
          const item = (
            <MessageItem
              key={msg.id}
              msg={msg}
              onOpenFile={onOpenFile}
              onFork={onFork}
              voiceMarks={voiceMarks}
              // 「進行中の bubble か」 は msg.streaming 単体では決まらない (= tool を呼んだ
              // 中間 message には result event が来ないので flag が落ちない)。 時系列
              // ソート後の末尾かどうかと合わせて MessageItem 側で導出する。
              isLast={i === orderedMessages.length - 1}
            />
          )
          const fold = folds.get(i)
          if (!fold) return [item]
          const open = isOpen(fold)
          const rows = open ? [item] : []
          if (msg.id !== fold.ids[0]) return rows
          // keyed by the last row: reading further back adds rows at the top, and the line in view has to stay
          const line = (
            <TabMessageFold key={`fold-${fold.ids.at(-1)}`} fold={fold} open={open} onToggle={() => toggleFold(fold)} />
          )
          return [line, ...rows]
        })}
      </div>

      {viewMode === 'chat' && showScrollBtn && (
        <button className="scroll-btn" onClick={() => scrollToBottom()} aria-label={t('chat.scroll_latest')}>
          ↓
          {hasNew && <span className="scroll-dot" />}
        </button>
      )}
    </div>
  )
}
