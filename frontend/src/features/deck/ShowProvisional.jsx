// The check of the bars of the task seat and of the calendar seat that shows the provisional rows (what the tabs put forward and the operator
// has not decided), which the views leave out unless it is on. They stand dashed when they show. Used by TaskBar.jsx and CalendarBar.jsx.

/** @param {{ checked: boolean, onChange: (checked: boolean) => void, t: Function }} props */
export default function ShowProvisional({ checked, onChange, t }) {
  return (
    <label className="deck-task-closed">
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} data-testid="deck-task-provisional" />
      {t('deck.show_provisional')}
    </label>
  )
}
