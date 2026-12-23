// Input-only listening: each time the person finishes speaking, the words are written out and added to the input field
// of a tab (the person presses send). Unlike a conversation (voice.js) it takes no hold of a conversation and stops
// neither a reply nor a turn, and there is one for the whole screen. micPress.js starts and stops it.
//
// Only one screen of the backend listens this way at a time, so that one voice does not land in two input fields: the
// screen whose button was pressed last. A screen that lost the place learns it when it next sends sound, and stops.
//
// The system may take the microphone away while the screen is out of sight and leave the button lit. So each time the
// screen is seen again, and when the track of the microphone ends while it is seen, the microphone is watched for a
// moment (micReturn.js); when it has stopped, what was heard is written out and the microphone and the sound are opened
// again. The system gives the microphone and the sound back over some seconds, not at the return, so each is woken and
// watched more than once before it is given up.
//
// Inside the iPhone app the sound comes from the app (appMic.js) instead: the app itself knows when the microphone was
// closed and opened again and says so, so nothing of micReturn.js is used there. After each opening again, the place of
// the listening screen is confirmed and what was held is written out.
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
  MIC, callElsewhere, dropVoiceInput, fetchModel, holdVoiceInput, refreshVoiceAvailable, transcribe, turnModelOf,
} from './voice.js'
import { appMicPlugin, createAppMic, reportAppMic } from './appMic.js'
import { createPieceClock, isSeen, reportReturn, stoppedSigns, watchReturn } from './micReturn.js'
import { LATE, within } from './within.js'

// How long the one line of a reason stays on the screen
export const NOTICE_MS = 6000
// How long opening again waits for the words said before, so that they are usually added ahead of what is said next.
// Writing out took 7.7 s for 124 s of sound, so this covers about half a minute of speech; past it the listening opens
// all the same and the words are added when they come.
export const LAST_WORDS_WAIT_MS = 2000
// How long opening the microphone and the sound again may take. The parts are already loaded; the length is for a
// question of the system about the microphone to be read and answered.
export const REOPEN_WAIT_MS = 10_000
// How often the microphone is watched (PIECE_WAIT_MS each) before it counts as stopped: the one held at the return, and
// one that was opened again; and how often it is opened again. On an iPhone a microphone was still unmuting one second
// after the return and one opened at that moment stayed muted, while one opened five seconds after the return ran:
// together these waits reach past that.
export const HELD_WATCHES = 2
export const REOPENED_WATCHES = 2
export const REOPENS = 2

// The listening that runs, or the one writing out its last words:
//   sid, target          the tab it was started from / the tab the next words go to
//   closed, stopping     released / stopped by the person and writing out its last words
//   endedBy              why it ended, when not by the person
//   handle, stream, track, audioContext, settings     the open parts (handle: null while loading or opening again)
//   app, flowing         the microphone of the iPhone app, in place of stream and audioContext / a piece has come
//   parts                counts the parts opened and given up, so that late answers of old ones are left out
//   opening, lastWords   the first opening / the words of parts that were closed, being written out
//   pieces, looking, away   when sound last came / a look after a return runs / how often the screen went away
//   unwatch, unwatchReturn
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
    sid, target: sid, closed: false, stopping: false, endedBy: null,
    handle: null, stream: null, track: null, audioContext: null, settings: null, parts: 0, app: null, flowing: false,
    stopped: null, opening: null, lastWords: null, pieces: createPieceClock(), looking: false, away: 0,
    unwatch: null, unwatchReturn: null,
  }
  run = started
  setVoiceInputPhase(sid, 'starting')
  try {
    const plugin = appMicPlugin()
    if (plugin) started.app = createAppMic(plugin, { onState: (event) => onAppState(started, event) })
    else openMicrophone(started)
  } catch (error) {
    fail(started, micRefusedText(error))
    return
  }
  if (isOpenTab(sid)) started.unwatch = subscribeSessions(() => { if (!isOpenTab(sid)) closeForGoneTab(started) })
  if (!started.app) {
    started.unwatchReturn = watchReturn({
      onReturn: (trigger) => look(started, trigger),
      onAway: () => { started.away += 1 },
    })
  }
  started.opening = listen(started).catch(async (error) => {
    if (started.closed) return
    console.warn('[voice] could not start the input-only listening:', error)
    if (started.app) reportAppMic('refused', error?.code || error?.message || String(error))
    const reason = await openFailureText(error)
    if (!started.closed) fail(started, reason)
  })
}

// Stop listening. Speech that was going on is written out and added before the listening closes. Resolves once the
// words are added and the listening is closed (at once when nothing was listening).
export function stopVoiceInput() {
  const stopping = run
  if (!stopping) return Promise.resolve()
  if (stopping.stopping) return stopping.stopped
  stopping.stopping = true
  // the microphone of the app is closed once the app has answered
  const closeApp = () => stopping.app?.stop()
  if (!stopping.handle && !stopping.lastWords) { release(stopping); return Promise.resolve(closeApp()) }
  setVoiceInputPhase(stopping.sid, 'hearing')
  stopping.stopped = closeParts(stopping).then(closeApp).finally(() => release(stopping))
  return stopping.stopped
}

// Neither stopped by the person nor released
const isOver = (started) => started.closed || started.stopping

// The microphone and the sound of the browser. Throws when the sound cannot be made; a microphone that is refused
// rejects `stream`.
function openMicrophone(started) {
  started.track = null
  started.audioContext = new AudioContext()
  started.stream = navigator.mediaDevices.getUserMedia(MIC)
  const asked = started.stream
  asked.then((stream) => {
    if (started.stream !== asked) return
    const track = stream.getTracks()[0]
    started.track = track
    track?.addEventListener?.('ended', () => { if (started.track === track && isSeen()) look(started, 'track-ended') })
  }).catch(() => {})
}

// Open the detection of speech on the microphone and the sound held now. null when they were given up meanwhile.
async function openParts(started, parts = started.parts) {
  const isCurrent = () => !started.closed && parts === started.parts
  const { openConversation } = await import('./conversation.js')
  if (!isCurrent()) return null
  const handle = await openConversation({
    ...(started.app ? { pieces: started.app.pieces } : { audioContext: started.audioContext, stream: started.stream }),
    turnModelUrl: turnModelOf(started.sid),
    settings: started.settings,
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
    onPiece: (samples) => {
      if (parts !== started.parts) return
      if (!started.app) { started.pieces.piece(samples); return }
      if (started.flowing) return
      // the app's microphone is lit once its sound arrives
      started.flowing = true
      if (!started.stopping) setVoiceInputPhase(started.sid, 'listening')
    },
    onPhase: (phase) => {
      if (!isCurrent() || started.stopping || (started.app && !started.flowing)) return
      setVoiceInputPhase(started.sid, phase === 'judging' ? 'hearing' : phase)
    },
    onError: (error) => {
      if (started.closed) return
      console.warn('[voice] speech could not be written out:', error)
      sayVoiceInput(error?.message || String(error))
    },
  })
  if (!isCurrent()) { await handle.close(); return null }
  return handle
}

// Close the open parts, writing out what was being said. The microphone is let go at once; what was heard is already
// held. Returns the writing out of this and of earlier parts.
function closeParts(started) {
  const { handle } = started
  started.handle = null
  started.parts += 1
  if (handle) {
    const written = handle.finish()
      .catch((error) => sayVoiceInput(error?.message || String(error)))
      .finally(() => handle.close())
    started.lastWords = Promise.all([started.lastWords, written])
  }
  stopTracks(started)
  return Promise.resolve(started.lastWords)
}

// Wake the sound and watch the microphone, up to `watches` times, until it runs. A track that ended never comes back, and
// nothing can be told while the screen is away, so those end it at once. Gives the signs of the last watch (none: it
// runs) and how often it watched.
async function watchMicrophone(started, away, watches) {
  let stoppedBy = []
  let watched = 0
  while (watched < watches) {
    // allowed without a press while the page holds a microphone (WebKit)
    started.audioContext?.resume?.()?.catch(() => {})
    const heard = await started.pieces.watch()
    watched += 1
    stoppedBy = stoppedSigns(heard, started.track)
    if (!stoppedBy.length || stoppedBy.includes('ended')) break
    if (isOver(started) || !isSeen() || started.away !== away) break
  }
  return { stoppedBy, watched }
}

// The screen was seen again, or the track ended while it was seen: when the microphone has stopped, open again. One
// look at a time, so the two events of one return make one.
async function look(started, trigger) {
  if (isOver(started) || started.looking) return
  started.looking = true
  const at = Date.now()
  const away = started.away
  const found = {
    trigger,
    readyState: started.track?.readyState ?? null,
    muted: started.track?.muted ?? null,
    audioContext: started.audioContext?.state ?? null,
  }
  const judge = async () => {
    await started.opening   // still loading: look once the parts are open
    if (isOver(started)) return { result: started.endedBy || 'stopped' }
    const { stoppedBy, watched } = await watchMicrophone(started, away, HELD_WATCHES)
    if (isOver(started)) return { result: started.endedBy || 'stopped' }
    const waited = {
      readyStateAfterWait: started.track?.readyState ?? null, mutedAfterWait: started.track?.muted ?? null,
      stoppedBy, watched,
    }
    if (!stoppedBy.length) return { ...waited, result: 'alive' }
    if (!isSeen() || started.away !== away) return { ...waited, result: 'hidden' }
    return { ...waited, ...await reopen(started, away) }
  }
  const judged = await judge()
  started.looking = false
  reportReturn({ ...found, reopened: false, ...judged, ms: Date.now() - at })
  // the screen went away and came back during this look, and the event of that return was passed over
  if (!isOver(started) && started.away !== away && isSeen()) look(started, trigger)
}

// Ask the backend whether this screen still listens, without taking the place back, and end the listening when not.
async function confirmPlace(started) {
  try {
    await inOrder(() => holdVoiceInput(started.sid, { resume: true }))
  } catch (error) {
    if (error?.code === 'voice_input_elsewhere') closeForElsewhere(started)
    else if (error?.code === 'voice_unknown_session') closeForGoneTab(started)
    // the question could not be asked (the network right after a return): the backend still refuses the sound of a
    // screen that lost the place
    else console.warn('[voice] could not ask whether this screen still listens:', error)
  }
}

// What the app says of its microphone ('paused' and 'resumed' keep the button lit).
function onAppState(started, { state, reason } = {}) {
  if (started.closed) return
  if (state === 'paused') reportAppMic('closed', reason)
  else if (state === 'resumed') {
    reportAppMic('reopened', reason)
    goOnAfterGap(started)
  } else if (state === 'closed') {
    reportAppMic('closed', reason)
    if (run !== started) return
    stopVoiceInput()   // writes out what was held
    sayVoiceInput(tRaw(reason === 'call' ? 'voice.input_call_started' : 'voice.mic_stopped'))
  }
}

// The app opened its microphone again: what was said before the gap is written out, unless another screen listens now.
async function goOnAfterGap(started) {
  await started.opening
  if (isOver(started)) return
  await confirmPlace(started)
  if (isOver(started)) return
  await started.handle?.cut()
}

// Write out what was heard, make sure this screen still holds the place, and open the microphone and the sound again, up
// to REOPENS times. What does not work then stops the listening. The answer is for the record (`reopened`: it got as far
// as asking for the microphone; `opens`: how often).
async function reopen(started, away) {
  const stopped = () => ({ result: started.endedBy || 'stopped' })
  setVoiceInputPhase(started.sid, 'starting')
  const written = closeParts(started)
  started.audioContext?.close().catch(() => {})
  await within(written, LAST_WORDS_WAIT_MS)
  if (isOver(started)) return stopped()
  await confirmPlace(started)
  if (isOver(started)) return stopped()

  const isAway = () => !isSeen() || started.away !== away
  let tried = null
  for (let opens = 1; opens <= REOPENS; opens += 1) {
    if (opens > 1) {
      setVoiceInputPhase(started.sid, 'starting')
      closeParts(started)
      started.audioContext?.close().catch(() => {})
    }
    tried = { reopened: true, opens, ...await openAgain(started, away) }
    if (isOver(started)) return { ...tried, ...stopped() }
    if (!['still-stopped', 'silent'].includes(tried.result) || isAway()) break
  }
  // silence alone is reason to open once more, not to stop: a quiet room may give exact zeros too
  if (tried.result === 'silent' && !isAway()) return { ...tried, result: 'reopened' }
  if (tried.result === 'reopened') return tried
  tried.audioContextAfter = started.audioContext?.state ?? null
  // out of sight again, nothing can be told about the microphone: the next return looks once more
  if (isAway()) {
    if (!started.handle) closeParts(started)
    return { ...tried, result: 'hidden' }
  }
  fail(started, tRaw('voice.mic_stopped'))
  return tried
}

// Open the microphone and the sound once and watch whether they run: 'reopened', 'silent' (it runs but gives only exact
// silence), 'still-stopped', 'refused' or 'timed-out'. Meaningless once the listening is over, which the caller looks at.
async function openAgain(started, away) {
  const { parts } = started   // read now: a microphone that answers late must not count as the current one
  try {
    openMicrophone(started)
    const handle = await within(started.stream.then(() => openParts(started, parts)), REOPEN_WAIT_MS)
    if (handle === LATE) return { result: 'timed-out' }
    if (handle && !isOver(started)) started.handle = handle
    else handle?.close()
  } catch (error) {
    console.warn('[voice] could not open the microphone again:', error)
    return { result: 'refused', error: error?.name || 'Error' }
  }
  if (isOver(started)) return {}
  const { stoppedBy, watched } = await watchMicrophone(started, away, REOPENED_WATCHES)
  let result = 'still-stopped'
  if (!stoppedBy.length) result = 'reopened'
  else if (stoppedBy.every((sign) => sign === 'silent')) result = 'silent'
  return { result, stoppedByAfter: stoppedBy, watchedAfter: watched }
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
  if (started.closed) return
  started.settings = getVoiceSnapshot().conversation[started.sid]
  if (!started.settings) throw new Error(tRaw('voice.conversation_unavailable'))
  started.handle = await openParts(started)
  if (!started.app || !started.handle || isOver(started)) return
  await started.app.start()
  reportAppMic('started')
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

// The line for a listening that could not start: the app's reasons, a refused microphone of the browser, or the error.
// A call of another backend is named by its server.
async function openFailureText(error) {
  if (error?.code === 'call_running') {
    const other = await callElsewhere().catch(() => null)
    return other ? tRaw('voice.talking_elsewhere', { title: other.name }) : tRaw('voice.input_call_running')
  }
  if (error?.code === 'denied') return tRaw('voice.mic_denied_app')
  if (error?.name === 'NotAllowedError' || error?.name === 'NotFoundError') return micRefusedText(error)
  return error?.message || String(error)
}

function fail(started, reason) {
  release(started)
  sayVoiceInput(reason)
}

// The tab it was started from was closed: its listening door is gone, so what was not written out is dropped.
function closeForGoneTab(started) {
  if (started.closed) return
  started.endedBy = 'tab-closed'
  fail(started, tRaw('voice.input_tab_closed'))
}

// Another screen started listening: what was heard here is dropped, so that it is not written out on both.
function closeForElsewhere(started) {
  if (started.closed) return
  started.endedBy = 'elsewhere'
  fail(started, tRaw('voice.input_elsewhere'))
}

function stopTracks(done) {
  done.app?.stop()
  done.stream?.then((stream) => { for (const track of stream.getTracks()) track.stop() }).catch(() => {})
}

function release(done) {
  if (done.closed) return
  done.closed = true
  done.unwatch?.()
  done.unwatchReturn?.()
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
  run?.unwatchReturn?.()
  run?.app?.stop()
  run = null
  clearTimeout(noticeTimer)
  if (getInput().phase || getInput().reason) {
    setVoiceInputPhase(null, null)
    setVoiceInputReason(null)
  }
}
