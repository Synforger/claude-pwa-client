import React, { useState, useEffect, useDeferredValue, useMemo } from 'react'
import { useT } from '../../i18n/t.js'
import ReactMarkdown, { defaultUrlTransform } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { visit } from 'unist-util-visit'
import { useThrottledStreamingText } from './useThrottledStreamingText.js'
import { apiFetch, apiUrl } from '../../_common/api.js'
import { openInBrowser } from '../../_common/externalBrowser.js'
import { onScreenHost } from '../../_common/localUrl.js'
import WebLink from './WebLink.jsx'
import CodeBlock from './code/CodeBlock.jsx'
import ReplyImage from './images/ReplyImage.jsx'
import RelativeFileLink from './RelativeFileLink.jsx'
import { RELATIVE_PATH_SOURCE, RELATIVE_PATH_WHOLE } from './writtenPath.js'
import { HOME_PATH_START } from '../../_common/homeFolder.js'
import MathTex from './math/MathTex.jsx'
import { mathFences } from './math/mathFences.js'
import remarkTexSyntax from './math/texSyntax.js'
import FigureBlock from './figure/FigureBlock.jsx'
import { FIGURE_LANGUAGES, figureLines, lengthWithoutFigures } from './figure/figureFences.js'
import './MessageRenderer.css'

// The scratchpad the harness gives a session (`/tmp/claude-<uid>/s/<session>/scratchpad/`, which macOS spells
// with `/private` in front). The backend reads a picture there in the same form, so a picture path from it is a path on the Mac.
const SCRATCHPAD_PREFIX = String.raw`\/(?:private\/)?tmp\/claude-\d+\/s\/[A-Za-z0-9]+\/scratchpad\/`
const IMAGE_EXTENSION = String.raw`\.(?:png|jpe?g|gif|webp)`
// A path in a sentence becomes a link: from `~/` or the home folder up to a blank or a closing quote or bracket, and from the
// scratchpad only a picture up to its extension (what else is there is not read, so a link to it would only fail).
// A path written without its start (`tiers/AP/x.md`) is a third kind: it is a link once the backend finds the file
// (writtenPath.js), and a plain word before that and when it does not.
// (\x60 is the backtick, which a template string cannot hold.)
const PATH_RE = new RegExp(
  String.raw`(?<![(\x60])(~\/[^\s\x60"')\]]+|${HOME_PATH_START}[^\s\x60"')\]]+|`
  + String.raw`${SCRATCHPAD_PREFIX}[^\s\x60"')\]]+?${IMAGE_EXTENSION}(?![\w/-]|\.\w))`
  + `|${RELATIVE_PATH_SOURCE}`,
  'gi',
)
const FROM_HOME_PATH = new RegExp(String.raw`^(?:~\/|${HOME_PATH_START})`)
const HOST_PATH_START = /^(~\/|\/)/
const RELATIVE_SCHEME = 'cpc-rel://'
// The link a path becomes: one the screen opens as it is, or (for a path without its start) one that is asked about first.
const pathLink = (written) => ({
  type: 'link',
  url: `${HOST_PATH_START.test(written) ? 'cpc-file://' : RELATIVE_SCHEME}${encodeURIComponent(written)}`,
  children: [{ type: 'text', value: written }],
})
const SCRATCHPAD_IMAGE_PATH = new RegExp(String.raw`^${SCRATCHPAD_PREFIX}\S+?${IMAGE_EXTENSION}$`, 'i')

// 長いメッセージの扱いは 2 段。 役割ごとに閾値を分ける (= 1 つの数字で兼ねると、 守りたい
// degeneration と畳みたい長文が 2 桁離れているので両立しない)。
//   ① 折りたたみ (= 読みやすさ): COLLAPSE_CHARS 超は markdown を保ったまま先頭だけ描画し、
//      残りは展開ボタンで開く。 畳んでいる間も展開後も読み味は普通の返答と同じ。
//   ② plain 退避 (= 重さ対策): code block の外が PLAIN_FALLBACK_CHARS を超えるか、 全体が
//      PLAIN_FALLBACK_TOTAL_CHARS を超えたら markdown を通さない。 出力 degeneration (= 同一語の
//      数万回反復等) が数万個の DOM ノードに展開してメインスレッドを固める事故を防ぐ (= スクロール /
//      ステータスライン更新も巻き添えで停止、 2026-06 実害)。
// 値の根拠 (= 2026-09-08 実測、 jsonl 470 本 / assistant 本文 22,003 件): 中央値 90 字 / p99 3,613 字 /
// 正常系の最大 25,916 字に対し degeneration は 518,658 字。 4,000 超は 0.78% なので日常の長文は畳まれない。
// 重さは字数ではなく展開される要素の数で決まる (= 2026-10-19 実測、 jsdom で全部を描く時間): code block
// 1 つは 4 要素で 40,000 字 8 ms / 200,000 字 32 ms、 箇条書きは 40,000 字 93 ms、 表は 40,000 字 338 ms・
// 200,000 字 5.5 s、 同じ行の反復は 40,000 字 485 ms・200,000 字 5.9 s。 なので code block の中は数えず、
// 外だけを 30,000 字 (= 表と反復で 200〜300 ms の所) で切る。 全体の上限は code block だけの文も含めた
// 最後の守り。
export const COLLAPSE_CHARS = 4_000
export const PLAIN_FALLBACK_CHARS = 30_000
export const PLAIN_FALLBACK_TOTAL_CHARS = 200_000
// 折りたたみ時のプレビュー長 (= ブロック境界まで下げて切るので実際はこれ以下になる)。
const COLLAPSE_PREVIEW_CHARS = 2_000
// plain 退避時のプレビュー長 (= markdown を通さない経路なので、 畳まれていると分かる程度)。
const LARGE_PREVIEW_CHARS = 800

// code block (= ``` か ~~~ の囲み) の外の字数。 CommonMark の囲みに合わせる: 開きは行頭の空白 3 個まで、
// 閉じは同じ記号で開きと同じ長さ以上、 閉じが無ければ最後まで中。 囲みと言い切れない行 (= 字下げ 4 以上、
// list の中の囲み) は外に数える (= 多めに数えて、 重い側の plain 退避に倒す)。
export function charsOutsideCodeBlocks(text) {
  let outside = 0
  let fence = null   // 開いている囲みの記号 (= 例 '```')、 外なら null
  for (const line of text.split('\n')) {
    const mark = /^ {0,3}(`{3,}|~{3,})/.exec(line)
    if (fence == null) {
      if (mark && !(mark[1][0] === '`' && line.slice(mark[0].length).includes('`'))) fence = mark[1]
      else outside += line.length + 1
    } else if (mark && mark[1][0] === fence[0] && mark[1].length >= fence.length && line.slice(mark[0].length).trim() === '') {
      fence = null
    }
  }
  return outside
}

// markdown を通さず plain text に倒すべき巨大メッセージか。 純関数 (= テスト対象)。
export function isOversizedMessage(text) {
  if (typeof text !== 'string') return false
  if (text.length > PLAIN_FALLBACK_TOTAL_CHARS) return true
  return text.length > PLAIN_FALLBACK_CHARS && charsOutsideCodeBlocks(text) > PLAIN_FALLBACK_CHARS
}

// markdown を保ったまま畳むべき長文か。 純関数 (= テスト対象)。 図の block の元の文は読む文ではないので数えない。
export function isCollapsibleMessage(text) {
  return typeof text === 'string' && text.length > COLLAPSE_CHARS && lengthWithoutFigures(text) > COLLAPSE_CHARS
}

/** markdown を壊さない位置で先頭 max 字までを切り出す純関数。
 *
 * 切り位置はコードフェンスの外側のブロック境界 (= 空行) だけ。 max を超える手前で最後に見た
 * 境界まで下げるので、 表もコードブロックも途中で切れない。 境界が 1 つも取れなければ行の
 * 切れ目まで戻し、 フェンスが開いたままなら閉じて返す (= 以降が全部コード扱いになるのを防ぐ)。
 * 1 行目だけで max を超える場合のみ文字数で切る (= 改行を持たない degeneration 系)。
 * 図の block の行は数えない (= 途中で切ると図が元の文の断片になる)。 */
export function previewUpTo(text, max) {
  if (typeof text !== 'string' || text.length <= max) return text
  const lines = text.split('\n')
  const figure = figureLines(text)
  let inFence = false
  let len = 0
  let cut = -1   // 最後に見たフェンス外の空行 (= ここまでを返す)
  let last = -1  // max に収まった最後の行
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const next = len + (figure[i] ? 0 : line.length + 1)
    if (next > max) break
    if (/^\s*(```|~~~)/.test(line)) inFence = !inFence
    if (!inFence && line.trim() === '') cut = i
    len = next
    last = i
  }
  if (last === lines.length - 1) return text
  if (cut > 0) return lines.slice(0, cut).join('\n')
  if (last < 0) return text.slice(0, max)
  const head = lines.slice(0, last + 1).join('\n')
  return inFence ? `${head}\n\`\`\`` : head
}

// --- streaming 増分描画 (= 2026-07-15 電力最適化 R1) ---
//
// 旧: streaming 中、 伸び続ける全文を 500ms ごとに ReactMarkdown で丸ごと再パース。
// 応答長 n に対し 1 tick O(n)、 累積 O(n^2) で長い応答ほど発熱していた (= 携帯が熱い主因)。
//
// 新: 確定済みブロック (= 空行区切り、 コードフェンス外) を CHUNK 単位に固定し、 各 CHUNK は
// React.memo で 1 回だけパース。 再パースが走るのは「伸びている末尾ブロック」 だけになり、
// 1 tick のコストが末尾サイズでほぼ一定になる。
//
// 見た目の等価性: 分割は top-level ブロック境界のみ (= フェンス内では絶対に切らない)。
// 万一 loose list 等で streaming 中の見た目が僅かに変わっても、 完了時 (= streaming=false)
// は従来どおり全文 1 回パースの単一 tree に置き換わるので、 最終表示は完全に従来と同一。
const STREAM_CHUNK_MIN_CHARS = 1_500

/** streaming テキストを (確定 chunk 列, 伸び続ける末尾) に分割する純関数。
 *
 * 境界 = コードフェンス外の空行。 直近の境界より後ろは「まだ伸びる」 とみなして tail。
 * chunk は STREAM_CHUNK_MIN_CHARS を超えたら閉じる (= chunk 数を抑えて memo 比較を安く)。
 * text は append-only なので、 過去に閉じた chunk の substring は不変 = memo が効く。 */
export function splitStreamingBlocks(text) {
  const lines = text.split('\n')
  const chunks = []
  let cur = []          // 今組み立て中の chunk の行
  let curLen = 0
  let block = []        // 今のブロック (= 最後の空行以降) の行
  let inFence = false
  for (const line of lines) {
    if (/^\s*(```|~~~)/.test(line)) inFence = !inFence
    if (!inFence && line.trim() === '') {
      // ブロック境界: block を chunk へ確定
      cur.push(...block, line)
      curLen += block.reduce((a, l) => a + l.length + 1, 0) + line.length + 1
      block = []
      if (curLen >= STREAM_CHUNK_MIN_CHARS) {
        chunks.push(cur.join('\n'))
        cur = []
        curLen = 0
      }
    } else {
      block.push(line)
    }
  }
  // cur に残った確定ブロックも chunk として閉じる (= tail は最後の未完ブロックのみ)。
  // 空白のみの chunk は描画に寄与しないので捨てる (= 空文字入力で chunks=[''] を作らない)
  if (cur.length > 0 && cur.some(l => l.trim() !== '')) chunks.push(cur.join('\n'))
  return { chunks, tail: block.join('\n') }
}

// 巨大テキストを markdown を介さず plain text で描画する。 既定は先頭だけ、 ボタンで全文。
// 全文展開しても 1 個の <pre> テキストノードなので DOM ノード爆発は起きない。
function LargeTextMessage({ text }) {
  const [expanded, setExpanded] = useState(false)
  const kb = Math.max(1, Math.round(text.length / 1024))
  const truncated = !expanded && text.length > LARGE_PREVIEW_CHARS
  const shown = truncated ? text.slice(0, LARGE_PREVIEW_CHARS) + '…' : text
  return (
    <div className="md-oversized">
      <div className="md-oversized-note">
        ⚠ Large message ({kb.toLocaleString()} KB) — shown as plain text to keep the app responsive.
      </div>
      <pre className="md-plain">{shown}</pre>
      {text.length > LARGE_PREVIEW_CHARS && (
        <button
          type="button"
          className="md-oversized-toggle"
          onClick={() => setExpanded((v) => !v)}
        >
          {expanded ? 'Collapse' : `Show full (${kb.toLocaleString()} KB)`}
        </button>
      )}
    </div>
  )
}

// remark プラグイン (= メモ用): 段落の中の改行と空白を、 書いたとおりに見せる。 改行は改行の印 (= <br>) に、
// 行頭の空白と 2 つ以上続く空白は詰められない空白 (= U+00A0) に替える。 markdown は段落の 2 行目以降の
// 行頭の空白を読む時に落とすので、 文の先頭の階層の段落だけ、 元の文から取り戻す (= リストの続きの字下げは
// 書式なので戻さない)。 取り戻すのは、 元の文との違いが空白だけの時 (= `\*` のような逃がしは読んだ後の値のまま)。
const NBSP = '\u00A0'
const keepSpaces = (line) =>
  line.replace(/^ +/, (m) => NBSP.repeat(m.length)).replace(/ {2,}/g, (m) => NBSP.repeat(m.length))

function remarkAsWritten() {
  return (tree, file) => {
    const source = String(file)
    visit(tree, 'paragraph', (para, _index, parent) => {
      const top = parent?.type === 'root'
      const children = []
      para.children.forEach((node, k) => {
        if (node.type !== 'text') { children.push(node); return }
        let value = node.value
        if (top && node.position) {
          const start = node.position.start.offset
          let raw = source.slice(start, node.position.end.offset)
          // 段落の 1 行目の行頭の空白 (= 3 つまでは段落の書き出しとして落とされる)
          if (k === 0) {
            const lead = source.slice(source.lastIndexOf('\n', start - 1) + 1, start)
            if (/^ +$/.test(lead)) raw = lead + raw
          }
          if (raw !== value && raw.replace(/\s/g, '') === value.replace(/\s/g, '')) value = raw
        }
        value.split('\n').forEach((line, i) => {
          if (i > 0) children.push({ type: 'break' })
          if (line) children.push({ type: 'text', value: keepSpaces(line) })
        })
      })
      para.children = children
    })
  }
}

// remarkプラグイン: テキストノード内のファイルパスをlinkノードに変換
function remarkFilePaths() {
  return (tree) => {
    visit(tree, 'text', (node, index, parent) => {
      if (!parent || index == null) return
      // inside a link (= a web address written out) a path is a part of the address
      if (parent.type === 'link' || parent.type === 'linkReference') return
      PATH_RE.lastIndex = 0
      if (!PATH_RE.test(node.value)) return

      PATH_RE.lastIndex = 0
      const parts = []
      let last = 0
      let match

      while ((match = PATH_RE.exec(node.value)) !== null) {
        if (match.index > last) {
          parts.push({ type: 'text', value: node.value.slice(last, match.index) })
        }
        parts.push(pathLink(match[0]))
        last = match.index + match[0].length
      }
      if (last < node.value.length) {
        parts.push({ type: 'text', value: node.value.slice(last) })
      }

      parent.children.splice(index, 1, ...parts)
      // 差し替えた分は飛ばして続ける (= 作ったリンクの中の文字へ降りると、 同じ path がもう一度
      // リンクになって入れ子になり、 1 回のタップで開く処理が 2 回走る)
      return index + parts.length
    })

    // インラインコード（`~/...`）もリンクに変換
    visit(tree, 'inlineCode', (node, index, parent) => {
      if (!parent || index == null) return
      if (!FROM_HOME_PATH.test(node.value) && !SCRATCHPAD_IMAGE_PATH.test(node.value)
        && !RELATIVE_PATH_WHOLE.test(node.value)) return
      parent.children.splice(index, 1, pathLink(node.value))
    })
  }
}

// The destination of an image is percent-encoded on its way to HTML, which would encode a path on the host twice. So the
// path as written is wrapped before that (the encoding leaves the wrapper alone), and imageSource opens the wrapper.
const HOST_IMAGE = 'cpc-image://'
const isHostPath = (url) => url.startsWith('~/') || (url.startsWith('/') && !url.startsWith('//'))

// The path of an image on the Mac as an agent writes it: from `~/`, from the absolute path of the home folder, or from the
// scratchpad the harness gives a session (`/tmp/claude-<uid>/s/<session>/scratchpad/`, which macOS spells with `/private` in front;
// the backend reads a picture there too, in the same form), up to an image's extension. The three ways an image path is
// drawn (a line of its own, a line of its own in backticks, inside a sentence) all read it from here.
const IMAGE_PATH_START = String.raw`(?:~\/|${HOME_PATH_START}|${SCRATCHPAD_PREFIX})`
const IMAGE_PATH = String.raw`${IMAGE_PATH_START}\S*?${IMAGE_EXTENSION}`
const IMAGE_PATH_LINE = new RegExp(`^${IMAGE_PATH}$`, 'i')
// A line that is only a path may hold blanks (half-width or full-width) in it, since nothing else on the line can be told
// from the path. An extension followed by a blank ends the path, so a line of two paths is not read as one.
const IMAGE_PATH_OWN_LINE = new RegExp(String.raw`^${IMAGE_PATH_START}(?:(?!${IMAGE_EXTENSION}\s).)+${IMAGE_EXTENSION}$`, 'i')
// Inside a sentence the path stops at the extension: a sentence mark or a Japanese word written on without a blank may
// follow it, a longer ASCII name (`.png.bak`, `.pngx`) may not.
const IMAGE_PATH_IN_SENTENCE = new RegExp(`(?<![\\w:/.~-])${IMAGE_PATH}(?![\\w/-]|\\.\\w)`, 'gi')

const hostImage = (path) => ({ type: 'image', url: HOST_IMAGE + encodeURIComponent(path), alt: path.split('/').pop() })

// The lines of a paragraph, each with what stood before it (a soft break written as text, or a hard `break` node).
function linesOf(paragraph) {
  const lines = [{ separator: null, nodes: [] }]
  for (const child of paragraph.children) {
    if (child.type === 'break') {
      lines.push({ separator: child, nodes: [] })
    } else if (child.type !== 'text') {
      lines.at(-1).nodes.push(child)
    } else {
      child.value.split('\n').forEach((piece, i) => {
        if (i > 0) lines.push({ separator: { type: 'text', value: '\n' }, nodes: [] })
        if (piece) lines.at(-1).nodes.push({ type: 'text', value: piece })
      })
    }
  }
  return lines
}

// The path when a line is that and nothing else (a text or one inline code, blanks around it allowed), else null.
function imagePathOfLine(nodes) {
  const parts = nodes.filter((node) => !(node.type === 'text' && node.value.trim() === ''))
  if (parts.length !== 1 || (parts[0].type !== 'text' && parts[0].type !== 'inlineCode')) return null
  const path = parts[0].value.trim()
  return IMAGE_PATH_OWN_LINE.test(path) ? path : null
}

// The image paths a line says inside its sentence, in the order written.
function imagePathsInSentence(nodes) {
  return nodes.flatMap((node) => {
    if (node.type === 'text') return node.value.match(IMAGE_PATH_IN_SENTENCE) ?? []
    if (node.type === 'inlineCode' && IMAGE_PATH_LINE.test(node.value.trim())) return [node.value.trim()]
    return []
  })
}

// Draw every image path of a reply's paragraphs, each path once, in the order of the reply (as `![…](…)` draws every image). A line
// that is only a path becomes the image; a path inside a sentence stays, and its image comes in a paragraph after it.
function drawImagePaths(tree) {
  const drawn = new Set()
  const takes = (path) => {
    if (drawn.has(path)) return false
    drawn.add(path)
    return true
  }
  visit(tree, 'paragraph', (paragraph, index, parent) => {
    const lines = linesOf(paragraph)
    const following = []
    let replaced = false
    for (const line of lines) {
      const own = imagePathOfLine(line.nodes)
      if (own) {
        if (takes(own)) { line.image = hostImage(own); replaced = true }
      } else {
        following.push(...imagePathsInSentence(line.nodes).filter(takes).map(hostImage))
      }
    }
    if (replaced) {
      paragraph.children = lines.flatMap((line) => [...(line.separator ? [line.separator] : []), ...(line.image ? [line.image] : line.nodes)])
    }
    if (!following.length || !parent || index == null) return
    parent.children.splice(index + 1, 0, {
      type: 'paragraph',
      children: following.flatMap((image, i) => (i ? [{ type: 'text', value: '\n' }, image] : [image])),
    })
    return index + 2
  })
}

function remarkHostImages() {
  return (tree) => {
    // `![alt][name]` takes its destination from `[name]: …`; the first of a name is the one that counts
    const definitions = new Map()
    visit(tree, 'definition', (node) => { if (!definitions.has(node.identifier)) definitions.set(node.identifier, node) })
    visit(tree, ['image', 'imageReference'], (node) => {
      const written = node.type === 'image' ? node : definitions.get(node.identifier)
      if (!written || !isHostPath(written.url)) return
      Object.assign(node, { type: 'image', url: HOST_IMAGE + encodeURIComponent(written.url), title: written.title })
    })
    drawImagePaths(tree)
  }
}

// 画像の出どころ (= `![説明](出どころ)`) を、 画面が読む URL にする純関数 (= テスト対象)。
//   - Mac の path (= 絶対 path、 `~/…`、 `file://…`) は backend の画像の口から読む (= ホームの下だけ・秘密の置き場は
//     拒否・10 MB まで。 画像は記録にも通話にも流れず、 画面が別に取りに行く)
//   - http / https はそのまま
//   - それ以外 (= 相対の path、 data: で埋め込んだ画像) は出さない (= 空文字)。 埋め込みは記録に大きな 1 行を作る
export function imageSource(url) {
  if (typeof url !== 'string' || !url) return ''
  let path = null
  if (url.startsWith('file://')) {
    try { path = decodeURI(url.slice('file://'.length)) } catch { return '' }
  } else if (url.startsWith(HOST_IMAGE)) {
    try { path = decodeURIComponent(url.slice(HOST_IMAGE.length)) } catch { return '' }
  } else if (isHostPath(url)) {
    path = url
  }
  if (path != null) return apiUrl(`/file/raw?path=${encodeURIComponent(path)}`)
  return /^https?:\/\//i.test(url) ? defaultUrlTransform(url) : ''
}

// 画像の口から読む URL なら、 その Mac の path (= 押した時に file のプレビューで開く)。 違えば null。
function localPathOf(src) {
  const raw = apiUrl('/file/raw?path=')
  return src.startsWith(raw) ? decodeURIComponent(src.slice(raw.length)) : null
}

// The host name in the address of a web image, empty when the address cannot be read.
function hostOf(url) {
  try { return new URL(url).hostname } catch { return '' }
}

// url sanitizer は全 render 共通の純関数 (= identity 安定、 memo を壊さない)。
function urlTransform(url, key) {
  // 画像の出どころは imageSource で決める (= Mac の path も読めるようにする)。
  if (key === 'src') return imageSource(url)
  // cpc-file:// は内部で onOpenFile に流す独自スキーム = pass-through。
  // それ以外は react-markdown 既定の sanitizer を使い、 javascript: / data:
  // 等の危険スキームをブロック。 過去ここで `(url) => url` にしてた結果、
  // 任意 URL スキームがそのまま <a href> に出ていた (XSS 経路)。
  if (typeof url === 'string' && (url.startsWith('cpc-file://') || url.startsWith(RELATIVE_SCHEME))) return url
  // slack:// は Slack のアプリを開くだけのスキーム (= 押すと OS がアプリへ渡す)。
  if (typeof url === 'string' && /^slack:\/\//i.test(url)) return url
  return defaultUrlTransform(url)
}

// The words that say why the backend would not show an image on the host, by the status it answered with. Any other
// status (or none, when the backend was out of reach) has no reason to tell.
const IMAGE_REFUSALS = { 403: 'markdown.image_forbidden', 404: 'markdown.image_file_gone' }

// The mark of an image that cannot be shown: its description, and for an image on the host the reason the backend gives.
// The reason is asked once, by reading the same address again when the mark first stands (the picture's own read does
// not hand its status over), and the body of that answer is not taken.
function MissingImage({ alt, local }) {
  const t = useT()
  const [status, setStatus] = useState(null)
  useEffect(() => {
    if (local == null) return undefined
    let cancelled = false
    apiFetch(`/file/raw?path=${encodeURIComponent(local)}`, { cache: 'no-cache', retry: 0 })
      .then((response) => {
        response.body?.cancel().catch(() => {})
        if (!cancelled) setStatus(response.status)
      })
      .catch(() => {})
    return () => { cancelled = true }
  }, [local])
  const reason = IMAGE_REFUSALS[status]
  return <span className="md-image-missing">🖼 {alt || t('markdown.image_missing')}{reason && ` — ${t(reason)}`}</span>
}

// 返事の中の画像。 読めない時は説明の文字を出す。 押すと、 Mac の画像は file のプレビューで、 外の画像は外のブラウザで開く。
// With `shrink` (the conversation's screen) an image on the host shows by its smaller picture, and the original is read
// by the preview only. A web image is shown as it is (the screen may not read its bytes) with the name of its host on
// it, taken from the address as written: nothing more is asked for it.
function MarkdownImage({ src, alt, onOpenFile, shrink }) {
  const [failed, setFailed] = useState(false)
  const local = src ? localPathOf(src) : null
  const missing = <MissingImage alt={alt} local={local} />
  if (!src || failed) return missing
  const open = () => {
    if (local != null) onOpenFile(local)
    else openInBrowser(src)
  }
  if (local != null && shrink) return <ReplyImage path={local} alt={alt || ''} onOpen={open} missing={missing} />
  // The site of a web image is not told the address of the screen.
  const picture = (
    <img className="md-image" src={src} alt={alt || ''} loading="lazy" referrerPolicy="no-referrer"
      onError={() => setFailed(true)} onClick={open} />
  )
  const host = local == null ? hostOf(src) : ''
  if (!host) return picture
  return (
    <span className="md-web-image">
      {picture}
      <span className="md-image-domain">{host}</span>
    </span>
  )
}

// The language a code fence says (null without one) and the source inside it.
function fenceOf(code) {
  const language = /(?:^|\s)language-(\S+)/.exec(code?.props?.className || '')?.[1] ?? null
  return { language, source: String(code?.props?.children ?? '') }
}

// components map の factory。 引数が変わった時だけ作り直す (= chunk memo が効く前提。
// inline で毎 render 新 object を作ると全 chunk が memo 貫通して再パースされる)。
function buildComponents(onOpenFile, { streaming, asWritten, math }) {
  return {
    a({ href: written, children: writtenChildren }) {
      // A link to this machine's own address opens on the screen's device by the tailnet name (= _common/localUrl.js).
      // The text of an autolink is the URL itself, so it changes with it.
      const href = onScreenHost(written, typeof window === 'undefined' ? null : window.location)
      const children = href === written ? writtenChildren
        : (Array.isArray(writtenChildren) ? writtenChildren : [writtenChildren]).map((child) => (child === written ? href : child))
      if (href?.startsWith(RELATIVE_SCHEME)) {
        let pathAsWritten
        try { pathAsWritten = decodeURIComponent(href.slice(RELATIVE_SCHEME.length)) } catch { pathAsWritten = href.slice(RELATIVE_SCHEME.length) }
        return <RelativeFileLink written={pathAsWritten} onOpenFile={onOpenFile}>{children}</RelativeFileLink>
      }
      if (href?.startsWith('cpc-file://')) {
        let path
        try { path = decodeURIComponent(href.slice('cpc-file://'.length)) } catch { path = href.slice('cpc-file://'.length) }
        return (
          <span className="file-link" onClick={() => onOpenFile(path)}>
            {children}
          </span>
        )
      }
      // slack:// は同じタブのまま OS に渡す (= 新しいタブにすると、 アプリが開いた後に空のタブが残る)。
      if (/^slack:\/\//i.test(href || '')) return <a href={href}>{children}</a>
      return <WebLink href={href}>{children}</WebLink>
    },
    pre({ children }) {
      const fence = fenceOf(children)
      const code = <CodeBlock {...fence} plain={streaming}>{children}</CodeBlock>
      if (FIGURE_LANGUAGES.includes(fence.language)) return <FigureBlock {...fence} code={code} />
      // a formula between two `$$` lines arrives as a ```math fence (math/mathFences.js)
      if (math && !streaming && fence.language === 'math') {
        return <MathTex tex={fence.source.trim()} display>{code}</MathTex>
      }
      return code
    },
    'math-tex': function mathTex({ node, children }) {
      return <MathTex tex={node.properties.tex} display={node.properties.display}>{children}</MathTex>
    },
    code({ className, children }) {
      if (!className) return <code className="inline-code">{children}</code>
      return <code className={className}>{children}</code>
    },
    table({ children }) {
      return <div className="table-wrapper"><table>{children}</table></div>
    },
    img({ src, alt }) {
      return <MarkdownImage src={src} alt={alt} onOpenFile={onOpenFile} shrink={!asWritten} />
    },
  }
}

// 確定 chunk の描画単体。 memo + text/props 不変で再 render されない = パースは chunk
// 生成時の 1 回だけ (= streaming 増分描画の心臓部)。
const MarkdownChunk = React.memo(function MarkdownChunk({ text, plugins, components }) {
  return (
    <ReactMarkdown remarkPlugins={plugins} urlTransform={urlTransform} components={components}>
      {text}
    </ReactMarkdown>
  )
})

// 長文を markdown のまま畳む。 プレビューはブロック境界で切るので、 畳んでいる間も表や
// コードブロックが途中で壊れない。 展開は同じ markdown 経路へ全文を通すだけなので、
// 折りたたみの前後で読み味が変わらない (= 旧実装は展開すると生の markdown が出ていた)。
function CollapsibleMarkdown({ text, plugins, components }) {
  const t = useT()
  const [expanded, setExpanded] = useState(false)
  const preview = useMemo(() => previewUpTo(text, COLLAPSE_PREVIEW_CHARS), [text])
  return (
    <div className="md-collapsible">
      <MarkdownChunk
        text={expanded ? text : preview}
        plugins={plugins}
        components={components}
      />
      <button
        type="button"
        className="md-collapse-toggle"
        onClick={() => setExpanded((v) => !v)}
      >
        {expanded
          ? t('message.collapsed.collapse')
          : t('message.collapsed.show_full', { n: text.length.toLocaleString() })}
      </button>
    </div>
  )
}

// asWritten = メモの描き方: 長さで畳まず (= 素の文へ退くこともしない)、 段落の改行と空白を書いたとおりに残す。
// `math` draws an agent's reply: `$…$` and `$$…$$` are drawn as formulas (what counts as one is in math/texSyntax.js).
const MessageRenderer = React.memo(function MessageRenderer({ text, onOpenFile, streaming, asWritten, math }) {
  // 2026-07-10 発熱対策: streaming 中の markdown 更新を 500ms に 1 回へ間引く。 完了時は即最終形。
  // 2026-07-15 R1: さらに増分化 — 再パースは「伸びている末尾ブロック」 だけ (= 下の chunk 分割)。
  const throttledText = useThrottledStreamingText(text, streaming)

  // F-24: さらに useDeferredValue で優先度も下げ、 入力 (= scroll / tap) を優先描画する。
  const deferredText = useDeferredValue(throttledText)

  // F-23: streaming 中はファイルパスのリンク化を skip する (= 不完全パスを毎フレーム
  // 探索して visit する処理は streaming 1 文字ごとに発火するので重い)。 完了後の最終
  // text で 1 回だけ走らせれば見た目は同じ。 remarkPlugins 配列は memo 化して
  // ReactMarkdown 内部の effect を毎回再評価させない。
  // no math while the reply arrives: a sign not yet closed would change what is shown at every step
  const drawsMath = !!math && !streaming
  const plugins = useMemo(() => {
    const always = [remarkGfm, remarkHostImages]
    if (streaming) return always
    const list = asWritten ? [...always, remarkAsWritten, remarkFilePaths] : [...always, remarkFilePaths]
    return drawsMath ? [...list, remarkTexSyntax] : list
  }, [streaming, asWritten, drawsMath])
  const components = useMemo(
    () => buildComponents(onOpenFile, { streaming, asWritten, math: drawsMath }),
    [onOpenFile, streaming, asWritten, drawsMath],
  )
  const markdown = useMemo(() => (drawsMath ? mathFences(deferredText) : deferredText), [drawsMath, deferredText])

  // streaming 中のみ chunk 分割 (= 完了時は従来どおり全文 1 tree、 最終表示は完全互換)。
  const streamingParts = useMemo(
    () => (streaming ? splitStreamingBlocks(deferredText) : null),
    [streaming, deferredText],
  )

  // 巨大メッセージは markdown を通さず plain text に倒す (= degeneration 等でメインスレッドが
  // 固まるのを防ぐ)。 streaming 中で途中まで巨大になったものも同様にガードされる。
  // deferred ではなく現在 text で判定 (= 巨大化を遅らせず即時に重い経路を切る)。
  if (!asWritten && isOversizedMessage(text)) {
    return <LargeTextMessage text={text} />
  }
  if (streamingParts) {
    // streaming 中: 確定 chunk は memo で再パースゼロ、 末尾だけ 500ms ごとに再パース。
    // 不完全な Markdown (閉じてない表/フェンス) でも react-markdown は例外を吐かない。
    return (
      <>
        {streamingParts.chunks.map((c, i) => (
          <MarkdownChunk key={i} text={c} plugins={plugins} components={components} />
        ))}
        <MarkdownChunk text={streamingParts.tail} plugins={plugins} components={components} />
      </>
    )
  }
  // 長文は markdown のまま畳む (= 描画する text で判定して、 表示と判定をずらさない)。
  if (!asWritten && isCollapsibleMessage(deferredText)) {
    return <CollapsibleMarkdown text={markdown} plugins={plugins} components={components} />
  }
  return <MarkdownChunk text={markdown} plugins={plugins} components={components} />
})

export default MessageRenderer
