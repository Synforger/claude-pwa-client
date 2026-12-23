// Input-only listening: each time the person finishes speaking, the words are written out and added to the input field
// of a tab (the person presses send). Unlike a conversation (voice.js) it takes no hold of a conversation and stops
// neither a reply nor a turn, and there is one for the whole screen. micPress.js starts and stops it.
//
// Only one screen of the backend listens this way at a time, so that one voice does not land in two input fields: the
// screen whose button was pressed last. A screen that lost the place learns it when it next sends sound, and stops.
//
// The words go to the tab that was on the screen when the end of the speech was sent to be written out; when no tab
// with an input field was, to the tab it was started from, whose listening door and settings it uses.

import { getSnapshot as getVoiceSnapshot } from '../../state/voice.js'
import { getSnapshot as getSessions, subscribe as subscribeSessions } from '../../state/sessions.js'
import {
  getSnapshot as getInput, setVoiceInputPhase, setVoiceInputReason,
} from '../../state/voiceInput.js'
import { appendSpoken } from '../../state/spokenText.js'
import { isApiTab } from '../../_common/apiTab.js'
import { tRaw } from '../../i18n/t.js'
import {
  MIC, dropVoiceInput, fetchModel, holdVoiceInput, refreshVoiceAvailable, transcribe, turnModelOf,
} from './voice.js'

// How long the one line of a reason stays on the screen
export const NOTICE_MS = 6000

// The listening that runs, or the one writing out its last words:
// { sid, closed, stopping, handle, stream, audioContext, target, unwatch }
let run = null
let noticeTimer = null
// The requests that take and give up the place of the listening screen, one after the other: a later one must not
// reach the backend before an earlier one.
let placing = Promise.resolve()

function inOrder(request) {
  const done = placing.then(request)
  placing = done.catch(() => {})
  return done
}

export const isVoiceInputOn = () => run !== null

// Show one line above the voice buttons of whichever tab is on the screen (null takes it away).
export function sayVoiceInput(reason) {
  clearTimeout(noticeTimer)
  setVoiceInputReason(reason)
  if (reason) noticeTimer = setTimeout(() => setVoiceInputReason(null), NOTICE_MS)
}

// Start listening from the tab `sid`. Call it from the handler of a press (the microphone and the sound of the browser
// open only there).
export function startVoiceInput(sid) {
  sayVoiceInput(null)
  if (run && !run.stopping) return
  const started = {
    sid, closed: false, stopping: false, handle: null, stream: null, audioContext: null, target: sid, unwatch: null,
  }
  run = started
  setVoiceInputPhase(sid, 'starting')
  try {
    started.audioContext = new AudioContext()
    started.stream = navigator.mediaDevices.getUserMedia(MIC)
    started.stream.catch(() => {})
  } catch (error) {
    fail(started, micRefusedText(error))
    return
  }
  if (isOpenTab(sid)) started.unwatch = subscribeSessions(() => { if (!isOpenTab(sid)) closeForGoneTab(started) })
  listen(started).catch((error) => {
    if (started.closed) return
    console.warn('[voice] could not start the input-only listening:', error)
    const micRefused = error?.name === 'NotAllowedError' || error?.name === 'NotFoundError'
    fail(started, micRefused ? micRefusedText(error) : error?.message || String(error))
  })
}

// Stop listening. Speech that was going on is written out and added before the listening closes.
export function stopVoiceInput() {
  const stopping = run
  if (!stopping || stopping.stopping) return
  stopping.stopping = true
  if (!stopping.handle) { release(stopping); return }
  setVoiceInputPhase(stopping.sid, 'hearing')
  const finished = stopping.handle.finish()
  stopTracks(stopping)   // the microphone is let go at once; what was heard is already held
  finished
    .catch((error) => sayVoiceInput(error?.message || String(error)))
    .finally(() => release(stopping))
}

async function listen(started) {
  try {
    await inOrder(() => holdVoiceInput(started.sid))
  } catch (error) {
    if (error?.code !== 'voice_unknown_session') throw error
    closeForGoneTab(started)
  }
  if (started.closed) return
  // read again at each start, so pauses the agent changed count from the next one
  await refreshVoiceAvailable(started.sid)
  await started.stream
  const { openConversation } = await import('./conversation.js')
  if (started.closed) return
  const settings = getVoiceSnapshot().conversation[started.sid]
  if (!settings) throw new Error(tRaw('voice.conversation_unavailable'))
  const handle = await openConversation({
    audioContext: started.audioContext,
    stream: started.stream,
    turnModelUrl: turnModelOf(started.sid),
    settings,
    fetchModel,
    transcribe: (wav) => {
      started.target = shownTab(started.sid)
      return writeOut(started, wav)
    },
    send: (text) => deliver(started, text),
    // it listens on while a reply plays, and leaves the reply playing
    isSpeaking: () => false,
    subscribeSpeaking: () => () => {},
    interrupt: () => {},
    onPhase: (phase) => {
      if (started.closed || started.stopping) return
      setVoiceInputPhase(started.sid, phase === 'judging' ? 'hearing' : phase)
    },
    onError: (error) => {
      if (started.closed) return
      console.warn('[voice] speech could not be written out:', error)
      sayVoiceInput(error?.message || String(error))
    },
  })
  if (started.closed) { await handle.close(); return }
  started.handle = handle
}

async function writeOut(started, wav) {
  try {
    return await transcribe(started.sid, wav, { holds: false })
  } catch (error) {
    if (error?.code === 'voice_unknown_session') closeForGoneTab(started)
    else if (error?.code === 'voice_input_elsewhere') closeForElsewhere(started)
    else throw error
    return ''
  }
}

function deliver(started, text) {
  if (started.closed) return
  if (!isOpenTab(started.target)) { sayVoiceInput(tRaw('voice.input_target_closed')); return }
  appendSpoken(started.target, text)
}

const isOpenTab = (sid) => getSessions().sessions.some((session) => session.id === sid)

// The tab whose input field is on the screen (an API tab has none), else `fallback`.
function shownTab(fallback) {
  const { sessions, activeId } = getSessions()
  const shown = sessions.find((session) => session.id === activeId)
  return shown && !isApiTab(shown) ? shown.id : fallback
}

const micRefusedText = (error) => tRaw('voice.mic_refused', { reason: error?.message || String(error) })

function fail(started, reason) {
  release(started)
  sayVoiceInput(reason)
}

// The tab it was started from was closed: its listening door is gone, so what was not written out is dropped.
function closeForGoneTab(started) {
  if (started.closed) return
  fail(started, tRaw('voice.input_tab_closed'))
}

// Another screen started listening: what was heard here is dropped, so that it is not written out on both.
function closeForElsewhere(started) {
  if (started.closed) return
  fail(started, tRaw('voice.input_elsewhere'))
}

function stopTracks(done) {
  done.stream?.then((stream) => { for (const track of stream.getTracks()) track.stop() }).catch(() => {})
}

function release(done) {
  if (done.closed) return
  done.closed = true
  done.unwatch?.()
  done.handle?.close()
  stopTracks(done)
  done.audioContext?.close().catch(() => {})
  // a newer listening of this screen holds the place itself, so only the current one gives it up
  if (run === done) {
    run = null
    inOrder(() => dropVoiceInput(done.sid)).catch(() => {})
    setVoiceInputPhase(null, null)
  }
}

// For tests: forget the listening and the line on the screen.
export function _resetForTest() {
  run = null
  clearTimeout(noticeTimer)
  if (getInput().phase || getInput().reason) {
    setVoiceInputPhase(null, null)
    setVoiceInputReason(null)
  }
}
