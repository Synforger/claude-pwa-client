// The VS Code window this screen runs in, when it was opened in the side panel of the editor extension. The extension
// opens the client with `?ide_window=<id>&ide_name=<name>`. Both are kept in sessionStorage too, so that they outlast
// a navigation that drops the query. A screen opened any other way has no window. Read by the send path
// (`features/chat/useChatStream.js`) and by the entry of this feature.

const ID_KEY = 'cpc_ide_window'
const NAME_KEY = 'cpc_ide_name'

// → { id, name }, or null on a screen outside VS Code
export function ideWindow() {
  const query = new URLSearchParams(window.location.search)
  const id = query.get('ide_window')
  if (id) {
    const name = query.get('ide_name') || ''
    try {
      sessionStorage.setItem(ID_KEY, id)
      sessionStorage.setItem(NAME_KEY, name)
    } catch { /* a frame without storage still has the query */ }
    return { id, name }
  }
  try {
    const kept = sessionStorage.getItem(ID_KEY)
    return kept ? { id: kept, name: sessionStorage.getItem(NAME_KEY) || '' } : null
  } catch {
    return null
  }
}
