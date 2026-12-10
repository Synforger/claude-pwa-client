// The small line above the input of a screen in the side panel of VS Code: the window it is in, and the file and lines
// the person is at there. It only shows them. A screen opened any other way has no such line. Placed by
// layout/ChatPanel.jsx.
import { useSyncExternalStore } from 'react'

import { ideWindow } from './ideWindow.js'
import { getIdePlace, subscribeIdePlace } from './idePlace.js'
import './IdePlaceChip.css'

// The two parts of `VS Code <window> · <file>:<start>-<end>`: the names, which are cut short when the panel is narrow,
// and the lines, which are always shown whole. The lines are the selected ones, else the ones in view. The window alone
// while the editor shows no file.
function placeParts(windowName, place) {
  const head = `VS Code ${windowName}`
  if (!place?.file) return { names: head, lines: '' }
  const range = place.selection || place.visible
  return {
    names: `${head} · ${place.file.split(/[\\/]/).pop()}`,
    lines: range ? `:${range.start}-${range.end}` : '',
  }
}

export default function IdePlaceChip() {
  const place = useSyncExternalStore(subscribeIdePlace, getIdePlace)
  const here = ideWindow()
  if (!here) return null
  const { names, lines } = placeParts(place?.name || here.name, place)
  return (
    <div className="ide-place-bar">
      <span className="ide-place-chip" data-testid="ide-place">
        <span className="ide-place-names">{names}</span>
        <span>{lines}</span>
      </span>
    </div>
  )
}
