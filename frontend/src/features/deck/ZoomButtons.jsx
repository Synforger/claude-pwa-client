// The buttons of a screen's zoom, in a row at the right of the screen's own bar: out (−), the zoom in percent (pressed, it returns to 100%), in (+), and "fit" that
// draws the whole of the screen in one screen (only a screen that can measure what it takes to fit has it). The fingers and the wheel do the same (`useZoom.js`).

import { zoomPercent } from './zoomState.js'
import './Zoom.css'

/** @param {{ screen: string, zoom: ReturnType<import('./useZoom.js').useZoom>, onFit?: () => void, t: (key: string, vars?: object) => string }} props
    `onFit` is the screen's own measure of what it takes to fit (each screen draws something else); a screen with none has no "fit". */
export default function ZoomButtons({ screen, zoom, onFit, t }) {
  return (
    <div className="deck-zoom" role="group" aria-label={t('deck.zoom')} data-testid="deck-zoom" data-screen={screen}>
      <button type="button" className="deck-choice deck-zoom-button" onClick={zoom.zoomOut} disabled={!zoom.canZoomOut} aria-label={t('deck.zoom_out')} title={t('deck.zoom_out')} data-testid="deck-zoom-out">−</button>
      <button type="button" className="deck-choice deck-zoom-button deck-zoom-percent" onClick={zoom.reset} title={t('deck.zoom_reset', { percent: zoomPercent(zoom.zoom) })} data-testid="deck-zoom-reset">{zoomPercent(zoom.zoom)}</button>
      <button type="button" className="deck-choice deck-zoom-button" onClick={zoom.zoomIn} disabled={!zoom.canZoomIn} aria-label={t('deck.zoom_in')} title={t('deck.zoom_in')} data-testid="deck-zoom-in">+</button>
      {onFit && <button type="button" className="deck-choice deck-zoom-button deck-zoom-fit" onClick={onFit} title={t('deck.zoom_fit')} data-testid="deck-zoom-fit">{t('deck.zoom_fit_short')}</button>}
    </div>
  )
}
