// 画面を開いた URL の印と、 SW が通知から送る `open-link` を読んで、 該当の物を開く。
import { useEffect } from 'react'

import { setOverlay } from '../../state/ui.js'
import { choose, TURN_PROPOSALS, TURN_QUESTIONS } from '../deck/seatState.js'
import { openRowSheet } from '../deck/sheetState.js'
import { openProposalTalk, openRowTalk } from '../deck/useGoToConversation.js'
import { startCall } from '../voice/voice.js'
import { listenAppLinks } from './appLinks.js'

// ?deck= の値。 your-turn は Deck の「あなたの番」、 item は一覧の行の 1 枚 (= &book=<帳面>&id=<番号>)
const DECK_YOUR_TURN = 'your-turn'
const DECK_ITEM = 'item'
// talk は、 行か提案の会話へ移る (= 別の機械の画面の「会話へ ›」が開く先。 行は &book=<帳面>&id=<番号>&title=<題>、 提案は &book=<帳面>&proposal=<番号>)
const DECK_TALK = 'talk'
const YOUR_TURN_PANE = 'your_turn'
const TASKS_PANE = 'tasks'
// URL から消す印。 book と id は ?deck=item の対なので、 ?deck= がある時だけ消す
const MARKS = ['ses', 'preview', 'deck']
const DECK_ITEM_MARKS = ['book', 'id', 'title', 'proposal', 'summary']

/** Deck の画面を `?deck=` の指す所で開く。 行の 1 枚は帳面と番号がそろっている時だけ (= 読めない印は何も開かない)。 */
function openDeck(params) {
  const kind = params.get('deck')
  if (kind === DECK_YOUR_TURN) {
    choose({ pane: YOUR_TURN_PANE, turnView: TURN_QUESTIONS })
    setOverlay('deck', true)
  } else if (kind === DECK_ITEM) {
    const book = params.get('book')
    const id = Number(params.get('id'))
    if (!book || !Number.isInteger(id) || id < 1) return
    // 行の 1 枚は盤から読むので、 盤を読む一覧の座席を開いてから 1 枚を開く
    choose({ pane: TASKS_PANE })
    openRowSheet(book, id)
    setOverlay('deck', true)
  } else if (kind === DECK_TALK) {
    const book = params.get('book')
    const id = Number(params.get('id'))
    const proposal = Number(params.get('proposal'))
    const opening = Number.isInteger(proposal) && proposal > 0 && book
      ? openProposalTalk({ book, proposal, summary: params.get('summary') || '' })
      : book && Number.isInteger(id) && id > 0 ? openRowTalk({ book, id, title: params.get('title') || '' }) : null
    // 行か提案の会話の口が選んだタブへ移る。 移れなかった時は、 あなたの番の画面に残す
    opening?.then((failure) => {
      if (!failure) return
      choose({ pane: YOUR_TURN_PANE, turnView: params.has('proposal') ? TURN_PROPOSALS : TURN_QUESTIONS })
      setOverlay('deck', true)
    })
  }
}

/**
 * 印 (?ses= / ?preview= / ?deck=) の指す物を開く。 URL を読む時と、 SW の `open-link` を受ける時の両方が呼ぶ 1 つの読み方。
 * @param {URLSearchParams} params
 * @param {(sid: string) => void} setActiveId
 */
export function openDeepLink(params, setActiveId) {
  const sid = params.get('ses')
  const preview = params.get('preview')
  if (sid) setActiveId(sid)
  if (preview) setOverlay('previewPath', preview)
  openDeck(params)
}

/** SW の `open-link` の url から、 同じ origin の相対 path の印だけを取り出す。 外の住所と読めない物は `null`。 */
function paramsOfLink(link) {
  if (typeof link !== 'string' || !link.startsWith('/') || link.startsWith('//')) return null
  return new URL(link, window.location.origin).searchParams
}

// --- PWA 通知から ?ses=xxx URL で該当 session に切替 ---
// ?preview=<path> は、 外から file の口をタブで開いた時に backend が回す先。 その file を client の中の
// プレビュー (= 上の × で会話へ戻る) で開く。 ?deck=your-turn は Deck の「あなたの番」、
// ?deck=item&book=<帳面>&id=<番号> は一覧のその行の 1 枚 (= Deck の通知を押した時の開き先)。
// どれも一度読んでから history.replaceState で URL から除去する。
export function useDeepLink(setActiveId) {
  useEffect(() => {
    try {
      const params = new URLSearchParams(window.location.search)
      if (!MARKS.some((mark) => params.has(mark))) return
      const url = new URL(window.location.href)
      const marks = params.has('deck') ? [...MARKS, ...DECK_ITEM_MARKS] : MARKS
      for (const mark of marks) url.searchParams.delete(mark)
      window.history.replaceState({}, '', url.toString())
      openDeepLink(params, setActiveId)
    } catch { /* ignore */ }
  }, [setActiveId])

  // SW: 通知を押した時、 選ばれた窓へ `open-link` が届く。 URL は書き換えず、 同じ読み方で開く
  useEffect(() => {
    if (!('serviceWorker' in navigator)) return undefined
    const onMessage = (event) => {
      if (event.data?.type !== 'open-link') return
      try {
        const params = paramsOfLink(event.data.url)
        if (params) openDeepLink(params, setActiveId)
      } catch { /* ignore */ }
    }
    navigator.serviceWorker.addEventListener('message', onMessage)
    return () => navigator.serviceWorker.removeEventListener('message', onMessage)
  }, [setActiveId])

  // app の中: app を開いた URL (= claudepwa://open?ses=xxx) のタブに切替。 Siri の「通話」 (= &call=1) なら、
  // そのタブで声とマイクの会話も始める。 Deck の URL (= claudepwa://open?deck=..) は、 URL を読む時と同じ読み方で開く。
  useEffect(() => listenAppLinks(
    (sid, { call } = {}) => {
      setActiveId(sid)
      if (call) startCall(sid)
    },
    (query) => openDeepLink(new URLSearchParams(query), setActiveId),
  ), [setActiveId])
}
