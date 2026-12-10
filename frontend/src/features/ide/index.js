// Wiring entry of features/ide: the screen inside the side panel of VS Code.
//
// It remembers which window it is in (ideWindow, sent along with a message), holds where the person is in that window
// (idePlace), and takes the line the backend adds to such a message off the text that is shown (hideIdeLine).

import { ideWindow } from './ideWindow.js'
import { listenIdePlace } from './idePlace.js'

export { ideWindow }
export { getIdePlace, subscribeIdePlace } from './idePlace.js'
export { hideIdeLine } from './ideLine.js'

// From the moment the code runs, not from a mount: the extension posts the place once, when the frame has loaded.
if (typeof window !== 'undefined' && ideWindow()) listenIdePlace(window)
