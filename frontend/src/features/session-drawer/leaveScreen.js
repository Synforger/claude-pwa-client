// Leaving this screen of the iPhone app for another backend's, by the button of the tab list or for a link that opened
// the app (LeaveAsk.jsx). What would be lost is asked about once, and the input-only listening is stopped so that its
// last words reach the input field. One leaving is under way at a time, so one question is on the screen at a time.

import { createStore } from '../../state/_store.js'
import { getSnapshot as getEphemeral } from '../../state/ephemeral.js'
import { isVoiceInputOn, stopVoiceInput } from '../voice/voiceInput.js'
import { LATE, within } from '../voice/within.js'

// How long the move waits for the last words. Writing out took 7.7 s for 124 s of sound, so this covers more than a
// minute of speech; past it the person says whether to leave without them.
export const LAST_WORDS_LIMIT_MS = 5000

// The question on the screen: the i18n key of its text, or null.
const question = createStore({ key: null }, { name: 'leaveQuestion' })
export const subscribe = (listener) => question.subscribe(listener)
export const getSnapshot = () => question.getSnapshot()

let answer = null     // resolves the question on the screen
let wanted = null     // { go, stay } of the leaving under way; null once it is taken back
let checking = false

function ask(key) {
  if (!wanted) return Promise.resolve(false)
  return new Promise((resolve) => {
    answer = resolve
    question.setState({ key })
  })
}

export function answerQuestion(yes) {
  const resolve = answer
  answer = null
  question.setState({ key: null })
  resolve?.(yes)
}

const hasUnsentAttachments = () => Object.values(getEphemeral().attachments).some((items) => items?.length > 0)

// Whether to leave: asks about what would be lost and waits for the last words.
async function ready() {
  if (hasUnsentAttachments() && !await ask('servers.attachments_lost')) return false
  if (!isVoiceInputOn()) return true
  // a stop that fails leaves the last words out as well
  const stopped = await within(stopVoiceInput(), LAST_WORDS_LIMIT_MS).catch(() => LATE)
  return stopped === LATE ? ask('servers.words_pending') : true
}

// Leave, unless the person would rather stay: go() moves, stay() (optional) says it will not. Asked again while the
// questions of an earlier request are open, the later request takes its place and no second question is shown.
export async function leaveFor(request) {
  wanted = request
  if (checking) return
  checking = true
  const leave = await ready()
  checking = false
  const last = wanted
  wanted = null
  await (leave ? last?.go() : last?.stay?.())
}

// Nothing waits for the answer any more: close the question, and neither go nor stay.
export function takeBack() {
  wanted = null
  answerQuestion(false)
}

export function _resetForTest() {
  wanted = null
  answerQuestion(false)
  checking = false
}
