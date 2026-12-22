// The named views of this machine's screen, as the screen holds them: the presets (a name, the screen it is for and the view), the preset each screen opens with, and what the last read or write came to. Read from the backend
// the first time something asks (`GET /deck/operator/view-presets`), and written after each change: the change reads them again first and puts the whole of them (`PUT`), so what another window kept stays; a refusal or a failure is kept as `failed`. The presets live on the machine of the backend, not in a book, so
// the PC and the iPhone that look at one machine share them. Read by the face and the band; written by the face.

import { useEffect, useSyncExternalStore } from 'react'
import { createStore } from '../../../state/_store.js'
import { fetchViewPresets, putViewPresets } from '../deckApi.js'

/** The screen a preset is for when it is the task seat's (a page of a row has one screen word per kind of page and view: `pages/pageGroup.js`). */
export const SCREEN_TASKS = 'tasks'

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

/**
 * Change what the backend keeps: read it again, let `edit` make the next presets and defaults out of what was just read, and put them in its place (the put is the whole of them, so what another window kept in
 * the meantime stays). A read that fails writes nothing. The error of a refusal is thrown as `DeckApiError`.
 * @param {(kept: ReturnType<typeof keptOf>) => { presets: object[], defaults: Record<string, string> }} edit
 */
async function change(edit) {
  try {
    const next = edit(keptOf(await fetchViewPresets()))
    store.setState(keptOf(await putViewPresets(next)))
  } catch (error) {
    store.setState((state) => ({ ...state, failed: true }))
    throw error
  }
}

/** The preset of a screen by its name. */
export const presetOf = (state, screen, name) => state.presets.find((preset) => preset.screen === screen && preset.name === name) ?? null

/** Keep `view` under `name` for `screen` (a preset of that name is put over). */
export const savePreset = (screen, name, view) => change(({ presets, defaults }) => ({
  presets: [...presets.filter((preset) => !(preset.screen === screen && preset.name === name)), { name, screen, view }],
  defaults,
}))

/** Take the preset away; the screen's default goes with it when it was that one. */
export const removePreset = (screen, name) => change(({ presets, defaults }) => ({
  presets: presets.filter((preset) => !(preset.screen === screen && preset.name === name)),
  defaults: Object.fromEntries(Object.entries(defaults).filter(([one, chosen]) => !(one === screen && chosen === name))),
}))

/** Make the preset the one `screen` opens with (`name` null: none is). */
export const setDefaultPreset = (screen, name) => change(({ presets, defaults }) => {
  const { [screen]: _gone, ...rest } = defaults
  return { presets, defaults: name === null ? rest : { ...rest, [screen]: name } }
})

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
