// The fakes of the tests of a reply's images: the backend's image door (`/file/raw`), and the image decoding, canvas
// and blob URLs that jsdom lacks. Used by the tests of this folder and by ../MessageRenderer.image.test.jsx.
import { vi } from 'vitest'

/**
 * Installs the fakes. `files` maps a path to `{ status, type, etag, width, height }`, each optional (a file without
 * `width` cannot be decoded); a path it lacks is `fallback`. What was asked and drawn is read from the returned object.
 */
export function installFakePictures(files, fallback = { status: 404 }) {
  const asked = []
  const decoded = []
  const drawn = [] // pictures drawn: { width, height, type, blob }
  const shownBlobs = new Map() // URL made → blob
  const revoked = []
  const sizes = new WeakMap()
  const cancel = vi.fn(() => Promise.resolve())

  vi.stubGlobal('fetch', vi.fn(async (url) => {
    const path = new URL(url, 'http://backend.invalid').searchParams.get('path')
    asked.push(path)
    const file = files[path] ?? fallback
    if (file.status === 'unreachable') throw new TypeError('network error')
    const status = file.status ?? 200
    return {
      ok: status < 300,
      status,
      headers: new Headers(file.etag === undefined ? {} : { etag: file.etag }),
      body: { cancel },
      blob: async () => {
        const blob = new Blob([path], { type: file.type ?? 'image/png' })
        if (file.width) sizes.set(blob, { width: file.width, height: file.height })
        return blob
      },
    }
  }))
  vi.stubGlobal('createImageBitmap', vi.fn(async (blob) => {
    const size = sizes.get(blob)
    if (!size) throw new Error('cannot decode')
    decoded.push(size)
    return { ...size, close: () => {} }
  }))
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage: () => {} })
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation(function toBlob(done, type) {
    const blob = new Blob(['smaller'], { type })
    drawn.push({ width: this.width, height: this.height, type, blob })
    done(blob)
  })
  URL.createObjectURL = (blob) => {
    const url = `blob:picture-${shownBlobs.size + 1}`
    shownBlobs.set(url, blob)
    return url
  }
  URL.revokeObjectURL = (url) => { revoked.push(url) }

  return { asked, decoded, drawn, shownBlobs, revoked, cancel }
}
