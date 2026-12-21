// A sentence of a row that may name what the work made (a PR, a commit, a path, a command, another row), drawn at the one place that decides how it is drawn. The refs unit's `refs/RefText.jsx`
// (`{ text, titleOf, onOpenRow }`) takes the place of the body when it is in; until then a sentence is its own text. Used by `SheetFields.jsx` and `pages/PageTimeline.jsx`.

/** @param {{ text: string, titleOf?: (id: number) => string | null, onOpenRow?: (id: number) => void }} props */
export default function RefLine({ text }) {
  return <>{text}</>
}
