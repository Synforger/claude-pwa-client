// A bar and "done / all" for the rows below a goal or a project.

export default function Progress({ done, total, label }) {
  return (
    <span className="deck-progress" data-testid="deck-list-progress" data-done={done} data-total={total}>
      <span className="deck-progress-bar" aria-hidden="true"><i style={{ width: `${total > 0 ? (done / total) * 100 : 0}%` }} /></span>
      {label}
    </span>
  )
}
