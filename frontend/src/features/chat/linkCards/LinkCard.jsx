// One link card: the picture of the linked page when it gives one, its title (else the text of the link) and the
// domain. Used by LinkCards.jsx. What the page says of itself is asked of the backend when the card comes into view
// (linkPreview.js); the picture is then read from its site by the screen, without a Referer.
import { useEffect, useRef, useState } from 'react'
import WebLink from '../WebLink.jsx'
import { knownPreview, loadPreview, removePreviewImage } from './linkPreview.js'

// The preview of `url`, asked for once the element of `ref` is seen.
function usePreview(ref, url) {
  const [preview, setPreview] = useState(() => knownPreview(url))
  const isKnown = preview !== undefined
  useEffect(() => {
    const element = ref.current
    if (isKnown || !element || typeof IntersectionObserver === 'undefined') return undefined
    let isShown = true
    const observer = new IntersectionObserver((entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return
      observer.disconnect()
      loadPreview(url).then((answer) => { if (isShown) setPreview(answer) })
    })
    observer.observe(element)
    return () => {
      isShown = false
      observer.disconnect()
    }
  }, [ref, url, isKnown])
  return [preview, () => setPreview(removePreviewImage(url))]
}

export default function LinkCard({ card }) {
  const ref = useRef(null)
  const [preview, removeImage] = usePreview(ref, card.url)
  const title = preview?.title || card.title
  return (
    <WebLink ref={ref} href={card.url} className="link-card" data-testid="link-card">
      {preview?.image && (
        <img className="link-card-image" src={preview.image} alt="" referrerPolicy="no-referrer" onError={removeImage} />
      )}
      <span className="link-card-text">
        {title && <span className="link-card-title">{title}</span>}
        <span className="link-card-domain">{card.domain}</span>
      </span>
    </WebLink>
  )
}
