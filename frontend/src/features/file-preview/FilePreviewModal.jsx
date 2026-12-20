import { useState, useEffect, useCallback, useRef, useMemo, useSyncExternalStore } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { PrismLight as SyntaxHighlighter } from 'react-syntax-highlighter'
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism'
// 頻出 10 言語は eager (= 開いた瞬間にハイライト可能、 初期 bundle に乗る)。
// 残り ~40 言語は detectLang で必要になった時だけ動的 import (= F-49、 50 言語全部 eager
// から「使うものだけ取り寄せる」 戦略に切替。 初期 chunk から ~80% の prism 言語を外す)。
import python from 'react-syntax-highlighter/dist/esm/languages/prism/python'
import javascript from 'react-syntax-highlighter/dist/esm/languages/prism/javascript'
import typescript from 'react-syntax-highlighter/dist/esm/languages/prism/typescript'
import jsx from 'react-syntax-highlighter/dist/esm/languages/prism/jsx'
import tsx from 'react-syntax-highlighter/dist/esm/languages/prism/tsx'
import json from 'react-syntax-highlighter/dist/esm/languages/prism/json'
import css from 'react-syntax-highlighter/dist/esm/languages/prism/css'
import bash from 'react-syntax-highlighter/dist/esm/languages/prism/bash'
import yaml from 'react-syntax-highlighter/dist/esm/languages/prism/yaml'
import markdown from 'react-syntax-highlighter/dist/esm/languages/prism/markdown'
import { apiFetch, apiUrl } from '../../_common/api.js'
import { isFav, toggleFav, subscribeFavs } from '../file-tree/favorites.js'
import { useEscape } from '../../_common/useEscape.js'
import { useTextZoom } from '../../_common/useTextZoom.js'
import { useT } from '../../i18n/t.js'
import { translateHttpErrorDetail } from '../../_common/httpError.js'
import { splitFrontMatter } from './frontMatter.js'
import ConfirmDialog from '../../_common/ConfirmDialog.jsx'
import ZoomableImage from './ZoomableImage.jsx'
import { isPagePath } from './openPath.js'
import {
  subscribe as subscribeUi,
  getSnapshot as getUiSnapshot,
  setOverlay,
} from '../../state/ui.js'
import '../../_common/Modal.css'

// eager 言語 (= 頻出 10 個)。 初期 bundle に乗る。
const EAGER_LANGS = {
  python, javascript, typescript, jsx, tsx, json, css, bash, yaml, markdown,
}
// すでに registerLanguage 済の言語名 set (= 再 register を避ける + 動的 load 済 track)。
const registeredLangs = new Set()
for (const [name, lang] of Object.entries(EAGER_LANGS)) {
  SyntaxHighlighter.registerLanguage(name, lang)
  registeredLangs.add(name)
}

// lazy 言語 → dynamic import 関数。 Vite は dynamic import の引数を解析して個別 chunk に
// 分けてくれる。 detectLang が返す名前 = この map の key。
// 未掲載の言語名は「ハイライトなし pre 表示」 にフォールバック (= 過剰最適化を防ぐ)。
const LAZY_LANG_LOADERS = {
  scss: () => import('react-syntax-highlighter/dist/esm/languages/prism/scss'),
  sass: () => import('react-syntax-highlighter/dist/esm/languages/prism/sass'),
  less: () => import('react-syntax-highlighter/dist/esm/languages/prism/less'),
  markup: () => import('react-syntax-highlighter/dist/esm/languages/prism/markup'),
  toml: () => import('react-syntax-highlighter/dist/esm/languages/prism/toml'),
  ini: () => import('react-syntax-highlighter/dist/esm/languages/prism/ini'),
  batch: () => import('react-syntax-highlighter/dist/esm/languages/prism/batch'),
  powershell: () => import('react-syntax-highlighter/dist/esm/languages/prism/powershell'),
  docker: () => import('react-syntax-highlighter/dist/esm/languages/prism/docker'),
  makefile: () => import('react-syntax-highlighter/dist/esm/languages/prism/makefile'),
  cmake: () => import('react-syntax-highlighter/dist/esm/languages/prism/cmake'),
  nginx: () => import('react-syntax-highlighter/dist/esm/languages/prism/nginx'),
  sql: () => import('react-syntax-highlighter/dist/esm/languages/prism/sql'),
  graphql: () => import('react-syntax-highlighter/dist/esm/languages/prism/graphql'),
  protobuf: () => import('react-syntax-highlighter/dist/esm/languages/prism/protobuf'),
  diff: () => import('react-syntax-highlighter/dist/esm/languages/prism/diff'),
  git: () => import('react-syntax-highlighter/dist/esm/languages/prism/git'),
  latex: () => import('react-syntax-highlighter/dist/esm/languages/prism/latex'),
  c: () => import('react-syntax-highlighter/dist/esm/languages/prism/c'),
  cpp: () => import('react-syntax-highlighter/dist/esm/languages/prism/cpp'),
  csharp: () => import('react-syntax-highlighter/dist/esm/languages/prism/csharp'),
  java: () => import('react-syntax-highlighter/dist/esm/languages/prism/java'),
  kotlin: () => import('react-syntax-highlighter/dist/esm/languages/prism/kotlin'),
  scala: () => import('react-syntax-highlighter/dist/esm/languages/prism/scala'),
  go: () => import('react-syntax-highlighter/dist/esm/languages/prism/go'),
  rust: () => import('react-syntax-highlighter/dist/esm/languages/prism/rust'),
  swift: () => import('react-syntax-highlighter/dist/esm/languages/prism/swift'),
  objectivec: () => import('react-syntax-highlighter/dist/esm/languages/prism/objectivec'),
  dart: () => import('react-syntax-highlighter/dist/esm/languages/prism/dart'),
  ruby: () => import('react-syntax-highlighter/dist/esm/languages/prism/ruby'),
  php: () => import('react-syntax-highlighter/dist/esm/languages/prism/php'),
  lua: () => import('react-syntax-highlighter/dist/esm/languages/prism/lua'),
  perl: () => import('react-syntax-highlighter/dist/esm/languages/prism/perl'),
  r: () => import('react-syntax-highlighter/dist/esm/languages/prism/r'),
  julia: () => import('react-syntax-highlighter/dist/esm/languages/prism/julia'),
  haskell: () => import('react-syntax-highlighter/dist/esm/languages/prism/haskell'),
  elixir: () => import('react-syntax-highlighter/dist/esm/languages/prism/elixir'),
  erlang: () => import('react-syntax-highlighter/dist/esm/languages/prism/erlang'),
  clojure: () => import('react-syntax-highlighter/dist/esm/languages/prism/clojure'),
  elm: () => import('react-syntax-highlighter/dist/esm/languages/prism/elm'),
  ocaml: () => import('react-syntax-highlighter/dist/esm/languages/prism/ocaml'),
  fsharp: () => import('react-syntax-highlighter/dist/esm/languages/prism/fsharp'),
  vim: () => import('react-syntax-highlighter/dist/esm/languages/prism/vim'),
  hcl: () => import('react-syntax-highlighter/dist/esm/languages/prism/hcl'),
}

// lazy load + register。 既に登録済 / loader 未登録なら no-op。
async function ensureLangRegistered(name) {
  if (!name || registeredLangs.has(name)) return true
  const loader = LAZY_LANG_LOADERS[name]
  if (!loader) return false
  try {
    const mod = await loader()
    SyntaxHighlighter.registerLanguage(name, mod.default)
    registeredLangs.add(name)
    return true
  } catch {
    return false
  }
}

const EXT_TO_LANG = {
  // Python
  py: 'python', pyi: 'python', pyw: 'python',
  // JS / TS
  js: 'javascript', cjs: 'javascript', mjs: 'javascript',
  ts: 'typescript', cts: 'typescript', mts: 'typescript',
  jsx: 'jsx', tsx: 'tsx',
  // Web
  json: 'json', json5: 'json', jsonc: 'json',
  css: 'css', scss: 'scss', sass: 'sass', less: 'less',
  html: 'markup', htm: 'markup', xml: 'markup', svg: 'markup', xhtml: 'markup',
  vue: 'markup', svelte: 'markup',
  // Config
  yaml: 'yaml', yml: 'yaml',
  toml: 'toml',
  ini: 'ini', cfg: 'ini', conf: 'ini', properties: 'ini', editorconfig: 'ini',
  env: 'bash',
  // Shell
  sh: 'bash', bash: 'bash', zsh: 'bash', fish: 'bash',
  bat: 'batch', cmd: 'batch',
  ps1: 'powershell', psm1: 'powershell', psd1: 'powershell',
  // Build / Infra
  dockerfile: 'docker',
  makefile: 'makefile', mk: 'makefile',
  cmake: 'cmake',
  tf: 'hcl', tfvars: 'hcl', hcl: 'hcl',
  // Data / Schema
  sql: 'sql',
  graphql: 'graphql', gql: 'graphql',
  proto: 'protobuf',
  // Diff / VCS
  diff: 'diff', patch: 'diff',
  gitignore: 'git', gitattributes: 'git', gitconfig: 'git',
  // Docs
  md: 'markdown', mdx: 'markdown', markdown: 'markdown',
  tex: 'latex', ltx: 'latex',
  // Systems
  c: 'c', h: 'c',
  cpp: 'cpp', cxx: 'cpp', cc: 'cpp', hpp: 'cpp', hxx: 'cpp', hh: 'cpp',
  cs: 'csharp', csx: 'csharp',
  java: 'java',
  kt: 'kotlin', kts: 'kotlin',
  scala: 'scala', sc: 'scala',
  go: 'go',
  rs: 'rust',
  swift: 'swift',
  m: 'objectivec', mm: 'objectivec',
  dart: 'dart',
  // Scripting
  rb: 'ruby', rake: 'ruby', gemspec: 'ruby',
  php: 'php', phtml: 'php',
  lua: 'lua',
  pl: 'perl', pm: 'perl',
  r: 'r', rmd: 'r',
  jl: 'julia',
  // Functional
  hs: 'haskell', lhs: 'haskell',
  ex: 'elixir', exs: 'elixir',
  erl: 'erlang', hrl: 'erlang',
  clj: 'clojure', cljs: 'clojure', cljc: 'clojure', edn: 'clojure',
  elm: 'elm',
  ml: 'ocaml', mli: 'ocaml',
  fs: 'fsharp', fsx: 'fsharp', fsi: 'fsharp',
  // Misc
  vim: 'vim', vimrc: 'vim',
  // Nginx
  nginx: 'nginx',
}

// 拡張子なしファイル (basename で判定)
const BASENAME_TO_LANG = {
  dockerfile: 'docker',
  containerfile: 'docker',
  makefile: 'makefile',
  gnumakefile: 'makefile',
  cmakelists: 'cmake',
  rakefile: 'ruby',
  gemfile: 'ruby',
  procfile: 'bash',
  '.zshrc': 'bash', '.bashrc': 'bash', '.profile': 'bash', '.bash_profile': 'bash',
  '.vimrc': 'vim',
  '.gitignore': 'git', '.gitattributes': 'git', '.gitconfig': 'git',
  '.env': 'bash',
  '.editorconfig': 'ini',
}

function detectLang(path) {
  const base = path.split('/').pop() || ''
  const lower = base.toLowerCase()
  if (BASENAME_TO_LANG[lower]) return BASENAME_TO_LANG[lower]
  const ext = (base.includes('.') ? base.split('.').pop() : '').toLowerCase()
  return EXT_TO_LANG[ext] || null
}

// 画像として表示する拡張子 (= backend `/file/raw` が返す形式と同じ。 SVG は script を持てるので除外)。
const IMAGE_EXTENSIONS = new Set(['png', 'jpg', 'jpeg', 'gif', 'webp'])

const TEXT_EXTENSIONS = new Set([
  ...Object.keys(EXT_TO_LANG),
  'txt', 'log', 'csv', 'tsv', 'lock', 'list', 'text',
])

// W2 Phase E1: OverlayHost 経由 render に対応するため props を全廃 (= props 自己解決契約)。
// path = `ui.overlays.previewPath` を subscribe、 onClose = `setOverlay('previewPath', null)` 直呼出。
// path が null (= 閉) の時は OverlayHost が render しない契約だが、 念のため safety 内部 early return。
export default function FilePreviewModal() {
  const ui = useSyncExternalStore(subscribeUi, getUiSnapshot)
  const path = ui.overlays.previewPath
  const onClose = useCallback(() => setOverlay('previewPath', null), [])
  if (!path) return null

  return <FilePreviewModalBody path={path} onClose={onClose} />
}

// 既存 body はそのまま中身を保持する閉じた function に分離 (= path 変化で内部 state を確実に
// reset するため、 path を key にしても良いが本体改変最小化方針で wrapper + body 分離を採用)。
function FilePreviewModalBody({ path, onClose }) {
  const t = useT()
  const [content, setContent] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const [editMode, setEditMode] = useState(false)
  const [editText, setEditText] = useState('')
  // markdown を見る時の字の大きさ (= 2 本の指 / Ctrl・⌘ + ホイール。 📋 のメモと同じ値)。 画像は別の拡大
  // (= ZoomableImage)、 コードと編集欄には掛けない (= 本文の要素が在る時だけ効く)。
  const bodyRef = useRef(null)
  const markdownRef = useRef(null)
  useTextZoom(bodyRef, markdownRef)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState(null)

  const base = (path.split('/').pop() || '').toLowerCase()
  const ext = (base.includes('.') ? base.split('.').pop() : '').toLowerCase()
  const isImage = IMAGE_EXTENSIONS.has(ext)
  const imageSrc = isImage ? apiUrl(`/file/raw?path=${encodeURIComponent(path)}`) : null
  // 画像の読み込み結果は src ごとに覚える (= 開いた時の reset と onLoad の順番に左右されない。
  // キャッシュ済みの画像は effect より先に onLoad が来ることがある)。
  const [imageLoadedSrc, setImageLoadedSrc] = useState(null)
  const [imageFailedSrc, setImageFailedSrc] = useState(null)
  const imageLoaded = isImage && imageLoadedSrc === imageSrc
  const imageFailed = isImage && imageFailedSrc === imageSrc
  // HTML と資料 (= pdf・Office・tif。 backend が頁の画像の頁にして返す) は、 返された頁を枠の中の iframe で見せる
  // (= 資料は全部の端末でここへ回り、 HTML は iPhone のホーム画面の PWA だけがここへ回す。 openPath)。
  // 隔てるのは backend の応答の sandbox (= スクリプトは動くが、 この画面とは別の origin)。 iframe に sandbox の属性は
  // 付けない: 付けると WebKit が CSP の 'self' を page の host と見なさず、 隣の画像を断る。
  const isPage = isPagePath(path)
  const pageSrc = isPage ? apiUrl(`/file/open?path=${encodeURIComponent(path)}`) : null
  const isMarkdown = /\.(md|mdx|markdown)$/i.test(path)
  // md の先頭の frontmatter は本文から外し、 本文の上に表 (表にできない時は yaml のコード) で出す
  const frontMatter = useMemo(() => (isMarkdown && content !== null ? splitFrontMatter(content) : null), [isMarkdown, content])
  const lang = detectLang(path)
  const isEditable = TEXT_EXTENSIONS.has(ext) || BASENAME_TO_LANG[base] !== undefined || lang !== null

  // F-50: window.confirm を ConfirmDialog 化。 modal 内 modal なので Escape はキャンセル扱い。
  const [saveConfirm, setSaveConfirm] = useState(false)
  // F-49: lang ハイライタが register 済になったかの flag。 lazy 言語は async load 後に true。
  const [langReady, setLangReady] = useState(() => false)

  const [favored, setFavored] = useState(() => isFav(path))
  useEffect(() => {
    setFavored(isFav(path))
    return subscribeFavs(() => setFavored(isFav(path)))
  }, [path])
  const handleToggleFav = useCallback(() => {
    toggleFav(path, false, path.split('/').pop() || path)
    setFavored(isFav(path))
  }, [path])

  // lang が変わった時 (= path 切替) に必要なハイライタを動的 load。 register 済 / eager は即 true。
  useEffect(() => {
    let cancelled = false
    if (!lang) { setLangReady(true); return undefined }
    if (registeredLangs.has(lang)) { setLangReady(true); return undefined }
    setLangReady(false)
    ensureLangRegistered(lang).then(() => {
      if (!cancelled) setLangReady(true)
    })
    return () => { cancelled = true }
  }, [lang])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError(null)
    setContent(null)
    // 画像は文字として読まず、 <img> が `/file/raw` から直接読む (= 読み込み状態は src ごとの state)。
    if (isImage || isPage) {
      setLoading(false)
      return () => controller.abort()
    }
    apiFetch(`/file?path=${encodeURIComponent(path)}`, { signal: controller.signal })
      .then(r => {
        if (r.status === 413) return r.json().then(d => Promise.reject(translateHttpErrorDetail(d.detail, t('file_preview.too_large'))))
        if (r.status === 415) return Promise.reject(t('file_preview.not_text'))
        return r.ok ? r.json() : Promise.reject(`HTTP ${r.status}`)
      })
      .then(data => setContent(data.content))
      .catch(e => { if (e.name !== 'AbortError') setError(typeof e === 'string' ? e : t('file_preview.load_error')) })
      .finally(() => setLoading(false))
    return () => controller.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path])

  const handleEdit = useCallback(() => {
    setEditText(content ?? '')
    setSaveError(null)
    setEditMode(true)
  }, [content])

  const handleCancel = useCallback(() => {
    setEditMode(false)
    setSaveError(null)
  }, [])

  // 保存実行 (= ConfirmDialog で「はい」 が押された後の本体)。
  const performSave = useCallback(async () => {
    setSaveConfirm(false)
    setSaving(true)
    setSaveError(null)
    try {
      const res = await apiFetch(`/file`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path, content: editText }),
      })
      if (!res.ok) {
        const d = await res.json().catch(() => ({}))
        throw new Error(translateHttpErrorDetail(d.detail, `HTTP ${res.status}`))
      }
      setContent(editText)
      setEditMode(false)
    } catch (e) {
      setSaveError(e.message)
    } finally {
      setSaving(false)
    }
  }, [path, editText])

  const handleSave = useCallback(() => setSaveConfirm(true), [])

  // Escape の挙動 (= F-29 集約): saveConfirm > editMode > 通常 で 1 段ずつ畳む。
  useEscape(() => {
    if (saveConfirm) setSaveConfirm(false)
    else if (editMode) handleCancel()
    else onClose()
  })

  return (
    <div className="modal-overlay modal-overlay-preview modal-overlay-file" onClick={editMode ? undefined : onClose} data-testid="file-preview-modal">
      <div className="modal" onClick={e => e.stopPropagation()}>
        <div className="modal-header">
          <span className="modal-path" data-testid="file-preview-path">{path}</span>
          <div className="modal-actions">
            {!editMode && (
              <button
                className={`modal-fav-btn ${favored ? 'on' : ''}`}
                onClick={handleToggleFav}
                title={favored ? t('file_preview.favorite_remove') : t('file_preview.favorite_add')}
                aria-label="favorite"
              >{favored ? '★' : '☆'}</button>
            )}
            {!editMode && isEditable && content !== null && (
              <button className="modal-edit-btn" onClick={handleEdit}>{t('file_preview.edit')}</button>
            )}
            {editMode && (
              <>
                <button className="modal-save-btn" onClick={handleSave} disabled={saving}>
                  {saving ? t('file_preview.saving') : t('file_preview.save')}
                </button>
                <button className="modal-cancel-btn" onClick={handleCancel} disabled={saving}>{t('common.cancel')}</button>
              </>
            )}
            {!editMode && <button className="modal-close" onClick={onClose}>✕</button>}
          </div>
        </div>
        <div className={isImage ? 'modal-body modal-body-image' : isPage ? 'modal-body modal-body-page' : 'modal-body'} ref={bodyRef}>
          {(loading || (isImage && !imageLoaded && !imageFailed)) && <span className="dim">{t('file_preview.loading')}</span>}
          {error && <span className="error">{error}</span>}
          {imageFailed && <span className="error">{t('file_preview.image_error')}</span>}
          {saveError && <span className="error">{t('file_preview.save_error', { detail: saveError })}</span>}
          {isImage && !imageFailed && (
            // key = src: 別の画像へ切り替えたら作り直す (= 拡大の状態が合わせへ戻る)
            <ZoomableImage
              key={imageSrc}
              src={imageSrc}
              alt={base}
              onLoad={() => setImageLoadedSrc(imageSrc)}
              onError={() => setImageFailedSrc(imageSrc)}
            />
          )}
          {isPage && (
            <iframe
              className="file-page"
              src={pageSrc}
              title={base}
              referrerPolicy="no-referrer"
              data-testid="file-preview-page"
            />
          )}
          {editMode ? (
            <textarea
              className="file-editor"
              value={editText}
              onChange={e => setEditText(e.target.value)}
              spellCheck={false}
              autoFocus
            />
          ) : content !== null && (
            isMarkdown ? (
              <div className="md-preview" ref={markdownRef}>
                {frontMatter?.fields?.length > 0 && (
                  <table className="md-frontmatter">
                    <tbody>
                      {frontMatter.fields.map(({ key, value }, index) => (
                        <tr key={index}>
                          <th scope="row">{key}</th>
                          <td>{value}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
                {frontMatter?.fields === null && frontMatter.raw !== null && (
                  <SyntaxHighlighter
                    language="yaml"
                    style={oneDark}
                    customStyle={{ margin: '8px 0 16px', borderRadius: '8px', fontSize: '12px', background: 'var(--bg3)' }}
                  >
                    {frontMatter.raw}
                  </SyntaxHighlighter>
                )}
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {frontMatter ? frontMatter.body : content}
                </ReactMarkdown>
              </div>
            ) : lang && langReady ? (
              <SyntaxHighlighter
                language={lang}
                style={oneDark}
                customStyle={{ margin: 0, borderRadius: 0, fontSize: '12px', background: 'transparent' }}
                showLineNumbers
              >
                {content}
              </SyntaxHighlighter>
            ) : (
              // lang 不明 or lazy load 待ち中はハイライト無しで先に出す (= load 完了で再 render)。
              <pre className="file-content">{content}</pre>
            )
          )}
        </div>
        <ConfirmDialog
          open={saveConfirm}
          text={t('file_preview.overwrite_confirm', { path })}
          onCancel={() => setSaveConfirm(false)}
          onConfirm={performSave}
        />
      </div>
    </div>
  )
}
