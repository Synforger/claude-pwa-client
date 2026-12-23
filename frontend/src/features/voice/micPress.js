// What a press of the microphone button of the input field does (the table of cases: docs/reference/voice.md). A tab's
// conversation is in voice.js, the input-only listening in voiceInput.js; only one of them takes the microphone for a
// press. Called by VoiceButtons.

import { getSnapshot as getVoiceSnapshot } from '../../state/voice.js'
import { getSnapshot as getMicMode, setMicMode } from '../../state/micMode.js'
import { getSnapshot as getSessions } from '../../state/sessions.js'
import { tRaw } from '../../i18n/t.js'
import { fixedSid, onTalkingElsewhere, toggleMic } from './voice.js'
import { isVoiceInputOn, sayVoiceInput, startVoiceInput, stopVoiceInput } from './voiceInput.js'

// a conversation that was not started because the app holds a call of another backend
onTalkingElsewhere((name) => sayVoiceInput(tRaw('voice.talking_elsewhere', { title: name })))

// sid = the tab whose button was pressed (null when no tab is open). chosen = the way picked in the menu of the long
// press ('conversation' | 'input'); a short press gives none and uses the way picked last on this device.
export function pressMic(sid, chosen) {
  sayVoiceInput(null)
  if (chosen) setMicMode(chosen)
  if (isVoiceInputOn()) {
    stopVoiceInput()
    // a press on any tab stops the input-only listening; only picking the conversation goes on to start one
    if (chosen !== 'conversation') return
  }
  const voice = getVoiceSnapshot()
  if (!sid || !voice.listen[sid]) return
  const held = fixedSid()
  if (held && held !== sid) {
    const title = getSessions().sessions.find((session) => session.id === held)?.title || held
    sayVoiceInput(tRaw('voice.talking_elsewhere', { title }))
    return
  }
  // a tab that cannot speak has the input-only way alone, whatever was picked
  const way = voice.listenOnly[sid] ? 'input' : getMicMode().mode
  if (!held && way === 'input') startVoiceInput(sid)
  else toggleMic(sid)
}
