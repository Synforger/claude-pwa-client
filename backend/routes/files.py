"""ホームディレクトリ配下のファイル閲覧・編集 / ディレクトリツリー取得。

セキュリティ: tailnet 経由で誰でも `/file` を叩けるので、 秘密ファイル (= SSH 鍵 / クラウド
認証情報 / token を平文で持つ設定 / シェル初期化ファイル) は読み書き両方禁止。 HOME 配下 deny list ベース。
"""
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Body, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response

from backend._common.config import FILE_SIZE_LIMIT, HOME, page_folders, page_origin
from backend._internal.path_rules import is_denied, is_write_denied
from backend.documents import convert, pages, strings
from backend.documents.store import get_store as get_document_store
from backend._common.errors import raise_error
from backend._common.page_folders import is_served
from backend._common.paths import PAGE_STORE_DIR

logger = logging.getLogger(__name__)
router = APIRouter()


def _resolve_safe(path_str: str) -> Path:
    resolved = Path(path_str).expanduser().resolve()
    # HOME 配下 (= 物理的に許可された roots) の境界チェック。 symlink は resolve() で展開済。
    try:
        resolved.relative_to(HOME)
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    # 秘密ファイル deny list。 SSH 鍵 / 認証情報 / シェル初期化ファイル等は読み書き不可。
    if is_denied(resolved):
        raise HTTPException(status_code=403, detail="Access denied")
    return resolved


@router.get("/file")
def get_file(path: str = Query(...)):
    resolved = _resolve_safe(path)
    if not resolved.exists():
        raise HTTPException(status_code=404, detail="File not found")
    if not resolved.is_file():
        raise HTTPException(status_code=400, detail="Not a file")
    if resolved.stat().st_size > FILE_SIZE_LIMIT:
        raise_error(413, "file_too_large", "ファイルが大きすぎます（上限 1MB）", limit="1MB")
    if not _is_text(resolved):
        raise HTTPException(status_code=415, detail="Not a text file")
    try:
        content = resolved.read_text(errors="replace")
    except Exception:
        # exception message にファイルパスや OS error が露出しないよう汎用 detail に統一。
        # 詳細は server log に残るので運用時の調査はそちらで。
        logger.exception("failed to read file: %s", resolved)
        raise HTTPException(status_code=500, detail="Internal error")
    return {"path": str(resolved), "content": content}


# 画像の生バイト (= プレビューの <img> 用)。 `/file` は中身を文字として読んで JSON で返すので、
# 画像はここで返す。 対象は添付と同じ 4 形式だけで、 SVG は外す (= スクリプトを持てるので、 同じ
# origin で直に開かれると script が走る)。 HOME 配下 / deny list の制限は `/file` と同じで、 例外は下の scratchpad の絵だけ。
_IMAGE_MEDIA_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}
# スマホのスクリーンショット (= 数 MB) は通し、 巨大な素材で backend が詰まらない上限。
IMAGE_SIZE_LIMIT = 10 * 1024 * 1024


# harness が返事の絵などを置く scratchpad (= `/tmp/claude-<uid>/s/<session>/scratchpad/`)。 HOME の外にあるので
# `/file/raw` は断っていたが、 返事に貼った絵が画面で絵にならなかった。 task の出力の例外
# (`_TASK_OUTPUT_RE`) と同じ狭い例外として、 この下の絵だけを読めるようにする (= 読むだけで、 書く口は無い)。
# `<uid>` の folder は backend を動かす利用者の物だけ。 macOS は resolve() で /tmp → /private/tmp になり、
# Linux (WSL2) は /tmp のままなので、 先頭の /private は任意にする。
_SCRATCHPAD_RE = re.compile(r"^/(?:private/)?tmp/claude-(\d+)/s/[A-Za-z0-9]+/scratchpad/.+$")


def _backend_uid() -> int:
    return os.getuid()


def _is_scratchpad_image(resolved: Path) -> bool:
    """resolve() 済 path が、 backend の利用者の scratchpad の下の、 その利用者が持つ絵 (= `_IMAGE_MEDIA_TYPES` の
    拡張子) か。 resolve() の後で見るので、 scratchpad の中から外へ向く symlink はここに当たらない。"""
    found = _SCRATCHPAD_RE.match(str(resolved))
    if found is None or int(found.group(1)) != _backend_uid():
        return False
    if resolved.suffix.lower() not in _IMAGE_MEDIA_TYPES:
        return False
    # /tmp は OS 共有領域なので、 file の持ち主が利用者の物だけ通す (= 無い file は 404 に回す)
    return not resolved.exists() or resolved.stat().st_uid == _backend_uid()


@router.get("/file/raw")
def get_file_raw(path: str = Query(...)):
    resolved = Path(path).expanduser().resolve()
    if not _is_scratchpad_image(resolved):
        resolved = _resolve_safe(path)
    media_type = _IMAGE_MEDIA_TYPES.get(resolved.suffix.lower())
    if media_type is None:
        raise HTTPException(status_code=415, detail="Unsupported media type")
    if not resolved.exists():
        raise HTTPException(status_code=404, detail="File not found")
    if not resolved.is_file():
        raise HTTPException(status_code=400, detail="Not a file")
    if resolved.stat().st_size > IMAGE_SIZE_LIMIT:
        raise_error(413, "file_too_large", "画像が大きすぎます（上限 10MB）", limit="10MB")
    return FileResponse(
        resolved,
        media_type=media_type,
        headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"},
    )


# HTML を、 隣の file (= 画像・スクリプト・CSS・フォント) ごとブラウザで開く口。 `/file/view/<HOME 配下の
# 絶対 path>` で配るので、 HTML の中の相対 path (= `cam/a.jpg`) は同じ口でそのまま読める。 スクリプトが動く形で
# 開くので、 どの応答にも sandbox の CSP を付ける: ページの origin は backend と別 (= null) になり、 fetch /
# WebSocket は connect-src で止まり、 読める画像・スクリプト・CSS はこの backend の物だけ。 ページは backend の
# 状態を変える口を叩けず (= 届くのは画像の形の GET だけで、 GET の口は読むだけ)、 外へも何も送れない。
# HOME 配下 / deny list の制限は `/file` と同じ。
_VIEW_MEDIA_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".csv": "text/csv; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".wav": "audio/wav",
}
# 図解の動画や大きな画像は通し、 巨大な素材で backend が詰まらない上限 (= 1 file ごと)。
VIEW_SIZE_LIMIT = 50 * 1024 * 1024
# ページが読める物と送れる先 (= /file/view とページの origin で共通。 違うのは sandbox・connect-src・frame-ancestors)。
_PAGE_POLICY = (
    "default-src 'none'; "
    "script-src 'self' 'unsafe-inline' 'unsafe-eval' blob:; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; media-src 'self' data: blob:; font-src 'self' data:; "
    "form-action 'none'; base-uri 'none'"
)
# frame-ancestors は同じ host だけ (= iPhone のホーム画面の PWA は、 HTML をプレビューの枠の iframe に嵌めて開く)。
# ページのリンクは、 新しいタブ (= `target="_blank"`) とダウンロードまで普通のページと同じに開く (= 開いた先は
# sandbox の外。 /file/view の先なら、 その応答がまた sandbox を付ける)。
VIEW_CSP = (
    "sandbox allow-scripts allow-popups allow-popups-to-escape-sandbox allow-downloads; "
    f"{_PAGE_POLICY}; connect-src 'none'; frame-ancestors 'self'"
)
_VIEW_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


# ページの origin の待ち受けが開いているか (= main の _PageServer が書く。 開けなかった間は今どおり /file/view で開く)
page_listening = False


def _same_host(request: Request, port: str | int) -> str:
    """今の要求と同じ scheme と host の、 別の port (= IPv6 の住所は括弧で包む)。"""
    host = request.url.hostname or ""
    return f"{request.url.scheme}://{f'[{host}]' if ':' in host else host}:{port}"


def _page_target(resolved: Path, request: Request) -> str | None:
    """ページの origin が配る file なら、 その別の port の URL (= 配らない file か、 待ち受けが開いていなければ None)。

    host と scheme は今の要求の物を使う (= Tailscale の serve 越しなら https、 手元なら http)。 別の port も同じ
    host の同じ番号で届く前提 (= Tailscale では同じ番号の port を serve で出す)。
    """
    origin = page_origin()
    if origin is None or not page_listening:
        return None
    folder, port = origin
    try:
        rel = resolved.relative_to(folder)
    except ValueError:
        return None
    if not is_served(rel.as_posix(), page_folders()):
        return None
    return f"{_same_host(request, port)}/{quote(rel.as_posix())}"


@router.get("/file/open")
def open_file_in_browser(request: Request, path: str = Query(...)):
    """チャットの path (= `~/…` も可) の HTML と資料 (= pdf・Office・tif) を、 page_origin の folder の中なら別の port へ、 それ以外は
    `/file/view/<絶対 path>` へ回す。"""
    resolved = _resolve_safe(path)
    preview = _client_preview(request, resolved)
    if preview is not None:
        return preview
    if resolved.suffix.lower() not in (".html", ".htm") and convert.kind_of(resolved) is None:
        raise HTTPException(status_code=415, detail="Unsupported media type")
    if not resolved.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    target = _page_target(resolved, request)
    if target is not None:
        return RedirectResponse(url=target, status_code=307)
    # 相対の行き先 (= backend が path の前置きの下に置かれても、 同じ前置きの下の view へ回る)。
    return RedirectResponse(url="view/" + quote(str(resolved).lstrip("/")), status_code=307)


# How long the OS may take to take the request (= `open` returns as soon as it has handed the path over).
OS_OPEN_TIMEOUT_SEC = 5.0
# How much of a file is read to tell text from binary, and the byte that tells (= the same test git uses for a diff).
TEXT_SNIFF_BYTES = 8000
BINARY_MARK = b"\0"
# Files the client shows itself on every screen (= Markdown in the preview, HTML in a browser through `/file/open`).
CLIENT_SUFFIXES = frozenset({".md", ".markdown", ".html", ".htm"})
# Files that run a program, install something or open another path when opened: they are only shown in Finder, so a
# tapped path never runs anything. A folder with a suffix (= a bundle such as `Foo.app`) is treated the same.
RUNS_SUFFIXES = frozenset({
    ".app", ".command", ".tool", ".terminal", ".pkg", ".mpkg", ".dmg", ".jar", ".workflow", ".action",
    ".fileloc", ".webloc", ".inetloc", ".mobileconfig", ".shortcut", ".scpt", ".scptd", ".applescript", ".osax",
    ".prefpane", ".saver", ".kext", ".plugin", ".bundle",
})


def _is_text(path: Path) -> bool:
    """Whether a file reads as text: no NUL byte in its first `TEXT_SNIFF_BYTES`."""
    try:
        with path.open("rb") as handle:
            return BINARY_MARK not in handle.read(TEXT_SNIFF_BYTES)
    except OSError:
        return False


def _runs_when_opened(target: Path) -> bool:
    """Whether opening the path would run something: a suffix in `RUNS_SUFFIXES`, a folder with any suffix, or an
    executable file without a suffix (= Finder runs such a file in Terminal)."""
    suffix = target.suffix.lower()
    if suffix in RUNS_SUFFIXES or (target.is_dir() and suffix):
        return True
    return target.is_file() and not suffix and os.access(target, os.X_OK)


def _os_open_commands(target: Path) -> list[list[str]]:
    """The commands that open a path as a double click in Finder would, tried in order. A path that would run something
    is only shown selected in its folder, which is also the fallback when no application opens a file."""
    reveal = ["open", "-R", str(target)]
    if _runs_when_opened(target):
        return [reveal]
    if target.is_dir():
        return [["open", "-a", "Finder", str(target)]]
    return [["open", str(target)], reveal]


@router.post("/file/os-open")
def open_with_os(path: str = Body(..., embed=True)) -> dict:
    """Open a path tapped in the chat or the memo on the machine the backend runs on, as a double click in Finder
    would: a folder in Finder, a file in its default application. `opened` is false for Markdown and HTML (= the client
    shows them), for a path that does not exist and when this machine is not a Mac, and the screen then opens the path
    as before. HOME and the deny list bound it as they bound `/file`. The e2e backend never opens anything on the
    machine running the tests."""
    resolved = _resolve_safe(path)
    if sys.platform != "darwin" or os.environ.get("CPC_E2E") == "1" or not resolved.exists():
        return {"opened": False}
    if resolved.is_file() and resolved.suffix.lower() in CLIENT_SUFFIXES:
        return {"opened": False}
    for command in _os_open_commands(resolved):
        try:
            subprocess.run(command, check=True, capture_output=True, timeout=OS_OPEN_TIMEOUT_SEC)
        except (OSError, subprocess.SubprocessError) as error:
            logger.warning("the OS did not open %s with %s (%s)", resolved, command[:-1], error)
            continue
        logger.info("opened by the OS with %s: %s", command[:-1], resolved)
        return {"opened": True}
    return {"opened": False}


# 資料 (= pdf・Office・tif) は頁の画像の頁にして返す。 元の file と同じ path の URL で配るので、 HTML のページから
# 資料への相対のリンクは書いたとおりに届く。 開ける範囲と検査は他の file と同じ (= 呼び元が HOME 配下 / deny list /
# ページの folder を見る。 大きさの上限も VIEW_SIZE_LIMIT)。
# 頁の画像は `<資料の URL>?page=N&v=<key>` で返す。 変換は時間が掛かるので、 初めて開く時は待ちの頁を返す。
_DOCUMENT_IMAGE_HEADERS = {**_VIEW_HEADERS, "Cache-Control": "private, max-age=31536000, immutable"}


def _shown_path(resolved: Path) -> str:
    try:
        return "~/" + resolved.relative_to(HOME).as_posix()
    except ValueError:
        return str(resolved)


def _document_response(resolved: Path, kind: str, request: Request, csp: str) -> Response:
    """資料 1 つの頁。"""
    lang = strings.pick_language(request.headers.get("accept-language"))
    shown = _shown_path(resolved)
    headers = {"Content-Security-Policy": csp, **_VIEW_HEADERS}
    store_status = get_document_store().status(resolved, retry=request.query_params.get("retry") is not None)
    url_name = quote(request.scope["path"].rsplit("/", 1)[-1])
    number = request.query_params.get("page")
    if number is not None:
        # 頁の画像: 頁を開いた時の版 (= v) と今の版が違えば、 立ち替わった別の画像を返さず断る
        entry = store_status.entry
        if not number.isdigit() or entry is None or not 1 <= int(number) <= len(entry.pages):
            raise HTTPException(status_code=404, detail="Page not found")
        if request.query_params.get("v") != entry.key:
            raise HTTPException(status_code=404, detail="Page not found")
        return FileResponse(
            entry.image(int(number)), media_type="image/jpeg",
            headers={"Content-Security-Policy": csp, **_DOCUMENT_IMAGE_HEADERS},
        )
    no_store = {**headers, "Cache-Control": "no-store"}
    if store_status.state == "ready":
        sizes = [(page.width, page.height) for page in store_status.entry.pages]
        return HTMLResponse(
            pages.ready(resolved.name, url_name, shown, store_status.entry.key, sizes, lang), headers=no_store,
        )
    if store_status.state == "running":
        return HTMLResponse(
            pages.waiting(resolved.name, url_name, shown, store_status.phase, store_status.elapsed, lang),
            headers=no_store,
        )
    return HTMLResponse(pages.failed(resolved.name, shown, store_status.error, lang), status_code=422, headers=no_store)


# ブラウザが頁としてそこへ移った印 (= ページのリンクを押した。 タブそのものか、 枠の中の頁)。 ページが自分で読む
# 画像・スクリプトの要求は別の印 (= `image`・`script` など) で、 印の無い要求 (= 古いブラウザ・curl) も頁ではない。
_NAVIGATION_DESTS = frozenset({"document", "iframe", "frame"})
_TEXT_MEDIA_TYPE = "text/plain; charset=utf-8"


def _view_response(resolved: Path, csp: str, request: Request) -> Response:
    """/file/view とページの origin が配る 1 file (= 形・在るか・大きさを確かめ、 CSP を付けて返す)。

    ページのリンクで開いた file は、 そのブラウザの中で見せる: 配る形の決まった物はその形、 資料は頁の画像の頁、
    それ以外は中身が文字なら文字 (= Markdown・コード)、 文字でなければダウンロード。 ページが自分で読む要求には、
    形の決まった物と資料だけを配る。
    """
    kind = convert.kind_of(resolved)
    media_type = _VIEW_MEDIA_TYPES.get(resolved.suffix.lower())
    followed = request.headers.get("sec-fetch-dest") in _NAVIGATION_DESTS
    if media_type is None and kind is None and not followed:
        raise HTTPException(status_code=415, detail="Unsupported media type")
    if not resolved.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    if resolved.stat().st_size > VIEW_SIZE_LIMIT:
        raise_error(413, "file_too_large", "ファイルが大きすぎます（上限 50MB）", limit="50MB")
    if kind is not None:
        return _document_response(resolved, kind, request, csp)
    headers = {"Content-Security-Policy": csp, **_VIEW_HEADERS}
    if media_type is not None:
        return FileResponse(resolved, media_type=media_type, headers=headers)
    if _is_text(resolved):
        return FileResponse(resolved, media_type=_TEXT_MEDIA_TYPE, headers=headers)
    return FileResponse(resolved, media_type="application/octet-stream", headers=headers, filename=resolved.name)


@router.get("/file/view/{path:path}")
def get_file_view(request: Request, path: str):
    return _view_response(_resolve_safe("/" + path), VIEW_CSP, request)


def _client_preview(request: Request, resolved: Path) -> RedirectResponse | None:
    """`/file/open` をブラウザのタブそのものとして開いた、 在る HTML 以外の file を、 client の画面のプレビューへ回す
    (= それ以外は None)。

    `/file/open` は、 会話の path と外の道具 (= ボードの拡張など) が file を開く入口。 そこから開いた Markdown・画像・
    PDF・コードは、 client の中のプレビュー (= 上の × で会話へ戻る) で見せる。 client の中のプレビューの枠 (= iframe)
    は、 ブラウザの印 (= `Sec-Fetch-Dest`) が `document` でないので今まで通りページの口へ回す。 印の無い要求
    (= 古いブラウザ・curl) も今まで通り。 HTML のページの中のリンクは `/file/view` かページの port へ届き、 ここは
    通らない (= そのブラウザで開く。 `_view_response`)。
    """
    if request.headers.get("sec-fetch-dest") != "document":
        return None
    if resolved.suffix.lower() in (".html", ".htm") or not resolved.is_file():
        return None
    return RedirectResponse(url="../?preview=" + quote(str(resolved), safe=""), status_code=307)


# ページの origin: page_origin の folder の file を、 sandbox を外した普通のページとして配る口。 backend とは別の
# 待ち受け (= 別の port。 立てるのは main の lifespan) なので、 ページの origin は backend と別になり、 その origin の
# localStorage は開き直しても残る (= /file/view の sandbox の origin は毎回 null で、 何も残らない)。 sandbox の他は
# /file/view と同じで、 読める画像・スクリプト・CSS はこの port の物だけ。 fetch が届くのは、 この port の保存箱
# (= `/.store/`) と、 そのページの folder とその下の file、 タブのトップページだけ (= `_tab_top_page`。 backend の口にも、
# 外にも、 隣の folder のページにも届かない)。 folder の中の全部のページが 1 つの origin を共有する。
# frame-ancestors は同じ host の全部の port (= ホーム画面の PWA は、 backend の origin のプレビューの枠に嵌めて開く)。
page_app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

# 保存箱: ページごとに JSON を 1 つ置く口 (= `/.store/<ページの path>`)。 localStorage はブラウザごと (= Safari・
# app の閲覧の画面・ホーム画面の PWA で別々) なので、 どこで開いても同じ物を読ませたいページはここへ読み書きする。
# 置けるのは folder の中に在る HTML の path の分だけで、 中身は JSON、 大きさは /file の書き込みと同じ上限まで。
# 書く時に `If-Match` (= 読んだ時の ETag) を付けると、 その間に別の画面が書いていたら 412 で断る。
_STORE_PREFIX = "/.store/"
_store_lock = threading.Lock()


# ページの origin のページが持つ権限。 origin は backend と別の実体のまま (= `allow-same-origin`。 localStorage が残る)
# で、 ページが自分で上の画面 (= 枠の外の画面) を別の頁へ移すことだけ封じる (= `allow-top-navigation` を渡さない)。
# 封じないと、 枠に嵌めて開いたページの `target="_top"` や `top.location` が会話の画面ごと置き換え、 ✕ で戻れなくなる
# (= ホーム画面の PWA には戻る口が無い)。 ほかの権限 (= スクリプト・フォーム・ポップアップ・ダイアログ等) は渡す。
_PAGE_SANDBOX = (
    "sandbox allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox "
    "allow-modals allow-downloads allow-pointer-lock allow-orientation-lock allow-presentation"
)


def _tab_top_page(path: str) -> str | None:
    """The top page of the tab a page in a branch folder belongs to (`.../pages/<tab>/<branch>/x.html` ->
    `.../pages/<tab>/index.html`, by the last `/pages/`), None for a page that is not in a branch of a tab."""
    before, marker, inside = path.rpartition("/pages/")
    if not marker or inside.count("/") < 2:
        return None
    return f"{before}{marker}{inside.split('/', 1)[0]}/index.html"


def _page_csp(request: Request) -> str:
    """ページの port が配る 1 file の CSP。 fetch の先は、 保存箱と、 要求の URL の folder とその下、 枝の folder の
    ページではタブのトップページの 1 file (= CSP の path の一致は、 `/` で終わる path をその下の全部に、 終わらない
    path をその file だけに当てる。 header は ASCII なので path は percent の形で書く)。"""
    origin = _same_host(request, page_origin()[1])
    path = request.scope["path"]
    targets = [_STORE_PREFIX, quote(path.rsplit("/", 1)[0] + "/")]
    top = _tab_top_page(path)
    if top is not None:
        targets.append(quote(top))
    allowed = " ".join(f"{origin}{target}" for target in targets)
    return (
        f"{_PAGE_POLICY}; {_PAGE_SANDBOX}; connect-src {allowed}; "
        f"frame-ancestors {_same_host(request, '*')}"
    )


def _in_folder(path: str) -> Path:
    """folder の中の path を resolve() した実体にする (= folder の外・一覧の外・設定が無い時は断る)。"""
    origin = page_origin()
    if origin is None:
        raise HTTPException(status_code=404, detail="File not found")
    folder = origin[0]
    resolved = (folder / path).resolve()
    try:
        inside = resolved.relative_to(folder)
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    if not is_served(inside.as_posix(), page_folders()):
        raise HTTPException(status_code=403, detail="Access denied")
    return _resolve_safe(str(resolved))


def _store_file(page: str) -> Path:
    """そのページの保存箱の file (= 名前はページの実体の path の hash。 ページが在る HTML の時だけ)。"""
    resolved = _in_folder(page)
    if resolved.suffix.lower() not in (".html", ".htm") or not resolved.is_file():
        raise HTTPException(status_code=404, detail="Page not found")
    return PAGE_STORE_DIR / (hashlib.sha256(str(resolved).encode()).hexdigest() + ".json")


def _store_too_large():
    raise_error(413, "file_too_large", "保存する中身が大きすぎます（上限 1MB）", limit="1MB")


def _etag(body: bytes) -> str:
    return '"' + hashlib.sha256(body).hexdigest()[:32] + '"'


@page_app.get(_STORE_PREFIX + "{page:path}")
def get_store(page: str):
    """保存箱の中身 (= まだ何も置いていなければ null)。"""
    path = _store_file(page)
    body = path.read_bytes() if path.is_file() else b"null"
    return Response(body, media_type="application/json", headers={"ETag": _etag(body), "Cache-Control": "no-store"})


@page_app.put(_STORE_PREFIX + "{page:path}")
async def put_store(request: Request, page: str):
    """保存箱を丸ごと置き換える (= 中身は JSON。 `If-Match` が今の ETag と違えば 412 で、 書かない)。"""
    path = _store_file(page)
    if not request.headers.get("content-type", "").startswith("application/json"):
        raise HTTPException(status_code=415, detail="Unsupported media type")
    # 名乗った大きさで先に断り (= 読み込む前)、 名乗らずに送られた物は読んだ後で断る
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > FILE_SIZE_LIMIT:
        _store_too_large()
    body = await request.body()
    if len(body) > FILE_SIZE_LIMIT:
        _store_too_large()
    try:
        json.loads(body)
    except ValueError:
        raise HTTPException(status_code=400, detail="Body is not JSON")
    with _store_lock:
        expected = request.headers.get("if-match")
        current = path.read_bytes() if path.is_file() else b"null"
        if expected is not None and expected != _etag(current):
            return Response(current, status_code=412, media_type="application/json",
                            headers={"ETag": _etag(current), "Cache-Control": "no-store"})
        PAGE_STORE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(body)
        os.replace(tmp, path)
    return Response(status_code=204, headers={"ETag": _etag(body)})


@page_app.get("/{path:path}")
def get_page(request: Request, path: str):
    return _view_response(_in_folder(path), _page_csp(request), request)


@router.put("/file")
def put_file(path: str = Body(...), content: str = Body(...)):
    resolved = _resolve_safe(path)
    if is_write_denied(resolved):
        raise HTTPException(status_code=403, detail="Access denied")
    if resolved.exists() and not resolved.is_file():
        raise HTTPException(status_code=400, detail="Not a file")
    # 書き込みサイズも GET と同じ上限で塞ぐ。 これがないと tailnet 内ユーザが HOME 配下の
    # 任意ファイルに数 GB 書いて disk を枯渇させられる。
    if len(content.encode("utf-8")) > FILE_SIZE_LIMIT:
        raise_error(413, "file_too_large", "ファイルが大きすぎます（上限 1MB）", limit="1MB")
    try:
        resolved.write_text(content, encoding="utf-8")
    except Exception:
        logger.exception("failed to write file: %s", resolved)
        raise HTTPException(status_code=500, detail="Internal error")
    return {"ok": True}


# background task の出力ログ (= `<task-notification>` の output-file)。 harness が
# `REDACTED_PATH/<project>/<session>/tasks/<task-id>.output` に書く一時ファイルで
# HOME の外にあるため `/file` (= HOME 限定) では読めない。 この狭いパターンだけ通す専用経路。
# resolve() で `..` / symlink を展開した後の絶対パスを再検査して traversal を物理的に塞ぐ。
# macOS は resolve() で /tmp → /private/tmp に展開、 Linux (WSL2) は /tmp のまま。 両対応で
# 先頭 /private を任意にする。
_TASK_OUTPUT_RE = re.compile(
    r"^/(?:private/)?tmp/claude-\d+/[^/]+/[^/]+/tasks/[A-Za-z0-9._-]+\.output$"
)


def _is_subagent_jsonl(resolved: Path) -> bool:
    """resolve() 済 path が `~/.claude/projects/<project>/<claude_sid>/subagents/[workflows/<runId>/]?agent-<id>.jsonl`
    (= Claude Code が subagent 実行時に生成する構造化 transcript) の実体を指しているか。

    Claude Code 側の仕様変化で `<task-notification>` の output-file が `/tmp/.../tasks/<id>.output`
    ではなく上記 jsonl への symlink になった (= 2026-07 頃観測)。 `_TASK_OUTPUT_RE` は
    /tmp 直系のパターンしか通さないので、 resolve() 後の実体が jsonl の場合に 403 を返して
    frontend の TaskNotification 展開が「出力を読めませんでした 403」 で固まる。 symlink 先が
    Claude 自身が書いた jsonl であることを構造で認めて許可する。 stat().st_uid == getuid() の
    UID 一致 check は既存を維持するので、 攻撃者制御 symlink での外部 file 読取は依然塞がる。"""
    # HOME 直下の Claude Code の config dir (= `.claude` / 別 account の `.claude-work`)
    # の projects dir の下でよい。
    try:
        rel_home = resolved.relative_to(HOME.resolve())
    except (OSError, ValueError):
        return False
    if len(rel_home.parts) < 3 or not rel_home.parts[0].startswith(".claude") or rel_home.parts[1] != "projects":
        return False
    rel = Path(*rel_home.parts[2:])
    if "subagents" not in rel.parts:
        return False
    return resolved.name.startswith("agent-") and resolved.suffix == ".jsonl"


def _resolve_task_output_path(path: str) -> Path:
    """/task-output と /task-transcript 共通の path 検証。 resolve() 後の絶対 path が
    task-output regex (= /tmp/claude-.../tasks/*.output) OR subagent jsonl symlink target
    にマッチすること + 実在 + is_file + UID 一致 の 4 条件を満たすものだけ通す。 それ以外は
    403 / 404 / 400 を raise する。"""
    resolved = Path(path).expanduser().resolve()
    if not (_TASK_OUTPUT_RE.match(str(resolved)) or _is_subagent_jsonl(resolved)):
        raise HTTPException(status_code=403, detail="Access denied")
    if not resolved.exists():
        raise HTTPException(status_code=404, detail="File not found")
    if not resolved.is_file():
        raise HTTPException(status_code=400, detail="Not a file")
    # /tmp は OS 共有領域なので、 自分が起動した claude プロセスが書いたファイルだけ通す
    # (= 別ユーザ / 攻撃者制御のシンボリックリンクを介した読み取りを塞ぐ)。
    if resolved.stat().st_uid != _backend_uid():
        raise HTTPException(status_code=403, detail="Access denied")
    return resolved


@router.get("/task-output")
def get_task_output(path: str = Query(...)):
    resolved = _resolve_task_output_path(path)
    if resolved.stat().st_size > FILE_SIZE_LIMIT:
        raise_error(413, "file_too_large", "ファイルが大きすぎます（上限 1MB）", limit="1MB")
    try:
        content = resolved.read_text(errors="replace")
    except Exception:
        logger.exception("failed to read task output: %s", resolved)
        raise HTTPException(status_code=500, detail="Internal error")
    return {"path": str(resolved), "content": content}


@router.get("/task-transcript")
def get_task_transcript(path: str = Query(...)):
    """<task-notification> の output-file が subagent jsonl symlink になった Claude Code 側
    仕様に追随する構造化 endpoint。 symlink 追跡後の実体が subagent jsonl なら parse して
    events 配列を返す (= /sessions/{sid}/subagents/{agent_id}/transcript と同じ描画情報)。

    /sessions 経路は現行 claude_sid 依存で、 session restart で drift すると 404 に倒れる。
    こちらは outputFile 引数を symlink 追跡だけで解決するので drift しない。 出力形状は
    /sessions transcript endpoint と揃える (= agentId / events + meta 任意)。 target が
    subagent jsonl でない (= Monitor / Bash 由来の raw output) 場合は 404 を返して frontend
    は /task-output raw 経路に fallback する。"""
    from backend.jsonl.events import subagent_line_to_events  # 局所 import: routes 起動時循環回避
    import json as _json
    resolved = _resolve_task_output_path(path)
    # symlink 追跡後の実体が subagent jsonl でなければ transcript 化不能。 /task-output 側の
    # 生読み経路に落として貰うため 404。
    if not _is_subagent_jsonl(resolved):
        raise HTTPException(status_code=404, detail="Not a subagent transcript")
    if resolved.stat().st_size > FILE_SIZE_LIMIT:
        raise_error(413, "file_too_large", "ファイルが大きすぎます（上限 1MB）", limit="1MB")
    events: list[dict] = []
    try:
        with resolved.open() as fh:
            for raw in fh:
                try:
                    line = _json.loads(raw)
                except _json.JSONDecodeError:
                    continue
                events.extend(subagent_line_to_events(line))
    except OSError:
        logger.exception("failed to read task transcript: %s", resolved)
        raise HTTPException(status_code=500, detail="Internal error")
    # agent_id は agent-<id>.jsonl の stem から抽出 (= SubagentsModal 側で focus 用に使う)
    agent_id = resolved.stem
    return {"agentId": agent_id, "path": str(resolved), "events": events}


@router.get("/files/tree")
def get_tree(path: str = Query(default="~")):
    resolved = _resolve_safe(path)
    if not resolved.exists():
        raise HTTPException(status_code=404, detail="Directory not found")
    if not resolved.is_dir():
        raise HTTPException(status_code=400, detail="Not a directory")
    entries = []
    try:
        # dotfile (= `.` で始まるエントリ) は非表示。 .git / .DS_Store / .env など普段
        # 触らないファイルが大量に並んで本来見たいものが埋もれるため。
        for entry in sorted(resolved.iterdir(), key=lambda e: (e.is_file(), e.name.lower())):
            if entry.name.startswith("."):
                continue
            entries.append({
                "name": entry.name,
                "path": str(entry),
                "is_dir": entry.is_dir(),
            })
    except PermissionError:
        raise HTTPException(status_code=403, detail="Permission denied")
    return {"path": str(resolved), "entries": entries}
