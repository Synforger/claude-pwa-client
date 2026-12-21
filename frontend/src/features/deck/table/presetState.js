// The named views of this machine's screen, as the screen holds them: the presets (a name, the screen it is for and the view), the preset each screen opens with, and what the last read or write came to. Read from the backend
// the first time something asks (`GET /deck/operator/view-presets`), and written whole after each change (`PUT`): a refusal or a failure is kept as `failed`. The presets live on the machine of the backend, not in a book, so
// the PC and the iPhone that look at one machine share them. Read by the face and the band; written by the face.

import { useEffect, useSyncExternalStore } from 'react'
import { createStore } from '../../../state/_store.js'
import { fetchViewPresets, putViewPresets } from '../deckApi.js'

/** The screens a preset is for: the task seat, and the page of a row. */
export const SCREEN_TASKS = 'tasks'
export const SCREEN_PAGE = 'page'

const EMPTY = Object.freeze({ loaded: false, available: true, presets: Object.freeze([]), defaults: Object.freeze({}), failed: false })
const store = createStore(EMPTY, { name: 'deck-view-presets' })
let loading = null

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

const keptOf = (answer) => ({ loaded: true, available: answer.available !== false, presets: answer.presets ?? [], defaults: answer.defaults ?? {}, failed: false })

/** Read the presets from the backend once (a second ask waits for the first); a read that fails leaves the state as it was, marked `failed`. */
export function loadPresets() {
  if (!loading) {
    loading = fetchViewPresets().then((answer) => store.setState(keptOf(answer)), () => store.setState((state) => ({ ...state, failed: true }))).finally(() => { loading = null })
  }
  return loading
}

/** Put what the screen holds in the backend's place of what it kept, and take the answer. The error of a refusal is thrown as `DeckApiError`. */
async function keep(presets, defaults) {
  try {
    store.setState(keptOf(await putViewPresets({ presets, defaults })))
  } catch (error) {
    store.setState((state) => ({ ...state, failed: true }))
    throw error
  }
}

/** The preset of a screen by its name. */
export const presetOf = (state, screen, name) => state.presets.find((preset) => preset.screen === screen && preset.name === name) ?? null

/** Keep `view` under `name` for `screen` (a preset of that name is put over). */
export function savePreset(screen, name, view) {
  const { presets, defaults } = store.getSnapshot()
  const rest = presets.filter((preset) => !(preset.screen === screen && preset.name === name))
  return keep([...rest, { name, screen, view }], defaults)
}

/** Take the preset away; the screen's default goes with it when it was that one. */
export function removePreset(screen, name) {
  const { presets, defaults } = store.getSnapshot()
  const rest = Object.fromEntries(Object.entries(defaults).filter(([one, chosen]) => !(one === screen && chosen === name)))
  return keep(presets.filter((preset) => !(preset.screen === screen && preset.name === name)), rest)
}

/** Make the preset the one `screen` opens with (`name` null: none is). */
export function setDefaultPreset(screen, name) {
  const { presets, defaults } = store.getSnapshot()
  const { [screen]: _gone, ...rest } = defaults
  return keep(presets, name === null ? rest : { ...rest, [screen]: name })
}

/** Forget what was read (a test starts from the same place). */
export function resetPresets() {
  loading = null
  store.setState(EMPTY)
}

/** @returns {typeof EMPTY} the state; it asks the backend for the presets the first time a screen holds it */
export function usePresetState() {
  const state = useSyncExternalStore(subscribe, getSnapshot)
  useEffect(() => { if (!getSnapshot().loaded) loadPresets() }, [])
  return state
}
