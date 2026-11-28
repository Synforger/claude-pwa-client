// Turns the text of a ```svg block into the address of an image. Called by the figure block of a reply.
//
// The drawing is only ever shown through <img>, where a browser runs no script of the SVG, loads nothing it names and
// keeps its styles to itself. It is never put into the page's own tree.

const SVG_NAMESPACE = 'http://www.w3.org/2000/svg'
const XLINK_NAMESPACE = 'http://www.w3.org/1999/xlink'
const ROOT_START = /<svg(?=[\s/>])/
const ROOT_TAG = /<svg(?=[\s/>])[^>]*>/

// Namespaces a drawing written by hand tends to leave out; without them an <img> shows nothing.
function withNamespaces(text) {
  const root = ROOT_TAG.exec(text)?.[0] ?? ''
  let added = ''
  if (!/\sxmlns\s*=/.test(root)) added += ` xmlns="${SVG_NAMESPACE}"`
  if (text.includes('xlink:') && !text.includes('xmlns:xlink')) added += ` xmlns:xlink="${XLINK_NAMESPACE}"`
  return text.replace(ROOT_START, `<svg${added}`)
}

// A `data:` address of the drawing, or null when the text is not one well-formed SVG document.
export function svgImageSource(source) {
  const text = source.trim()
  if (!ROOT_START.test(text)) return null
  const document = new DOMParser().parseFromString(withNamespaces(text), 'image/svg+xml')
  const root = document.documentElement
  if (root.localName !== 'svg' || document.getElementsByTagName('parsererror').length > 0) return null
  // A drawing sized only by its viewBox (or in percent) has no size of its own as an image: give it the viewBox's.
  const box = (root.getAttribute('viewBox') ?? '').trim().split(/[\s,]+/).map(Number)
  const sized = ['width', 'height'].every((name) => root.hasAttribute(name) && !root.getAttribute(name).includes('%'))
  if (!sized && box.length === 4 && box[2] > 0 && box[3] > 0) {
    root.setAttribute('width', String(box[2]))
    root.setAttribute('height', String(box[3]))
  }
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(root))}`
}
