// The two inputs the parts of the face share: a check and a radio, each with its words.

export function Check({ checked, onChange, testId, children }) {
  return (
    <label className="deck-display-check">
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} data-testid={testId} />
      {children}
    </label>
  )
}

export function Radio({ name, value, checked, onChange, testId, children }) {
  return (
    <label className="deck-display-check">
      <input type="radio" name={name} value={value} checked={checked} onChange={() => onChange(value)} data-testid={testId} />
      {children}
    </label>
  )
}
