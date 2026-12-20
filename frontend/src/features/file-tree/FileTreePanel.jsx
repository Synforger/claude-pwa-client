import { useState, useEffect, useCallback, useSyncExternalStore } from 'react'
import { apiFetch } from '../../_common/api.js'
import { loadFavs, toggleFav as toggleFavStore, removeFav as removeFavStore, subscribeFavs } from './favorites.js'
import { windowGet, windowSet } from '../../_common/storage.js'
import { useT } from '../../i18n/t.js'
import { openPath } from '../file-preview/openPath.js'
import {
  subscribe as subscribeUi,
  getSnapshot as getUiSnapshot,
  setOverlay,
} from '../../state/ui.js'
import { isHomeFolder, shortenHomePath } from '../../_common/homeFolder.js'
import './FileTreePanel.css'

const HOME = '~'
const FAVS_OPEN_KEY = 'cpc.fileTree.favsOpen'

function parentPath(p) {
  if (!p || p === '~' || p === '/') return null
  // HOME (= the home dir of macOS or Linux) は `~` と等価。 backend は HOME 外を 403 で弾くので、
  // これ以上遡ろうとすると「読み込みエラー」 が出てしまう。
  if (isHomeFolder(p)) return null
  // backend が解決済みの絶対 path も `~` 起点の表示も両方扱う
  const trimmed = p.replace(/\/+$/, '')
  const idx = trimmed.lastIndexOf('/')
  if (idx < 0) return null
  const parent = trimmed.slice(0, idx)
  if (parent === '' || parent === '~') return '~'
  return parent
}

// W2 Phase E1: OverlayHost 経由 render に対応するため props を全廃 (= props 自己解決契約)。
// initialPath = `ui.overlays.treeOpen` を subscribe、
// onOpenFile = path 末尾 '/' 判定で `setOverlay('treeOpen', path)` / `setOverlay('previewPath', path)` 切替 (= 旧 AppShell handleOpenPath 移送)、
// onClose = `setOverlay('treeOpen', null)` 直呼出。
export default function FileTreePanel() {
  const ui = useSyncExternalStore(subscribeUi, getUiSnapshot)
  const initialPath = ui.overlays.treeOpen
  const onOpenFile = useCallback((path) => openPath(path), [])
  const onClose = useCallback(() => setOverlay('treeOpen', null), [])
  if (!initialPath) return null

  return <FileTreePanelBody initialPath={initialPath} onOpenFile={onOpenFile} onClose={onClose} />
}

function FileTreePanelBody({ onOpenFile, onClose, initialPath }) {
  const t = useT()
  const [currentPath, setCurrentPath] = useState(initialPath || HOME)
  const [entries, setEntries] = useState([])
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [favs, setFavs] = useState(() => loadFavs())
  // The favorites section is open or shut per window (`windowGet`). Builds before kept it as a bare 0 / 1 (0 = shut) or
  // as a boolean, so all of them are read; nothing kept means open.
  const [favsOpen, setFavsOpen] = useState(() => {
    const saved = windowGet(FAVS_OPEN_KEY, true)
    return saved !== false && saved !== 0
  })
  const toggleFavsOpen = () => {
    setFavsOpen(prev => {
      const next = !prev
      windowSet(FAVS_OPEN_KEY, next)
      return next
    })
  }

  const loadDir = useCallback((path) => {
    setLoading(true)
    setError(null)
    apiFetch(`/files/tree?path=${encodeURIComponent(path)}`)
      .then(r => r.ok ? r.json() : Promise.reject(r.status))
      .then(data => {
        setCurrentPath(data.path)
        setEntries(data.entries)
      })
      .catch(e => setError(t('file_tree.load_error', { detail: e })))
      .finally(() => setLoading(false))
  }, [t])

  useEffect(() => {
    setHistory([])
    loadDir(initialPath || HOME)
  }, [initialPath, loadDir])

  const handleEntry = (entry) => {
    if (entry.is_dir) {
      setHistory(prev => [...prev, currentPath])
      loadDir(entry.path)
    } else {
      onOpenFile(entry.path)
    }
  }

  const handleBack = () => {
    // 履歴があれば pop、 無くてもルート (~) より上でなければ親へ移動する
    // (= お気に入りから initialPath で開いた時も親へ遡れる)。
    if (history.length > 0) {
      const prev = history[history.length - 1]
      setHistory(h => h.slice(0, -1))
      loadDir(prev)
      return
    }
    const parent = parentPath(currentPath)
    if (parent && parent !== currentPath) loadDir(parent)
  }

  useEffect(() => subscribeFavs(setFavs), [])

  const isFav = (path) => favs.some(f => f.path === path)
  const toggleFav = (path, is_dir, name) => setFavs(toggleFavStore(path, is_dir, name))
  const removeFav = (path) => setFavs(removeFavStore(path))

  const openFav = (fav) => {
    if (fav.is_dir) {
      setHistory(prev => [...prev, currentPath])
      loadDir(fav.path)
    } else {
      onOpenFile(fav.path)
    }
  }

  const displayPath = shortenHomePath(currentPath)
  const currentIsFav = isFav(currentPath)

  return (
    <div className="tree-overlay" onClick={onClose} data-testid="file-tree-modal">
      <div className="tree-panel" onClick={e => e.stopPropagation()}>
        <div className="tree-header">
          <div className="tree-nav">
            <button
              className="tree-back"
              onClick={handleBack}
              disabled={history.length === 0 && !parentPath(currentPath)}
            >←</button>
            <span className="tree-path">{displayPath}</span>
          </div>
          <button
            className={`tree-fav-toggle ${currentIsFav ? 'on' : ''}`}
            onClick={() => toggleFav(currentPath, true, displayPath.split('/').filter(Boolean).pop() || currentPath)}
            title={currentIsFav ? t('file_preview.favorite_remove') : t('file_preview.favorite_add')}
            aria-label="favorite-current"
          >{currentIsFav ? '★' : '☆'}</button>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>
        {favs.length > 0 && (
          <div className={`tree-favs ${favsOpen ? 'open' : 'closed'}`}>
            <button
              type="button"
              className="tree-favs-label"
              onClick={toggleFavsOpen}
              aria-expanded={favsOpen}
            >
              <span className="tree-favs-chev">{favsOpen ? '▼' : '▶'}</span>
              <span>{t('file_tree.favorites_header')}</span>
              <span className="tree-favs-count">{favs.length}</span>
            </button>
            {favsOpen && (
              <div className="tree-favs-list">
                {favs.map(fav => (
                  <div key={fav.path} className="tree-fav-entry">
                    <div className="tree-fav-main" onClick={() => openFav(fav)}>
                      <span className="tree-icon">{fav.is_dir ? '📁' : '📄'}</span>
                      <div className="tree-fav-text">
                        <div className="tree-fav-name">{fav.name}</div>
                        <div className="tree-fav-path">{shortenHomePath(fav.path)}</div>
                      </div>
                    </div>
                    <button
                      className="tree-fav-remove"
                      onClick={(e) => { e.stopPropagation(); removeFav(fav.path) }}
                      aria-label="remove-favorite"
                    >✕</button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
        <div className="tree-body">
          {loading && <span className="dim tree-loading">{t('file_preview.loading')}</span>}
          {error && <span className="error tree-loading">{error}</span>}
          {entries.map(entry => {
            const favored = isFav(entry.path)
            return (
              <div
                key={entry.path}
                className={`tree-entry ${entry.is_dir ? 'dir' : 'file'}`}
                onClick={() => handleEntry(entry)}
                data-testid="tree-entry"
              >
                <span className="tree-icon">{entry.is_dir ? '📁' : '📄'}</span>
                <span className="tree-name">{entry.name}</span>
                <button
                  className={`tree-fav-row ${favored ? 'on' : ''}`}
                  onClick={(e) => { e.stopPropagation(); toggleFav(entry.path, entry.is_dir, entry.name) }}
                  aria-label="favorite-entry"
                >{favored ? '★' : '☆'}</button>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
