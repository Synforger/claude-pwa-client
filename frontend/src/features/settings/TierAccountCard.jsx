// One card of the table of accounts by tier on the settings screen: the account the tab of a tier belongs to and the
// account its child tabs start on, each chosen among "default (the value of the row)" and "<account> only". A row has a
// name and can be removed; the card of the tiers no hierarchy holds (`mark` null) has neither. The card of a hierarchy
// saves all the tiers inside it, and removes the rows of single tiers there; the card of a single tier saves its row.
// The values of the row (the default) are changed under "change the default values".
import { useState } from 'react'
import { useT } from '../../i18n/t.js'
import { SaveBar, SelectField, TextField } from './SettingsFields.jsx'
import { useReportDirty } from './SettingsDirty.js'
import { accountLostBy, hierarchyBody, onlyDraft, onlyOf, rowUpdate } from './tierAccountsDraft.js'
import { useCardSave } from './useCardSave.js'
import { useDraft } from './useDraft.js'

/** `row` = { label, parent, child, only, resolved } of the settings answer (`parent` null while the tabs stay where they
 *  are), `tier` the name of its tier where a tab of the list works in it, `options` the accounts as [{ value, label }],
 *  `accounts` the accounts of the answer. `hierarchy` = the card saves a hierarchy. onSave(request) → { ok, reasons }
 *  takes `{ body }` (the write of a hierarchy) or `{ update }` (PUT /settings). `children` shows under the save button. */
export default function TierAccountCard({ mark, row, tier, options, accounts, hierarchy = false, onSave, children }) {
  const t = useT()
  const isDefault = mark === null
  const stored = { label: row.label ?? '', parent: row.parent ?? '', child: row.child ?? '', ...onlyDraft(row) }
  const [draft, setDraft] = useDraft(stored, JSON.stringify(stored))
  const [editingDefaults, setEditingDefaults] = useState(false)
  const { saving, reasons, saved, run } = useCardSave(onSave)
  const set = field => value => setDraft(prev => ({ ...prev, [field]: value }))
  const changed = Object.keys(stored).some(field => (field === 'label' ? draft.label.trim() : draft[field]) !== stored[field])
  // The backend takes the two accounts together, so the child's cannot be chosen while the parents stay where they are.
  // A hierarchy writes the accounts whether or not they changed (it also overwrites the rows inside it), so it needs both.
  // An `only` for the parent stands in for the value the row has none of.
  const parentValue = draft.parent || draft.onlyParent
  const lacksParent = (changed || hierarchy) && !parentValue
  const lacksLabel = !isDefault && !draft.label.trim()
  useReportDirty(`tier:${mark ?? 'default'}`, changed)
  const values = { label: draft.label.trim(), parent: parentValue, child: draft.child, only: onlyOf(draft) }
  const save = () => run(hierarchy ? { body: hierarchyBody(mark, values) } : { update: rowUpdate(mark, values) })
  const name = isDefault ? t('settings.tiers.default_name')
    : hierarchy ? t('settings.tiers.hierarchy_name', { label: row.label }) : row.label
  const parentOptions = stored.parent ? options : [{ value: '', label: t('settings.tiers.as_is') }, ...options]
  const valueName = (value, list) => list.find(option => option.value === value)?.label ?? t('settings.tiers.as_is')
  const choices = value => [
    { value: '', label: t('settings.tiers.by_default', { value: valueName(value, parentOptions) }) },
    ...options.map(option => ({ value: option.value, label: t('settings.tiers.only_option', { account: option.label }) })),
  ]
  const lost = draft.onlyParent ? accountLostBy(accounts, draft.onlyParent) : null
  // with no default value of its own, an only parent is also written as the default value (the row needs both)
  const writesDefault = !draft.parent && draft.onlyParent
    ? options.find(option => option.value === draft.onlyParent)?.label ?? draft.onlyParent : null

  return (
    <section className="settings-card" data-testid={`settings-tier-${mark ?? 'default'}`}>
      <header className="settings-card-head">
        <span className="settings-card-name">{name}</span>
        {!isDefault && (
          <button type="button" className="modal-cancel-btn" disabled={saving} onClick={() => run({ update: rowUpdate(mark, null) })}
            data-testid="settings-tier-remove">
            {t(hierarchy ? 'settings.tiers.remove_hierarchy' : 'settings.tiers.remove')}
          </button>
        )}
      </header>
      {tier && <div className="settings-note settings-tier-path">{t('settings.tiers.tier', { tier })}</div>}
      {!isDefault && (
        <TextField label={t('settings.tiers.label')} value={draft.label} onChange={set('label')} invalid={lacksLabel}
          error={t('settings.tiers.need_label')} testId="settings-tier-label" />
      )}
      <div className="settings-tier-accounts">
        <SelectField label={t('settings.tiers.parent')} value={draft.onlyParent}
          options={choices(draft.parent)} onChange={set('onlyParent')} testId="settings-tier-only-parent" />
        <SelectField label={t('settings.tiers.child')} value={draft.onlyChild}
          options={choices(draft.child)} onChange={set('onlyChild')} testId="settings-tier-only-child" />
      </div>
      {lost && (
        <div className="settings-note warn" data-testid="settings-tier-only-parent-note">
          {t('settings.tiers.only_parent_note', { account: lost })}
        </div>
      )}
      <button type="button" className="modal-edit-btn settings-tier-defaults-toggle" aria-expanded={editingDefaults}
        onClick={() => setEditingDefaults(open => !open)} data-testid="settings-tier-defaults-toggle">
        {t(editingDefaults ? 'settings.tiers.defaults_close' : 'settings.tiers.defaults_open')}
      </button>
      {editingDefaults && (
        <div className="settings-tier-accounts" data-testid="settings-tier-defaults">
          <SelectField label={t('settings.tiers.default_parent')} value={draft.parent} options={parentOptions}
            onChange={set('parent')} testId="settings-tier-parent" />
          <SelectField label={t('settings.tiers.default_child')} value={draft.child} options={options}
            onChange={set('child')} testId="settings-tier-child" />
        </div>
      )}
      {lacksParent && <div className="settings-note warn">{t('settings.tiers.need_parent')}</div>}
      {writesDefault && (
        <div className="settings-note" data-testid="settings-tier-writes-default">
          {t('settings.tiers.only_writes_default', { account: writesDefault })}
        </div>
      )}
      <SaveBar dirty={(changed || hierarchy) && !lacksParent} invalid={lacksLabel} saving={saving} saved={saved}
        reasons={reasons} action={hierarchy ? t('settings.tiers.save_hierarchy') : undefined} onSave={save}
        testId="settings-tier-save" />
      {hierarchy && <div className="settings-note" data-testid="settings-tier-overwrite">{t('settings.tiers.overwrite_note')}</div>}
      {children}
    </section>
  )
}
