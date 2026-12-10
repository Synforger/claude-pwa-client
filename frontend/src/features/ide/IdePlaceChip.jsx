// The small line above the input of a screen in the side panel of VS Code: the window it is in, and the file and lines
// the person is at there. It only shows them. A screen opened any other way has no such line. Placed by
// layout/ChatPanel.jsx.
import { useSyncExternalStore } from 'react'

import { ideWindow } from './ideWindow.js'
import { getIdePlace, subscribeIdePlace } from './idePlace.js'
import './IdePlaceChip.css'

// `VS Code <window> · <file>:<start>-<end>`: the selected lines, else the lines in view. The window alone while the
// editor shows no file.
function placeText(windowName, place) {
  const head = `VS Code ${windowName}`
  if (!place?.file) return head
  const fileName = place.file.split(/[\\/]/).pop()
  const lines = place.selection || place.visible
  return lines ? `${head} · ${fileName}:${lines.start}-${lines.end}` : `${head} · ${fileName}`
}

export default function IdePlaceChip() {
  const place = useSyncExternalStore(subscribeIdePlace, getIdePlace)
  const here = ideWindow()
  if (!here) return null
  return (
    <div className="ide-place-bar">
      <span className="ide-place-chip" data-testid="ide-place">{placeText(place?.name || here.name, place)}</span>
    </div>
  )
}
