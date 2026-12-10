// Wiring entry of features/ide: the screen inside the side panel of VS Code.
//
// It remembers which window it is in (ideWindow, sent along with a message), holds where the person is in that window
// (idePlace), and takes the line the backend adds to such a message off the text that is shown (hideIdeLine).

export { ideWindow } from './ideWindow.js'
export { getIdePlace, subscribeIdePlace } from './idePlace.js'
export { hideIdeLine } from './ideLine.js'
