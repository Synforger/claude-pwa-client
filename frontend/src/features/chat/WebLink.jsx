// One link out of a reply. Used by the links in the text (MessageRenderer.jsx) and the cards under the bubble
// (linkCards/LinkCards.jsx), so both open the same way.
import { isHomeScreenWebApp, openInBrowser } from '../../_common/externalBrowser.js'

export default function WebLink({ href, children, ...attributes }) {
  // In the home screen web app a new tab is a viewer inside the app, so the URL goes to the outside browser
  // (_common/externalBrowser.js).
  const toBrowser = (event) => {
    if (!isHomeScreenWebApp() || !/^https?:\/\//i.test(href || '')) return
    event.preventDefault()
    openInBrowser(href)
  }
  return <a {...attributes} href={href} target="_blank" rel="noreferrer" onClick={toBrowser}>{children}</a>
}
