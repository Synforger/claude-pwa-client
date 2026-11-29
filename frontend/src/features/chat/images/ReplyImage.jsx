// An image of a message that is a file on the host, shown by its smaller picture. Used by
// features/chat/MessageRenderer.jsx. The picture is read once its place comes near the screen; a file that cannot be
// shown leaves `missing`.

import { useEffect, useRef, useState } from 'react'
import { loadShrunkImage, peekShrunkImage } from './shrunkImages.js'

// Read from this far above and below the screen (about one iPhone screen ahead, so a picture is there when it is
// scrolled to).
const NEAR_MARGIN = '800px 0px'

export default function ReplyImage({ path, alt, onOpen, missing }) {
  const ref = useRef(null)
  const [shown, setShown] = useState(() => ({ path, url: peekShrunkImage(path), failed: false }))
  const current = shown.path === path ? shown : { path, url: peekShrunkImage(path), failed: false }
  useEffect(() => {
    let cancelled = false
    let observer = null
    const load = () => loadShrunkImage(path).then((url) => {
      if (!cancelled) setShown({ path, url, failed: url == null })
    })
    if (typeof IntersectionObserver === 'undefined' || !ref.current) load()
    else {
      observer = new IntersectionObserver((entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return
        observer.disconnect()
        load()
      }, { root: ref.current.closest('.messages'), rootMargin: NEAR_MARGIN })
      observer.observe(ref.current)
    }
    return () => { cancelled = true; observer?.disconnect() }
  }, [path])
  if (current.failed) return missing
  // The same element holds the place while the picture is read, so that its nearness to the screen can be watched.
  if (!current.url) return <span ref={ref} className="md-image-waiting" />
  return (
    <img
      ref={ref}
      className="md-image"
      src={current.url}
      alt={alt}
      loading="lazy"
      onError={() => setShown({ path, url: null, failed: true })}
      onClick={onOpen}
    />
  )
}
