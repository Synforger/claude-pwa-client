// What happens before the app leaves this screen for another backend's (the button of the tab list): what would be
// lost is asked about once, and the input-only listening is stopped so that its last words reach the input field.

import { getSnapshot as getEphemeral } from '../../state/ephemeral.js'
import { isVoiceInputOn, stopVoiceInput } from '../voice/voiceInput.js'
import { LATE, within } from '../voice/within.js'

// How long the move waits for the last words. Writing out took 7.7 s for 124 s of sound, so this covers more than a
// minute of speech; past it the person says whether to leave without them.
export const LAST_WORDS_LIMIT_MS = 5000

const hasUnsentAttachments = () => Object.values(getEphemeral().attachments).some((items) => items?.length > 0)

// ask(key) shows the question of the i18n key and resolves to the answer. Resolves to whether to leave.
export async function readyToLeave(ask) {
  if (hasUnsentAttachments() && !await ask('servers.attachments_lost')) return false
  if (isVoiceInputOn() && await within(stopVoiceInput(), LAST_WORDS_LIMIT_MS) === LATE) {
    return ask('servers.words_pending')
  }
  return true
}
