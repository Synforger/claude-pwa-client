// Reading back in the open tab (called by ChatPanel). At the top of the chat, and at a press of the unread line, the
// window of messages grows upward: first over the messages the screen holds, then over the ones it asks the backend
// for. What is being read stays where it is on screen. While the reader is up there the tab holds more than its
// limit of messages; back at the bottom, and on leaving the tab, it is cut to the limit again.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useSyncExternalStore } from 'react'
import { DISPLAY_LIMIT } from '../../_common/displayLimit.js'
import { holdOlder, releaseOlder } from './clampMessages.js'
import { fetchHistory } from './historyCatchUp.js'
import { unreadMark } from './historyMarks.js'
import { getSnapshot, noteRecord, subscribe } from './historyState.js'
import { oldestPos } from './messagePos.js'
import { mergeOlder } from './olderHistory.js'
import { processStreamEvent } from './processStreamEvent.js'
import { reconcileUserEvent } from './reconcileUserMessage.js'
import { sortByTs } from './sortByTs.js'
import { useStreamBuffer } from './useStreamBuffer.js'

// How near the top of the list a scroll has to come to read further back.
export const TOP_REACH_PX = 40

// The first message in view and where it stands, to put it back there after messages come in above it.
function anchorOf(scroller) {
  if (!scroller) return null
  const top = scroller.getBoundingClientRect().top
  const node = Array.from(scroller.querySelectorAll(':scope > .message'))
    .find(message => message.getBoundingClientRect().bottom > top)
  return node ? { node, top: node.getBoundingClientRect().top } : null
}

// How far down the list has to be for the line above the first unread message to stand at its top.
function unreadLineTop(scroller) {
  const line = scroller.querySelector(':scope > .history-line-unread')
  if (!line) return 0
  return scroller.scrollTop + line.getBoundingClientRect().top - scroller.getBoundingClientRect().top
}

// Moves the list at once: the list scrolls smoothly by its style, and iOS lets a running scroll win over a position
// that is set unless its overflow is cut for a moment.
function scrollAtOnce(scroller, top) {
  const { scrollBehavior, overflowY } = scroller.style
  scroller.style.scrollBehavior = 'auto'
  scroller.style.overflowY = 'hidden'
  scroller.scrollTop = top
  scroller.style.overflowY = overflowY
  scroller.style.scrollBehavior = scrollBehavior
}

// The messages the events of a history response draw, built by the same path as the stream's, apart from the tab.
function useMessagesOfEvents() {
  const built = useRef([])
  const setBuilt = useCallback((update) => {
    const next = typeof update === 'function' ? update({ older: built.current }) : update
    built.current = next.older || []
  }, [])
  const buffer = useStreamBuffer({ setMessages: setBuilt })
  const bufferRef = useRef(buffer)
  useLayoutEffect(() => { bufferRef.current = buffer })
  return useCallback((events) => {
    const { cancelAndFlush, scheduleFlush, bufFor, resetBuf } = bufferRef.current
    built.current = []
    resetBuf('older')
    for (const event of events) {
      if (event.type === 'user_message') {
        cancelAndFlush('older')
        built.current = reconcileUserEvent(built.current, event)
      } else {
        processStreamEvent({ setMessages: setBuilt, cancelAndFlush, scheduleFlush, bufFor }, 'older', event)
      }
    }
    cancelAndFlush('older')
    return built.current
  }, [setBuilt])
}

/**
 * @returns `{ noteScroll, lines }`: noteScroll(atTop) is told of every scroll of the list and reads further back when
 *   the list arrives at its top; lines is what MessageList draws among the messages (`{ unread }`).
 */
export function useReadingBack({
  sid, messages, setMessages, shown, scrolledUp, frozenFirstKey, setFrozenFirstKey, windowStart, keyOf,
  scrollerDomRef, holdPosition,
}) {
  const history = useSyncExternalStore(subscribe, getSnapshot).tabs[sid]
  const messagesOfEvents = useMessagesOfEvents()
  const latest = useRef({})
  useLayoutEffect(() => { latest.current = { sid, messages: messages || [], frozenFirstKey } })
  const reading = useRef(Promise.resolve())  // the reads, one after another
  const waiting = useRef(0)                   // how many of them have not ended
  const pendingScroll = useRef(null)
  const wasAtTop = useRef(false)

  const release = useCallback((targetSid) => {
    if (!releaseOlder(targetSid)) return
    // A new list of the same messages: the setter cuts a list that changed.
    setMessages(prev => (prev[targetSid] ? { ...prev, [targetSid]: [...prev[targetSid]] } : prev))
  }, [setMessages])
  useEffect(() => { if (sid && !scrolledUp) release(sid) }, [sid, scrolledUp, release])
  useEffect(() => () => { if (sid) release(sid) }, [sid, release])

  // The messages that come before `held`; null when there is nothing older, or it cannot be read, or the tab was left
  // meanwhile.
  const fetchOlder = useCallback(async (targetSid, held) => {
    const before = oldestPos(held)
    const oldest = getSnapshot().tabs[targetSid]?.oldest
    if (before === undefined || !(before > oldest)) return null
    const data = await fetchHistory(targetSid, null, null, before)
    if (!data || latest.current.sid !== targetSid) return null
    noteRecord(targetSid, data)
    const older = messagesOfEvents(data.events)
    return mergeOlder(held, older).added.length > 0 ? older : null
  }, [messagesOfEvents])

  // Puts `older` under the tab's messages and starts the list at `first`. The list is moved once it is drawn so (=
  // `scroll`: the anchor to keep in place, or the unread line to bring to the top). All in one go, so the reader sees
  // one change.
  const show = useCallback((targetSid, older, first, scroll) => {
    pendingScroll.current = { firstKey: keyOf(first), ...scroll }
    // what the next read starts from, before the screen is drawn again
    latest.current = {
      ...latest.current, messages: mergeOlder(latest.current.messages, older).messages, frozenFirstKey: keyOf(first),
    }
    holdPosition()
    if (older.length > 0) {
      holdOlder(targetSid)
      setMessages(prev => ({ ...prev, [targetSid]: mergeOlder(prev[targetSid] || [], older).messages }))
    }
    setFrozenFirstKey(keyOf(first))
  }, [keyOf, holdPosition, setMessages, setFrozenFirstKey])

  // Runs `read` after the read in progress, with what the tab holds by then.
  const inTurn = useCallback((read) => {
    waiting.current += 1
    const next = reading.current.then(read).finally(() => { waiting.current -= 1 })
    reading.current = next.catch(() => {})  // a read that failed does not stop the ones after it
    return next
  }, [])

  const reachTop = useCallback(() => {
    if (waiting.current > 0) return reading.current
    return inTurn(async () => {
      const { sid: targetSid, messages: held, frozenFirstKey: frozen } = latest.current
      if (!targetSid) return
      const ordered = sortByTs(held)
      const start = windowStart(ordered, frozen)
      if (start > 0) {
        const first = ordered[Math.max(0, start - DISPLAY_LIMIT)]
        show(targetSid, [], first, { anchor: anchorOf(scrollerDomRef.current) })
        return
      }
      const older = await fetchOlder(targetSid, held)
      if (!older) return
      const first = sortByTs(mergeOlder(latest.current.messages, older).messages)[0]
      show(targetSid, older, first, { anchor: anchorOf(scrollerDomRef.current) })
    })
  }, [inTurn, windowStart, fetchOlder, show, scrollerDomRef])

  const noteScroll = useCallback((atTop) => {
    const arrived = atTop && !wasAtTop.current
    wasAtTop.current = atTop
    return arrived ? reachTop() : undefined
  }, [reachTop])

  // Reads back until a message the screen had already drawn (up to `since`) is held, or the record has no more, and
  // shows the list from there with the unread line at its top. A press while the list is reading further back by
  // itself waits for that read.
  const readBackToUnread = useCallback((since) => {
    const targetSid = latest.current.sid
    if (!targetSid) return undefined
    return inTurn(async () => {
      let held = latest.current.messages
      let read = []
      while (latest.current.sid === targetSid && oldestPos(held) > since) {
        const older = await fetchOlder(targetSid, held)
        if (!older) break
        held = mergeOlder(held, older).messages
        read = mergeOlder(read, older).messages
      }
      if (latest.current.sid !== targetSid) return
      const ordered = sortByTs(mergeOlder(latest.current.messages, read).messages)
      // from the last message already drawn: the line goes between it and the first unread one
      const first = ordered[Math.max(0, ordered.findLastIndex(message => message.pos <= since))]
      if (first) show(targetSid, read, first, { toUnread: true })
    })
  }, [inTurn, fetchOlder, show])

  useLayoutEffect(() => {
    const pending = pendingScroll.current
    const scroller = scrollerDomRef.current
    if (!pending || !scroller || !shown[0] || keyOf(shown[0]) !== pending.firstKey) return
    pendingScroll.current = null
    if (pending.toUnread) {
      const top = unreadLineTop(scroller)
      // a jump that lands at the top is not the reader arriving there, so nothing more is read
      wasAtTop.current = top <= TOP_REACH_PX
      scrollAtOnce(scroller, top)
    } else if (pending.anchor?.node.isConnected) {
      const moved = pending.anchor.node.getBoundingClientRect().top - pending.anchor.top
      if (moved !== 0) scrollAtOnce(scroller, scroller.scrollTop + moved)
    }
  }, [shown, keyOf, scrollerDomRef])

  const lines = useMemo(() => {
    const mark = unreadMark(history?.unread, shown, history?.oldest)
    if (!mark?.earlier) return { unread: mark }
    return { unread: { ...mark, onPress: () => readBackToUnread(history.unread.since) } }
  }, [history, shown, readBackToUnread])

  return { noteScroll, lines }
}
