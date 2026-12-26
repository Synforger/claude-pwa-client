"""GENERATED FILE — do not edit by hand.

Source: contracts/schema/http-endpoints.yaml
Generator: contracts/codegen/gen-python.py
Regenerate: cd contracts && python codegen/gen-python.py
"""
from __future__ import annotations

from typing import Any, Literal, Optional, Union
from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "1.0"

class GetSessionsResponseItem(BaseModel):
    """GET /sessions response[i]"""
    model_config = ConfigDict(extra="forbid")
    sid: str
    title: str
    agent_id: str
    account_id: Optional[str] = None
    notify_mode: Optional[str] = None
    created_at: Optional[str] = None
    tier: Optional[str] = None  # the tier the tab's agent started in (= its AGENT_TIER), else the tier a tier tab was placed for; null when not known
    tier_tab: Optional[str] = None  # the tier a tier tab was placed for (= its new conversations start in it); null for other tabs
    child_account: Optional[str] = None  # the account the operator chose for the child tabs this tab opens; null = the table of accounts by tier (tier_accounts) decides
    parent_home: Optional[str] = None  # for a child tab (and a fork of one), the account its parent belonged to when it opened it; another machine is open to the tab only when it is open to this account too. null for every other tab, and for a child opened before this was kept
    account_named: Optional[bool] = None  # for a child tab (and a fork of one): its account is the one `tabs new --account` named, so a rewrite of the table of accounts by tier leaves it; false for every other tab, and for a child opened before this was kept
    list_folder: Optional[str] = None  # the folder of the list this tab goes in (<agent id>/<folder>/...), ahead of its agent's list_folder; null for a tab placed by its agent
    list_in_other: Optional[bool] = None  # where the operator put the tab in the list: true = in the folder Other at the bottom, false = above it; null = no choice, so the screen decides by what the tab is (an API tab and a tab of an agent a program asks are in Other). A tab under a listed parent goes where its parent is
    landed_at: Optional[float] = None  # when (epoch seconds) the tab last landed: its turn ended (a warm's turn does not count) or the operator sent to it. The list orders the tabs of a folder by it, newest first; null for a tab that has not landed since this was first kept (the list uses created_at)
    pin: Optional[int] = None  # the tab's place among the tabs the operator pinned to the top of their folder in the list (0 = the top); null when it is not pinned. Kept in a file of this machine's state folder, so each machine has its own
    pin_folder: Optional[str] = None  # the key the screen gives the folder the tab is pinned in; null when it is not pinned. The pin counts only while the list shows the tab in that folder
    asleep: Optional[bool] = None  # true while the tab's claude is put to sleep (= it starts again in the same conversation when the tab is opened or written to)
    account_on_wake: Optional[str] = None  # for a sleeping tab, the account it runs on once it is woken (= what the account fallback decides when it wakes it, which can differ from account_id); null for a tab that is awake
    kind: Optional[Literal["api"]] = None  # api = a tab with no Claude Code whose conversation a program outside the client writes to a record file and the client only shows (id api_<name>, account_id = its wallet, tier null, never asleep). A Claude tab's row has no kind
    context_tokens: Optional[int] = None  # API tabs only: how much of the context the conversation holds. A tab of api_tabs counts it from its record (= input_tokens + cache_read_input_tokens + cache_creation_input_tokens of the last answer that carries a usage); a tab an api_tab_sources file lists has the amount its program wrote (0 right after the program rolled the conversation over). null when there is none, never 0 for none
    context_window: Optional[int] = None  # API tabs only: the size of the context window the tab's program says (api_tab_sources); null for a tab of api_tabs, or when the program says none


class GetSessionsOverviewResponse(BaseModel):
    """GET /sessions/overview response"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostSessionsRequest(BaseModel):
    """POST /sessions request body"""
    model_config = ConfigDict(extra="forbid")
    agent_id: str
    title: Optional[str] = None
    account_id: Optional[str] = None
    list_folder: Optional[str] = None  # the folder of the list the tab goes in (<agent id>/<folder>/...); none = placed by its agent


class PostSessionsResponse(BaseModel):
    """POST /sessions response"""
    model_config = ConfigDict(extra="forbid")
    sid: str


class PatchSessionsSidRequest(BaseModel):
    """PATCH /sessions/{sid} request body"""
    model_config = ConfigDict(extra="forbid")
    title: Optional[str] = None
    notify_mode: Optional[str] = None  # always / mentions / never
    account_pinned: Optional[bool] = None
    child_account: Optional[str] = None  # the account the child tabs this tab opens start on; null = follow the table of accounts by tier. Unlike the other fields, null is a value: leave the field out to leave it as it is
    list_folder: Optional[str] = None  # the folder of the list the tab goes in (<agent id>/<folder>/...); null or empty = placed by its agent again
    list_in_other: Optional[bool] = None  # true = put the tab in the list's folder Other, false = above it


class PostSessionsSidPinRequest(BaseModel):
    """POST /sessions/{sid}/pin request body"""
    model_config = ConfigDict(extra="forbid")
    action: Literal["pin", "up", "down", "unpin"]  # pin = to the top of the folder's pins (off the folder it was pinned in); up / down = one place; unpin = off
    folder: str  # the key the screen gives the list folder (the folders' names joined by /); the folder holding every tab when the list has one agent has the empty key


class PostSessionsSidPinResponse(BaseModel):
    """POST /sessions/{sid}/pin response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    pin: Optional[int] = None
    pin_folder: Optional[str] = None


class PostSessionsSidForkRequest(BaseModel):
    """POST /sessions/{sid}/fork request body"""
    model_config = ConfigDict(extra="forbid")
    from_uuid: str  # 分岐起点


class PostSessionsSidForkResponse(BaseModel):
    """POST /sessions/{sid}/fork response"""
    model_config = ConfigDict(extra="forbid")
    sid: str  # 新 session id


class GetSessionsSidChildAccountResponse(BaseModel):
    """GET /sessions/{sid}/child-account response"""
    model_config = ConfigDict(extra="forbid")
    account: Optional[str] = None  # the account the child would run on. null when nothing names one and no account is the default one
    home: Optional[str] = None  # the account the child would belong to: `account` of the request, else the parent's choice for its children, else the table of accounts by tier, else the default account. null when none of them names one
    pinned: bool  # whether the child would be pinned to the account it belongs to
    override: Optional[str] = None  # one line when the tier forces an account on its children (`only.child` of the table of accounts by tier) and that took the place of the account the request named or the parent chose; null otherwise


class PostSessionsSidAccountRequest(BaseModel):
    """POST /sessions/{sid}/account request body"""
    model_config = ConfigDict(extra="forbid")
    account_id: str  # 移し先 account


class PostSessionsSidAccountResponse(BaseModel):
    """POST /sessions/{sid}/account response"""
    model_config = ConfigDict(extra="forbid")
    id: str
    account_id: str


class PostSessionsSidRestartResponse(BaseModel):
    """POST /sessions/{sid}/restart response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    reason: Optional[str] = None


class GetAgentsResponseItem(BaseModel):
    """GET /agents response[i]"""
    model_config = ConfigDict(extra="forbid")
    id: str
    display_name: str
    list_folder: Optional[str] = None
    offered_for_new_tab: Optional[bool] = None
    asked_by_program: Optional[bool] = None


class GetAccountsResponseItem(BaseModel):
    """GET /accounts response[i]"""
    model_config = ConfigDict(extra="forbid")
    id: str
    display_name: str
    is_default: bool  # account_id 未設定の session と等価な account (= env に CLAUDE_CONFIG_DIR を持たない最初のもの)
    same_login_as: list[str]  # 同じ口座でログインしている別の欄の id (= 各欄の .claude.json の oauthAccount が同じ)。 無ければ空


class PostAccountsAccountContinueResponse(BaseModel):
    """POST /accounts/{account}/continue response"""
    model_config = ConfigDict(extra="forbid")
    continued: list[str]  # 続けたタブの id
    failed: list[str]  # 連絡が届かず、 印が残ったタブの id


class GetCapacityResponse(BaseModel):
    """GET /capacity response"""
    model_config = ConfigDict(extra="forbid")
    machine: str  # this machine's name (= machine_name of the settings, else the host name)
    child_sessions_max: Optional[int] = None  # the child tabs one tab may hold at once. null = no limit
    children_of_caller: Optional[int] = None  # the child tabs the asking tab holds now. null when no session was given
    tabs: dict[str, Any]  # total / with_claude (a claude runs in the pane) / asleep (the sleep patrol stopped it and no claude runs) / without_claude (neither) / children
    claude_mb: Optional[dict[str, Any]] = None  # the physical footprint of each running claude in megabytes (= what `footprint <pid>` prints): count / median / min / max / total. null when none could be read
    memory: dict[str, Any]  # total_mb / available_mb (what a new program gets without swapping) / pressure_level (the operating system's: 1 normal, 2 warning, 4 critical, or null) / swap_used_mb
    claudes_fitting_available: Optional[int] = None  # available_mb divided by the median footprint, rounded down. null without a footprint
    accounts: list[dict[str, Any]]
    same_login: list[list[str]]  # the accounts that are logged in to one login (= the oauthAccount of their .claude.json is the same), one list of account ids per login. Empty when none
    compacted_first: list[dict[str, Any]]  # the automatic compactions that ran in a tab with a rollover setting before its close, in the last 7 days, newest first (= backend/rollover/compact_first.py). Empty when none


class GetMachineLoadResponse(BaseModel):
    """GET /machine-load response"""
    model_config = ConfigDict(extra="forbid")
    state: str  # under / narrow (the machine's CPU, tab_load plus outside_load, is over the line: one heavy run at a time) / stop (the tabs' own load or the memory pressure is over the line: no new heavy run) / unknown (the file is missing, cannot be read or is older than stale_minutes; then no other key is answered)
    at: Optional[str] = None  # when the watch measured (ISO 8601 with its offset)
    cores: Optional[int] = None  # the machine's cores
    line: Optional[float] = None  # the load line in cores of CPU, cores times the settings' tab_ratio. null when the file holds no core count
    load1: Optional[float] = None  # the 1-minute load average, shown only: no state is decided from it
    load5: Optional[float] = None  # the 5-minute load average
    load15: Optional[float] = None  # the 15-minute load average
    pressure: Optional[int] = None  # the operating system's memory pressure: 1 normal, 2 warning, 4 critical, or null
    outside_load: Optional[float] = None  # the CPU% of the bundles outside the tabs divided by 100
    tab_load: Optional[float] = None  # the tabs' own CPU in cores: the CPU% of all processes divided by 100, minus outside_load, never under 0
    tab_heavy_bundles: Optional[int] = None  # the tabs' heavy bundles that run now
    top: Optional[list[dict[str, Any]]] = None  # the heaviest bundles, by CPU% first, at most 10


class GetTabStatusResponse(BaseModel):
    """GET /tab-status response"""
    model_config = ConfigDict(extra="forbid")
    children: dict[str, Any]  # count / oldest_activity_sec (the longest any child's conversation has done nothing, null without a record) / tokens (input, cache write, cache read and output tokens of the conversations the client keeps for the children, sub-agents included, each answer once; null without a record) / without_record (the children with no conversation record, left out of the two figures)


class GetSettingsResponse(BaseModel):
    """GET /settings response"""
    model_config = ConfigDict(extra="forbid")
    accounts: list[dict[str, Any]]
    agents: list[dict[str, Any]]
    child_sessions_max: Optional[int] = None  # 1 つのタブが同時に持てる子のタブの数。 null = 上限なし
    child_usage_line_pct: float  # 子のタブの消費の線 (= 口座の 7 日枠の %)。 子がこの線とその倍々を越えるたびに親へ 1 通知らせる。 書かない時は 1、 0 は見ない
    tier_accounts: dict[str, Any]  # the table of accounts by tier as the client uses it, in the shape PUT /settings takes. No path of a tier is in it
    notification_title: str
    machine: dict[str, Any]  # version / backend_started_at / loop_stall ({ stood_still_sec, back_at } か null)
    limits: dict[str, Any]  # weekdays / line_pct_min / line_pct_max / ahead_pct_min / ahead_pct_max / context_pct_min / context_pct_max / minutes_min / warm_minutes_max
    api_accounts: Optional[list[dict[str, Any]]] = None  # the API wallets (= the setting api_accounts), read-only. They are not accounts: tabs are never moved to one, stopped by one or continued on one
    api_sources: Optional[list[dict[str, Any]]] = None  # the programs that list API tabs (= the setting api_tab_sources) with the settings each lets the screen change, in the order of the setting


class PutSettingsRequest(BaseModel):
    """PUT /settings request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PutSettingsResponse(BaseModel):
    """PUT /settings response"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostTierAccountsRequest(BaseModel):
    """POST /tier-accounts request body"""
    model_config = ConfigDict(extra="forbid")
    tab: Optional[str] = None  # a tab's id or title
    default: Optional[bool] = None
    hierarchy: Optional[bool] = None  # with tab + label + parent + child: write the row as a hierarchy
    remove: Optional[bool] = None
    label: Optional[str] = None  # the name the settings screen shows the row by
    parent: Optional[str] = None  # account id of the tabs of the tier
    child: Optional[str] = None  # account id their child tabs start on
    only_parent: Optional[str] = None  # an account id: the tab of the tier (and the tiers in its folder) belongs to it whatever parent says, and is never moved off it to a fallback; `none` takes it off; left out, it stays as the row has it
    only_child: Optional[str] = None  # the same for the child tabs: they start on it whatever `tabs new --account` and the parent's own choice say


class PostTierAccountsResponse(BaseModel):
    """POST /tier-accounts response"""
    model_config = ConfigDict(extra="forbid")
    default: bool
    hierarchy: bool  # true when the row was written as a hierarchy
    removed: bool  # true when there was a row and it was removed
    removed_rows: int  # how many rows of single tiers a hierarchy or the default write removed (0 for the other forms)
    label: Optional[str] = None
    parent: Optional[str] = None
    child: Optional[str] = None
    only: dict[str, Any]  # the `only` the row has after the write ({ parent?, child? }, {} for none)
    resolved: Optional[dict[str, Any]] = None  # { parent, child }: what the row gives with `only` applied; null for a removal
    applied: dict[str, Any]  # rewritten / unchanged / pinned / kept / busy, as tier_accounts_applied of PUT /settings


class PostSettingsTierAccountsHierarchyRequest(BaseModel):
    """POST /settings/tier-accounts/hierarchy request body"""
    model_config = ConfigDict(extra="forbid")
    hierarchy: str  # the mark of the hierarchy's row, or `default`
    parent: str  # account id of the tabs of the tiers in the hierarchy
    child: str  # account id their child tabs start on
    label: Optional[str] = None  # the name of the row; needed when the mark has no row yet, else it renames the row
    only: Optional[dict[str, Any]] = None  # { parent?, child? }: an account id sets that side of `only` of the row, null takes it off, a side left out stays as the row has it. The screen sends both sides every time


class PostSettingsTierAccountsHierarchyResponse(BaseModel):
    """POST /settings/tier-accounts/hierarchy response"""
    model_config = ConfigDict(extra="forbid")
    hierarchy: str  # the mark or `default`, as sent
    label: Optional[str] = None
    parent: str
    child: str
    removed_rows: int  # how many rows of single tiers were removed
    only: dict[str, Any]  # the `only` the row has after the write ({ parent?, child? }, {} for none)
    resolved: Optional[dict[str, Any]] = None  # { parent, child }: what the row gives with `only` applied
    applied: dict[str, Any]  # rewritten / unchanged / pinned / kept / busy, as tier_accounts_applied of PUT /settings


class PutSettingsApiSourcesSourceRequest(BaseModel):
    """PUT /settings/api-sources/{source} request body"""
    model_config = ConfigDict(extra="forbid")
    values: dict[str, Any]  # key → number, for the keys to change only


class PutSettingsApiSourcesSourceResponse(BaseModel):
    """PUT /settings/api-sources/{source} response"""
    model_config = ConfigDict(extra="forbid")
    pass


class GetExtensionsResponseItem(BaseModel):
    """GET /extensions response[i]"""
    model_config = ConfigDict(extra="forbid")
    id: str  # ^[a-z0-9][a-z0-9-]{0,31}$
    title: str  # 一覧の名前と iframe の title (= 未指定なら id)
    icon: str  # 🧩 の一覧で名前の前に出す文字 (= 未指定なら 🧩)
    path: str  # /ext/<id>/ (= id から導出、 config には書かない)
    https_port: Optional[int] = None  # 拡張を client と別の origin で配る https の port。 画面は自分の hostname のこの port の path を開く (= config に無ければ key ごと無い)
    local_url: Optional[str] = None  # 画面を loopback の address で開いている時に https_port の代わりに開く URL (= config の urls.local。 無ければ key ごと無い)
    view: Literal["band", "page"]  # 開き方。 band = チャットの上の帯、 page = 入力欄の上を全部使う頁 (= 未指定なら band)
    url: Optional[str] = None  # 枠に拡張の置き場の代わりに出す URL (= config の urls.default。 無ければ key ごと無い)
    tab_urls: Optional[dict[str, Any]] = None  # タブの id → そのタブの段の URL (= urls.tiers の行が当たるタブだけが並ぶ)。 urls.tiers を持つ拡張だけにある key


class GetFileResponse(BaseModel):
    """GET /file response"""
    model_config = ConfigDict(extra="forbid")
    path: str
    content: str


class PostFileOsOpenRequest(BaseModel):
    """POST /file/os-open request body"""
    model_config = ConfigDict(extra="forbid")
    path: str  # 押された path (= ~/... も可)


class PostFileOsOpenResponse(BaseModel):
    """POST /file/os-open response"""
    model_config = ConfigDict(extra="forbid")
    opened: bool  # OS に渡したか。 Markdown・HTML・無い path・Mac でない時は false で、 画面は今までどおり開く


class GetFileResolveResponse(BaseModel):
    """GET /file/resolve response"""
    model_config = ConfigDict(extra="forbid")
    path: Optional[str] = None  # 実物の絶対 path。 どの folder にも無ければ null で、 画面は書かれた文字のままにする


class PutFileRequest(BaseModel):
    """PUT /file request body"""
    model_config = ConfigDict(extra="forbid")
    path: str
    content: str


class PutFileResponse(BaseModel):
    """PUT /file response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool


class GetTaskOutputResponse(BaseModel):
    """GET /task-output response"""
    model_config = ConfigDict(extra="forbid")
    path: str
    content: str


class GetFilesTreeResponse(BaseModel):
    """GET /files/tree response"""
    model_config = ConfigDict(extra="forbid")
    path: Optional[str] = None
    entries: Optional[list[dict[str, Any]]] = None


class GetFavoritesResponse(BaseModel):
    """GET /favorites response"""
    model_config = ConfigDict(extra="forbid")
    favorites: list[dict[str, Any]]


class PostFavoritesRequest(BaseModel):
    """POST /favorites request body"""
    model_config = ConfigDict(extra="forbid")
    path: str  # 絶対 path or `~/...`


class PostFavoritesResponse(BaseModel):
    """POST /favorites response"""
    model_config = ConfigDict(extra="forbid")
    favorites: list[dict[str, Any]]


class DeleteFavoritesResponse(BaseModel):
    """DELETE /favorites response"""
    model_config = ConfigDict(extra="forbid")
    favorites: list[dict[str, Any]]


class GetSessionsSidNoteResponse(BaseModel):
    """GET /sessions/{sid}/note response"""
    model_config = ConfigDict(extra="forbid")
    path: Optional[str] = None  # メモの file の絶対 path (= エージェントには PWA_NOTE で渡る物)。 タブの階層が決まっていてその folder が無い時は null
    content: str
    page: Optional[str] = None  # そのタブのトップページ (= メモの隣の index.html) の絶対 path。 まだ無ければ null


class PutSessionsSidNoteRequest(BaseModel):
    """PUT /sessions/{sid}/note request body"""
    model_config = ConfigDict(extra="forbid")
    content: str


class PutSessionsSidNoteResponse(BaseModel):
    """PUT /sessions/{sid}/note response"""
    model_config = ConfigDict(extra="forbid")
    path: str
    content: str


class GetSessionsSidSubagentsResponse(BaseModel):
    """GET /sessions/{sid}/subagents response"""
    model_config = ConfigDict(extra="forbid")
    subagents: Optional[list[Any]] = None
    workflows: Optional[list[Any]] = None


class GetSessionsSidWorkflowsRunIdAgentsResponse(BaseModel):
    """GET /sessions/{sid}/workflows/{run_id}/agents response"""
    model_config = ConfigDict(extra="forbid")
    agents: Optional[list[Any]] = None


class GetSessionsSidSubagentsAgentIdTranscriptResponse(BaseModel):
    """GET /sessions/{sid}/subagents/{agent_id}/transcript response"""
    model_config = ConfigDict(extra="forbid")
    lines: Optional[list[str]] = None


class PostPtySidSendRequest(BaseModel):
    """POST /pty/{sid}/send request body"""
    model_config = ConfigDict(extra="forbid")
    text: Optional[str] = None
    key: Optional[str] = None  # send-keys 経由の特殊キー名
    enter: Optional[bool] = None  # 末尾 Enter 送信
    ide_window: Optional[str] = None  # the id of the VS Code window the screen runs in (= the side panel of the editor extension); left out by every other screen
    voice: Optional[Literal["conversation", "input"]] = None  # how the words were put in by voice: conversation = a spoken turn of a voice conversation (a running turn is stopped), input = a draft filled by voice; left out for typed words


class PostPtySidSendResponse(BaseModel):
    """POST /pty/{sid}/send response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    delivered: Optional[bool] = None
    incomplete: Optional[bool] = None
    ide_line: Optional[str] = None  # only in the answer of a send that carried ide_window: the line that was added to the end of the text, null when none was


class PostPtySidSendWithFilesRequest(BaseModel):
    """POST /pty/{sid}/send-with-files request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostPtySidSendWithFilesResponse(BaseModel):
    """POST /pty/{sid}/send-with-files response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    saved_files: Optional[list[str]] = None
    ide_line: Optional[str] = None  # only in the answer of a send that carried ide_window: the line that was added after the attachments, null when none was


class PutIdeWindowsWindowPlaceRequest(BaseModel):
    """PUT /ide/windows/{window}/place request body"""
    model_config = ConfigDict(extra="forbid")
    name: str  # the window's name (= its workspace folder's name)
    folder: str  # the absolute path of the workspace folder, empty when no folder is open
    file: Optional[str] = None  # the absolute path of the file shown, null when the window shows no file (no editor, an untitled one, a diff)
    selection: Optional[dict[str, Any]] = None  # {start, end}: the selected lines, counted from 1
    visible: Optional[dict[str, Any]] = None  # {start, end}: the lines on screen, counted from 1
    preview: Optional[bool] = None  # true when file is the source of the Markdown preview in front (then selection and visible are null); left out by an extension older than the preview, which counts as false
    protocol: Optional[int] = None  # the protocol of the extension (2 for the second version). Left out by the first version, which counts as 1: it gets only open, mark and clear, in their flat frames, and every other hand is refused 409 ide_extension_old
    last_error: Optional[dict[str, Any]] = None  # {kind, message}: the last hand the window could not carry out. Left out until there is one


class PutIdeWindowsWindowPlaceResponse(BaseModel):
    """PUT /ide/windows/{window}/place response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool


class DeleteIdeWindowsWindowResponse(BaseModel):
    """DELETE /ide/windows/{window} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool


class GetSessionsSidIdeResponse(BaseModel):
    """GET /sessions/{sid}/ide response"""
    model_config = ConfigDict(extra="forbid")
    window: str
    name: str
    folder: str
    file: Optional[str] = None
    selection: Optional[dict[str, Any]] = None  # {start, end}
    visible: Optional[dict[str, Any]] = None  # {start, end}
    preview: Optional[bool] = None  # true when file is the source of a Markdown preview in front
    at: Optional[float] = None  # when (epoch seconds) the window last said its place; null when it has not yet
    last_error: Optional[dict[str, Any]] = None  # {kind, message}: the last hand the window could not carry out; left out until there is one


class PostSessionsSidIdeActionsRequest(BaseModel):
    """POST /sessions/{sid}/ide/actions request body"""
    model_config = ConfigDict(extra="forbid")
    kind: str  # the kind of an action row of the table of hands (backend/ide/hands/hand_table.py): open, mark and clear in the first version; diff, note, note-clear, decorate, tour and notify since the second
    args: Optional[dict[str, Any]] = None  # the args of that row, checked against its model: open {file, start, end?}, mark {file, start, end, color?}, clear {file}, diff {file, proposal, title?}, note {file, line, text}, note-clear {file?}. file is an absolute path; lines count from 1; color is info | warn | ok (info when left out); proposal is the whole text the window shows beside the file (it is never written to the file), title is the name of the diff (the file's name and "(proposal)" when left out). The window gets a note with two fields more: id (the place of the note, <file>:<line>, shortened to 12 characters of its sha256, so that a note at the same place replaces the one there) and tab (the tab that wrote it, which the backend adds and the tab cannot write); decorate {files: [{file, badge (1 to 2 code points), tooltip?}]} (replaces the set), tour {title, steps: [{file, line, text}]} (replaces the tour, no steps takes it away), notify {text, level?: info | warn | error} (info when left out)


class PostSessionsSidIdeActionsResponse(BaseModel):
    """POST /sessions/{sid}/ide/actions response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool


class PostSessionsSidIdeQueriesRequest(BaseModel):
    """POST /sessions/{sid}/ide/queries request body"""
    model_config = ConfigDict(extra="forbid")
    kind: str  # the kind of a query row of the table of hands: definition, references, implementation, type-definition, calls, symbols, problems and pick
    args: Optional[dict[str, Any]] = None  # the args of that row, checked as POST /sessions/{sid}/ide/actions does: definition, references, implementation and type-definition {file, line, column?}; calls {file, line, column?, direction: in | out}; symbols and problems {file}. file is an absolute path; line and column count from 1 (the column is in UTF-16 units, the first character that is not a space when left out); pick {title, options: [string] (1 to 50), multi?} answers {picked: [string]} or {picked: null} when the operator closed the list, and waits 100 seconds for the operator


class PostSessionsSidIdeQueriesResponse(BaseModel):
    """POST /sessions/{sid}/ide/queries response"""
    model_config = ConfigDict(extra="forbid")
    result: Any  # what the window answered, a JSON value of the row's shape: {locations: [{file, start, end}], dropped} for definition, references, implementation and type-definition (500 at most); {calls: [{name, file, start, end}], dropped} for calls (the first item of the place, one step, 500 at most); {symbols: [{name, kind, start, end, parent}]} for symbols (1000 at most, kind is the name of the editor's SymbolKind, parent the name of the enclosing symbol or null); {problems: [{start, end, severity, message, source}]} for problems (500 at most, severity is error | warning | info | hint, message cut at 300 characters). Lines count from 1 and end is the last line included; dropped counts what the window found and left out (more than the cap, not a file on disk)


class PostIdeWindowsWindowAnswersIdRequest(BaseModel):
    """POST /ide/windows/{window}/answers/{id} request body"""
    model_config = ConfigDict(extra="forbid")
    result: Optional[Any] = None  # what the window found, a JSON value; sent without error
    error: Optional[Literal["unsupported", "failed"]] = None  # sent instead of result: unsupported = this extension does not take the kind, failed = it took it and could not carry it out
    message: Optional[str] = None  # with error: what VS Code said


class PostIdeWindowsWindowAnswersIdResponse(BaseModel):
    """POST /ide/windows/{window}/answers/{id} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool


class GetIdeWindowsWindowTalkerResponse(BaseModel):
    """GET /ide/windows/{window}/talker response"""
    model_config = ConfigDict(extra="forbid")
    sid: Optional[str] = None  # the tab's id, null when the window talks to no tab
    name: Optional[str] = None  # the tab's name; left out when sid is null


class PostSessionsSidRolloverRequest(BaseModel):
    """POST /sessions/{sid}/rollover request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostSessionsSidRolloverResponse(BaseModel):
    """POST /sessions/{sid}/rollover response"""
    model_config = ConfigDict(extra="forbid")
    rolling: bool


class GetSessionsSidVoiceResponse(BaseModel):
    """GET /sessions/{sid}/voice response"""
    model_config = ConfigDict(extra="forbid")
    enabled: bool
    speaks: bool  # 返事を声にするか (= 合成を持つか。 聞き取りだけの設定と、 声を持たないタブは false)
    marks: list[str]  # 言い方の印の名前 (= 設定に書いた順。 最後に予約の印 mute。 声を持たない / 返事を声にしないタブは空)
    default: str  # 印の無い文の印 (= 印を 1 つも持たなければ空文字)
    listen: bool  # 人の声を聞き取るか (= 設定に voice.listen が在るか)
    turn: bool  # 言い終えを判定する model を持つか (= 設定に voice.listen.turn が在るか)
    conversation: Optional[dict[str, Any]] = None  # 会話の間の取り方 (= 設定と調整の file の値、 書いていない項目は既定。 声を持たなければ null)
    tuning_error: str  # 調整の file (= voice.tuning) を使えない理由 (= 使えている / 書いていなければ空文字)


class GetSessionsSidVoiceEngineResponse(BaseModel):
    """GET /sessions/{sid}/voice/engine response"""
    model_config = ConfigDict(extra="forbid")
    engine: Optional[Literal["ready", "waking", "asleep", "failed"]] = None  # ready = 繋がる / waking = 起こしている途中 / asleep = 繋がらない・止めている途中 / failed = 起こすのに失敗し、 次に試すまでの間。 使う時だけ起こす engine でなければ null


class PostSessionsSidVoiceUtterancesRequest(BaseModel):
    """POST /sessions/{sid}/voice/utterances request body"""
    model_config = ConfigDict(extra="forbid")
    text: str  # agent の返事の文 (= markdown のまま)


class PostSessionsSidVoiceUtterancesResponse(BaseModel):
    """POST /sessions/{sid}/voice/utterances response"""
    model_config = ConfigDict(extra="forbid")
    utterances: list[dict[str, Any]]


class PostSessionsSidVoiceSynthesisRequest(BaseModel):
    """POST /sessions/{sid}/voice/synthesis request body"""
    model_config = ConfigDict(extra="forbid")
    text: str  # 声にする 1 文 (= utterances が返した文)
    mark: Optional[str] = None  # 言い方の印 (= 省けば既定の印)
    values: Optional[dict[str, Any]] = None  # 印に添えた値 (= utterances が返した values。 省略可)


class PostSessionsSidVoiceReadingRequest(BaseModel):
    """POST /sessions/{sid}/voice/reading request body"""
    model_config = ConfigDict(extra="forbid")
    text: str  # 読みにする文


class PostSessionsSidVoiceReadingResponse(BaseModel):
    """POST /sessions/{sid}/voice/reading response"""
    model_config = ConfigDict(extra="forbid")
    reading: str  # 拍のカナをつなげた物 (= 間の無音は含めない)


class PostSessionsSidVoiceTranscriptionRequest(BaseModel):
    """POST /sessions/{sid}/voice/transcription request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostSessionsSidVoiceTranscriptionResponse(BaseModel):
    """POST /sessions/{sid}/voice/transcription response"""
    model_config = ConfigDict(extra="forbid")
    text: str  # 聞き取った文 (= 1 行。 声が聞き取れなければ空文字)


class PostSessionsSidVoiceInterruptionResponse(BaseModel):
    """POST /sessions/{sid}/voice/interruption response"""
    model_config = ConfigDict(extra="forbid")
    stopped: bool  # 止めたか (= turn の実行中でなければ false で、 何もしない)


class PostSessionsSidVoiceConversationRequest(BaseModel):
    """POST /sessions/{sid}/voice/conversation request body"""
    model_config = ConfigDict(extra="forbid")
    client: str  # 画面が名乗る名前 (= 英数字と - _ の 64 文字まで。 画面を読み込むたびに作る)


class PostSessionsSidVoiceConversationResponse(BaseModel):
    """POST /sessions/{sid}/voice/conversation response"""
    model_config = ConfigDict(extra="forbid")
    client: str


class DeleteSessionsSidVoiceConversationRequest(BaseModel):
    """DELETE /sessions/{sid}/voice/conversation request body"""
    model_config = ConfigDict(extra="forbid")
    client: str  # 会話を開いた時に名乗った名前


class DeleteSessionsSidVoiceConversationResponse(BaseModel):
    """DELETE /sessions/{sid}/voice/conversation response"""
    model_config = ConfigDict(extra="forbid")
    closed: bool  # 閉じたか (= 別の画面が持っていれば false で、 そのまま)


class PostSessionsSidVoiceInputRequest(BaseModel):
    """POST /sessions/{sid}/voice/input request body"""
    model_config = ConfigDict(extra="forbid")
    client: str  # 画面が名乗る名前 (= 英数字と - _ の 64 文字まで)
    resume: Optional[bool] = None  # 聞き続ける確かめ (= 裏から戻った画面が送る。 聞く画面を取り返さない)


class PostSessionsSidVoiceInputResponse(BaseModel):
    """POST /sessions/{sid}/voice/input response"""
    model_config = ConfigDict(extra="forbid")
    client: str


class DeleteSessionsSidVoiceInputRequest(BaseModel):
    """DELETE /sessions/{sid}/voice/input request body"""
    model_config = ConfigDict(extra="forbid")
    client: str  # 聞き始めた時に名乗った名前


class DeleteSessionsSidVoiceInputResponse(BaseModel):
    """DELETE /sessions/{sid}/voice/input response"""
    model_config = ConfigDict(extra="forbid")
    closed: bool  # 空けたか (= 別の画面が聞いていれば false で、 そのまま)


class PostSessionsSidVoiceCallRequest(BaseModel):
    """POST /sessions/{sid}/voice/call request body"""
    model_config = ConfigDict(extra="forbid")
    sdp: str
    type: str
    pc_id: Optional[str] = None
    restart_pc: Optional[bool] = None


class PostSessionsSidVoiceCallResponse(BaseModel):
    """POST /sessions/{sid}/voice/call response"""
    model_config = ConfigDict(extra="forbid")
    sdp: str
    type: str
    pc_id: str


class PostSessionsSidVoiceCallVolumeRequest(BaseModel):
    """POST /sessions/{sid}/voice/call/volume request body"""
    model_config = ConfigDict(extra="forbid")
    volume: float  # 0 〜 2 (= 1 で engine の音のまま)


class PostSessionsSidVoiceCallVolumeResponse(BaseModel):
    """POST /sessions/{sid}/voice/call/volume response"""
    model_config = ConfigDict(extra="forbid")
    calls: int  # 倍率を伝えた通話の数 (= 通話が無ければ 0)


class PutSessionsSidVoiceCallSpeechRequest(BaseModel):
    """PUT /sessions/{sid}/voice/call/speech request body"""
    model_config = ConfigDict(extra="forbid")
    on: bool  # 返事の声が点いているか


class PutSessionsSidVoiceCallSpeechResponse(BaseModel):
    """PUT /sessions/{sid}/voice/call/speech response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool


class PatchSessionsSidVoiceCallRequest(BaseModel):
    """PATCH /sessions/{sid}/voice/call request body"""
    model_config = ConfigDict(extra="forbid")
    pc_id: str
    candidates: list[dict[str, Any]]


class PatchSessionsSidVoiceCallResponse(BaseModel):
    """PATCH /sessions/{sid}/voice/call response"""
    model_config = ConfigDict(extra="forbid")
    status: str


class PostAgentMessagesRequest(BaseModel):
    """POST /agent-messages request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostAgentMessagesResponse(BaseModel):
    """POST /agent-messages response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    delivered: Optional[bool] = None
    to: str  # 届け先のタブの id (= 別の機械のタブは <相手の名前>:<id>)
    operator_said: bool  # 送り主のタブで人が打った発話を封筒に入れたか
    kept: Optional[bool] = None  # 宛先が口座の止める線で止まっていて動ける口座が無いので、 起こさずに預かったか (= 動ける口座ができた時に届く)


class PostSessionsSessionIdAskRequest(BaseModel):
    """POST /sessions/{session_id}/ask request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostSessionsSessionIdAskResponse(BaseModel):
    """POST /sessions/{session_id}/ask response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    id: str  # the asked tab's id
    answer: str  # the last answer of the turn (= last_assistant_message of the Stop hook)


class PostTicketsRequest(BaseModel):
    """POST /tickets request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostTicketsResponse(BaseModel):
    """POST /tickets response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class PostTicketsTicketEntriesRequest(BaseModel):
    """POST /tickets/{ticket}/entries request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostTicketsTicketEntriesResponse(BaseModel):
    """POST /tickets/{ticket}/entries response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class PostTicketsTicketAsksRequest(BaseModel):
    """POST /tickets/{ticket}/asks request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostTicketsTicketAsksResponse(BaseModel):
    """POST /tickets/{ticket}/asks response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class PostTicketsTicketWithdrawRequest(BaseModel):
    """POST /tickets/{ticket}/withdraw request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostTicketsTicketWithdrawResponse(BaseModel):
    """POST /tickets/{ticket}/withdraw response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class PostTicketsTicketAnswerRequest(BaseModel):
    """POST /tickets/{ticket}/answer request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostTicketsTicketAnswerResponse(BaseModel):
    """POST /tickets/{ticket}/answer response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class PostTicketsTicketOverturnRequest(BaseModel):
    """POST /tickets/{ticket}/overturn request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostTicketsTicketOverturnResponse(BaseModel):
    """POST /tickets/{ticket}/overturn response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class GetTicketsTicketAnswerResponse(BaseModel):
    """GET /tickets/{ticket}/answer response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class PostTicketsTicketAnswerHolderRequest(BaseModel):
    """POST /tickets/{ticket}/answer/holder request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostTicketsTicketAnswerHolderResponse(BaseModel):
    """POST /tickets/{ticket}/answer/holder response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class PostTicketsTicketAnswerSeenResponse(BaseModel):
    """POST /tickets/{ticket}/answer/seen response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class PostTicketsTicketCloseRequest(BaseModel):
    """POST /tickets/{ticket}/close request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostTicketsTicketCloseResponse(BaseModel):
    """POST /tickets/{ticket}/close response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class PostTicketsTicketPassRequest(BaseModel):
    """POST /tickets/{ticket}/pass request body"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostTicketsTicketPassResponse(BaseModel):
    """POST /tickets/{ticket}/pass response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class GetTicketsHeldResponse(BaseModel):
    """GET /tickets/held response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    tab: str
    tickets: list[dict[str, Any]]
    peer_unreachable: list[str]  # the machines that did not answer; their tickets are left out


class GetTicketsRelocateStaysResponse(BaseModel):
    """GET /tickets/relocate-stays response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    stays: dict[str, Any]  # the codes outside_boundary / opener_removed / place_split / not_fit, each with the tickets left for it (sorted by id); a code with no ticket is not there. A closed ticket is a record that went to Deck: only an open one leaves something for a person to decide
    judged_at: Optional[float] = None  # the time (epoch seconds) of the newest remembered judgement; null when none is remembered


class GetTicketsTicketResponse(BaseModel):
    """GET /tickets/{ticket} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    id: str
    status: str
    wants: Optional[str] = None  # decide, mac or report; null when the ticket asks nothing of the operator
    holder: str  # the tab that holds the ticket
    opener: str  # the tab that asked first
    place_outside: Optional[bool] = None
    entries: list[dict[str, Any]]  # the lines; one the reader may not read is {kind, at, hidden: true, text} (= ticket_read_check)


class GetTicketsResponse(BaseModel):
    """GET /tickets response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    tickets: list[dict[str, Any]]


class PostAgentMessagesTicketsTicketEntriesResponse(BaseModel):
    """POST /agent-messages/tickets/{ticket}/entries response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class PostAgentMessagesTicketsTicketCloseResponse(BaseModel):
    """POST /agent-messages/tickets/{ticket}/close response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class PostAgentMessagesTicketsTicketPassResponse(BaseModel):
    """POST /agent-messages/tickets/{ticket}/pass response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class PostAgentMessagesTicketsTicketNotifyResponse(BaseModel):
    """POST /agent-messages/tickets/{ticket}/notify response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None  # never true: every answer of this door is the 410


class GetAgentMessagesTicketsHeldResponse(BaseModel):
    """GET /agent-messages/tickets/held response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    home: str  # the machine that keeps the tickets
    tickets: list[dict[str, Any]]


class GetAgentMessagesTicketsTicketResponse(BaseModel):
    """GET /agent-messages/tickets/{ticket} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    id: str
    status: str
    wants: Optional[str] = None
    home: Optional[str] = None  # the machine that keeps the ticket
    holder: str
    opener: str
    entries: list[dict[str, Any]]


class GetAgentMessagesTicketsResponse(BaseModel):
    """GET /agent-messages/tickets response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    home: str
    tickets: list[dict[str, Any]]


class PostAgentMessagesRemoteRunsRequest(BaseModel):
    """POST /agent-messages/remote-runs request body"""
    model_config = ConfigDict(extra="forbid")
    repo: str  # a name in <platform root>/manifest/repos.toml
    ref: str  # a commit: 7 to 40 hexadecimal digits
    label: str  # [a-z0-9][a-z0-9:_-]{0,39}
    command: list[str]  # the command and its arguments, run with no shell
    cwd: Optional[str] = None  # a folder of the repository, relative to its root, to run the command in (optional; the root when it is left out)


class PostAgentMessagesRemoteRunsResponse(BaseModel):
    """POST /agent-messages/remote-runs response"""
    model_config = ConfigDict(extra="forbid")
    run_id: str  # 32 hexadecimal digits


class GetAgentMessagesRemoteRunsRunIdResponse(BaseModel):
    """GET /agent-messages/remote-runs/{run_id} response"""
    model_config = ConfigDict(extra="forbid")
    state: Literal["running", "done", "lost"]  # lost = this backend stopped while the run went, or no run of this process holds it
    exit_code: Optional[int] = None  # the command's exit code (a signal as 128 + the signal; 127 for a command that could not be started); null until done
    tail: str  # the last 200 lines of the log; empty while the run goes
    log_path: str  # the log's absolute path on the machine that runs the command


class PostRemoteRunsMachineRequest(BaseModel):
    """POST /remote-runs/{machine} request body"""
    model_config = ConfigDict(extra="forbid")
    repo: str
    ref: str
    label: str
    command: list[str]
    cwd: Optional[str] = None


class PostRemoteRunsMachineResponse(BaseModel):
    """POST /remote-runs/{machine} response"""
    model_config = ConfigDict(extra="forbid")
    run_id: str


class GetRemoteRunsMachineRunIdResponse(BaseModel):
    """GET /remote-runs/{machine}/{run_id} response"""
    model_config = ConfigDict(extra="forbid")
    state: Literal["running", "done", "lost"]  # lost = this backend stopped while the run went, or no run of this process holds it
    exit_code: Optional[int] = None  # the command's exit code (a signal as 128 + the signal; 127 for a command that could not be started); null until done
    tail: str  # the last 200 lines of the log; empty while the run goes
    log_path: str  # the log's absolute path on the machine that runs the command


class PostAgentMessagesPeerUpdateResponse(BaseModel):
    """POST /agent-messages/peer-update response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    kicked: bool


class PostPeerUpdateMachineResponse(BaseModel):
    """POST /peer-update/{machine} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    kicked: bool


class GetDeckBooksResponse(BaseModel):
    """GET /deck/books response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    default: str  # the book of the boundary the tab's tier works in; `personal` for a tier in no boundary
    books: list[dict[str, Any]]
    problems: list[str]  # a line for each line of the declaration files that is not sound (= file:line: code); empty when all are


class GetDeckItemsResponse(BaseModel):
    """GET /deck/items response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    books: list[str]
    items: list[dict[str, Any]]


class GetDeckItemsBookItemResponse(BaseModel):
    """GET /deck/items/{book}/{item} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]
    path: list[dict[str, Any]]  # the rows above this one, the goal first
    links: list[dict[str, Any]]
    totals: dict[str, Any]


class GetDeckItemsBookItemRecordResponse(BaseModel):
    """GET /deck/items/{book}/{item}/record response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    events: list[dict[str, Any]]
    work_log: list[dict[str, Any]]  # the entries of the `log.md` of the row's folder (`work_path`), in the order of the file; none for a row with no folder, or when the folder is not inside the agent's folder and the boundary of the book (a path with `..` or a link to the outside is not read). Text that does not fit the form of an entry is not dropped: what comes before the first heading is one entry with no `at`, and a line inside an entry that is none of the three is in its `body`
    notes: list[dict[str, Any]]  # the entries of the work done on the row (`tabs deck log`), newest first: a line of the record each, written whether the row has a folder or not (a row with a folder also has them in its `log.md`)


class GetDeckItemsBookItemTotalsResponse(BaseModel):
    """GET /deck/items/{book}/{item}/totals response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    estimate: Optional[dict[str, Any]] = None  # {head_pct, children_pct, hours}; null when nothing is estimated
    actual: Optional[dict[str, Any]] = None  # {head_pct, children_pct, hours}; null when nothing is done


class GetDeckMineResponse(BaseModel):
    """GET /deck/mine response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    tier: str  # the tier id the rows are held by
    books: list[str]
    items: list[dict[str, Any]]
    provisional_count: int  # how many provisional rows the tier holds (rows made provisional, not those put back); they wait for the operator's confirmation and are not in `items`
    back_marked: list[dict[str, Any]]  # the rows of the tier that were put back to provisional (`tabs deck provisional`) and whose shape the operator has not confirmed yet: they are in `items` like any row of the tier (in the state they were put back from, and the tab may start, wait, close or cancel them and mend their fields), named here so that `mine` marks them; a row made provisional (a proposal) is not one, and is only counted in `provisional_count`
    missing_summary: list[dict[str, Any]]  # the open bundles of the tab's tier (those `/deck/proposals` gives it) that have no summary, for the tab to withdraw and put forward again with one; none when every bundle has a summary
    off_rule: list[dict[str, Any]]  # the rows of the tab's tier (and the entries of its proposals) that the rules would refuse now, each with its codes, until they are mended
    changes: list[dict[str, Any]]  # the changes of Deck this tab has not been told (each said once: the read marks it told to this tab); a tab that was running when Deck was deployed was sent them as a message


class GetDeckOrderResponse(BaseModel):
    """GET /deck/order response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    books: list[str]
    items: list[dict[str, Any]]
    provisional_count: int  # how many provisional tasks and subtasks the books hold; they wait for the operator's confirmation and are not in `items`


class GetDeckReviewResponse(BaseModel):
    """GET /deck/review response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    books: list[str]
    items: list[dict[str, Any]]


class GetDeckMarksResponse(BaseModel):
    """GET /deck/marks response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    marks: list[dict[str, Any]]


class PostDeckItemsRequest(BaseModel):
    """POST /deck/items request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str  # the id of the tab that writes
    book: Optional[str] = None  # the book to write; left out, the tab's default book
    fields: dict[str, Any]  # the fields of the row: level, parent_id, title, and any of description, purpose, owner, assignee, counterpart_tab, waiting_on, wait_condition, deliverable, done_condition, state, start_planned, due, deadline, deadline_with, estimate_head_pct, estimate_children_pct, estimate_hours, needs_human, conclusion, recommendation, candidates, next_step, origin, for_whom, next_check (the day a waiting row is looked at next; asked when the row is put into waiting), due_follows (what the due day is fitted to: `deadline:<row>`, `event:<id>`, `after:<row>` or `operator`), overview (the overview of a theme), and request_text (the first words of a request as they were said: only when the row is made). An owner, an assignee or a counterpart_tab may be written `me` (the asking tab's tier, its tab; a child tab's tier is its parent's), `operator`, a tier id, or the id or name of a tab
    source: Optional[str] = None  # `<name>:<id>`, cut at the first colon: the key of the row in an outside list. A row with that key is mended in the fields given (its state is kept unless `state` is given); there is none, it is made, and with no `state` given it is made `provisional`
    labels: Optional[list[str]] = None  # names on the list of the book (`GET /deck/labels`) to tie to the row in the same write as it is made, each with the line of the record `POST /deck/items/{book}/{item}/labels` writes; a name that is not on the list is refused as 403 deck_refused `label_not_listed:<name>` and no row is made, a blank one `empty_label`; not with `source` (`labels_not_with_source`)
    at: Optional[str] = None  # an ISO 8601 time with its offset: the time the record keeps, for a row moved from another list that keeps the day it was written there
    operator_said: Optional[bool] = None  # write on the operator's own words: the backend reads what the operator last typed in the tab's conversation (the reader `tabs send --operator-said` uses; `no_operator_words` when it holds none) and the write carries it. What waits for the operator (box 3 of the approval line: a deadline, the goals, the words and the cancel of a row the operator asked for) is refused as 403 deck_refused `needs_approval:<field or move>` without words
    operator_quote: Optional[str] = None  # write on the operator's own words that the tab quotes: the backend looks for the quote (white space not compared; shorter than 3 characters only when it is a whole utterance) in what a person typed in the tab's conversation in the words other tabs carried to it with `tabs send --operator-said`, and in the `<operator-last>` of the envelope the client wrote to start the conversation after a rollover; not found is 409 deck_refused `operator_quote_not_found`. The words, found or read, are judged by the guard with the other words of the write


class PostDeckItemsResponse(BaseModel):
    """POST /deck/items response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    book: str
    created: bool  # false when `source` named a row that was there and it was mended
    item: dict[str, Any]


class PatchDeckItemsBookItemRequest(BaseModel):
    """PATCH /deck/items/{book}/{item} request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    changes: dict[str, Any]  # only the fields that change; the level, the parent, the state, the position and the key of an outside list are not fields to change
    at: Optional[str] = None  # the time the record keeps
    operator_said: Optional[bool] = None  # write on the operator's own words: the backend reads what the operator last typed in the tab's conversation (the reader `tabs send --operator-said` uses; `no_operator_words` when it holds none) and the write carries it. What waits for the operator (box 3 of the approval line: a deadline, the goals, the words and the cancel of a row the operator asked for) is refused as 403 deck_refused `needs_approval:<field or move>` without words
    operator_quote: Optional[str] = None  # write on the operator's own words that the tab quotes: the backend looks for the quote (white space not compared; shorter than 3 characters only when it is a whole utterance) in what a person typed in the tab's conversation in the words other tabs carried to it with `tabs send --operator-said`, and in the `<operator-last>` of the envelope the client wrote to start the conversation after a rollover; not found is 409 deck_refused `operator_quote_not_found`. The words, found or read, are judged by the guard with the other words of the write


class PatchDeckItemsBookItemResponse(BaseModel):
    """PATCH /deck/items/{book}/{item} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]


class PostDeckItemsBookItemSubmitRequest(BaseModel):
    """POST /deck/items/{book}/{item}/submit request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    show: Optional[str] = None  # what to look at: one sentence and a link
    reviewer: Optional[str] = None  # a tier id, `operator`, or the id or name of a tab (its tier); left out: the reviewer the row holds
    at: Optional[str] = None


class PostDeckItemsBookItemSubmitResponse(BaseModel):
    """POST /deck/items/{book}/{item}/submit response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]
    told: list[str]  # the reviewer the backend tells (none for the operator, who sees it on their turn)


class PostDeckItemsBookItemReviewRequest(BaseModel):
    """POST /deck/items/{book}/{item}/review request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    verdict: Literal["pass", "fix"]
    reason: Optional[str] = None  # why it is sent back (asked of `fix`)
    at: Optional[str] = None
    operator_said: Optional[bool] = None  # write on what the operator last typed in the tab's conversation
    operator_quote: Optional[str] = None  # write on the operator's own words that the tab quotes


class PostDeckItemsBookItemReviewResponse(BaseModel):
    """POST /deck/items/{book}/{item}/review response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]
    told: list[str]  # the holder of the row the backend tells


class PostDeckItemsBookItemStateRequest(BaseModel):
    """POST /deck/items/{book}/{item}/state request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    to: Literal["todo", "doing", "waiting", "someday", "done", "cancelled"]
    reason: Optional[str] = None  # why, for a cancel
    evidence: Optional[str] = None  # what shows it is done (a commit, a PR, a URL, a file), for a task
    due: Optional[str] = None  # the due day (YYYY-MM-DD) the move writes with it, for a row brought back from someday; not with a done (400 deck_refused `due_not_with_done`)
    at: Optional[str] = None
    next_check: Optional[str] = None  # for a move to waiting: the day the row is looked at next (YYYY-MM-DD), written in the same write as the move
    waiting_on: Optional[str] = None  # for a move to waiting: whom the row waits on, written in the same write
    wait_condition: Optional[str] = None  # for a move to waiting: what must happen for the row to go on, written in the same write
    depends: Optional[list[int]] = None  # rows of the book the row waits on (`--depends`): a `depends` line is drawn to each in the same write as the move
    no_row: Optional[str] = None  # why the wait has no line to a row (`--no-row`): the wait is then not refused for the line it lacks (400 deck_refused `wait_line_missing`, `wait_line_missing:<row>`), and the reason is kept in the record
    operator_said: Optional[bool] = None  # write on the operator's own words: the backend reads what the operator last typed in the tab's conversation (the reader `tabs send --operator-said` uses; `no_operator_words` when it holds none) and the write carries it. What waits for the operator (box 3 of the approval line: a deadline, the goals, the words and the cancel of a row the operator asked for) is refused as 403 deck_refused `needs_approval:<field or move>` without words
    operator_quote: Optional[str] = None  # write on the operator's own words that the tab quotes: the backend looks for the quote (white space not compared; shorter than 3 characters only when it is a whole utterance) in what a person typed in the tab's conversation in the words other tabs carried to it with `tabs send --operator-said`, and in the `<operator-last>` of the envelope the client wrote to start the conversation after a rollover; not found is 409 deck_refused `operator_quote_not_found`. The words, found or read, are judged by the guard with the other words of the write


class PostDeckItemsBookItemStateResponse(BaseModel):
    """POST /deck/items/{book}/{item}/state response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]
    told: list[str]  # the tabs (their ids) the backend has to tell of this write: a row whose wait ended
    log_written: Optional[bool] = None  # for a move to done: whether the entry `済: ...` was added to the `log.md` of the row's folder (the row's, or its task's for a subtask), which is done only for a row that has one


class PostDeckItemsBookItemStartRequest(BaseModel):
    """POST /deck/items/{book}/{item}/start request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    session_id: str  # the Claude conversation that takes the work up; the actuals are counted from here
    at: Optional[str] = None


class PostDeckItemsBookItemStartResponse(BaseModel):
    """POST /deck/items/{book}/{item}/start response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]


class PostDeckItemsBookItemActualRequest(BaseModel):
    """POST /deck/items/{book}/{item}/actual request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    head_pct: Optional[float] = None
    children_pct: Optional[float] = None
    hours: Optional[float] = None
    at: Optional[str] = None


class PostDeckItemsBookItemActualResponse(BaseModel):
    """POST /deck/items/{book}/{item}/actual response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]


class PostDeckItemsBookItemWorkRequest(BaseModel):
    """POST /deck/items/{book}/{item}/work request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    name: Optional[str] = None  # the short name of the folder: lower case letters and digits joined with `-`, 40 characters at most; left out, it is made from the title when the title is plain ASCII; given for a row that has a folder, it is the new short name the folder is moved to
    at: Optional[str] = None


class PostDeckItemsBookItemWorkResponse(BaseModel):
    """POST /deck/items/{book}/{item}/work response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    made: bool  # whether this call made the folder (false for a row that had one)
    work_path: str
    moved_from: Optional[str] = None  # the path the folder had when this call moved it to a new short name; null otherwise
    item: dict[str, Any]


class PostDeckItemsBookItemLogRequest(BaseModel):
    """POST /deck/items/{book}/{item}/log request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    what: str  # what happened (the line `- 起きた事:`)
    decided: Optional[str] = None  # what was decided (the line `- 決め:`)
    next: Optional[str] = None  # the next step (the line `- 次の 1 手:`)
    name: Optional[str] = None  # the short name of the folder, used only when the row has none yet (as in /work)
    at: Optional[str] = None


class PostDeckItemsBookItemLogResponse(BaseModel):
    """POST /deck/items/{book}/{item}/log response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    work_path: Optional[str] = None  # the folder of the `log.md` the entry went to; null when the row has none (the entry is in its record only)
    item: dict[str, Any]


class PostDeckItemsBookItemAskRequest(BaseModel):
    """POST /deck/items/{book}/{item}/ask request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    question: str  # the question, in words the operator reads
    recommendation: str
    candidates: list[str]
    due: str  # YYYY-MM-DD, the day the answer is due; written to `question_due`, the task's own due does not move
    conclusion: Optional[str] = None  # why the recommendation: the reason the operator reads beside it; a question is refused without it (`missing_field:conclusion`)
    since_last: Optional[str] = None  # what happened since the operator last touched the question and why it is asked again now (1 to 3 lines); a question is refused without it (`missing_field:since_last`)
    now_state: Optional[str] = None  # how things stand now, in words the operator reads; a question is refused without it (`missing_field:now_state`)
    outcomes: Optional[list[str]] = None  # for each candidate, in the same number and order as `candidates`, what the operator would see happen if they chose it; a question is refused without them (`missing_field:outcomes`)
    rewrite: Optional[bool] = None  # true writes again a question the task asks now (= `tabs deck ask --rewrite`), by the tab that asked it, its tier or the operator, with the answer still waiting; a task that asks none is refused `not_asking`
    needs_human: Optional[bool] = None  # true makes it a question only a human answers (= `--box3`: money, what reaches others, the guard's yes, the operator's keys)
    at: Optional[str] = None


class PostDeckItemsBookItemAskResponse(BaseModel):
    """POST /deck/items/{book}/{item}/ask response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]


class PostDeckItemsBookItemAnswerRequest(BaseModel):
    """POST /deck/items/{book}/{item}/answer request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    answer: str
    at: Optional[str] = None
    operator_said: Optional[bool] = None  # keep with the row what the operator last typed in the tab's conversation, which the backend reads from the record (= `tabs deck answer --operator-said`); it does not answer a row that needs a human answer
    operator_quote: Optional[str] = None  # the words the operator answered with, quoted by the tab and found by the backend in the record of the conversation as the make door does (= `tabs deck answer --operator-quote`; a quote shorter than 3 characters only when it is a whole utterance); not found is 409 deck_refused `operator_quote_not_found`
    operator_does: Optional[str] = None  # what the operator will do with their own hands after this answer (= `tabs deck answer --operator-does`): the title of a do made under the task in the same write as the answer; only on a task's question (`operator_does_only_on_a_task`), and it needs `does_due` and `does_done_condition`
    does_due: Optional[str] = None  # the day the do is due (= `--due`)
    does_done_condition: Optional[str] = None  # what makes the do done (= `--done-condition`)
    does_check: Optional[str] = None  # how the machine sees the do is done (= `--check "<kind> <arguments>"`, the `done_check` of a request)


class PostDeckItemsBookItemAnswerResponse(BaseModel):
    """POST /deck/items/{book}/{item}/answer response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]


class PostDeckItemsBookReorderRequest(BaseModel):
    """POST /deck/items/{book}/reorder request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    parent_id: Optional[int] = None  # the parent; null for the goals
    ids: list[int]  # every row under the parent, once each, in the new order
    at: Optional[str] = None
    operator_said: Optional[bool] = None  # write on the operator's own words: the backend reads what the operator last typed in the tab's conversation (the reader `tabs send --operator-said` uses; `no_operator_words` when it holds none) and the write carries it. What waits for the operator (box 3 of the approval line: a deadline, the goals, the words and the cancel of a row the operator asked for) is refused as 403 deck_refused `needs_approval:<field or move>` without words
    operator_quote: Optional[str] = None  # write on the operator's own words that the tab quotes: the backend looks for the quote (white space not compared; shorter than 3 characters only when it is a whole utterance) in what a person typed in the tab's conversation in the words other tabs carried to it with `tabs send --operator-said`, and in the `<operator-last>` of the envelope the client wrote to start the conversation after a rollover; not found is 409 deck_refused `operator_quote_not_found`. The words, found or read, are judged by the guard with the other words of the write


class PostDeckItemsBookReorderResponse(BaseModel):
    """POST /deck/items/{book}/reorder response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    items: list[dict[str, Any]]


class PostDeckProposalsBookRowsRequest(BaseModel):
    """POST /deck/proposals/{book}/rows request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    proposal: Optional[str] = None  # the name of the bundle; the day when left out
    reason: Optional[str] = None  # one line that says why; it replaces the reason the bundle held; a new bundle is refused without it (`proposal_reason_missing`)
    summary: Optional[str] = None  # one sentence that says what the proposal does; a new bundle is refused without it (`proposal_summary_missing`)
    context: Optional[str] = None  # the gist of the conversation the proposal came out of (the operator's words quoted, else why the tab saw it was needed); a new bundle is refused without it (`proposal_context_missing`)
    since_last: Optional[str] = None  # what happened since the operator last touched this matter and why the proposal comes now (1 to 3 lines); a new bundle is refused without it (`proposal_since_last_missing`)
    now_state: Optional[str] = None  # how things stand now, in words the operator reads; a new bundle is refused without it (`proposal_now_state_missing`)
    if_passed: Optional[str] = None  # what the operator would see happen if they pass it, in one sentence; a new bundle is refused without it (`proposal_if_passed_missing`)
    fields: dict[str, Any]  # the fields of the row, as of `POST /deck/items`; its state is provisional whatever is given
    at: Optional[str] = None


class PostDeckProposalsBookRowsResponse(BaseModel):
    """POST /deck/proposals/{book}/rows response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    proposal: int  # the id of the proposal the row is in
    item: dict[str, Any]


class PostDeckProposalsBookChangesRequest(BaseModel):
    """POST /deck/proposals/{book}/changes request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    item_id: int
    changes: dict[str, Any]  # title, done_condition, parent_id, deadline, deadline_with, and `cancel` (the reason) to cancel the row
    proposal: Optional[str] = None
    reason: Optional[str] = None  # as of `POST /deck/proposals/{book}/rows`; a new bundle is refused without it
    summary: Optional[str] = None  # as of `POST /deck/proposals/{book}/rows`; a new bundle is refused without it
    context: Optional[str] = None  # as of `POST /deck/proposals/{book}/rows`; a new bundle is refused without it
    since_last: Optional[str] = None  # what happened since the operator last touched this matter and why the proposal comes now (1 to 3 lines); a new bundle is refused without it (`proposal_since_last_missing`)
    now_state: Optional[str] = None  # how things stand now, in words the operator reads; a new bundle is refused without it (`proposal_now_state_missing`)
    if_passed: Optional[str] = None  # what the operator would see happen if they pass it, in one sentence; a new bundle is refused without it (`proposal_if_passed_missing`)
    at: Optional[str] = None


class PostDeckProposalsBookChangesResponse(BaseModel):
    """POST /deck/proposals/{book}/changes response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    proposal: int
    entry: int


class PostDeckProposalsBookProvisionalRequest(BaseModel):
    """POST /deck/proposals/{book}/provisional request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    item_ids: list[int]  # the rows to put back (hundreds in one call); one book, the one in the path
    proposal: Optional[str] = None  # the name of the bundle they go into; the day when left out
    reason: Optional[str] = None  # as of `POST /deck/proposals/{book}/rows`; a new bundle is refused without it
    summary: Optional[str] = None  # as of `POST /deck/proposals/{book}/rows`; a new bundle is refused without it
    context: Optional[str] = None  # as of `POST /deck/proposals/{book}/rows`; a new bundle is refused without it
    since_last: Optional[str] = None  # what happened since the operator last touched this matter and why the proposal comes now (1 to 3 lines); a new bundle is refused without it (`proposal_since_last_missing`)
    now_state: Optional[str] = None  # how things stand now, in words the operator reads; a new bundle is refused without it (`proposal_now_state_missing`)
    if_passed: Optional[str] = None  # what the operator would see happen if they pass it, in one sentence; a new bundle is refused without it (`proposal_if_passed_missing`)
    operator_said: Optional[bool] = None  # write on the operator's own words: the backend reads what the operator last typed in the tab's conversation (`no_operator_words` when it holds none)
    operator_quote: Optional[str] = None  # write on the operator's own words that the tab quotes: the backend looks for the quote in the conversation (`operator_quote_not_found` when it is not there)
    at: Optional[str] = None


class PostDeckProposalsBookProvisionalResponse(BaseModel):
    """POST /deck/proposals/{book}/provisional response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    proposal: Optional[int] = None  # the id of the first proposal the rows went into (the only one when the rows are of one tier); null when none moved
    proposals: list[int]  # the ids of the proposals the rows went into, one for each tier that holds rows among them (the same name and three texts in each); empty when none moved
    moved: list[int]  # the rows that were put back
    already: list[int]  # the rows that were provisional already (left as they are)
    kept: list[int]  # the open questions of the operator's (a task that waits on them, a request made for them): they stay on the operator's turn with their due days, not put back


class PostDeckProposalsBookProposalWithdrawRequest(BaseModel):
    """POST /deck/proposals/{book}/{proposal}/withdraw request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    at: Optional[str] = None
    note: Optional[str] = None  # a sentence the operator wrote with the decision (empty or left out: none): kept as a line of the record of each row the proposal holds, and said to the tab that put the proposal forward in the notice that it was taken back


class PostDeckProposalsBookProposalWithdrawResponse(BaseModel):
    """POST /deck/proposals/{book}/{proposal}/withdraw response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    taken: int  # how many entries were taken back
    told: list[str]  # the tabs told (the tab that put the proposal forward, when the tab that took it back is not that tab and wrote a sentence)


class PostDeckProposalsBookProposalDecideRequest(BaseModel):
    """POST /deck/proposals/{book}/{proposal}/decide request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    operator_said: Optional[bool] = None  # decide on the operator's own words: the backend reads what the operator last typed in the tab's conversation (`no_operator_words` when it holds none)
    operator_quote: Optional[str] = None  # decide on the operator's own words that the tab quotes: the backend looks for the quote in the conversation (`operator_quote_not_found` when it is not there)
    at: Optional[str] = None
    note: Optional[str] = None  # a sentence the operator wrote with the decision (empty or left out: none): kept as a line of the record of each row the decision settled, and said to the tab that put the proposal forward in the notice that the proposal was decided


class PostDeckProposalsBookProposalDecideResponse(BaseModel):
    """POST /deck/proposals/{book}/{proposal}/decide response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    settled: int  # how many entries were written
    left: int  # how many entries of the proposal are still to be decided
    told: list[str]  # the tabs told (the tab that put the proposal forward, when nothing is left and it is not the deciding tab)


class PostDeckProposalsBookProposalEntriesEntryConfirmRequest(BaseModel):
    """POST /deck/proposals/{book}/{proposal}/entries/{entry}/confirm request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    operator_said: Optional[bool] = None  # decide on the operator's own words: the backend reads what the operator last typed in the tab's conversation (`no_operator_words` when it holds none)
    operator_quote: Optional[str] = None  # decide on the operator's own words that the tab quotes: the backend looks for the quote in the conversation (`operator_quote_not_found` when it is not there)
    at: Optional[str] = None
    note: Optional[str] = None  # a sentence the operator wrote with the decision (empty or left out: none): kept as a line of the record of the row, and said to the tab that put the proposal forward (also while other entries of the proposal are left to decide)


class PostDeckProposalsBookProposalEntriesEntryConfirmResponse(BaseModel):
    """POST /deck/proposals/{book}/{proposal}/entries/{entry}/confirm response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    settled: int  # how many entries were written
    left: int  # how many entries of the proposal are still to be decided
    told: list[str]  # the tabs told (the tab that put the proposal forward, when nothing is left and it is not the deciding tab)


class GetDeckProposalsResponse(BaseModel):
    """GET /deck/proposals response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    proposals: list[dict[str, Any]]  # each bundle as `GET /deck/operator/your-turn` gives it (entries with `problems`, the bundle with `blocked`)
    check: bool  # whether only the entries that would be refused are in `proposals`


class GetDeckProposalsMissingSummaryCountResponse(BaseModel):
    """GET /deck/proposals/missing-summary-count response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    count: int


class PostDeckLinksRequest(BaseModel):
    """POST /deck/links request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    book: Optional[str] = None
    item_id: int  # for a dependency, the row that waits
    kind: Literal["depends", "related", "duplicate", "milestone", "theme"]
    other_id: Optional[int] = None  # the row it needs first (or is tied to)
    external_db: Optional[str] = None  # instead of other_id: the name of another book the row waits on; its title is never written
    at: Optional[str] = None


class PostDeckLinksResponse(BaseModel):
    """POST /deck/links response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    book: str
    link: dict[str, Any]


class DeleteDeckLinksBookLinkResponse(BaseModel):
    """DELETE /deck/links/{book}/{link} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    told: list[str]  # the tabs (their ids) the backend has to tell: the holder of a row that waits for nothing now


class PostDeckItemsBookItemLabelsRequest(BaseModel):
    """POST /deck/items/{book}/{item}/labels request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    name: str
    at: Optional[str] = None


class PostDeckItemsBookItemLabelsResponse(BaseModel):
    """POST /deck/items/{book}/{item}/labels response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    changed: bool  # false when the label was tied already; nothing is recorded then


class DeleteDeckItemsBookItemLabelsNameResponse(BaseModel):
    """DELETE /deck/items/{book}/{item}/labels/{name} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    changed: bool  # false when the label was not tied


class GetDeckLabelsResponse(BaseModel):
    """GET /deck/labels response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    book: str
    labels: list[dict[str, Any]]


class PostDeckLabelsBookRequest(BaseModel):
    """POST /deck/labels/{book} request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    name: str
    note: str  # what the label gathers
    on_row: Optional[int] = None  # the row the change is told on in the operator's changes (a line of the record is a row's), when the tab names one; an addition that names none is on the list and in no line
    at: Optional[str] = None


class PostDeckLabelsBookResponse(BaseModel):
    """POST /deck/labels/{book} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    added: bool  # false when the name was on the list already; nothing is changed then


class GetDeckOutlookResponse(BaseModel):
    """GET /deck/outlook response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    accounts: list[dict[str, Any]]
    today: str  # the day on this machine, YYYY-MM-DD


class GetDeckCalendarResponse(BaseModel):
    """GET /deck/calendar response"""
    model_config = ConfigDict(extra="forbid")
    events: list[dict[str, Any]]  # id, color, title, start, end, all_day and what the calendar holds of the event: location (text or null), description (plain text or null), guests ([{name, email, response}], empty for none), calendar_name, html_link (the address of the event in the calendar's own page; null for none), organizer ({name, email} or null), meeting_url (the address that joins its video meeting; null for none) and attachments ([{title, url}], empty for none). Every address begins with https://. An event only Deck has holds none of them
    unread_calendars: int


class PostDeckCalendarRequest(BaseModel):
    """POST /deck/calendar request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str
    book: Optional[str] = None  # the book the event is kept in; the tab's own book when left out
    title: str
    starts_at: str  # an ISO 8601 time with its offset, or `YYYY-MM-DD` for an all-day event
    ends_at: str  # an ISO 8601 time with its offset not before `starts_at`, or for an all-day event the day after the last one
    all_day: Optional[bool] = None  # true when both times are dates (false when left out)


class PostDeckCalendarResponse(BaseModel):
    """POST /deck/calendar response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    book: str
    event: dict[str, Any]


class GetDeckOperatorBooksResponse(BaseModel):
    """GET /deck/operator/books response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    books: list[dict[str, Any]]
    problems: list[str]


class GetAgentMessagesDeckYourTurnResponse(BaseModel):
    """GET /agent-messages/deck/your-turn response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    machine: str  # this machine's name
    open: list[dict[str, Any]]  # as `GET /deck/operator/your-turn` gives `open`, for those books only
    answered: list[dict[str, Any]]  # as `GET /deck/operator/your-turn` gives `answered`, for those books only
    proposals: list[dict[str, Any]]  # as `GET /deck/operator/your-turn` gives `proposals`, for those books only: what the tabs of this machine put forward, for the other machine's screen to read (it decides none of them)
    machine_display_name: Optional[str] = None  # the name the other machine's screen writes for this machine (`machine_display_name` of the settings, else `machine_name`; a version before this gave none: the screen then writes the machine's name)
    agents: Optional[dict[str, Any]] = None  # by the id of each agent of this machine's settings: the name the other machine's screen writes for it (a version before this gave none: the screen then says it does not know the agent)


class GetAgentMessagesDeckItemsResponse(BaseModel):
    """GET /agent-messages/deck/items response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    machine: str  # this machine's name
    today: str  # the day on this machine, YYYY-MM-DD
    books: list[dict[str, Any]]
    machine_display_name: Optional[str] = None  # the name the other machine's screen writes for this machine (`machine_display_name` of the settings, else `machine_name`; a version before this gave none: the screen then writes the machine's name)
    agents: Optional[dict[str, Any]] = None  # by the id of each agent of this machine's settings: the name the other machine's screen writes for it (a version before this gave none: the screen then says it does not know the agent)


class GetAgentMessagesDeckExportBookResponse(BaseModel):
    """GET /agent-messages/deck/export/{book} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    machine: str  # this machine's name
    book: str
    schema_version: int  # the last step of the tables this book has taken
    tables: dict[str, Any]  # the rows of each carried table, by the table's name, each row by its column names


class GetDeckMergeMapResponse(BaseModel):
    """GET /deck/merge-map response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    moves: list[dict[str, Any]]
    runs: dict[str, Any]  # by the key of the setting: {request, ok, at, result} (an `error` code and `detail` in place of `result` for a run the move refused)
    pending: dict[str, Any]  # by the key of the setting that has not run yet: {why, tried_at}


class PostAgentMessagesDeckChangeNoticesRequest(BaseModel):
    """POST /agent-messages/deck/change-notices request body"""
    model_config = ConfigDict(extra="forbid")
    id: str  # the key of the note: the same id is never told twice
    title: str
    what: str  # what changed
    do: str  # what the tab does


class PostAgentMessagesDeckChangeNoticesResponse(BaseModel):
    """POST /agent-messages/deck/change-notices response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    machine: str  # this machine's name
    told: int  # how many running tabs were told now


class PostAgentMessagesDeckDecideRequest(BaseModel):
    """POST /agent-messages/deck/decide request body"""
    model_config = ConfigDict(extra="forbid")
    decision_id: str  # the id the sending machine wrote the decision down under (uuid4 hex), which this machine asks back
    kind: Literal["decide", "entry", "withdraw", "confirm"]  # decide the whole proposal, decide one entry, take the proposal back, confirm a row of no proposal
    book: str
    proposal: Optional[int] = None  # the proposal, for decide, entry and withdraw
    entry: Optional[int] = None  # the entry, for entry
    item: Optional[int] = None  # the row, for confirm
    note: Optional[str] = None  # the sentence the operator wrote with the decision (empty: none)
    from_machine: Optional[str] = None  # the sending machine's own name for itself (not read: the record names the machine by this machine's own entry of agent_message_peers)


class PostAgentMessagesDeckDecideResponse(BaseModel):
    """POST /agent-messages/deck/decide response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    machine: str  # this machine's name
    settled: Optional[int] = None  # decide and entry: how many entries were written
    left: Optional[int] = None  # decide and entry: how many entries of the proposal are still to be decided
    taken: Optional[int] = None  # withdraw: how many entries were taken back
    told: Optional[list[str]] = None  # the tabs told
    item: Optional[dict[str, Any]] = None  # confirm: the row as it is now


class GetAgentMessagesDeckDecidedDecisionIdResponse(BaseModel):
    """GET /agent-messages/deck/decided/{decision_id} response"""
    model_config = ConfigDict(extra="forbid")
    decision_id: str
    kind: str
    book: str
    proposal: Optional[int] = None
    entry: Optional[int] = None
    item: Optional[int] = None
    note: str


class PostAgentMessagesDeckActualsRequest(BaseModel):
    """POST /agent-messages/deck/actuals request body"""
    model_config = ConfigDict(extra="forbid")
    holder: Optional[str] = None  # the tier id that holds the row, whose accounts' windows the % is of
    spans: list[dict[str, Any]]  # the stretches to count, times with a zone


class PostAgentMessagesDeckActualsResponse(BaseModel):
    """POST /agent-messages/deck/actuals response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    values: dict[str, Any]  # actual field to its value (% of a 7-day window of this machine's accounts, or hours); null when it could not be counted
    why: dict[str, Any]  # actual field to the reason code it could not be counted
    substituted: dict[str, Any]  # actual field to the models counted at another's price (model to that one)
    blocked: Optional[str] = None  # the reason code when nothing at all could be counted (the values then mean nothing)


class PostAgentMessagesDeckRelayRequest(BaseModel):
    """POST /agent-messages/deck/relay request body"""
    model_config = ConfigDict(extra="forbid")
    relay_id: str  # the id the sending machine wrote the call down under (uuid4 hex), which this machine asks back
    book: str
    method: Literal["GET", "POST", "PATCH", "PUT", "DELETE"]
    path: str  # the door: `/deck/...` for a tab's call, `/deck/operator/...` for the screen's
    query: dict[str, Any]  # the query of the call, text to text
    body: Optional[Any] = None  # the body of the call (null for none)
    caller: dict[str, Any]
    operator_words: Optional[dict[str, Any]] = None  # the operator's words a tab's write rests on, as the sending machine read them from its record of the tab's conversation


class PostAgentMessagesDeckRelayResponse(BaseModel):
    """POST /agent-messages/deck/relay response"""
    model_config = ConfigDict(extra="forbid")
    pass


class GetAgentMessagesDeckRelayedRelayIdResponse(BaseModel):
    """GET /agent-messages/deck/relayed/{relay_id} response"""
    model_config = ConfigDict(extra="forbid")
    relay_id: str
    book: str
    method: str
    path: str
    query: dict[str, Any]
    body: Optional[Any] = None  # the body carried
    caller: dict[str, Any]
    operator_words: Optional[dict[str, Any]] = None


class PostAgentMessagesDeckNoticeRequest(BaseModel):
    """POST /agent-messages/deck/notice request body"""
    model_config = ConfigDict(extra="forbid")
    book: str  # the book the notice is about
    notice: int  # the id of the line the sending machine kept the notice under (`pending_notices`), which this machine asks back
    kind: str  # the kind of the notice (assigned, answered, did, ...)
    item: int  # the row the notice is about
    detail: str  # the words the kind carries
    tab: Optional[str] = None  # the tab of this machine to tell (exactly one of tab and tier)
    tier: Optional[str] = None  # the tier whose tab on this machine is to be told


class PostAgentMessagesDeckNoticeResponse(BaseModel):
    """POST /agent-messages/deck/notice response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    to: str  # the tab that was told
    duplicate: Optional[bool] = None  # true: the notice was delivered before and nothing was typed


class GetAgentMessagesDeckNoticeSentBookNoticeIdResponse(BaseModel):
    """GET /agent-messages/deck/notice-sent/{book}/{notice_id} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    kind: str
    item: int
    detail: str
    to: str  # whom the notice is owed to as it was kept: the tab as `<machine>:<tab id>`, or the tier


class GetDeckOperatorYourTurnResponse(BaseModel):
    """GET /deck/operator/your-turn response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    open: list[dict[str, Any]]  # not done and not cancelled, in the one order of what to do: sorted by `order_key` (a blocked row below every row that is not blocked, a row with a deadline within 3 days above the rest, then the hand order of its own book, then the nearer due day, the name of the book and the id), whatever the book; a row put away for someday has no place in its book and comes last. The open rows of the other machines' books that have no boundary are in it too, each with `item.machine` and an `order_key` that ends with the machine
    answered: list[dict[str, Any]]  # answered within the last 7 days, newest first, with the answer in the row (the screen shows them under `answered`): a request done (counted from its last move to done) and a task whose question was answered (counted from the line of the record that wrote the answer). The answered rows of the other machines' books that have no boundary are in it too, each with `item.machine`
    news: list[dict[str, Any]]  # the rows the operator asked for (they keep the words of the request, `request_text`) that were done by someone else within the last 14 days and that the operator has not marked seen, newest first (the screen shows them in the watch group of your turn; seeing one takes it off)
    proposals: list[dict[str, Any]]  # what the tabs put forward for the operator to decide: a bundle for each tab and name, with its live entries (a row that is still provisional, a change not decided yet); a bundle with nothing left is not here
    changed_count: int  # how many sittings the changes a tab made on its own and the operator has not seen make (one for each tab and day: the pairs of `writer_id` and the day on this machine of `at` (the time moved to the machine's own zone, as the name of a bundle is) over `GET /deck/operator/changes`)
    count: int  # how many things wait on this machine for the operator to act: its rows in `open` and the bundles in `proposals` that have no entry with `problems` (the number on the screen's band; `changed_count` and `news` are only looked at and are not in it, and the other machines' rows are not counted)
    book_kinds: dict[str, Any]  # by the name of every declared book of this machine: `company` for a book that declares a boundary, `personal` for one that declares none (the screen splits the rows and the proposals by it; every row of another machine is of a book with no boundary, so personal)
    peer_machines: list[str]  # every other machine this machine's configuration names (`agent_message_peers`), whether it answered or not; empty when there is none
    peer_unreachable: list[str]  # the machines that gave no picture this time (the rows of such a machine are not shown, whatever was read from it before), as the tickets name them
    peer_down: dict[str, Any]  # by machine in `peer_unreachable`: why it gave no picture
    machine: str  # this machine's own name (`machine_name` of the settings), which the screen heads the rows of this machine with when it puts every machine's rows in one list
    machine_display_name: str  # the name the operator reads for this machine (`machine_display_name` of the settings, else `machine_name`): the heading and the tag of this machine's rows are written with it
    agents: dict[str, Any]  # by the id of each agent of this machine's settings (`agents.<id>`, the first part of a tier id): the name the screen writes for it (`display_name`, the id in capitals when none is set)
    peer_agents: dict[str, Any]  # by machine that gave its picture: that machine's table of agent names, as `agents` (an agent id is that machine's own, so a row of that machine is named by this table, never by this machine's)
    peer_machine_names: dict[str, Any]  # by machine that gave its picture: the name that machine gave for itself (`machine_display_name`); a machine that gave none is left out, and the screen writes its name


class GetDeckOperatorChangesResponse(BaseModel):
    """GET /deck/operator/changes response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    changes: list[dict[str, Any]]  # the lines marked `review` that no `reviewed` line names yet, newest first


class PostDeckOperatorChangesSeenRequest(BaseModel):
    """POST /deck/operator/changes/seen request body"""
    model_config = ConfigDict(extra="forbid")
    book: str
    event_ids: list[int]  # the `event_id` of each change seen
    decision: Optional[Literal["seen", "reverted"]] = None  # how the operator looked at them (left out: seen): `reverted` when they put the changes back first, which the tab that wrote them is always told
    note: Optional[str] = None  # a sentence the operator wrote with it (empty or left out: none): kept as a line of the record of each row the lines are of, and said to the tab that wrote them
    label: Optional[str] = None  # what the card of these changes is called, in the notice to the tab (left out: the day and how many rows)


class PostDeckOperatorChangesSeenResponse(BaseModel):
    """POST /deck/operator/changes/seen response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    seen: int  # how many lines were marked (an id that is not a change not yet seen is left out)
    told: list[str]  # the tabs told (the tab that wrote the changes, when it is still there and there was a sentence to say or the changes were put back)


class GetDeckOperatorItemsResponse(BaseModel):
    """GET /deck/operator/items response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    today: str  # the day on this machine, YYYY-MM-DD
    books: list[dict[str, Any]]
    machines: list[dict[str, Any]]  # a block for each other machine that gave its picture this time, read each time the screen asks and kept nowhere; read only (the screen offers no write for these rows)
    book_kinds: dict[str, Any]  # as `book_kinds` of `GET /deck/operator/your-turn`: by the name of every declared book of this machine, the books kept on another machine included (one that does not answer too, so that `books` being short of a book does not change what the screen splits by)
    peer_machines: list[str]  # every other machine this machine's configuration names (`agent_message_peers`), whether it answered or not; empty when there is none
    peer_unreachable: list[str]  # the machines that gave no picture this time (the rows of such a machine are not shown, whatever was read from it before), as the tickets name them
    peer_down: dict[str, Any]  # by machine in `peer_unreachable`: why it gave no picture
    machine: str  # this machine's own name (`machine_name` of the settings), which the screen heads the rows of this machine with when it puts every machine's rows in one list
    machine_display_name: str  # the name the operator reads for this machine (`machine_display_name` of the settings, else `machine_name`): the heading and the tag of this machine's rows are written with it
    agents: dict[str, Any]  # by the id of each agent of this machine's settings (`agents.<id>`, the first part of a tier id): the name the screen writes for it (`display_name`, the id in capitals when none is set)
    peer_agents: dict[str, Any]  # by machine that gave its picture: that machine's table of agent names, as `agents` (an agent id is that machine's own, so a row of that machine is named by this table, never by this machine's)
    peer_machine_names: dict[str, Any]  # by machine that gave its picture: the name that machine gave for itself (`machine_display_name`); a machine that gave none is left out, and the screen writes its name


class GetDeckOperatorItemsBookItemRecordResponse(BaseModel):
    """GET /deck/operator/items/{book}/{item}/record response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    events: list[dict[str, Any]]
    work_log: list[dict[str, Any]]  # the entries of the `log.md` of the row's folder (`work_path`), in the order of the file; none for a row with no folder, or when the folder is not inside the agent's folder and the boundary of the book (a path with `..` or a link to the outside is not read). Text that does not fit the form of an entry is not dropped: what comes before the first heading is one entry with no `at`, and a line inside an entry that is none of the three is in its `body`
    notes: list[dict[str, Any]]  # the entries of the work done on the row (`tabs deck log`), newest first: a line of the record each, written whether the row has a folder or not (a row with a folder also has them in its `log.md`)


class GetDeckOperatorItemsBookItemQuestionsResponse(BaseModel):
    """GET /deck/operator/items/{book}/{item}/questions response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    questions: list[dict[str, Any]]  # the newest first; none for a row that was never asked


class GetDeckOperatorItemsBookItemTimelineResponseItem(BaseModel):
    """GET /deck/operator/items/{book}/{item}/timeline response[i]"""
    model_config = ConfigDict(extra="forbid")
    at: str  # an ISO 8601 time with the offset `+09:00`
    kind: Literal["done", "decided", "answered"]  # `done`: the row was closed (`line` is the first paragraph of its proof of done, up to the first blank line), `decided`: a decision written in the work done on the row, `answered`: the operator answered a question of the row (`line` is the answer)
    item_id: int  # the row the entry is of
    title: str  # the title of that row
    line: str
    refs: list[str]  # for `done`: the lines of the proof after its first blank line, each a reference to what was made (a pull request, a commit, a path, a command); empty for the other kinds


class GetDeckOperatorOutlookResponse(BaseModel):
    """GET /deck/operator/outlook response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    accounts: list[dict[str, Any]]
    today: str  # the day on this machine, YYYY-MM-DD


class GetDeckOperatorLabelsResponse(BaseModel):
    """GET /deck/operator/labels response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    ok: bool
    labels: list[dict[str, Any]]  # by name, once each, in the order the names sort


class GetDeckOperatorViewPresetsResponse(BaseModel):
    """GET /deck/operator/view-presets response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    available: bool  # false on a machine with no platform root, which keeps none
    presets: list[dict[str, Any]]
    defaults: dict[str, Any]  # the name of the preset each screen opens with, by screen


class PutDeckOperatorViewPresetsRequest(BaseModel):
    """PUT /deck/operator/view-presets request body"""
    model_config = ConfigDict(extra="forbid")
    presets: Optional[list[dict[str, Any]]] = None
    defaults: Optional[dict[str, Any]] = None  # the name of the preset each screen opens with, by screen


class PutDeckOperatorViewPresetsResponse(BaseModel):
    """PUT /deck/operator/view-presets response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    available: bool
    presets: list[dict[str, Any]]
    defaults: dict[str, Any]  # the name of the preset each screen opens with, by screen


class GetDeckOperatorCalendarResponse(BaseModel):
    """GET /deck/operator/calendar response"""
    model_config = ConfigDict(extra="forbid")
    unreachable_books: Optional[list[dict[str, Any]]] = None  # the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`)
    events: list[dict[str, Any]]  # id, color, title, start, end, all_day, the book each is of and what the calendar holds of it: location, description, guests, calendar_name, html_link, organizer, meeting_url, attachments (as in GET /deck/calendar)
    unread_calendars: int  # the calendars that could not be read, over the books
    books: list[dict[str, Any]]  # one line for each book read: how many of its calendars could not be read, and the code its read failed with (null when it was read)


class PostDeckOperatorAnswerRequest(BaseModel):
    """POST /deck/operator/answer request body"""
    model_config = ConfigDict(extra="forbid")
    book: str
    item_id: int
    text: Optional[str] = None  # the operator's words (not read when recommend is true)
    recommend: Optional[bool] = None  # true takes the row's recommendation as the answer


class PostDeckOperatorAnswerResponse(BaseModel):
    """POST /deck/operator/answer response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]
    told: list[str]  # the tabs (their ids) the backend has to tell of the answer


class PostDeckOperatorTabsTabOpenResponse(BaseModel):
    """POST /deck/operator/tabs/{tab}/open response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    tab: str
    title: str
    was: Literal["asleep", "running"]  # asleep = the tab was asleep or had no claude running (it starts the same way), running = it was open already
    opened: bool  # true when a claude was started for the tab by this call


class PostDeckOperatorItemsBookItemConversationResponse(BaseModel):
    """POST /deck/operator/items/{book}/{item}/conversation response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    tab: str  # the tab the screen moves to
    title: str
    was: Literal["asleep", "running"]  # asleep = the tab was asleep or had no claude running (it starts the same way), running = it was open already
    opened: bool  # true when a claude was started for the tab by this call
    taken_over: bool  # true when the row is open, its own tab was gone or there was none, and the tab that holds the row took the row over (it is the row's counterpart tab from now on); false for an answered or cancelled row, which is handed to no one


class PostDeckOperatorItemsBookItemMessageRequest(BaseModel):
    """POST /deck/operator/items/{book}/{item}/message request body"""
    model_config = ConfigDict(extra="forbid")
    text: str  # what the operator wrote; blank is refused as 400 deck_message_empty


class PostDeckOperatorItemsBookItemMessageResponse(BaseModel):
    """POST /deck/operator/items/{book}/{item}/message response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    tab: str  # the tab the words were sent to
    kept: bool  # true when the tab was stopped by the account hold and the message waits for it; false when it was delivered


class PostDeckOperatorProposalsBookProposalConversationResponse(BaseModel):
    """POST /deck/operator/proposals/{book}/{proposal}/conversation response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    tab: str  # the tab the screen moves to
    title: str
    was: Literal["asleep", "running"]
    opened: bool


class PostDeckOperatorProposalsBookProposalWithdrawRequest(BaseModel):
    """POST /deck/operator/proposals/{book}/{proposal}/withdraw request body"""
    model_config = ConfigDict(extra="forbid")
    note: Optional[str] = None  # a sentence the operator wrote with the decision (empty or left out: none): kept as a line of the record of each row the proposal holds, and said to the tab that put the proposal forward in the notice that it was taken back


class PostDeckOperatorProposalsBookProposalWithdrawResponse(BaseModel):
    """POST /deck/operator/proposals/{book}/{proposal}/withdraw response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    taken: int  # how many entries were taken back
    told: list[str]  # the tabs told (the tab that put the proposal forward, when it is still there)


class PostDeckOperatorConfirmRequest(BaseModel):
    """POST /deck/operator/confirm request body"""
    model_config = ConfigDict(extra="forbid")
    book: str
    item_id: int


class PostDeckOperatorConfirmResponse(BaseModel):
    """POST /deck/operator/confirm response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]


class PostDeckOperatorProposalsBookProposalDecideRequest(BaseModel):
    """POST /deck/operator/proposals/{book}/{proposal}/decide request body"""
    model_config = ConfigDict(extra="forbid")
    note: Optional[str] = None  # a sentence the operator wrote with the decision (empty or left out: none): kept as a line of the record of each row the decision settled, and said to the tab that put the proposal forward in the notice that the proposal was decided


class PostDeckOperatorProposalsBookProposalDecideResponse(BaseModel):
    """POST /deck/operator/proposals/{book}/{proposal}/decide response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    settled: int  # how many entries were written
    left: int  # how many entries of the proposal are still to be decided
    told: list[str]  # the tabs told (the tab that put the proposal forward, when nothing is left)


class PostDeckOperatorProposalsBookProposalEntriesEntryConfirmRequest(BaseModel):
    """POST /deck/operator/proposals/{book}/{proposal}/entries/{entry}/confirm request body"""
    model_config = ConfigDict(extra="forbid")
    note: Optional[str] = None  # a sentence the operator wrote with the decision (empty or left out: none): kept as a line of the record of the row, and said to the tab that put the proposal forward (also while other entries of the proposal are left to decide)


class PostDeckOperatorProposalsBookProposalEntriesEntryConfirmResponse(BaseModel):
    """POST /deck/operator/proposals/{book}/{proposal}/entries/{entry}/confirm response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    settled: int
    left: int
    told: list[str]


class PostDeckOperatorPeersMachineDecideRequest(BaseModel):
    """POST /deck/operator/peers/{machine}/decide request body"""
    model_config = ConfigDict(extra="forbid")
    kind: Literal["decide", "entry", "withdraw", "confirm"]  # decide the whole proposal, decide one entry, take the proposal back, confirm a row of no proposal
    book: str
    proposal: Optional[int] = None
    entry: Optional[int] = None
    item: Optional[int] = None
    note: Optional[str] = None  # the sentence the operator wrote with the decision (empty or left out: none)


class PostDeckOperatorPeersMachineDecideResponse(BaseModel):
    """POST /deck/operator/peers/{machine}/decide response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    machine: str  # the machine that wrote it
    settled: Optional[int] = None
    left: Optional[int] = None
    taken: Optional[int] = None
    told: Optional[list[str]] = None
    item: Optional[dict[str, Any]] = None


class PostDeckOperatorItemsRequest(BaseModel):
    """POST /deck/operator/items request body"""
    model_config = ConfigDict(extra="forbid")
    book: str
    fields: dict[str, Any]  # the fields of the row, as on POST /deck/items; a state of provisional is allowed here
    source: Optional[str] = None
    at: Optional[str] = None


class PostDeckOperatorItemsResponse(BaseModel):
    """POST /deck/operator/items response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    created: bool
    item: dict[str, Any]


class PatchDeckOperatorItemsBookItemRequest(BaseModel):
    """PATCH /deck/operator/items/{book}/{item} request body"""
    model_config = ConfigDict(extra="forbid")
    changes: dict[str, Any]
    at: Optional[str] = None


class PatchDeckOperatorItemsBookItemResponse(BaseModel):
    """PATCH /deck/operator/items/{book}/{item} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]


class PostDeckOperatorItemsBookItemReviewRequest(BaseModel):
    """POST /deck/operator/items/{book}/{item}/review request body"""
    model_config = ConfigDict(extra="forbid")
    verdict: Literal["pass", "fix"]
    reason: Optional[str] = None  # why it is sent back (asked of `fix`)


class PostDeckOperatorItemsBookItemReviewResponse(BaseModel):
    """POST /deck/operator/items/{book}/{item}/review response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]
    told: list[str]


class PostDeckOperatorItemsBookItemStateRequest(BaseModel):
    """POST /deck/operator/items/{book}/{item}/state request body"""
    model_config = ConfigDict(extra="forbid")
    to: Literal["todo", "doing", "waiting", "someday", "done", "cancelled"]
    reason: Optional[str] = None
    evidence: Optional[str] = None
    due: Optional[str] = None  # the due day (YYYY-MM-DD) the move writes with it, for a row brought back from someday; not with a done (400 deck_refused `due_not_with_done`)
    at: Optional[str] = None


class PostDeckOperatorItemsBookItemStateResponse(BaseModel):
    """POST /deck/operator/items/{book}/{item}/state response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    item: dict[str, Any]
    told: list[str]


class PostDeckOperatorLinksRequest(BaseModel):
    """POST /deck/operator/links request body"""
    model_config = ConfigDict(extra="forbid")
    book: str
    item_id: int  # for a milestone line, the project
    kind: Literal["depends", "related", "duplicate", "milestone", "theme"]
    other_id: int  # the row it is tied to (for a milestone line, the milestone)
    at: Optional[str] = None


class PostDeckOperatorLinksResponse(BaseModel):
    """POST /deck/operator/links response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    book: str
    link: dict[str, Any]


class DeleteDeckOperatorLinksBookLinkResponse(BaseModel):
    """DELETE /deck/operator/links/{book}/{link} response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    told: list[str]


class PostDeckOperatorItemsBookReorderRequest(BaseModel):
    """POST /deck/operator/items/{book}/reorder request body"""
    model_config = ConfigDict(extra="forbid")
    parent_id: Optional[int] = None
    ids: list[int]


class PostDeckOperatorItemsBookReorderResponse(BaseModel):
    """POST /deck/operator/items/{book}/reorder response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    items: list[dict[str, Any]]


class PostAgentMessagesRelayedRequest(BaseModel):
    """POST /agent-messages/relayed request body"""
    model_config = ConfigDict(extra="forbid")
    to: str  # 宛先のタブの id か名前 (= この機械のタブ)
    from_title: str  # 送り主のタブの名前
    from_session: str  # 送り主のタブの id (= 相手の機械での id)
    text: str  # 本文
    operator_said_text: Optional[str] = None  # 送り主のタブで人が最後に打った発話 (= 送り手の backend が記録から読んだ物。 任意)。 文字列でない物・空白だけの物・20000 字を超える物は 400 にせず本文だけ届け、 理由 bad_operator_said を返す


class PostAgentMessagesRelayedResponse(BaseModel):
    """POST /agent-messages/relayed response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    delivered: Optional[bool] = None
    to: str  # 届け先のタブの id
    operator_said: bool  # 届いた発話を封筒に入れたか (= 発話が無い連絡は false)
    operator_said_left_out: Optional[str] = None  # 発話が届いたのに入れなかった時の理由: bad_operator_said・peer_not_trusted (= 相手の設定 operator_said が false)・peer_unverified (= 相手が問い返しで認めなかった)・receiver_unknown・check_failed・boundary_not_read・refused
    kept: Optional[bool] = None  # 宛先が口座の止める線で止まっていて動ける口座が無いので、 起こさずに預かったか


class GetAgentMessagesTabsResponse(BaseModel):
    """GET /agent-messages/tabs response"""
    model_config = ConfigDict(extra="forbid")
    tabs: list[dict[str, Any]]


class GetAgentMessagesPeerSaidMessageIdResponse(BaseModel):
    """GET /agent-messages/peer-said/{message_id} response"""
    model_config = ConfigDict(extra="forbid")
    message_id: str  # 連絡の id (= relay の message_id)
    to: str  # 宛先のタブ (= relay の to。 相手の名前を外した部分)
    from_session: str  # 送り主のタブの id (= relay の from_session)
    text_sha256: str  # 本文の UTF-8 の sha256 (= 小文字の hex)
    operator_said_text: str  # 運んだ人の発話


class GetUsageCostResponse(BaseModel):
    """GET /usage-cost response"""
    model_config = ConfigDict(extra="forbid")
    account: str
    since: int  # epoch seconds; an answer written at it is counted
    until: int  # epoch seconds, not included; the time of counting when none was asked
    usd: float  # what the answers cost by the table of model prices (= the settings' model_prices)
    sessions: int  # the conversation records with at least one answer in the span
    answers: int
    unpriced_tokens: int  # the tokens of the answers whose model the table does not hold; their cost is in no sum
    usd_by_model: dict[str, Any]  # model to its USD
    shared_with: list[str]  # the other accounts that write their records into the same folder, so that the sums are theirs too
    substituted_models: dict[str, Any]  # model to the model whose price it was counted at, for each model the table does not hold that was counted at the newest price of its family (empty: none)


class GetAgentMessagesUsageCostResponse(BaseModel):
    """GET /agent-messages/usage-cost response"""
    model_config = ConfigDict(extra="forbid")
    account: str
    since: int  # epoch seconds; an answer written at it is counted
    until: int  # epoch seconds, not included; the time of counting when none was asked
    usd: float  # what the answers cost by the table of model prices (= the settings' model_prices)
    sessions: int  # the conversation records with at least one answer in the span
    answers: int
    unpriced_tokens: int  # the tokens of the answers whose model the table does not hold; their cost is in no sum
    usd_by_model: dict[str, Any]  # model to its USD
    shared_with: list[str]  # the other accounts that write their records into the same folder, so that the sums are theirs too
    substituted_models: dict[str, Any]  # model to the model whose price it was counted at, for each model the table does not hold that was counted at the newest price of its family (empty: none)


class GetAgentMessagesLocalTabsResponse(BaseModel):
    """GET /agent-messages/local-tabs response"""
    model_config = ConfigDict(extra="forbid")
    tabs: list[dict[str, Any]]


class GetAgentMessagesPeersResponse(BaseModel):
    """GET /agent-messages/peers response"""
    model_config = ConfigDict(extra="forbid")
    peers: list[dict[str, Any]]


class PostPtySidSendRawKeyRequest(BaseModel):
    """POST /pty/{sid}/send-raw-key request body"""
    model_config = ConfigDict(extra="forbid")
    key: str  # 単一 printable char は literal、 Up/Down/Enter 等は tmux キー名
    enter: Optional[bool] = None  # key 送信後に Enter を続けるか (= shell prompt 用、 Ink dialog は不要)


class PostPtySidSendRawKeyResponse(BaseModel):
    """POST /pty/{sid}/send-raw-key response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool


class PostHooksEventRequest(BaseModel):
    """POST /hooks/event request body"""
    model_config = ConfigDict(extra="forbid")
    hook_event_name: str
    session_id: str
    prompt: Optional[str] = None  # UserPromptSubmit の発話


class PostHooksEventResponse(BaseModel):
    """POST /hooks/event response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    context: Optional[str] = None  # agent へ渡す 1 行 (= 在る時だけ)


class GetPushVapidPublicKeyResponse(BaseModel):
    """GET /push/vapid-public-key response"""
    model_config = ConfigDict(extra="forbid")
    public_key: str


class PostPushSubscribeRequest(BaseModel):
    """POST /push/subscribe request body"""
    model_config = ConfigDict(extra="forbid")
    subscription: dict[str, Any]  # PushSubscription dict (= endpoint / keys / expirationTime)


class PostPushSubscribeResponse(BaseModel):
    """POST /push/subscribe response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool


class PostPushUnsubscribeRequest(BaseModel):
    """POST /push/unsubscribe request body"""
    model_config = ConfigDict(extra="forbid")
    endpoint: str


class PostPushUnsubscribeResponse(BaseModel):
    """POST /push/unsubscribe response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool


class PostNotificationsReadAllResponse(BaseModel):
    """POST /notifications/read-all response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool


class PostNotificationsSyncResponse(BaseModel):
    """POST /notifications/sync response"""
    model_config = ConfigDict(extra="forbid")
    unread_count: int


class PostLogSwRequest(BaseModel):
    """POST /log/sw request body"""
    model_config = ConfigDict(extra="forbid")
    event: str


class PostLogSwResponse(BaseModel):
    """POST /log/sw response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool


class GetJsonlHistorySessionIdResponse(BaseModel):
    """GET /jsonl/history/{session_id} response"""
    model_config = ConfigDict(extra="forbid")
    events: list[Any]
    positions: list[Any]
    pos: int
    reached: bool
    oldest: Optional[int] = None


class GetJsonlDebugBindingsResponse(BaseModel):
    """GET /jsonl/_debug/bindings response"""
    model_config = ConfigDict(extra="forbid")
    pass


class PostStreamUnifiedConnControlRequest(BaseModel):
    """POST /stream/unified/{conn}/control request body"""
    model_config = ConfigDict(extra="forbid")
    op: Literal["jsonl", "view", "voice", "stop", "subagents"]
    sid: Optional[str] = None
    sids: Optional[list[Any]] = None
    speakers: Optional[list[Any]] = None  # op=voice: the tabs whose 🔊 is on in this screen
    mics: Optional[list[Any]] = None  # op=voice: the tabs whose 🎙 is on in this screen


class PostStreamUnifiedConnControlResponse(BaseModel):
    """POST /stream/unified/{conn}/control response"""
    model_config = ConfigDict(extra="forbid")
    ok: Optional[bool] = None
    subscribed: Optional[list[Any]] = None
    speakers: Optional[list[Any]] = None
    mics: Optional[list[Any]] = None


class PostDeviceOpsRequest(BaseModel):
    """POST /device/ops request body"""
    model_config = ConfigDict(extra="forbid")
    op: str  # <種類>.<操作> (= app の一覧の名前)
    args: Optional[dict[str, Any]] = None  # 操作の引数 (= 一覧の params に従う)
    timeout_s: Optional[float] = None  # 答えを待つ秒 (= 省けば操作が名乗る長さ、 名乗らなければ 30)


class PostDeviceOpsResponse(BaseModel):
    """POST /device/ops response"""
    model_config = ConfigDict(extra="forbid")
    ok: bool
    result: Optional[Any] = None  # app の答え (= 大きい答えは files に path の並びで入る)


class PostDeviceScreenResponse(BaseModel):
    """POST /device/screen response"""
    model_config = ConfigDict(extra="forbid")
    bytes: int


class PostDeviceScreenStateRequest(BaseModel):
    """POST /device/screen/state request body"""
    model_config = ConfigDict(extra="forbid")
    live: bool


class PostDeviceScreenStateResponse(BaseModel):
    """POST /device/screen/state response"""
    model_config = ConfigDict(extra="forbid")
    live: bool


class GetDeviceScreenSettingsResponse(BaseModel):
    """GET /device/screen/settings response"""
    model_config = ConfigDict(extra="forbid")
    interval_s: float  # 1 枚を送る間隔 (秒)
    max_side: int  # 長辺の上限 (px)
    quality: float  # JPEG の質 (= 0 より大きく 1 以下)


class GetDeviceScreenResponse(BaseModel):
    """GET /device/screen response"""
    model_config = ConfigDict(extra="forbid")
    live: bool  # 配信中で、 最後の 1 枚が 5 秒より新しい
    path: Optional[str] = None
    at: Optional[float] = None  # 最後の 1 枚の時刻 (= unix 秒)
    age_s: Optional[float] = None
    bytes: Optional[int] = None


class GetDeviceCatalogResponse(BaseModel):
    """GET /device/catalog response"""
    model_config = ConfigDict(extra="forbid")
    connected: bool
    device: Optional[str] = None
    app: Optional[str] = None  # app の版
    since: Optional[float] = None  # つないだ時刻 (= unix 秒)
    catalog: list[Any]  # 操作の並び (= name / kind / summary / params / timeout_s / foreground)


class GetCalendarEventsResponse(BaseModel):
    """GET /calendar/events response"""
    model_config = ConfigDict(extra="forbid")
    events: list[dict[str, Any]]
    unread_calendars: int  # how many calendars could not be read; their events are not in events


class PostLinkPreviewRequest(BaseModel):
    """POST /link-preview request body"""
    model_config = ConfigDict(extra="forbid")
    url: str  # an http or https URL of the open internet, 2048 characters at most (in the body, so that no log writes it)


class PostLinkPreviewResponse(BaseModel):
    """POST /link-preview response"""
    model_config = ConfigDict(extra="forbid")
    title: Optional[str] = None  # og:title, else <title>; null when the page is not read or names neither
    image: Optional[str] = None  # og:image, else twitter:image, as an absolute URL that passed the same address rules; null otherwise


class PostTiersCloseRequest(BaseModel):
    """POST /tiers/close request body"""
    model_config = ConfigDict(extra="forbid")
    tab: str  # the id or title of the tab placed for the tier
    evidence: str  # operator-door (the screen) or operator-said (a command the operator ordered); the guard's script checks it
    dry_run: Optional[bool] = None  # only look: nothing is changed
    sender: Optional[str] = None  # the tab that asks (its PWA_SID); refused when it is a child tab


class PostTiersCloseResponse(BaseModel):
    """POST /tiers/close response"""
    model_config = ConfigDict(extra="forbid")
    dry_run: bool
    tabs: int  # how many tabs the close takes out of the list (the tier and below, children and forks too)
    hidden: int  # how many rows of the tier's books are hidden
    permanent: int  # how many standing rows are among them
    assigned_elsewhere: list[str]  # `<book>#<number>` of the rows outside the tier that the tier is assigned; they stay shown, only named here
    stops_first: int  # how many claudes run under the folder now; the close stops them first (counted by the guard's look, which does not refuse for them)
    closed_below: int  # how many tiers below this one were closed earlier; their folders go along, and they stay closed when this one is reopened
    lines_naming_old_path: int  # how many lines name the old folder path
    destination: Optional[str] = None  # where the folder goes (from the platform root); null when the move is skipped
    folder_state: str  # where the tier's folder is: present (the guard moves it), archived (in the parent's _archive already) or missing (nowhere)
    move_skipped: bool  # true when the folder is archived or missing: the guard is not asked and the tab and rows close without a move
    mark: Optional[str] = None  # the mark the closed tier is reopened by; null for dry_run
    notice: str  # how the summary tier was told: none_needed, sent, kept, no_receiver or failed


class PostTiersReopenRequest(BaseModel):
    """POST /tiers/reopen request body"""
    model_config = ConfigDict(extra="forbid")
    mark: str  # the mark `tabs tier-closed` shows
    evidence: str  # operator-door or operator-said
    sender: Optional[str] = None  # the tab that asks (its PWA_SID); refused when it is a child tab


class PostTiersReopenResponse(BaseModel):
    """POST /tiers/reopen response"""
    model_config = ConfigDict(extra="forbid")
    mark: str
    tabs: int  # how many tabs were listed again
    rows: int  # how many rows of the books were shown again
    folder_put_back: bool  # false for a tier closed with no folder to move: only its rows and tabs came back
    still_closed_below: int  # how many tiers below it, closed earlier, stay closed (each is reopened by its own mark)


class GetTiersClosedResponse(BaseModel):
    """GET /tiers/closed response"""
    model_config = ConfigDict(extra="forbid")
    closed: list[dict[str, Any]]


CALLER_BY_DOOR: dict[tuple[str, str, str], str] = {
    ("main", "GET", "/sessions"): "both",
    ("main", "GET", "/sessions/overview"): "operator",
    ("main", "POST", "/sessions"): "both",
    ("main", "PATCH", "/sessions/{sid}"): "operator",
    ("main", "POST", "/sessions/{sid}/pin"): "operator",
    ("main", "POST", "/sessions/{sid}/fork"): "operator",
    ("main", "GET", "/sessions/{sid}/child-account"): "agent",
    ("main", "POST", "/sessions/{sid}/account"): "operator",
    ("main", "POST", "/sessions/{sid}/restart"): "operator",
    ("main", "DELETE", "/sessions/{sid}"): "operator",
    ("main", "POST", "/sessions/{sid}/seen"): "operator",
    ("main", "GET", "/agents"): "both",
    ("main", "GET", "/accounts"): "operator",
    ("main", "POST", "/accounts/{account}/continue"): "operator",
    ("main", "GET", "/capacity"): "agent",
    ("main", "GET", "/machine-load"): "operator",
    ("main", "GET", "/tab-status"): "agent",
    ("main", "GET", "/settings"): "operator",
    ("main", "PUT", "/settings"): "operator",
    ("main", "POST", "/tier-accounts"): "agent",
    ("main", "POST", "/settings/tier-accounts/hierarchy"): "operator",
    ("main", "PUT", "/settings/api-sources/{source}"): "operator",
    ("main", "GET", "/extensions"): "operator",
    ("main", "GET", "/file"): "operator",
    ("main", "GET", "/file/raw"): "operator",
    ("main", "POST", "/file/os-open"): "operator",
    ("main", "GET", "/file/resolve"): "operator",
    ("main", "PUT", "/file"): "operator",
    ("main", "GET", "/task-output"): "operator",
    ("main", "GET", "/files/tree"): "operator",
    ("main", "GET", "/favorites"): "operator",
    ("main", "POST", "/favorites"): "operator",
    ("main", "DELETE", "/favorites"): "operator",
    ("main", "GET", "/sessions/{sid}/note"): "operator",
    ("main", "PUT", "/sessions/{sid}/note"): "operator",
    ("main", "GET", "/sessions/{sid}/subagents"): "operator",
    ("main", "GET", "/sessions/{sid}/subagents/stream"): "operator",
    ("main", "GET", "/sessions/{sid}/workflows/{run_id}/agents"): "operator",
    ("main", "GET", "/sessions/{sid}/subagents/{agent_id}/transcript"): "operator",
    ("main", "POST", "/pty/{sid}/send"): "operator",
    ("main", "POST", "/pty/{sid}/send-with-files"): "operator",
    ("main", "PUT", "/ide/windows/{window}/place"): "operator",
    ("main", "GET", "/ide/windows/{window}/actions"): "operator",
    ("main", "DELETE", "/ide/windows/{window}"): "operator",
    ("main", "GET", "/sessions/{sid}/ide"): "agent",
    ("main", "POST", "/sessions/{sid}/ide/actions"): "agent",
    ("main", "POST", "/sessions/{sid}/ide/queries"): "agent",
    ("main", "POST", "/ide/windows/{window}/answers/{id}"): "operator",
    ("main", "GET", "/ide/windows/{window}/talker"): "operator",
    ("main", "POST", "/sessions/{sid}/rollover"): "agent",
    ("main", "GET", "/sessions/{sid}/voice"): "both",
    ("main", "GET", "/sessions/{sid}/voice/engine"): "operator",
    ("main", "POST", "/sessions/{sid}/voice/utterances"): "operator",
    ("main", "POST", "/sessions/{sid}/voice/synthesis"): "operator",
    ("main", "POST", "/sessions/{sid}/voice/reading"): "operator",
    ("main", "POST", "/sessions/{sid}/voice/transcription"): "operator",
    ("main", "POST", "/sessions/{sid}/voice/interruption"): "operator",
    ("main", "GET", "/sessions/{sid}/voice/turn-model"): "operator",
    ("main", "POST", "/sessions/{sid}/voice/conversation"): "operator",
    ("main", "DELETE", "/sessions/{sid}/voice/conversation"): "operator",
    ("main", "POST", "/sessions/{sid}/voice/input"): "operator",
    ("main", "DELETE", "/sessions/{sid}/voice/input"): "operator",
    ("main", "POST", "/sessions/{sid}/voice/call"): "operator",
    ("main", "POST", "/sessions/{sid}/voice/call/volume"): "operator",
    ("main", "PUT", "/sessions/{sid}/voice/call/speech"): "operator",
    ("main", "PATCH", "/sessions/{sid}/voice/call"): "operator",
    ("main", "POST", "/agent-messages"): "agent",
    ("main", "POST", "/sessions/{session_id}/ask"): "agent",
    ("main", "POST", "/tickets"): "agent",
    ("main", "POST", "/tickets/{ticket}/entries"): "agent",
    ("main", "POST", "/tickets/{ticket}/asks"): "agent",
    ("main", "POST", "/tickets/{ticket}/withdraw"): "agent",
    ("main", "POST", "/tickets/{ticket}/answer"): "operator",
    ("main", "POST", "/tickets/{ticket}/overturn"): "operator",
    ("main", "GET", "/tickets/{ticket}/answer"): "operator",
    ("main", "POST", "/tickets/{ticket}/answer/holder"): "operator",
    ("main", "POST", "/tickets/{ticket}/answer/seen"): "operator",
    ("main", "POST", "/tickets/{ticket}/close"): "agent",
    ("main", "POST", "/tickets/{ticket}/pass"): "agent",
    ("main", "GET", "/tickets/held"): "agent",
    ("main", "GET", "/tickets/relocate-stays"): "agent",
    ("main", "GET", "/tickets/{ticket}"): "agent",
    ("main", "GET", "/tickets"): "operator",
    ("main", "POST", "/agent-messages/tickets/{ticket}/entries"): "agent",
    ("main", "POST", "/agent-messages/tickets/{ticket}/close"): "agent",
    ("main", "POST", "/agent-messages/tickets/{ticket}/pass"): "agent",
    ("main", "POST", "/agent-messages/tickets/{ticket}/notify"): "agent",
    ("main", "GET", "/agent-messages/tickets/held"): "agent",
    ("main", "GET", "/agent-messages/tickets/{ticket}"): "agent",
    ("main", "GET", "/agent-messages/tickets"): "agent",
    ("main", "POST", "/agent-messages/remote-runs"): "agent",
    ("main", "GET", "/agent-messages/remote-runs/{run_id}"): "agent",
    ("main", "POST", "/remote-runs/{machine}"): "agent",
    ("main", "GET", "/remote-runs/{machine}/{run_id}"): "agent",
    ("main", "POST", "/agent-messages/peer-update"): "agent",
    ("main", "POST", "/peer-update/{machine}"): "agent",
    ("main", "GET", "/deck/books"): "agent",
    ("main", "GET", "/deck/items"): "agent",
    ("main", "GET", "/deck/items/{book}/{item}"): "agent",
    ("main", "GET", "/deck/items/{book}/{item}/record"): "agent",
    ("main", "GET", "/deck/items/{book}/{item}/totals"): "agent",
    ("main", "GET", "/deck/mine"): "agent",
    ("main", "GET", "/deck/order"): "agent",
    ("main", "GET", "/deck/review"): "agent",
    ("main", "GET", "/deck/marks"): "agent",
    ("main", "POST", "/deck/items"): "agent",
    ("main", "PATCH", "/deck/items/{book}/{item}"): "agent",
    ("main", "POST", "/deck/items/{book}/{item}/submit"): "agent",
    ("main", "POST", "/deck/items/{book}/{item}/review"): "agent",
    ("main", "POST", "/deck/items/{book}/{item}/state"): "agent",
    ("main", "POST", "/deck/items/{book}/{item}/start"): "agent",
    ("main", "POST", "/deck/items/{book}/{item}/actual"): "agent",
    ("main", "POST", "/deck/items/{book}/{item}/work"): "agent",
    ("main", "POST", "/deck/items/{book}/{item}/log"): "agent",
    ("main", "POST", "/deck/items/{book}/{item}/ask"): "agent",
    ("main", "POST", "/deck/items/{book}/{item}/answer"): "agent",
    ("main", "POST", "/deck/items/{book}/reorder"): "agent",
    ("main", "POST", "/deck/proposals/{book}/rows"): "agent",
    ("main", "POST", "/deck/proposals/{book}/changes"): "agent",
    ("main", "POST", "/deck/proposals/{book}/provisional"): "agent",
    ("main", "POST", "/deck/proposals/{book}/{proposal}/withdraw"): "agent",
    ("main", "POST", "/deck/proposals/{book}/{proposal}/decide"): "agent",
    ("main", "POST", "/deck/proposals/{book}/{proposal}/entries/{entry}/confirm"): "agent",
    ("main", "GET", "/deck/proposals"): "agent",
    ("main", "GET", "/deck/proposals/missing-summary-count"): "agent",
    ("main", "POST", "/deck/links"): "agent",
    ("main", "DELETE", "/deck/links/{book}/{link}"): "agent",
    ("main", "POST", "/deck/items/{book}/{item}/labels"): "agent",
    ("main", "DELETE", "/deck/items/{book}/{item}/labels/{name}"): "agent",
    ("main", "GET", "/deck/labels"): "agent",
    ("main", "POST", "/deck/labels/{book}"): "agent",
    ("main", "GET", "/deck/outlook"): "agent",
    ("main", "GET", "/deck/calendar"): "agent",
    ("main", "POST", "/deck/calendar"): "agent",
    ("main", "GET", "/deck/operator/books"): "operator",
    ("main", "GET", "/agent-messages/deck/your-turn"): "operator",
    ("main", "GET", "/agent-messages/deck/items"): "operator",
    ("main", "GET", "/agent-messages/deck/export/{book}"): "operator",
    ("main", "GET", "/deck/merge-map"): "agent",
    ("main", "POST", "/agent-messages/deck/change-notices"): "agent",
    ("main", "POST", "/agent-messages/deck/decide"): "operator",
    ("main", "GET", "/agent-messages/deck/decided/{decision_id}"): "operator",
    ("main", "POST", "/agent-messages/deck/actuals"): "agent",
    ("main", "POST", "/agent-messages/deck/relay"): "operator",
    ("main", "GET", "/agent-messages/deck/relayed/{relay_id}"): "operator",
    ("main", "POST", "/agent-messages/deck/notice"): "agent",
    ("main", "GET", "/agent-messages/deck/notice-sent/{book}/{notice_id}"): "agent",
    ("main", "GET", "/deck/operator/your-turn"): "operator",
    ("main", "GET", "/deck/operator/changes"): "operator",
    ("main", "POST", "/deck/operator/changes/seen"): "operator",
    ("main", "GET", "/deck/operator/items"): "operator",
    ("main", "GET", "/deck/operator/items/{book}/{item}/record"): "operator",
    ("main", "GET", "/deck/operator/items/{book}/{item}/questions"): "operator",
    ("main", "GET", "/deck/operator/items/{book}/{item}/timeline"): "operator",
    ("main", "GET", "/deck/operator/outlook"): "operator",
    ("main", "GET", "/deck/operator/labels"): "operator",
    ("main", "GET", "/deck/operator/view-presets"): "operator",
    ("main", "PUT", "/deck/operator/view-presets"): "operator",
    ("main", "GET", "/deck/operator/calendar"): "operator",
    ("main", "POST", "/deck/operator/answer"): "operator",
    ("main", "POST", "/deck/operator/tabs/{tab}/open"): "operator",
    ("main", "POST", "/deck/operator/items/{book}/{item}/conversation"): "operator",
    ("main", "POST", "/deck/operator/items/{book}/{item}/message"): "operator",
    ("main", "POST", "/deck/operator/proposals/{book}/{proposal}/conversation"): "operator",
    ("main", "POST", "/deck/operator/proposals/{book}/{proposal}/withdraw"): "operator",
    ("main", "POST", "/deck/operator/confirm"): "operator",
    ("main", "POST", "/deck/operator/proposals/{book}/{proposal}/decide"): "operator",
    ("main", "POST", "/deck/operator/proposals/{book}/{proposal}/entries/{entry}/confirm"): "operator",
    ("main", "POST", "/deck/operator/peers/{machine}/decide"): "operator",
    ("main", "POST", "/deck/operator/items"): "operator",
    ("main", "PATCH", "/deck/operator/items/{book}/{item}"): "operator",
    ("main", "POST", "/deck/operator/items/{book}/{item}/review"): "operator",
    ("main", "POST", "/deck/operator/items/{book}/{item}/state"): "operator",
    ("main", "POST", "/deck/operator/links"): "operator",
    ("main", "DELETE", "/deck/operator/links/{book}/{link}"): "operator",
    ("main", "POST", "/deck/operator/items/{book}/reorder"): "operator",
    ("main", "POST", "/agent-messages/relayed"): "agent",
    ("main", "GET", "/agent-messages/tabs"): "agent",
    ("main", "GET", "/agent-messages/peer-said/{message_id}"): "agent",
    ("main", "GET", "/usage-cost"): "agent",
    ("main", "GET", "/agent-messages/usage-cost"): "agent",
    ("main", "GET", "/agent-messages/local-tabs"): "agent",
    ("main", "GET", "/agent-messages/peers"): "agent",
    ("main", "POST", "/pty/{sid}/send-raw-key"): "operator",
    ("main", "POST", "/hooks/event"): "agent",
    ("main", "GET", "/push/vapid-public-key"): "operator",
    ("main", "POST", "/push/subscribe"): "operator",
    ("main", "POST", "/push/unsubscribe"): "operator",
    ("main", "POST", "/notifications/read-all"): "operator",
    ("main", "POST", "/notifications/sync"): "operator",
    ("main", "POST", "/log/sw"): "operator",
    ("main", "GET", "/jsonl/history/{session_id}"): "operator",
    ("main", "GET", "/jsonl/_debug/bindings"): "operator",
    ("main", "GET", "/stream/unified"): "operator",
    ("main", "POST", "/stream/unified/{conn}/control"): "operator",
    ("main", "POST", "/device/ops"): "agent",
    ("main", "POST", "/device/screen"): "operator",
    ("main", "POST", "/device/screen/state"): "operator",
    ("main", "GET", "/device/screen/settings"): "operator",
    ("main", "GET", "/device/screen"): "agent",
    ("main", "GET", "/device/catalog"): "agent",
    ("main", "GET", "/calendar/events"): "operator",
    ("main", "POST", "/link-preview"): "operator",
    ("main", "GET", "/healthz"): "operator",
    ("main", "GET", "/openapi.json"): "operator",
    ("main", "GET", "/docs"): "operator",
    ("main", "GET", "/docs/oauth2-redirect"): "operator",
    ("main", "GET", "/redoc"): "operator",
    ("main", "GET", "/sessions/{sid}/children"): "agent",
    ("main", "POST", "/sessions/{sid}/children"): "agent",
    ("main", "POST", "/sessions/{sid}/children/{child_id}/sleep"): "agent",
    ("main", "POST", "/sessions/{sid}/children/{child_id}/title"): "agent",
    ("main", "GET", "/device/boards"): "both",
    ("main", "GET", "/device/boards/{name}"): "operator",
    ("main", "PUT", "/device/boards/{name}"): "agent",
    ("main", "DELETE", "/device/boards/{name}"): "agent",
    ("main", "GET", "/file/open"): "operator",
    ("main", "GET", "/file/view/{path}"): "operator",
    ("main", "GET", "/task-transcript"): "operator",
    ("main", "POST", "/pty/{sid}/permission/answer"): "operator",
    ("main", "GET", "/page-url"): "agent",
    ("main", "GET", "/backend/restartable"): "operator",
    ("main", "POST", "/backend/restart"): "operator",
    ("main", "POST", "/tier-tabs"): "agent",
    ("main", "POST", "/tiers/close"): "both",
    ("main", "POST", "/tiers/reopen"): "both",
    ("main", "GET", "/tiers/closed"): "both",
    ("main", "GET", "/debug/state"): "operator",
    ("main", "GET", "/debug/metrics"): "operator",
    ("main", "GET", "/debug/healthcheck"): "agent",
    ("main", "POST", "/debug/e2e/seed"): "operator",
    ("main", "POST", "/debug/e2e/working/{sid}"): "operator",
    ("main", "POST", "/debug/e2e/asleep/{sid}"): "operator",
    ("main", "POST", "/debug/e2e/forget-sends"): "operator",
    ("main", "POST", "/debug/e2e/wake-delay"): "operator",
    ("main", "POST", "/debug/e2e/inject-pending-plan/{sid}"): "operator",
    ("main", "POST", "/debug/e2e/inject-pending-permission/{sid}"): "operator",
    ("main", "POST", "/debug/e2e/pty-write/{sid}"): "operator",
    ("main", "GET", "/ext/fixture/"): "operator",
    ("main", "GET", "/ext/fixture-page/"): "operator",
    ("main", "POST", "/ext/fixture-voice/audio_query"): "operator",
    ("main", "POST", "/ext/fixture-voice/synthesis"): "operator",
    ("main", "POST", "/ext/fixture-listen/inference"): "operator",
    ("page", "GET", "/.store/{page}"): "operator",
    ("page", "PUT", "/.store/{page}"): "operator",
    ("page", "GET", "/{path}"): "operator",
}

PROGRAM_HEADER = "x-cpc-program"
PROGRAM_NAMES = ('voice-call', 'vscode')

ALERT_PROGRAMS_BY_DOOR: dict[tuple[str, str, str], tuple[str, ...]] = {
    ("main", "POST", "/pty/{sid}/send"): ('voice-call', 'vscode'),
    ("main", "POST", "/pty/{sid}/send-with-files"): (),
    ("main", "POST", "/tickets/{ticket}/answer"): (),
    ("main", "POST", "/tickets/{ticket}/overturn"): (),
    ("main", "POST", "/deck/operator/answer"): (),
    ("main", "POST", "/deck/operator/proposals/{book}/{proposal}/decide"): (),
    ("main", "POST", "/deck/operator/peers/{machine}/decide"): (),
    ("main", "POST", "/pty/{sid}/send-raw-key"): (),
    ("main", "POST", "/pty/{sid}/permission/answer"): (),
}
