// The card that adds a row to the table of accounts by tier: a tier is picked among those a tab works in, and the
// rest of the row shows once it is picked.
import { useCallback, useState } from 'react'
import { useT } from '../../i18n/t.js'
import { SaveBar, SelectField, TextField } from './SettingsFields.jsx'
import { useReportDirty } from './SettingsDirty.js'
import { labelOfTier, rowUpdate } from './tierAccountsDraft.js'
import { useCardSave } from './useCardSave.js'

/** `choices` = [{ mark, tier }] with no row yet, `defaults` = { parent, child } a new row starts with, `options` the
 *  accounts as [{ value, label }]. onSave(update) → { ok, reasons }. */
export default function TierAccountAddCard({ choices, defaults, options, onSave }) {
  const t = useT()
  const [draft, setDraft] = useState(null)   // null until a tier is picked
  const add = useCallback(async (update) => {
    const result = await onSave(update)
    if (result.ok) setDraft(null)
    return result
  }, [onSave])
  const { saving, reasons, run } = useCardSave(add)
  useReportDirty('tier:add', draft !== null)
  const set = field => value => setDraft(prev => ({ ...prev, [field]: value }))
  const pick = (mark) => {
    const choice = choices.find(c => c.mark === mark)
    setDraft(choice ? { mark, label: labelOfTier(choice.tier), ...defaults } : null)
  }
  const lacksLabel = draft !== null && !draft.label.trim()

  return (
    <section className="settings-card" data-testid="settings-tier-add">
      <header className="settings-card-head">
        <span className="settings-card-name">{t('settings.tiers.add_title')}</span>
      </header>
      <SelectField label={t('settings.tiers.pick_label')} value={draft?.mark ?? ''} onChange={pick}
        options={[{ value: '', label: t('settings.tiers.pick') }, ...choices.map(c => ({ value: c.mark, label: c.tier }))]}
        testId="settings-tier-add-tier" />
      {draft && (
        <>
          <TextField label={t('settings.tiers.label')} value={draft.label} onChange={set('label')} invalid={lacksLabel}
            error={t('settings.tiers.need_label')} testId="settings-tier-add-label" />
          <div className="settings-tier-accounts">
            <SelectField label={t('settings.tiers.parent')} value={draft.parent} options={options} onChange={set('parent')}
              testId="settings-tier-add-parent" />
            <SelectField label={t('settings.tiers.child')} value={draft.child} options={options} onChange={set('child')}
              testId="settings-tier-add-child" />
          </div>
          <SaveBar dirty invalid={lacksLabel} saving={saving} saved={false} reasons={reasons} action={t('settings.tiers.add')}
            onSave={() => run(rowUpdate(draft.mark, { label: draft.label.trim(), parent: draft.parent, child: draft.child }))}
            testId="settings-tier-add-save" />
        </>
      )}
    </section>
  )
}
