// The part of the face that keeps the views of this machine: the presets of the screen (a press puts one back, "default" makes the screen open with it, ✕ takes it away) and a field to keep the view in force now
// under a name. The presets live in the backend of this machine, so another machine has its own; a machine that keeps none says so.

import { useState } from 'react'
import { applyPreset, saveCurrentAs } from './useViewPage.js'
import { removePreset, setDefaultPreset, usePresetState } from './presetState.js'

/** @param {{ screen: string, t: Function, apply?: (preset: object) => void, save?: (screen: string, name: string) => Promise<unknown> }} props `screen` is the screen the presets are for; `apply` puts one back and `save` keeps the view in force (the task seat's by default) */
export default function PresetPart({ screen, t, apply = applyPreset, save: keep = saveCurrentAs }) {
  const state = usePresetState()
  const [name, setName] = useState('')
  const [note, setNote] = useState(null)
  const mine = state.presets.filter((preset) => preset.screen === screen)
  // what the machine kept is not known until it has been read, and a write made then would put the few the screen holds in place of all of them
  const unread = !state.loaded
  const run = (work, done) => work().then(() => setNote(done), () => setNote('failed'))
  const save = () => {
    const trimmed = name.trim()
    if (trimmed) run(() => keep(screen, trimmed), 'saved').then(() => setName(''))
  }
  return (
    <div className="deck-display-part" data-part="presets" data-testid="deck-view-presets-part">
      <strong>{t('deck.view_presets')}</strong>
      {!state.available && <span className="deck-display-note" data-testid="deck-view-presets-unavailable">{t('deck.view_presets_unavailable')}</span>}
      {state.available && mine.length === 0 && <span className="deck-display-note" data-testid="deck-view-presets-empty">{t('deck.view_presets_none')}</span>}
      {mine.map((preset) => {
        const isDefault = state.defaults[screen] === preset.name
        return (
          <div key={preset.name} className="deck-preset" data-testid="deck-view-preset" data-name={preset.name}>
            <button type="button" className="deck-choice deck-preset-name" onClick={() => apply(preset)} data-testid="deck-view-preset-apply">{preset.name}</button>
            <button type="button" className="deck-choice" aria-pressed={isDefault} disabled={unread} onClick={() => run(() => setDefaultPreset(screen, isDefault ? null : preset.name), 'default')} data-testid="deck-view-preset-default">
              {t(isDefault ? 'deck.view_preset_default_on' : 'deck.view_preset_default')}
            </button>
            <button type="button" className="deck-choice" aria-label={t('deck.view_preset_remove')} disabled={unread} onClick={() => run(() => removePreset(screen, preset.name), 'removed')} data-testid="deck-view-preset-remove">✕</button>
          </div>
        )
      })}
      {state.available && (
        <div className="deck-preset-save">
          <input type="text" value={name} placeholder={t('deck.view_preset_name')} maxLength={80} onChange={(event) => setName(event.target.value)} onKeyDown={(event) => event.key === 'Enter' && save()} data-testid="deck-view-preset-name" />
          <button type="button" className="deck-choice" disabled={unread || !name.trim()} onClick={save} data-testid="deck-view-preset-save">{t('deck.view_preset_save')}</button>
        </div>
      )}
      <span className="deck-display-note" role={note === 'failed' ? 'alert' : undefined} data-testid="deck-view-preset-note">{t({ failed: 'deck.view_preset_failed', saved: 'deck.view_preset_saved', removed: 'deck.view_preset_removed', default: 'deck.view_preset_default_set' }[note] ?? 'deck.view_presets_note')}</span>
    </div>
  )
}
