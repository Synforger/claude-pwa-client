// The buttons of the zoom of the frame they stand in (`ZoomPane.jsx`): the screen puts them in its heading row, at the right. No "fit": a screen of words has no whole to draw in one screen.

import { useZoomPane } from './ZoomContext.js'
import ZoomButtons from './ZoomButtons.jsx'

/** @param {{ t: (key: string, vars?: object) => string }} props */
export default function ZoomControl({ t }) {
  const { screen, zoom } = useZoomPane()
  return <ZoomButtons screen={screen} zoom={zoom} t={t} />
}
