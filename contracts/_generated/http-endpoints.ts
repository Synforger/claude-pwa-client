/** GENERATED FILE — do not edit by hand.
 * Source: contracts/schema/http-endpoints.yaml
 */

export const HTTP_ENDPOINTS_SCHEMA_VERSION = "1.0" as const

/** GET /sessions response[i] */
export interface GetSessionsResponseItem {
  sid: string
  title: string
  agent_id: string
  account_id?: string | null
  notify_mode?: string
  created_at?: string
  /** the tier the tab's agent started in (= its AGENT_TIER), else the tier a tier tab was placed for; null when not known */
  tier?: string | null
  /** the tier a tier tab was placed for (= its new conversations start in it); null for other tabs */
  tier_tab?: string | null
  /** the account the operator chose for the child tabs this tab opens; null = the table of accounts by tier (tier_accounts) decides */
  child_account?: string | null
  /** for a child tab (and a fork of one), the account its parent belonged to when it opened it; another machine is open to the tab only when it is open to this account too. null for every other tab, and for a child opened before this was kept */
  parent_home?: string | null
  /** for a child tab (and a fork of one): its account is the one `tabs new --account` named, so a rewrite of the table of accounts by tier leaves it; false for every other tab, and for a child opened before this was kept */
  account_named?: boolean
  /** the folder of the list this tab goes in (<agent id>/<folder>/...), ahead of its agent's list_folder; null for a tab placed by its agent */
  list_folder?: string | null
  /** where the operator put the tab in the list: true = in the folder Other at the bottom, false = above it; null = no choice, so the screen decides by what the tab is (an API tab and a tab of an agent a program asks are in Other). A tab under a listed parent goes where its parent is */
  list_in_other?: boolean | null
  /** when (epoch seconds) the tab last landed: its turn ended (a warm's turn does not count) or the operator sent to it. The list orders the tabs of a folder by it, newest first; null for a tab that has not landed since this was first kept (the list uses created_at) */
  landed_at?: number | null
  /** the tab's place among the tabs the operator pinned to the top of their folder in the list (0 = the top); null when it is not pinned. Kept in a file of this machine's state folder, so each machine has its own */
  pin?: number | null
  /** the key the screen gives the folder the tab is pinned in; null when it is not pinned. The pin counts only while the list shows the tab in that folder */
  pin_folder?: string | null
  /** true while the tab's claude is put to sleep (= it starts again in the same conversation when the tab is opened or written to) */
  asleep?: boolean
  /** for a sleeping tab, the account it runs on once it is woken (= what the account fallback decides when it wakes it, which can differ from account_id); null for a tab that is awake */
  account_on_wake?: string | null
  /** api = a tab with no Claude Code whose conversation a program outside the client writes to a record file and the client only shows (id api_<name>, account_id = its wallet, tier null, never asleep). A Claude tab's row has no kind */
  kind?: "api"
  /** API tabs only: how much of the context the conversation holds. A tab of api_tabs counts it from its record (= input_tokens + cache_read_input_tokens + cache_creation_input_tokens of the last answer that carries a usage); a tab an api_tab_sources file lists has the amount its program wrote (0 right after the program rolled the conversation over). null when there is none, never 0 for none */
  context_tokens?: number | null
  /** API tabs only: the size of the context window the tab's program says (api_tab_sources); null for a tab of api_tabs, or when the program says none */
  context_window?: number | null
}

export type GetSessionsResponse = GetSessionsResponseItem[]

/** GET /sessions/overview response */
export type GetSessionsOverviewResponse = Record<string, unknown>

/** POST /sessions request body */
export interface PostSessionsRequest {
  agent_id: string
  title?: string
  account_id?: string | null
  /** the folder of the list the tab goes in (<agent id>/<folder>/...); none = placed by its agent */
  list_folder?: string | null
}

/** POST /sessions response */
export interface PostSessionsResponse {
  sid: string
}

/** PATCH /sessions/{sid} request body */
export interface PatchSessionsSidRequest {
  title?: string
  /** always / mentions / never */
  notify_mode?: string
  account_pinned?: boolean
  /** the account the child tabs this tab opens start on; null = follow the table of accounts by tier. Unlike the other fields, null is a value: leave the field out to leave it as it is */
  child_account?: string | null
  /** the folder of the list the tab goes in (<agent id>/<folder>/...); null or empty = placed by its agent again */
  list_folder?: string | null
  /** true = put the tab in the list's folder Other, false = above it */
  list_in_other?: boolean
}

/** POST /sessions/{sid}/pin request body */
export interface PostSessionsSidPinRequest {
  /** pin = to the top of the folder's pins (off the folder it was pinned in); up / down = one place; unpin = off */
  action: "pin" | "up" | "down" | "unpin"
  /** the key the screen gives the list folder (the folders' names joined by /); the folder holding every tab when the list has one agent has the empty key */
  folder: string
}

/** POST /sessions/{sid}/pin response */
export interface PostSessionsSidPinResponse {
  ok: boolean
  pin?: number | null
  pin_folder?: string | null
}

/** POST /sessions/{sid}/fork request body */
export interface PostSessionsSidForkRequest {
  /** 分岐起点 */
  from_uuid: string
}

/** POST /sessions/{sid}/fork response */
export interface PostSessionsSidForkResponse {
  /** 新 session id */
  sid: string
}

/** GET /sessions/{sid}/child-account response */
export interface GetSessionsSidChildAccountResponse {
  /** the account the child would run on. null when nothing names one and no account is the default one */
  account?: string | null
  /** the account the child would belong to: `account` of the request, else the parent's choice for its children, else the table of accounts by tier, else the default account. null when none of them names one */
  home?: string | null
  /** whether the child would be pinned to the account it belongs to */
  pinned: boolean
  /** one line when the tier forces an account on its children (`only.child` of the table of accounts by tier) and that took the place of the account the request named or the parent chose; null otherwise */
  override?: string | null
}

/** POST /sessions/{sid}/account request body */
export interface PostSessionsSidAccountRequest {
  /** 移し先 account */
  account_id: string
}

/** POST /sessions/{sid}/account response */
export interface PostSessionsSidAccountResponse {
  id: string
  account_id: string
}

/** POST /sessions/{sid}/restart response */
export interface PostSessionsSidRestartResponse {
  ok: boolean
  reason?: string
}

/** GET /agents response[i] */
export interface GetAgentsResponseItem {
  id: string
  display_name: string
  list_folder?: string
  offered_for_new_tab?: boolean
  asked_by_program?: boolean
}

export type GetAgentsResponse = GetAgentsResponseItem[]

/** GET /accounts response[i] */
export interface GetAccountsResponseItem {
  id: string
  display_name: string
  /** account_id 未設定の session と等価な account (= env に CLAUDE_CONFIG_DIR を持たない最初のもの) */
  is_default: boolean
  /** 同じ口座でログインしている別の欄の id (= 各欄の .claude.json の oauthAccount が同じ)。 無ければ空 */
  same_login_as: string[]
}

export type GetAccountsResponse = GetAccountsResponseItem[]

/** POST /accounts/{account}/continue response */
export interface PostAccountsAccountContinueResponse {
  /** 続けたタブの id */
  continued: string[]
  /** 連絡が届かず、 印が残ったタブの id */
  failed: string[]
}

/** GET /capacity response */
export interface GetCapacityResponse {
  /** this machine's name (= machine_name of the settings, else the host name) */
  machine: string
  /** the child tabs one tab may hold at once. null = no limit */
  child_sessions_max?: number | null
  /** the child tabs the asking tab holds now. null when no session was given */
  children_of_caller?: number | null
  /** total / with_claude (a claude runs in the pane) / asleep (the sleep patrol stopped it and no claude runs) / without_claude (neither) / children */
  tabs: Record<string, unknown>
  /** the physical footprint of each running claude in megabytes (= what `footprint <pid>` prints): count / median / min / max / total. null when none could be read */
  claude_mb?: Record<string, unknown> | null
  /** total_mb / available_mb (what a new program gets without swapping) / pressure_level (the operating system's: 1 normal, 2 warning, 4 critical, or null) / swap_used_mb */
  memory: Record<string, unknown>
  /** available_mb divided by the median footprint, rounded down. null without a footprint */
  claudes_fitting_available?: number | null
  accounts: ({
      id: string
      /** five_hour_pct / five_hour_resets_at / seven_day_pct / seven_day_resets_at (epoch seconds). null when no usage line was written for the account; a window the plan does not have (the 5 hours of a plan with the week alone) has null fields */
      usage?: Record<string, unknown> | null
      /** the tabs on this account whose claude runs */
      tabs_with_claude: number
    })[]
  /** the accounts that are logged in to one login (= the oauthAccount of their .claude.json is the same), one list of account ids per login. Empty when none */
  same_login: string[][]
  /** the automatic compactions that ran in a tab with a rollover setting before its close, in the last 7 days, newest first (= backend/rollover/compact_first.py). Empty when none */
  compacted_first: ({
      /** when the compaction ran (ISO 8601) */
      at: string
      /** the tab */
      session: string
      /** the compaction mark in the record */
      uuid: string
      /** the context before the compaction, null when the record did not say */
      pre_tokens?: number | null
      /** the tab's working.context_pct then */
      line_pct?: number | null
      /** the asks to close the tab had then */
      asks: number
    })[]
}

/** GET /machine-load response */
export interface GetMachineLoadResponse {
  /** under / narrow (the machine's CPU, tab_load plus outside_load, is over the line: one heavy run at a time) / stop (the tabs' own load or the memory pressure is over the line: no new heavy run) / unknown (the file is missing, cannot be read or is older than stale_minutes; then no other key is answered) */
  state: string
  /** when the watch measured (ISO 8601 with its offset) */
  at?: string
  /** the machine's cores */
  cores?: number
  /** the load line in cores of CPU, cores times the settings' tab_ratio. null when the file holds no core count */
  line?: number | null
  /** the 1-minute load average, shown only: no state is decided from it */
  load1?: number
  /** the 5-minute load average */
  load5?: number
  /** the 15-minute load average */
  load15?: number
  /** the operating system's memory pressure: 1 normal, 2 warning, 4 critical, or null */
  pressure?: number | null
  /** the CPU% of the bundles outside the tabs divided by 100 */
  outside_load?: number
  /** the tabs' own CPU in cores: the CPU% of all processes divided by 100, minus outside_load, never under 0 */
  tab_load?: number
  /** the tabs' heavy bundles that run now */
  tab_heavy_bundles?: number
  /** the heaviest bundles, by CPU% first, at most 10 */
  top?: ({
      /** true for a bundle no tab owns */
      outside?: boolean
      /** the owning tab's name, or the program's name outside the tabs */
      name?: string | null
      tier?: string | null
      /** the owning tab's id */
      tab?: string | null
      /** the owning tab's parent tab, when it is a child */
      parent?: string | null
      cwd?: string | null
      /** the head of the command */
      command?: string | null
      processes?: number
      cpu_percent?: number
      /** the bundle's resident memory in megabytes */
      rss_mb?: number
      /** the age of the bundle's oldest process */
      age_seconds?: number | null
      orphaned?: boolean | null
    })[]
}

/** GET /tab-status response */
export interface GetTabStatusResponse {
  /** count / oldest_activity_sec (the longest any child's conversation has done nothing, null without a record) / tokens (input, cache write, cache read and output tokens of the conversations the client keeps for the children, sub-agents included, each answer once; null without a record) / without_record (the children with no conversation record, left out of the two figures) */
  children: Record<string, unknown>
}

/** GET /settings response */
export interface GetSettingsResponse {
  accounts: ({
      id: string
      display_name: string
      is_default?: boolean
      /** five_hour_pct / five_hour_resets_at / seven_day_pct / seven_day_resets_at。 使用率の行が無い口座は null。 プランに無い枠 (= 5 時間) の欄は null */
      usage?: Record<string, unknown> | null
      /** fallback = タブを逃げ先へ移す / hold = 区切りで止める / none */
      mode: string
      /** to / to_display_name / at_pct / ahead_pct (先回りの幅、 0 = 先回りしない) / seven_day_at_pct / seven_day_today_pct */
      fallback?: Record<string, unknown> | null
      /** five_hour_at_pct (5 時間の線、 無ければ null) / seven_day_at_pct (曜日 → 線) / today_pct (今日の 7 日の線、 無ければ null) */
      hold?: Record<string, unknown> | null
      held_count: number
      /** その口座で動くタブの数 (total / running = 眠っていない / pinned = 固定 / held = 線で止まっている) */
      tabs: Record<string, unknown>
      /** 止まったタブが在り、 使用率が今日の線を下回っている (= 続けられる) */
      can_continue: boolean
      pinned_tabs: ({
          id?: string
          title?: string
        })[]
    })[]
  agents: ({
      id: string
      display_name: string
      sleep_minutes?: number | null
      /** メモリの逼迫の間に眠らせるまでの分数。 null = 早く眠らせない */
      sleep_pressure_minutes?: number | null
      /** working_context_pct (書いていなければ null) */
      rollover: Record<string, unknown>
      /** minutes / times / min_context_pct (黙ったタブの温め。 書いていなければ null) */
      warm: Record<string, unknown>
    })[]
  /** 1 つのタブが同時に持てる子のタブの数。 null = 上限なし */
  child_sessions_max?: number | null
  /** 子のタブの消費の線 (= 口座の 7 日枠の %)。 子がこの線とその倍々を越えるたびに親へ 1 通知らせる。 書かない時は 1、 0 は見ない */
  child_usage_line_pct: number
  /** the table of accounts by tier as the client uses it, in the shape PUT /settings takes. No path of a tier is in it */
  tier_accounts: {
    /** parent (account id, or null while the tabs of a tier without a row stay on the account they have) / child (the account their children start on) / only ({ parent?, child? }, {} for none) / resolved ({ parent, child }: what it gives with `only` applied) */
    default: Record<string, unknown>
    /** mark → { label, hierarchy, parent, child, only, resolved }. The mark of a tier is the first 12 hex digits of the sha256 of its path; a row covers its tier and the tiers in its folder. `parent` and `child` are the values the row gives when it has no `only`; `only` is { parent?, child? } (an account id each, {} for none), which makes every tab of the tier (every child it opens) belong to that account and keeps them from a fallback; `resolved` is { parent, child }, what the row gives with `only` applied */
    tiers: Record<string, unknown>
    /** tab id → the mark of its tier, for each tab (not a child) the table speaks for. The screen offers a tier by a tab in it (its name is in GET /sessions) and writes the row under the mark. Read only */
    tab_marks: Record<string, unknown>
    /** tab id → { child_forced, unpin_to, pin_to }, for each tab the table speaks for (a child too): the account its tier forces on the children it opens (`only.child`, null for none), and the account the tab would belong to if its pin were taken off (null when the table leaves it where it is), and pin_to: the account a pin would send it back to (the account it belongs to, when it is not pinned and runs on another; else null). Read only */
    tab_accounts: Record<string, unknown>
  }
  notification_title: string
  /** version / backend_started_at / loop_stall ({ stood_still_sec, back_at } か null) */
  machine: Record<string, unknown>
  /** weekdays / line_pct_min / line_pct_max / ahead_pct_min / ahead_pct_max / context_pct_min / context_pct_max / minutes_min / warm_minutes_max */
  limits: Record<string, unknown>
  /** the API wallets (= the setting api_accounts), read-only. They are not accounts: tabs are never moved to one, stopped by one or continued on one */
  api_accounts?: ({
      id: string
      display_name: string
      /** this month's spend (= month / spent / limit / currency / updated_at); null when the spend file is missing, unreadable or of another month (never 0) */
      spend?: Record<string, unknown> | null
    })[]
  /** the programs that list API tabs (= the setting api_tab_sources) with the settings each lets the screen change, in the order of the setting */
  api_sources?: ({
      /** the source's name in api_tab_sources */
      id: string
      /** the fields the program declared (settings_fields of its tab list file): key / label / unit (or null) / min / max / step (or null) / default. Empty when the source declares no settings file */
      fields: unknown[]
      /** key → the value now: the settings file's own when it is a number, else the field's default */
      values: Record<string, unknown>
      /** why the source offers nothing to change (null when it does): no settings file declared / no field declared by the program yet / a settings file the screen cannot read */
      problem?: "no_settings" | "no_fields" | "settings_unreadable" | null
      /** with settings_unreadable: why the file cannot be read */
      reason?: string | null
      /** why the tab list file could not be read the last time it changed (the tabs it listed last are shown); null when it was read or is missing */
      tabs_unreadable?: string | null
    })[]
}

/** PUT /settings request body */
export type PutSettingsRequest = Record<string, unknown>

/** PUT /settings response */
export type PutSettingsResponse = Record<string, unknown>

/** POST /tier-accounts request body */
export interface PostTierAccountsRequest {
  /** a tab's id or title */
  tab?: string
  default?: boolean
  /** with tab + label + parent + child: write the row as a hierarchy */
  hierarchy?: boolean
  remove?: boolean
  /** the name the settings screen shows the row by */
  label?: string
  /** account id of the tabs of the tier */
  parent?: string
  /** account id their child tabs start on */
  child?: string
  /** an account id: the tab of the tier (and the tiers in its folder) belongs to it whatever parent says, and is never moved off it to a fallback; `none` takes it off; left out, it stays as the row has it */
  only_parent?: string
  /** the same for the child tabs: they start on it whatever `tabs new --account` and the parent's own choice say */
  only_child?: string
}

/** POST /tier-accounts response */
export interface PostTierAccountsResponse {
  default: boolean
  /** true when the row was written as a hierarchy */
  hierarchy: boolean
  /** true when there was a row and it was removed */
  removed: boolean
  /** how many rows of single tiers a hierarchy or the default write removed (0 for the other forms) */
  removed_rows: number
  label?: string | null
  parent?: string | null
  child?: string | null
  /** the `only` the row has after the write ({ parent?, child? }, {} for none) */
  only: Record<string, unknown>
  /** { parent, child }: what the row gives with `only` applied; null for a removal */
  resolved?: Record<string, unknown> | null
  /** rewritten / unchanged / pinned / kept / busy, as tier_accounts_applied of PUT /settings */
  applied: Record<string, unknown>
}

/** POST /settings/tier-accounts/hierarchy request body */
export interface PostSettingsTierAccountsHierarchyRequest {
  /** the mark of the hierarchy's row, or `default` */
  hierarchy: string
  /** account id of the tabs of the tiers in the hierarchy */
  parent: string
  /** account id their child tabs start on */
  child: string
  /** the name of the row; needed when the mark has no row yet, else it renames the row */
  label?: string
  /** { parent?, child? }: an account id sets that side of `only` of the row, null takes it off, a side left out stays as the row has it. The screen sends both sides every time */
  only?: Record<string, unknown>
}

/** POST /settings/tier-accounts/hierarchy response */
export interface PostSettingsTierAccountsHierarchyResponse {
  /** the mark or `default`, as sent */
  hierarchy: string
  label?: string | null
  parent: string
  child: string
  /** how many rows of single tiers were removed */
  removed_rows: number
  /** the `only` the row has after the write ({ parent?, child? }, {} for none) */
  only: Record<string, unknown>
  /** { parent, child }: what the row gives with `only` applied */
  resolved?: Record<string, unknown> | null
  /** rewritten / unchanged / pinned / kept / busy, as tier_accounts_applied of PUT /settings */
  applied: Record<string, unknown>
}

/** PUT /settings/api-sources/{source} request body */
export interface PutSettingsApiSourcesSourceRequest {
  /** key → number, for the keys to change only */
  values: Record<string, unknown>
}

/** PUT /settings/api-sources/{source} response */
export type PutSettingsApiSourcesSourceResponse = Record<string, unknown>

/** GET /extensions response[i] */
export interface GetExtensionsResponseItem {
  /** ^[a-z0-9][a-z0-9-]{0,31}$ */
  id: string
  /** 一覧の名前と iframe の title (= 未指定なら id) */
  title: string
  /** 🧩 の一覧で名前の前に出す文字 (= 未指定なら 🧩) */
  icon: string
  /** /ext/<id>/ (= id から導出、 config には書かない) */
  path: string
  /** 拡張を client と別の origin で配る https の port。 画面は自分の hostname のこの port の path を開く (= config に無ければ key ごと無い) */
  https_port?: number
  /** 画面を loopback の address で開いている時に https_port の代わりに開く URL (= config の urls.local。 無ければ key ごと無い) */
  local_url?: string
  /** 開き方。 band = チャットの上の帯、 page = 入力欄の上を全部使う頁 (= 未指定なら band) */
  view: "band" | "page"
  /** 枠に拡張の置き場の代わりに出す URL (= config の urls.default。 無ければ key ごと無い) */
  url?: string
  /** タブの id → そのタブの段の URL (= urls.tiers の行が当たるタブだけが並ぶ)。 urls.tiers を持つ拡張だけにある key */
  tab_urls?: Record<string, unknown>
}

export type GetExtensionsResponse = GetExtensionsResponseItem[]

/** GET /file response */
export interface GetFileResponse {
  path: string
  content: string
}

/** POST /file/os-open request body */
export interface PostFileOsOpenRequest {
  /** 押された path (= ~/... も可) */
  path: string
}

/** POST /file/os-open response */
export interface PostFileOsOpenResponse {
  /** OS に渡したか。 Markdown・HTML・無い path・Mac でない時は false で、 画面は今までどおり開く */
  opened: boolean
}

/** GET /file/resolve response */
export interface GetFileResolveResponse {
  /** 実物の絶対 path。 どの folder にも無ければ null で、 画面は書かれた文字のままにする */
  path?: string | null
}

/** PUT /file request body */
export interface PutFileRequest {
  path: string
  content: string
}

/** PUT /file response */
export interface PutFileResponse {
  ok: boolean
}

/** GET /task-output response */
export interface GetTaskOutputResponse {
  path: string
  content: string
}

/** GET /files/tree response */
export interface GetFilesTreeResponse {
  path?: string
  entries?: ({
      name: string
      path: string
      is_dir: boolean
    })[]
}

/** GET /favorites response */
export interface GetFavoritesResponse {
  favorites: ({
      /** 絶対 path */
      path: string
      /** path の末尾の名前 */
      name: string
      is_dir: boolean
    })[]
}

/** POST /favorites request body */
export interface PostFavoritesRequest {
  /** 絶対 path or `~/...` */
  path: string
}

/** POST /favorites response */
export interface PostFavoritesResponse {
  favorites: ({
      path: string
      name: string
      is_dir: boolean
    })[]
}

/** DELETE /favorites response */
export interface DeleteFavoritesResponse {
  favorites: ({
      path: string
      name: string
      is_dir: boolean
    })[]
}

/** GET /sessions/{sid}/note response */
export interface GetSessionsSidNoteResponse {
  /** メモの file の絶対 path (= エージェントには PWA_NOTE で渡る物)。 タブの階層が決まっていてその folder が無い時は null */
  path?: string | null
  content: string
  /** そのタブのトップページ (= メモの隣の index.html) の絶対 path。 まだ無ければ null */
  page?: string | null
}

/** PUT /sessions/{sid}/note request body */
export interface PutSessionsSidNoteRequest {
  content: string
}

/** PUT /sessions/{sid}/note response */
export interface PutSessionsSidNoteResponse {
  path: string
  content: string
}

/** GET /sessions/{sid}/subagents response */
export interface GetSessionsSidSubagentsResponse {
  subagents?: unknown[]
  workflows?: unknown[]
}

/** GET /sessions/{sid}/workflows/{run_id}/agents response */
export interface GetSessionsSidWorkflowsRunIdAgentsResponse {
  agents?: unknown[]
}

/** GET /sessions/{sid}/subagents/{agent_id}/transcript response */
export interface GetSessionsSidSubagentsAgentIdTranscriptResponse {
  lines?: string[]
}

/** POST /pty/{sid}/send request body */
export interface PostPtySidSendRequest {
  text?: string
  /** send-keys 経由の特殊キー名 */
  key?: string
  /** 末尾 Enter 送信 */
  enter?: boolean
  /** the id of the VS Code window the screen runs in (= the side panel of the editor extension); left out by every other screen */
  ide_window?: string
  /** how the words were put in by voice: conversation = a spoken turn of a voice conversation (a running turn is stopped), input = a draft filled by voice; left out for typed words */
  voice?: "conversation" | "input"
}

/** POST /pty/{sid}/send response */
export interface PostPtySidSendResponse {
  ok: boolean
  delivered?: boolean
  incomplete?: boolean
  /** only in the answer of a send that carried ide_window: the line that was added to the end of the text, null when none was */
  ide_line?: string | null
}

/** POST /pty/{sid}/send-with-files request body */
export type PostPtySidSendWithFilesRequest = Record<string, unknown>

/** POST /pty/{sid}/send-with-files response */
export interface PostPtySidSendWithFilesResponse {
  ok: boolean
  saved_files?: string[]
  /** only in the answer of a send that carried ide_window: the line that was added after the attachments, null when none was */
  ide_line?: string | null
}

/** PUT /ide/windows/{window}/place request body */
export interface PutIdeWindowsWindowPlaceRequest {
  /** the window's name (= its workspace folder's name) */
  name: string
  /** the absolute path of the workspace folder, empty when no folder is open */
  folder: string
  /** the absolute path of the file shown, null when the window shows no file (no editor, an untitled one, a diff) */
  file?: string | null
  /** {start, end}: the selected lines, counted from 1 */
  selection?: Record<string, unknown> | null
  /** {start, end}: the lines on screen, counted from 1 */
  visible?: Record<string, unknown> | null
  /** true when file is the source of the Markdown preview in front (then selection and visible are null); left out by an extension older than the preview, which counts as false */
  preview?: boolean
  /** the protocol of the extension (2 for the second version). Left out by the first version, which counts as 1: it gets only open, mark and clear, in their flat frames, and every other hand is refused 409 ide_extension_old */
  protocol?: number
  /** {kind, message}: the last hand the window could not carry out. Left out until there is one */
  last_error?: Record<string, unknown> | null
}

/** PUT /ide/windows/{window}/place response */
export interface PutIdeWindowsWindowPlaceResponse {
  ok: boolean
}

/** DELETE /ide/windows/{window} response */
export interface DeleteIdeWindowsWindowResponse {
  ok: boolean
}

/** GET /sessions/{sid}/ide response */
export interface GetSessionsSidIdeResponse {
  window: string
  name: string
  folder: string
  file?: string | null
  /** {start, end} */
  selection?: Record<string, unknown> | null
  /** {start, end} */
  visible?: Record<string, unknown> | null
  /** true when file is the source of a Markdown preview in front */
  preview?: boolean
  /** when (epoch seconds) the window last said its place; null when it has not yet */
  at?: number | null
  /** {kind, message}: the last hand the window could not carry out; left out until there is one */
  last_error?: Record<string, unknown> | null
}

/** POST /sessions/{sid}/ide/actions request body */
export interface PostSessionsSidIdeActionsRequest {
  /** the kind of an action row of the table of hands (backend/ide/hands/hand_table.py): open, mark and clear in the first version; diff, note, note-clear, decorate, tour and notify since the second */
  kind: string
  /** the args of that row, checked against its model: open {file, start, end?}, mark {file, start, end, color?}, clear {file}, diff {file, proposal, title?}, note {file, line, text}, note-clear {file?}. file is an absolute path; lines count from 1; color is info | warn | ok (info when left out); proposal is the whole text the window shows beside the file (it is never written to the file), title is the name of the diff (the file's name and "(proposal)" when left out). The window gets a note with two fields more: id (the place of the note, <file>:<line>, shortened to 12 characters of its sha256, so that a note at the same place replaces the one there) and tab (the tab that wrote it, which the backend adds and the tab cannot write); decorate {files: [{file, badge (1 to 2 code points), tooltip?}]} (replaces the set), tour {title, steps: [{file, line, text}]} (replaces the tour, no steps takes it away), notify {text, level?: info | warn | error} (info when left out) */
  args?: Record<string, unknown>
}

/** POST /sessions/{sid}/ide/actions response */
export interface PostSessionsSidIdeActionsResponse {
  ok: boolean
}

/** POST /sessions/{sid}/ide/queries request body */
export interface PostSessionsSidIdeQueriesRequest {
  /** the kind of a query row of the table of hands: definition, references, implementation, type-definition, calls, symbols, problems and pick */
  kind: string
  /** the args of that row, checked as POST /sessions/{sid}/ide/actions does: definition, references, implementation and type-definition {file, line, column?}; calls {file, line, column?, direction: in | out}; symbols and problems {file}. file is an absolute path; line and column count from 1 (the column is in UTF-16 units, the first character that is not a space when left out); pick {title, options: [string] (1 to 50), multi?} answers {picked: [string]} or {picked: null} when the operator closed the list, and waits 100 seconds for the operator */
  args?: Record<string, unknown>
}

/** POST /sessions/{sid}/ide/queries response */
export interface PostSessionsSidIdeQueriesResponse {
  /** what the window answered, a JSON value of the row's shape: {locations: [{file, start, end}], dropped} for definition, references, implementation and type-definition (500 at most); {calls: [{name, file, start, end}], dropped} for calls (the first item of the place, one step, 500 at most); {symbols: [{name, kind, start, end, parent}]} for symbols (1000 at most, kind is the name of the editor's SymbolKind, parent the name of the enclosing symbol or null); {problems: [{start, end, severity, message, source}]} for problems (500 at most, severity is error | warning | info | hint, message cut at 300 characters). Lines count from 1 and end is the last line included; dropped counts what the window found and left out (more than the cap, not a file on disk) */
  result: unknown
}

/** POST /ide/windows/{window}/answers/{id} request body */
export interface PostIdeWindowsWindowAnswersIdRequest {
  /** what the window found, a JSON value; sent without error */
  result?: unknown
  /** sent instead of result: unsupported = this extension does not take the kind, failed = it took it and could not carry it out */
  error?: "unsupported" | "failed"
  /** with error: what VS Code said */
  message?: string
}

/** POST /ide/windows/{window}/answers/{id} response */
export interface PostIdeWindowsWindowAnswersIdResponse {
  ok: boolean
}

/** GET /ide/windows/{window}/talker response */
export interface GetIdeWindowsWindowTalkerResponse {
  /** the tab's id, null when the window talks to no tab */
  sid?: string | null
  /** the tab's name; left out when sid is null */
  name?: string
}

/** POST /sessions/{sid}/rollover request body */
export type PostSessionsSidRolloverRequest = Record<string, unknown>

/** POST /sessions/{sid}/rollover response */
export interface PostSessionsSidRolloverResponse {
  rolling: boolean
}

/** GET /sessions/{sid}/voice response */
export interface GetSessionsSidVoiceResponse {
  enabled: boolean
  /** 返事を声にするか (= 合成を持つか。 聞き取りだけの設定と、 声を持たないタブは false) */
  speaks: boolean
  /** 言い方の印の名前 (= 設定に書いた順。 最後に予約の印 mute。 声を持たない / 返事を声にしないタブは空) */
  marks: string[]
  /** 印の無い文の印 (= 印を 1 つも持たなければ空文字) */
  default: string
  /** 人の声を聞き取るか (= 設定に voice.listen が在るか) */
  listen: boolean
  /** 言い終えを判定する model を持つか (= 設定に voice.listen.turn が在るか) */
  turn: boolean
  /** 会話の間の取り方 (= 設定と調整の file の値、 書いていない項目は既定。 声を持たなければ null) */
  conversation?: {
    /** 声が途切れてから、 言い終えたかの判定に入るまでの無音 (ミリ秒) */
    pause_ms: number
    /** 言い終えていない時に、 送るまで待つ無音 (ミリ秒。 声が途切れた時から) */
    wait_ms: number
    /** 言い終えた発話を送る前に待つ時間 (ミリ秒)。 この間に話し始めたら続きとつなげる。 0 なら待たない */
    resume_ms: number
    /** 聞き取った文がこれで終わる時は、 wait_ms まで待つ */
    unfinished_endings: string[]
    /** 返事が鳴っている間も聞き、 話し始めたら返事を止めるか */
    interrupt: boolean
  } | null
  /** 調整の file (= voice.tuning) を使えない理由 (= 使えている / 書いていなければ空文字) */
  tuning_error: string
}

/** GET /sessions/{sid}/voice/engine response */
export interface GetSessionsSidVoiceEngineResponse {
  /** ready = 繋がる / waking = 起こしている途中 / asleep = 繋がらない・止めている途中 / failed = 起こすのに失敗し、 次に試すまでの間。 使う時だけ起こす engine でなければ null */
  engine?: "ready" | "waking" | "asleep" | "failed" | null
}

/** POST /sessions/{sid}/voice/utterances request body */
export interface PostSessionsSidVoiceUtterancesRequest {
  /** agent の返事の文 (= markdown のまま) */
  text: string
}

/** POST /sessions/{sid}/voice/utterances response */
export interface PostSessionsSidVoiceUtterancesResponse {
  utterances: ({
      /** その文の言い方の印 (= 文頭に印が無ければ既定の印) */
      mark: string
      text: string
      /** 印に添えた値 (= engine の問い合わせの値の名前 → 数。 添えていなければ空) */
      values: Record<string, number>
    })[]
}

/** POST /sessions/{sid}/voice/synthesis request body */
export interface PostSessionsSidVoiceSynthesisRequest {
  /** 声にする 1 文 (= utterances が返した文) */
  text: string
  /** 言い方の印 (= 省けば既定の印) */
  mark?: string
  /** 印に添えた値 (= utterances が返した values。 省略可) */
  values?: Record<string, number>
}

/** POST /sessions/{sid}/voice/reading request body */
export interface PostSessionsSidVoiceReadingRequest {
  /** 読みにする文 */
  text: string
}

/** POST /sessions/{sid}/voice/reading response */
export interface PostSessionsSidVoiceReadingResponse {
  /** 拍のカナをつなげた物 (= 間の無音は含めない) */
  reading: string
}

/** POST /sessions/{sid}/voice/transcription request body */
export type PostSessionsSidVoiceTranscriptionRequest = Record<string, unknown>

/** POST /sessions/{sid}/voice/transcription response */
export interface PostSessionsSidVoiceTranscriptionResponse {
  /** 聞き取った文 (= 1 行。 声が聞き取れなければ空文字) */
  text: string
}

/** POST /sessions/{sid}/voice/interruption response */
export interface PostSessionsSidVoiceInterruptionResponse {
  /** 止めたか (= turn の実行中でなければ false で、 何もしない) */
  stopped: boolean
}

/** POST /sessions/{sid}/voice/conversation request body */
export interface PostSessionsSidVoiceConversationRequest {
  /** 画面が名乗る名前 (= 英数字と - _ の 64 文字まで。 画面を読み込むたびに作る) */
  client: string
}

/** POST /sessions/{sid}/voice/conversation response */
export interface PostSessionsSidVoiceConversationResponse {
  client: string
}

/** DELETE /sessions/{sid}/voice/conversation request body */
export interface DeleteSessionsSidVoiceConversationRequest {
  /** 会話を開いた時に名乗った名前 */
  client: string
}

/** DELETE /sessions/{sid}/voice/conversation response */
export interface DeleteSessionsSidVoiceConversationResponse {
  /** 閉じたか (= 別の画面が持っていれば false で、 そのまま) */
  closed: boolean
}

/** POST /sessions/{sid}/voice/input request body */
export interface PostSessionsSidVoiceInputRequest {
  /** 画面が名乗る名前 (= 英数字と - _ の 64 文字まで) */
  client: string
  /** 聞き続ける確かめ (= 裏から戻った画面が送る。 聞く画面を取り返さない) */
  resume?: boolean
}

/** POST /sessions/{sid}/voice/input response */
export interface PostSessionsSidVoiceInputResponse {
  client: string
}

/** DELETE /sessions/{sid}/voice/input request body */
export interface DeleteSessionsSidVoiceInputRequest {
  /** 聞き始めた時に名乗った名前 */
  client: string
}

/** DELETE /sessions/{sid}/voice/input response */
export interface DeleteSessionsSidVoiceInputResponse {
  /** 空けたか (= 別の画面が聞いていれば false で、 そのまま) */
  closed: boolean
}

/** POST /sessions/{sid}/voice/call request body */
export interface PostSessionsSidVoiceCallRequest {
  sdp: string
  type: string
  pc_id?: string
  restart_pc?: boolean
}

/** POST /sessions/{sid}/voice/call response */
export interface PostSessionsSidVoiceCallResponse {
  sdp: string
  type: string
  pc_id: string
}

/** POST /sessions/{sid}/voice/call/volume request body */
export interface PostSessionsSidVoiceCallVolumeRequest {
  /** 0 〜 2 (= 1 で engine の音のまま) */
  volume: number
}

/** POST /sessions/{sid}/voice/call/volume response */
export interface PostSessionsSidVoiceCallVolumeResponse {
  /** 倍率を伝えた通話の数 (= 通話が無ければ 0) */
  calls: number
}

/** PUT /sessions/{sid}/voice/call/speech request body */
export interface PutSessionsSidVoiceCallSpeechRequest {
  /** 返事の声が点いているか */
  on: boolean
}

/** PUT /sessions/{sid}/voice/call/speech response */
export interface PutSessionsSidVoiceCallSpeechResponse {
  ok: boolean
}

/** PATCH /sessions/{sid}/voice/call request body */
export interface PatchSessionsSidVoiceCallRequest {
  pc_id: string
  candidates: (Record<string, unknown>)[]
}

/** PATCH /sessions/{sid}/voice/call response */
export interface PatchSessionsSidVoiceCallResponse {
  status: string
}

/** POST /agent-messages request body */
export type PostAgentMessagesRequest = Record<string, unknown>

/** POST /agent-messages response */
export interface PostAgentMessagesResponse {
  ok: boolean
  delivered?: boolean
  /** 届け先のタブの id (= 別の機械のタブは <相手の名前>:<id>) */
  to: string
  /** 送り主のタブで人が打った発話を封筒に入れたか */
  operator_said: boolean
  /** 宛先が口座の止める線で止まっていて動ける口座が無いので、 起こさずに預かったか (= 動ける口座ができた時に届く) */
  kept?: boolean
}

/** POST /sessions/{session_id}/ask request body */
export type PostSessionsSessionIdAskRequest = Record<string, unknown>

/** POST /sessions/{session_id}/ask response */
export interface PostSessionsSessionIdAskResponse {
  ok: boolean
  /** the asked tab's id */
  id: string
  /** the last answer of the turn (= last_assistant_message of the Stop hook) */
  answer: string
}

/** POST /tickets request body */
export type PostTicketsRequest = Record<string, unknown>

/** POST /tickets response */
export interface PostTicketsResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** POST /tickets/{ticket}/entries request body */
export type PostTicketsTicketEntriesRequest = Record<string, unknown>

/** POST /tickets/{ticket}/entries response */
export interface PostTicketsTicketEntriesResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** POST /tickets/{ticket}/asks request body */
export type PostTicketsTicketAsksRequest = Record<string, unknown>

/** POST /tickets/{ticket}/asks response */
export interface PostTicketsTicketAsksResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** POST /tickets/{ticket}/withdraw request body */
export type PostTicketsTicketWithdrawRequest = Record<string, unknown>

/** POST /tickets/{ticket}/withdraw response */
export interface PostTicketsTicketWithdrawResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** POST /tickets/{ticket}/answer request body */
export type PostTicketsTicketAnswerRequest = Record<string, unknown>

/** POST /tickets/{ticket}/answer response */
export interface PostTicketsTicketAnswerResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** POST /tickets/{ticket}/overturn request body */
export type PostTicketsTicketOverturnRequest = Record<string, unknown>

/** POST /tickets/{ticket}/overturn response */
export interface PostTicketsTicketOverturnResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** GET /tickets/{ticket}/answer response */
export interface GetTicketsTicketAnswerResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** POST /tickets/{ticket}/answer/holder request body */
export type PostTicketsTicketAnswerHolderRequest = Record<string, unknown>

/** POST /tickets/{ticket}/answer/holder response */
export interface PostTicketsTicketAnswerHolderResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** POST /tickets/{ticket}/answer/seen response */
export interface PostTicketsTicketAnswerSeenResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** POST /tickets/{ticket}/close request body */
export type PostTicketsTicketCloseRequest = Record<string, unknown>

/** POST /tickets/{ticket}/close response */
export interface PostTicketsTicketCloseResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** POST /tickets/{ticket}/pass request body */
export type PostTicketsTicketPassRequest = Record<string, unknown>

/** POST /tickets/{ticket}/pass response */
export interface PostTicketsTicketPassResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** GET /tickets/held response */
export interface GetTicketsHeldResponse {
  ok: boolean
  tab: string
  tickets: ({
      id: string
      /** what the tab may read of the first line; null when it may not or the place is not known */
      title?: string | null
      /** open, waiting or waiting-operator */
      status: string
      /** operator (= the operator's words went in when it opened), tab (= another tab than the holder opened it) or self */
      source: string
      /** YYYY-MM-DD */
      due?: string | null
      /** overdue, due_soon, waiting_stale, idle, in that order */
      marks: string[]
      /** the first line of the text of the last line a tab wrote that has text, as the tab may read it */
      next: string
      /** the time of the last line a tab wrote (the client's lines do not count) */
      last_at: string
      /** whether the tab itself wrote a line at or after since; null without since */
      written_since?: boolean | null
      /** true while the ticket's place can be found (= what a tab adds is judged by its text, not by what the tab has read); false when the place is not known now */
      writable: boolean
    })[]
  /** the machines that did not answer; their tickets are left out */
  peer_unreachable: string[]
}

/** GET /tickets/relocate-stays response */
export interface GetTicketsRelocateStaysResponse {
  ok: boolean
  /** the codes outside_boundary / opener_removed / place_split / not_fit, each with the tickets left for it (sorted by id); a code with no ticket is not there. A closed ticket is a record that went to Deck: only an open one leaves something for a person to decide */
  stays: Record<string, ({
        id: string
        /** the ticket's status in the index (open, closed); null when the index has no row of it */
        status?: string | null
      })[]>
  /** the time (epoch seconds) of the newest remembered judgement; null when none is remembered */
  judged_at?: number | null
}

/** GET /tickets/{ticket} response */
export interface GetTicketsTicketResponse {
  ok: boolean
  id: string
  status: string
  /** decide, mac or report; null when the ticket asks nothing of the operator */
  wants?: string | null
  /** the tab that holds the ticket */
  holder: string
  /** the tab that asked first */
  opener: string
  place_outside?: boolean
  /** the lines; one the reader may not read is {kind, at, hidden: true, text} (= ticket_read_check) */
  entries: (Record<string, unknown>)[]
}

/** GET /tickets response */
export interface GetTicketsResponse {
  ok: boolean
  tickets: ({
      id: string
      /** read from the ticket's place; null when the place is not known */
      title?: string | null
      opened_at?: string | null
      /** open, waiting, waiting-operator or closed */
      status: string
      wants?: string | null
      holder: string
      opener: string
      place_outside: boolean
      /** operator (= the operator's words went in when it opened) or self */
      origin?: string
      /** YYYY-MM-DD */
      due?: string | null
      /** overdue, due_soon, waiting_stale, idle, in that order (= none for a closed ticket) */
      marks?: string[]
      /** the first line of the last line a tab wrote (= not a line the client wrote, nor the operator's words); empty when there is none */
      next?: string
      /** the time of the last line */
      last_at?: string
    })[]
}

/** POST /agent-messages/tickets/{ticket}/entries response */
export interface PostAgentMessagesTicketsTicketEntriesResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** POST /agent-messages/tickets/{ticket}/close response */
export interface PostAgentMessagesTicketsTicketCloseResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** POST /agent-messages/tickets/{ticket}/pass response */
export interface PostAgentMessagesTicketsTicketPassResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** POST /agent-messages/tickets/{ticket}/notify response */
export interface PostAgentMessagesTicketsTicketNotifyResponse {
  /** never true: every answer of this door is the 410 */
  ok?: boolean
}

/** GET /agent-messages/tickets/held response */
export interface GetAgentMessagesTicketsHeldResponse {
  ok: boolean
  /** the machine that keeps the tickets */
  home: string
  tickets: ({
      id: string
      /** open, waiting or waiting-operator */
      status: string
      origin: string
      /** named as the other machine reads it */
      opener: string
      /** YYYY-MM-DD */
      due?: string | null
      /** the first line's title as the tab may read it; null when it may not */
      title?: string | null
      /** the first line of the text of the last line a tab wrote that has text, as the tab may read it */
      next: string
      /** the time of the last line a tab wrote (the client's lines and the operator's words do not count) */
      last_at: string
      /** whether the tab itself wrote a line at or after since; null without since */
      written_since?: boolean | null
    })[]
}

/** GET /agent-messages/tickets/{ticket} response */
export interface GetAgentMessagesTicketsTicketResponse {
  ok: boolean
  id: string
  status: string
  wants?: string | null
  /** the machine that keeps the ticket */
  home?: string
  holder: string
  opener: string
  entries: (Record<string, unknown>)[]
}

/** GET /agent-messages/tickets response */
export interface GetAgentMessagesTicketsResponse {
  ok: boolean
  home: string
  tickets: (Record<string, unknown>)[]
}

/** POST /agent-messages/remote-runs request body */
export interface PostAgentMessagesRemoteRunsRequest {
  /** a name in <platform root>/manifest/repos.toml */
  repo: string
  /** a commit: 7 to 40 hexadecimal digits */
  ref: string
  /** [a-z0-9][a-z0-9:_-]{0,39} */
  label: string
  /** the command and its arguments, run with no shell */
  command: string[]
  /** a folder of the repository, relative to its root, to run the command in (optional; the root when it is left out) */
  cwd?: string | null
}

/** POST /agent-messages/remote-runs response */
export interface PostAgentMessagesRemoteRunsResponse {
  /** 32 hexadecimal digits */
  run_id: string
}

/** GET /agent-messages/remote-runs/{run_id} response */
export interface GetAgentMessagesRemoteRunsRunIdResponse {
  /** lost = this backend stopped while the run went, or no run of this process holds it */
  state: "running" | "done" | "lost"
  /** the command's exit code (a signal as 128 + the signal; 127 for a command that could not be started); null until done */
  exit_code?: number | null
  /** the last 200 lines of the log; empty while the run goes */
  tail: string
  /** the log's absolute path on the machine that runs the command */
  log_path: string
}

/** POST /remote-runs/{machine} request body */
export interface PostRemoteRunsMachineRequest {
  repo: string
  ref: string
  label: string
  command: string[]
  cwd?: string | null
}

/** POST /remote-runs/{machine} response */
export interface PostRemoteRunsMachineResponse {
  run_id: string
}

/** GET /remote-runs/{machine}/{run_id} response */
export interface GetRemoteRunsMachineRunIdResponse {
  /** lost = this backend stopped while the run went, or no run of this process holds it */
  state: "running" | "done" | "lost"
  /** the command's exit code (a signal as 128 + the signal; 127 for a command that could not be started); null until done */
  exit_code?: number | null
  /** the last 200 lines of the log; empty while the run goes */
  tail: string
  /** the log's absolute path on the machine that runs the command */
  log_path: string
}

/** POST /agent-messages/peer-update response */
export interface PostAgentMessagesPeerUpdateResponse {
  ok: boolean
  kicked: boolean
}

/** POST /peer-update/{machine} response */
export interface PostPeerUpdateMachineResponse {
  ok: boolean
  kicked: boolean
}

/** GET /deck/books response */
export interface GetDeckBooksResponse {
  ok: boolean
  /** the book of the boundary the tab's tier works in; `personal` for a tier in no boundary */
  default: string
  books: ({
      name: string
      /** the boundary a tab must read to read the book; null for a book that has none */
      boundary?: string | null
    })[]
  /** a line for each line of the declaration files that is not sound (= file:line: code); empty when all are */
  problems: string[]
}

/** GET /deck/items response */
export interface GetDeckItemsResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  books: string[]
  items: ({
      id: number
      book: string
      level: "milestone" | "goal" | "project" | "task" | "subtask"
      parent_id?: number | null
      title: string
      description?: string | null
      purpose?: string | null
      /** the tier id of the tab that owns a project */
      owner?: string | null
      /** `operator`, a tier id or a person's name */
      assignee?: string | null
      /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
      counterpart_tab?: string | null
      waiting_on?: string | null
      wait_condition?: string | null
      deliverable?: string | null
      done_condition?: string | null
      done_evidence?: string | null
      state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
      cancel_reason?: string | null
      /** YYYY-MM-DD */
      start_planned?: string | null
      /** YYYY-MM-DD */
      start_actual?: string | null
      /** YYYY-MM-DD */
      due?: string | null
      /** YYYY-MM-DD */
      deadline?: string | null
      deadline_with?: string | null
      health?: "on_track" | "at_risk" | "late" | null
      /** the place among the rows of the same parent */
      position: number
      estimate_head_pct?: number | null
      estimate_children_pct?: number | null
      estimate_hours?: number | null
      actual_head_pct?: number | null
      actual_children_pct?: number | null
      actual_hours?: number | null
      needs_human?: boolean
      conclusion?: string | null
      recommendation?: string | null
      candidates?: string[]
      answer?: string | null
      permanent_key?: string | null
      source_name?: string | null
      source_id?: string | null
      created_at?: string
      updated_at?: string
      /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
      request_text?: string | null
      /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
      next_step?: string | null
      /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
      work_path?: string | null
      /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
      question_due?: string | null
      /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
      done_check?: string | null
      /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
      since_last?: string | null
      /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
      now_state?: string | null
      /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
      outcomes?: string[]
      /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
      origin?: string | null
      /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
      for_whom?: string | null
      /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
      why?: {
        origin?: string | null
        purpose?: string | null
        for_whom?: string | null
        from_above?: string[]
        for_whom_is_operator?: boolean
      }
      /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
      next_check?: string | null
      /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
      due_follows?: string | null
      /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
      overview?: string | null
      /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
      operator_waits?: number[]
      /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
      reviewer?: string | null
      /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
      review_note?: string | null
      /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
      review_passed_at?: string | null
      /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
      state_at?: string | null
      /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
      due_kind?: "sure" | "estimate" | null
      /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
      due_follow?: {
        kind?: "deadline" | "event" | "after" | "operator"
        target?: string | null
        title?: string | null
      } | null
      /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
      held_by?: ("assignee" | "owner" | "reviewer")[]
      labels: string[]
      /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
      marks: string[]
      /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
      rank?: number | null
      /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
      done_at?: string | null
      /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
      derived_state?: "todo" | "doing" | "done_ready" | null
      /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
      progress?: {
        done?: number
        total?: number
        doing?: number
        waiting?: number
        review?: number
        todo?: number
        estimate_pct?: number | null
        actual_pct?: number | null
        projects?: {
          done?: number
          total?: number
        }
        tasks?: {
          done?: number
          total?: number
        }
      } | null
      /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
      situation?: {
        level?: "on_track" | "at_risk" | "late"
        why?: string[]
      } | null
      /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
      theme_counts?: {
        open: number
        late: number
      } | null
      /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
      theme_ids?: number[]
      /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
      milestone_ids?: number[]
      /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
      machine?: string
      /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
      open_url?: string
      /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
      talk_url?: string
    })[]
}

/** GET /deck/items/{book}/{item} response */
export interface GetDeckItemsBookItemResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
  /** the rows above this one, the goal first */
  path: ({
      id: number
      level: string
      title: string
      /** the key of a standing row, null for any other row */
      permanent_key?: string | null
    })[]
  links: ({
      id: number
      kind: "depends" | "related" | "duplicate" | "milestone" | "theme"
      /** the row the line starts at; for `depends`, the row that waits */
      item_id: number
      other_id?: number | null
      /** the book a wait names instead of a row: its name and nothing of what it holds */
      external_db?: string | null
    })[]
  totals: {
    /** {head_pct, children_pct, hours}, the % being shares of the 7-day window of the account that pays, added up from the leaves in and under the row; null when nothing is estimated */
    estimate?: Record<string, unknown> | null
    /** the same for the actuals */
    actual?: Record<string, unknown> | null
  }
}

/** GET /deck/items/{book}/{item}/record response */
export interface GetDeckItemsBookItemRecordResponse {
  ok: boolean
  events: ({
      id: number
      at: string
      writer_kind: "human" | "tab"
      writer_id: string
      kind: string
      payload: Record<string, unknown>
    })[]
  /** the entries of the `log.md` of the row's folder (`work_path`), in the order of the file; none for a row with no folder, or when the folder is not inside the agent's folder and the boundary of the book (a path with `..` or a link to the outside is not read). Text that does not fit the form of an entry is not dropped: what comes before the first heading is one entry with no `at`, and a line inside an entry that is none of the three is in its `body` */
  work_log: ({
      /** the heading of the entry (`## YYYY-MM-DD HH:MM`, Japan time) as an ISO 8601 time with its offset; null for the text before the first heading */
      at?: string | null
      /** the line `- 起きた事:` */
      what?: string | null
      /** the line `- 決め:` */
      decided?: string | null
      /** the line `- 次の 1 手:` */
      next?: string | null
      /** what in the entry is none of the three lines, as it was written */
      body?: string | null
    })[]
  /** the entries of the work done on the row (`tabs deck log`), newest first: a line of the record each, written whether the row has a folder or not (a row with a folder also has them in its `log.md`) */
  notes: ({
      at: string
      writer_id: string
      /** what happened */
      what?: string | null
      /** what was decided */
      decided?: string | null
      /** the next step */
      next?: string | null
    })[]
}

/** GET /deck/items/{book}/{item}/totals response */
export interface GetDeckItemsBookItemTotalsResponse {
  ok: boolean
  /** {head_pct, children_pct, hours}; null when nothing is estimated */
  estimate?: Record<string, unknown> | null
  /** {head_pct, children_pct, hours}; null when nothing is done */
  actual?: Record<string, unknown> | null
}

/** GET /deck/mine response */
export interface GetDeckMineResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  /** the tier id the rows are held by */
  tier: string
  books: string[]
  items: ({
      id: number
      book: string
      level: "milestone" | "goal" | "project" | "task" | "subtask"
      parent_id?: number | null
      title: string
      description?: string | null
      purpose?: string | null
      /** the tier id of the tab that owns a project */
      owner?: string | null
      /** `operator`, a tier id or a person's name */
      assignee?: string | null
      /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
      counterpart_tab?: string | null
      waiting_on?: string | null
      wait_condition?: string | null
      deliverable?: string | null
      done_condition?: string | null
      done_evidence?: string | null
      state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
      cancel_reason?: string | null
      /** YYYY-MM-DD */
      start_planned?: string | null
      /** YYYY-MM-DD */
      start_actual?: string | null
      /** YYYY-MM-DD */
      due?: string | null
      /** YYYY-MM-DD */
      deadline?: string | null
      deadline_with?: string | null
      health?: "on_track" | "at_risk" | "late" | null
      /** the place among the rows of the same parent */
      position: number
      estimate_head_pct?: number | null
      estimate_children_pct?: number | null
      estimate_hours?: number | null
      actual_head_pct?: number | null
      actual_children_pct?: number | null
      actual_hours?: number | null
      needs_human?: boolean
      conclusion?: string | null
      recommendation?: string | null
      candidates?: string[]
      answer?: string | null
      permanent_key?: string | null
      source_name?: string | null
      source_id?: string | null
      created_at?: string
      updated_at?: string
      /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
      request_text?: string | null
      /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
      next_step?: string | null
      /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
      work_path?: string | null
      /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
      question_due?: string | null
      /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
      done_check?: string | null
      /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
      since_last?: string | null
      /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
      now_state?: string | null
      /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
      outcomes?: string[]
      /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
      origin?: string | null
      /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
      for_whom?: string | null
      /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
      why?: {
        origin?: string | null
        purpose?: string | null
        for_whom?: string | null
        from_above?: string[]
        for_whom_is_operator?: boolean
      }
      /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
      next_check?: string | null
      /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
      due_follows?: string | null
      /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
      overview?: string | null
      /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
      operator_waits?: number[]
      /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
      reviewer?: string | null
      /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
      review_note?: string | null
      /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
      review_passed_at?: string | null
      /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
      state_at?: string | null
      /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
      due_kind?: "sure" | "estimate" | null
      /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
      due_follow?: {
        kind?: "deadline" | "event" | "after" | "operator"
        target?: string | null
        title?: string | null
      } | null
      /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
      held_by: ("assignee" | "owner" | "reviewer")[]
      labels: string[]
      /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
      marks: string[]
      /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
      rank?: number | null
      /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
      done_at?: string | null
      /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
      derived_state?: "todo" | "doing" | "done_ready" | null
      /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
      progress?: {
        done?: number
        total?: number
        doing?: number
        waiting?: number
        review?: number
        todo?: number
        estimate_pct?: number | null
        actual_pct?: number | null
        projects?: {
          done?: number
          total?: number
        }
        tasks?: {
          done?: number
          total?: number
        }
      } | null
      /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
      situation?: {
        level?: "on_track" | "at_risk" | "late"
        why?: string[]
      } | null
      /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
      theme_counts?: {
        open: number
        late: number
      } | null
      /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
      theme_ids?: number[]
      /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
      milestone_ids?: number[]
      /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
      machine?: string
      /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
      open_url?: string
      /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
      talk_url?: string
    })[]
  /** how many provisional rows the tier holds (rows made provisional, not those put back); they wait for the operator's confirmation and are not in `items` */
  provisional_count: number
  /** the rows of the tier that were put back to provisional (`tabs deck provisional`) and whose shape the operator has not confirmed yet: they are in `items` like any row of the tier (in the state they were put back from, and the tab may start, wait, close or cancel them and mend their fields), named here so that `mine` marks them; a row made provisional (a proposal) is not one, and is only counted in `provisional_count` */
  back_marked: ({
      book: string
      id: number
      title: string
      /** the state the row was put back to provisional from */
      back_to: string
    })[]
  /** the open bundles of the tab's tier (those `/deck/proposals` gives it) that have no summary, for the tab to withdraw and put forward again with one; none when every bundle has a summary */
  missing_summary: ({
      book: string
      id: number
      name: string
      /** how many rows still wait to be decided in the bundle */
      entry_count: number
    })[]
  /** the rows of the tab's tier (and the entries of its proposals) that the rules would refuse now, each with its codes, until they are mended */
  off_rule: ({
      book: string
      id: number
      codes: string[]
      /** empty for a row, `提案 <name> の項目 <number>` for an entry of a proposal */
      where: string
    })[]
  /** the changes of Deck this tab has not been told (each said once: the read marks it told to this tab); a tab that was running when Deck was deployed was sent them as a message */
  changes: ({
      id: string
      title: string
      what: string
      do: string
    })[]
}

/** GET /deck/order response */
export interface GetDeckOrderResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  books: string[]
  items: ({
      id: number
      book: string
      level: "milestone" | "goal" | "project" | "task" | "subtask"
      parent_id?: number | null
      title: string
      description?: string | null
      purpose?: string | null
      /** the tier id of the tab that owns a project */
      owner?: string | null
      /** `operator`, a tier id or a person's name */
      assignee?: string | null
      /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
      counterpart_tab?: string | null
      waiting_on?: string | null
      wait_condition?: string | null
      deliverable?: string | null
      done_condition?: string | null
      done_evidence?: string | null
      state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
      cancel_reason?: string | null
      /** YYYY-MM-DD */
      start_planned?: string | null
      /** YYYY-MM-DD */
      start_actual?: string | null
      /** YYYY-MM-DD */
      due?: string | null
      /** YYYY-MM-DD */
      deadline?: string | null
      deadline_with?: string | null
      health?: "on_track" | "at_risk" | "late" | null
      /** the place among the rows of the same parent */
      position: number
      estimate_head_pct?: number | null
      estimate_children_pct?: number | null
      estimate_hours?: number | null
      actual_head_pct?: number | null
      actual_children_pct?: number | null
      actual_hours?: number | null
      needs_human?: boolean
      conclusion?: string | null
      recommendation?: string | null
      candidates?: string[]
      answer?: string | null
      permanent_key?: string | null
      source_name?: string | null
      source_id?: string | null
      created_at?: string
      updated_at?: string
      /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
      request_text?: string | null
      /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
      next_step?: string | null
      /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
      work_path?: string | null
      /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
      question_due?: string | null
      /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
      done_check?: string | null
      /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
      since_last?: string | null
      /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
      now_state?: string | null
      /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
      outcomes?: string[]
      /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
      origin?: string | null
      /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
      for_whom?: string | null
      /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
      why?: {
        origin?: string | null
        purpose?: string | null
        for_whom?: string | null
        from_above?: string[]
        for_whom_is_operator?: boolean
      }
      /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
      next_check?: string | null
      /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
      due_follows?: string | null
      /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
      overview?: string | null
      /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
      operator_waits?: number[]
      /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
      reviewer?: string | null
      /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
      review_note?: string | null
      /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
      review_passed_at?: string | null
      /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
      state_at?: string | null
      /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
      due_kind?: "sure" | "estimate" | null
      /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
      due_follow?: {
        kind?: "deadline" | "event" | "after" | "operator"
        target?: string | null
        title?: string | null
      } | null
      /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
      held_by?: ("assignee" | "owner" | "reviewer")[]
      labels: string[]
      /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
      marks: string[]
      /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
      rank?: number | null
      /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
      done_at?: string | null
      /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
      derived_state?: "todo" | "doing" | "done_ready" | null
      /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
      progress?: {
        done?: number
        total?: number
        doing?: number
        waiting?: number
        review?: number
        todo?: number
        estimate_pct?: number | null
        actual_pct?: number | null
        projects?: {
          done?: number
          total?: number
        }
        tasks?: {
          done?: number
          total?: number
        }
      } | null
      /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
      situation?: {
        level?: "on_track" | "at_risk" | "late"
        why?: string[]
      } | null
      /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
      theme_counts?: {
        open: number
        late: number
      } | null
      /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
      theme_ids?: number[]
      /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
      milestone_ids?: number[]
      /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
      machine?: string
      /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
      open_url?: string
      /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
      talk_url?: string
    })[]
  /** how many provisional tasks and subtasks the books hold; they wait for the operator's confirmation and are not in `items` */
  provisional_count: number
}

/** GET /deck/review response */
export interface GetDeckReviewResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  books: string[]
  items: ({
      item: {
        id: number
        book: string
        level: "milestone" | "goal" | "project" | "task" | "subtask"
        parent_id?: number | null
        title: string
        description?: string | null
        purpose?: string | null
        /** the tier id of the tab that owns a project */
        owner?: string | null
        /** `operator`, a tier id or a person's name */
        assignee?: string | null
        /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
        counterpart_tab?: string | null
        waiting_on?: string | null
        wait_condition?: string | null
        deliverable?: string | null
        done_condition?: string | null
        done_evidence?: string | null
        state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
        cancel_reason?: string | null
        /** YYYY-MM-DD */
        start_planned?: string | null
        /** YYYY-MM-DD */
        start_actual?: string | null
        /** YYYY-MM-DD */
        due?: string | null
        /** YYYY-MM-DD */
        deadline?: string | null
        deadline_with?: string | null
        health?: "on_track" | "at_risk" | "late" | null
        /** the place among the rows of the same parent */
        position: number
        estimate_head_pct?: number | null
        estimate_children_pct?: number | null
        estimate_hours?: number | null
        actual_head_pct?: number | null
        actual_children_pct?: number | null
        actual_hours?: number | null
        needs_human?: boolean
        conclusion?: string | null
        recommendation?: string | null
        candidates?: string[]
        answer?: string | null
        permanent_key?: string | null
        source_name?: string | null
        source_id?: string | null
        created_at?: string
        updated_at?: string
        /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
        request_text?: string | null
        /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
        next_step?: string | null
        /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
        work_path?: string | null
        /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
        question_due?: string | null
        /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
        done_check?: string | null
        /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
        since_last?: string | null
        /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
        now_state?: string | null
        /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
        outcomes?: string[]
        /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
        origin?: string | null
        /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
        for_whom?: string | null
        /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
        why?: {
          origin?: string | null
          purpose?: string | null
          for_whom?: string | null
          from_above?: string[]
          for_whom_is_operator?: boolean
        }
        /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
        next_check?: string | null
        /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
        due_follows?: string | null
        /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
        overview?: string | null
        /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
        operator_waits?: number[]
        /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
        reviewer?: string | null
        /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
        review_note?: string | null
        /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
        review_passed_at?: string | null
        /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
        state_at?: string | null
        /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
        due_kind?: "sure" | "estimate" | null
        /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
        due_follow?: {
          kind?: "deadline" | "event" | "after" | "operator"
          target?: string | null
          title?: string | null
        } | null
        /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
        held_by?: ("assignee" | "owner" | "reviewer")[]
        labels: string[]
        /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
        marks: string[]
        /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
        rank?: number | null
        /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
        done_at?: string | null
        /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
        derived_state?: "todo" | "doing" | "done_ready" | null
        /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
        progress?: {
          done?: number
          total?: number
          doing?: number
          waiting?: number
          review?: number
          todo?: number
          estimate_pct?: number | null
          actual_pct?: number | null
          projects?: {
            done?: number
            total?: number
          }
          tasks?: {
            done?: number
            total?: number
          }
        } | null
        /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
        situation?: {
          level?: "on_track" | "at_risk" | "late"
          why?: string[]
        } | null
        /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
        theme_counts?: {
          open: number
          late: number
        } | null
        /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
        theme_ids?: number[]
        /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
        milestone_ids?: number[]
        /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
        machine?: string
        /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
        open_url?: string
        /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
        talk_url?: string
      }
      /** only the marks of the review */
      marks: string[]
    })[]
}

/** GET /deck/marks response */
export interface GetDeckMarksResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  marks: ({
      book: string
      item_id: number
      marks: string[]
    })[]
}

/** POST /deck/items request body */
export interface PostDeckItemsRequest {
  /** the id of the tab that writes */
  tab: string
  /** the book to write; left out, the tab's default book */
  book?: string | null
  /** the fields of the row: level, parent_id, title, and any of description, purpose, owner, assignee, counterpart_tab, waiting_on, wait_condition, deliverable, done_condition, state, start_planned, due, deadline, deadline_with, estimate_head_pct, estimate_children_pct, estimate_hours, needs_human, conclusion, recommendation, candidates, next_step, origin, for_whom, next_check (the day a waiting row is looked at next; asked when the row is put into waiting), due_follows (what the due day is fitted to: `deadline:<row>`, `event:<id>`, `after:<row>` or `operator`), overview (the overview of a theme), and request_text (the first words of a request as they were said: only when the row is made). An owner, an assignee or a counterpart_tab may be written `me` (the asking tab's tier, its tab; a child tab's tier is its parent's), `operator`, a tier id, or the id or name of a tab */
  fields: Record<string, unknown>
  /** `<name>:<id>`, cut at the first colon: the key of the row in an outside list. A row with that key is mended in the fields given (its state is kept unless `state` is given); there is none, it is made, and with no `state` given it is made `provisional` */
  source?: string | null
  /** names on the list of the book (`GET /deck/labels`) to tie to the row in the same write as it is made, each with the line of the record `POST /deck/items/{book}/{item}/labels` writes; a name that is not on the list is refused as 403 deck_refused `label_not_listed:<name>` and no row is made, a blank one `empty_label`; not with `source` (`labels_not_with_source`) */
  labels?: string[] | null
  /** an ISO 8601 time with its offset: the time the record keeps, for a row moved from another list that keeps the day it was written there */
  at?: string | null
  /** write on the operator's own words: the backend reads what the operator last typed in the tab's conversation (the reader `tabs send --operator-said` uses; `no_operator_words` when it holds none) and the write carries it. What waits for the operator (box 3 of the approval line: a deadline, the goals, the words and the cancel of a row the operator asked for) is refused as 403 deck_refused `needs_approval:<field or move>` without words */
  operator_said?: boolean | null
  /** write on the operator's own words that the tab quotes: the backend looks for the quote (white space not compared; shorter than 3 characters only when it is a whole utterance) in what a person typed in the tab's conversation in the words other tabs carried to it with `tabs send --operator-said`, and in the `<operator-last>` of the envelope the client wrote to start the conversation after a rollover; not found is 409 deck_refused `operator_quote_not_found`. The words, found or read, are judged by the guard with the other words of the write */
  operator_quote?: string | null
}

/** POST /deck/items response */
export interface PostDeckItemsResponse {
  ok: boolean
  book: string
  /** false when `source` named a row that was there and it was mended */
  created: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
}

/** PATCH /deck/items/{book}/{item} request body */
export interface PatchDeckItemsBookItemRequest {
  tab: string
  /** only the fields that change; the level, the parent, the state, the position and the key of an outside list are not fields to change */
  changes: Record<string, unknown>
  /** the time the record keeps */
  at?: string | null
  /** write on the operator's own words: the backend reads what the operator last typed in the tab's conversation (the reader `tabs send --operator-said` uses; `no_operator_words` when it holds none) and the write carries it. What waits for the operator (box 3 of the approval line: a deadline, the goals, the words and the cancel of a row the operator asked for) is refused as 403 deck_refused `needs_approval:<field or move>` without words */
  operator_said?: boolean | null
  /** write on the operator's own words that the tab quotes: the backend looks for the quote (white space not compared; shorter than 3 characters only when it is a whole utterance) in what a person typed in the tab's conversation in the words other tabs carried to it with `tabs send --operator-said`, and in the `<operator-last>` of the envelope the client wrote to start the conversation after a rollover; not found is 409 deck_refused `operator_quote_not_found`. The words, found or read, are judged by the guard with the other words of the write */
  operator_quote?: string | null
}

/** PATCH /deck/items/{book}/{item} response */
export interface PatchDeckItemsBookItemResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
}

/** POST /deck/items/{book}/{item}/submit request body */
export interface PostDeckItemsBookItemSubmitRequest {
  tab: string
  /** what to look at: one sentence and a link */
  show?: string | null
  /** a tier id, `operator`, or the id or name of a tab (its tier); left out: the reviewer the row holds */
  reviewer?: string | null
  at?: string | null
}

/** POST /deck/items/{book}/{item}/submit response */
export interface PostDeckItemsBookItemSubmitResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
  /** the reviewer the backend tells (none for the operator, who sees it on their turn) */
  told: string[]
}

/** POST /deck/items/{book}/{item}/review request body */
export interface PostDeckItemsBookItemReviewRequest {
  tab: string
  verdict: "pass" | "fix"
  /** why it is sent back (asked of `fix`) */
  reason?: string | null
  at?: string | null
  /** write on what the operator last typed in the tab's conversation */
  operator_said?: boolean | null
  /** write on the operator's own words that the tab quotes */
  operator_quote?: string | null
}

/** POST /deck/items/{book}/{item}/review response */
export interface PostDeckItemsBookItemReviewResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
  /** the holder of the row the backend tells */
  told: string[]
}

/** POST /deck/items/{book}/{item}/state request body */
export interface PostDeckItemsBookItemStateRequest {
  tab: string
  to: "todo" | "doing" | "waiting" | "someday" | "done" | "cancelled"
  /** why, for a cancel */
  reason?: string | null
  /** what shows it is done (a commit, a PR, a URL, a file), for a task */
  evidence?: string | null
  /** the due day (YYYY-MM-DD) the move writes with it, for a row brought back from someday; not with a done (400 deck_refused `due_not_with_done`) */
  due?: string | null
  at?: string | null
  /** for a move to waiting: the day the row is looked at next (YYYY-MM-DD), written in the same write as the move */
  next_check?: string | null
  /** for a move to waiting: whom the row waits on, written in the same write */
  waiting_on?: string | null
  /** for a move to waiting: what must happen for the row to go on, written in the same write */
  wait_condition?: string | null
  /** rows of the book the row waits on (`--depends`): a `depends` line is drawn to each in the same write as the move */
  depends?: number[] | null
  /** why the wait has no line to a row (`--no-row`): the wait is then not refused for the line it lacks (400 deck_refused `wait_line_missing`, `wait_line_missing:<row>`), and the reason is kept in the record */
  no_row?: string | null
  /** write on the operator's own words: the backend reads what the operator last typed in the tab's conversation (the reader `tabs send --operator-said` uses; `no_operator_words` when it holds none) and the write carries it. What waits for the operator (box 3 of the approval line: a deadline, the goals, the words and the cancel of a row the operator asked for) is refused as 403 deck_refused `needs_approval:<field or move>` without words */
  operator_said?: boolean | null
  /** write on the operator's own words that the tab quotes: the backend looks for the quote (white space not compared; shorter than 3 characters only when it is a whole utterance) in what a person typed in the tab's conversation in the words other tabs carried to it with `tabs send --operator-said`, and in the `<operator-last>` of the envelope the client wrote to start the conversation after a rollover; not found is 409 deck_refused `operator_quote_not_found`. The words, found or read, are judged by the guard with the other words of the write */
  operator_quote?: string | null
}

/** POST /deck/items/{book}/{item}/state response */
export interface PostDeckItemsBookItemStateResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
  /** the tabs (their ids) the backend has to tell of this write: a row whose wait ended */
  told: string[]
  /** for a move to done: whether the entry `済: ...` was added to the `log.md` of the row's folder (the row's, or its task's for a subtask), which is done only for a row that has one */
  log_written?: boolean
}

/** POST /deck/items/{book}/{item}/start request body */
export interface PostDeckItemsBookItemStartRequest {
  tab: string
  /** the Claude conversation that takes the work up; the actuals are counted from here */
  session_id: string
  at?: string | null
}

/** POST /deck/items/{book}/{item}/start response */
export interface PostDeckItemsBookItemStartResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
}

/** POST /deck/items/{book}/{item}/actual request body */
export interface PostDeckItemsBookItemActualRequest {
  tab: string
  head_pct?: number | null
  children_pct?: number | null
  hours?: number | null
  at?: string | null
}

/** POST /deck/items/{book}/{item}/actual response */
export interface PostDeckItemsBookItemActualResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
}

/** POST /deck/items/{book}/{item}/work request body */
export interface PostDeckItemsBookItemWorkRequest {
  tab: string
  /** the short name of the folder: lower case letters and digits joined with `-`, 40 characters at most; left out, it is made from the title when the title is plain ASCII; given for a row that has a folder, it is the new short name the folder is moved to */
  name?: string | null
  at?: string | null
}

/** POST /deck/items/{book}/{item}/work response */
export interface PostDeckItemsBookItemWorkResponse {
  ok: boolean
  /** whether this call made the folder (false for a row that had one) */
  made: boolean
  work_path: string
  /** the path the folder had when this call moved it to a new short name; null otherwise */
  moved_from?: string | null
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
}

/** POST /deck/items/{book}/{item}/log request body */
export interface PostDeckItemsBookItemLogRequest {
  tab: string
  /** what happened (the line `- 起きた事:`) */
  what: string
  /** what was decided (the line `- 決め:`) */
  decided?: string | null
  /** the next step (the line `- 次の 1 手:`) */
  next?: string | null
  /** the short name of the folder, used only when the row has none yet (as in /work) */
  name?: string | null
  at?: string | null
}

/** POST /deck/items/{book}/{item}/log response */
export interface PostDeckItemsBookItemLogResponse {
  ok: boolean
  /** the folder of the `log.md` the entry went to; null when the row has none (the entry is in its record only) */
  work_path?: string | null
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
}

/** POST /deck/items/{book}/{item}/ask request body */
export interface PostDeckItemsBookItemAskRequest {
  tab: string
  /** the question, in words the operator reads */
  question: string
  recommendation: string
  candidates: string[]
  /** YYYY-MM-DD, the day the answer is due; written to `question_due`, the task's own due does not move */
  due: string
  /** why the recommendation: the reason the operator reads beside it; a question is refused without it (`missing_field:conclusion`) */
  conclusion?: string | null
  /** what happened since the operator last touched the question and why it is asked again now (1 to 3 lines); a question is refused without it (`missing_field:since_last`) */
  since_last?: string | null
  /** how things stand now, in words the operator reads; a question is refused without it (`missing_field:now_state`) */
  now_state?: string | null
  /** for each candidate, in the same number and order as `candidates`, what the operator would see happen if they chose it; a question is refused without them (`missing_field:outcomes`) */
  outcomes?: string[] | null
  /** true writes again a question the task asks now (= `tabs deck ask --rewrite`), by the tab that asked it, its tier or the operator, with the answer still waiting; a task that asks none is refused `not_asking` */
  rewrite?: boolean | null
  /** true makes it a question only a human answers (= `--box3`: money, what reaches others, the guard's yes, the operator's keys) */
  needs_human?: boolean | null
  at?: string | null
}

/** POST /deck/items/{book}/{item}/ask response */
export interface PostDeckItemsBookItemAskResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
}

/** POST /deck/items/{book}/{item}/answer request body */
export interface PostDeckItemsBookItemAnswerRequest {
  tab: string
  answer: string
  at?: string | null
  /** keep with the row what the operator last typed in the tab's conversation, which the backend reads from the record (= `tabs deck answer --operator-said`); it does not answer a row that needs a human answer */
  operator_said?: boolean | null
  /** the words the operator answered with, quoted by the tab and found by the backend in the record of the conversation as the make door does (= `tabs deck answer --operator-quote`; a quote shorter than 3 characters only when it is a whole utterance); not found is 409 deck_refused `operator_quote_not_found` */
  operator_quote?: string | null
  /** what the operator will do with their own hands after this answer (= `tabs deck answer --operator-does`): the title of a do made under the task in the same write as the answer; only on a task's question (`operator_does_only_on_a_task`), and it needs `does_due` and `does_done_condition` */
  operator_does?: string | null
  /** the day the do is due (= `--due`) */
  does_due?: string | null
  /** what makes the do done (= `--done-condition`) */
  does_done_condition?: string | null
  /** how the machine sees the do is done (= `--check "<kind> <arguments>"`, the `done_check` of a request) */
  does_check?: string | null
}

/** POST /deck/items/{book}/{item}/answer response */
export interface PostDeckItemsBookItemAnswerResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
}

/** POST /deck/items/{book}/reorder request body */
export interface PostDeckItemsBookReorderRequest {
  tab: string
  /** the parent; null for the goals */
  parent_id?: number | null
  /** every row under the parent, once each, in the new order */
  ids: number[]
  at?: string | null
  /** write on the operator's own words: the backend reads what the operator last typed in the tab's conversation (the reader `tabs send --operator-said` uses; `no_operator_words` when it holds none) and the write carries it. What waits for the operator (box 3 of the approval line: a deadline, the goals, the words and the cancel of a row the operator asked for) is refused as 403 deck_refused `needs_approval:<field or move>` without words */
  operator_said?: boolean | null
  /** write on the operator's own words that the tab quotes: the backend looks for the quote (white space not compared; shorter than 3 characters only when it is a whole utterance) in what a person typed in the tab's conversation in the words other tabs carried to it with `tabs send --operator-said`, and in the `<operator-last>` of the envelope the client wrote to start the conversation after a rollover; not found is 409 deck_refused `operator_quote_not_found`. The words, found or read, are judged by the guard with the other words of the write */
  operator_quote?: string | null
}

/** POST /deck/items/{book}/reorder response */
export interface PostDeckItemsBookReorderResponse {
  ok: boolean
  items: ({
      id: number
      book: string
      level: "milestone" | "goal" | "project" | "task" | "subtask"
      parent_id?: number | null
      title: string
      description?: string | null
      purpose?: string | null
      /** the tier id of the tab that owns a project */
      owner?: string | null
      /** `operator`, a tier id or a person's name */
      assignee?: string | null
      /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
      counterpart_tab?: string | null
      waiting_on?: string | null
      wait_condition?: string | null
      deliverable?: string | null
      done_condition?: string | null
      done_evidence?: string | null
      state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
      cancel_reason?: string | null
      /** YYYY-MM-DD */
      start_planned?: string | null
      /** YYYY-MM-DD */
      start_actual?: string | null
      /** YYYY-MM-DD */
      due?: string | null
      /** YYYY-MM-DD */
      deadline?: string | null
      deadline_with?: string | null
      health?: "on_track" | "at_risk" | "late" | null
      /** the place among the rows of the same parent */
      position: number
      estimate_head_pct?: number | null
      estimate_children_pct?: number | null
      estimate_hours?: number | null
      actual_head_pct?: number | null
      actual_children_pct?: number | null
      actual_hours?: number | null
      needs_human?: boolean
      conclusion?: string | null
      recommendation?: string | null
      candidates?: string[]
      answer?: string | null
      permanent_key?: string | null
      source_name?: string | null
      source_id?: string | null
      created_at?: string
      updated_at?: string
      /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
      request_text?: string | null
      /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
      next_step?: string | null
      /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
      work_path?: string | null
      /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
      question_due?: string | null
      /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
      done_check?: string | null
      /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
      since_last?: string | null
      /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
      now_state?: string | null
      /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
      outcomes?: string[]
      /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
      origin?: string | null
      /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
      for_whom?: string | null
      /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
      why?: {
        origin?: string | null
        purpose?: string | null
        for_whom?: string | null
        from_above?: string[]
        for_whom_is_operator?: boolean
      }
      /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
      next_check?: string | null
      /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
      due_follows?: string | null
      /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
      overview?: string | null
      /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
      operator_waits?: number[]
      /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
      reviewer?: string | null
      /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
      review_note?: string | null
      /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
      review_passed_at?: string | null
      /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
      state_at?: string | null
      /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
      due_kind?: "sure" | "estimate" | null
      /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
      due_follow?: {
        kind?: "deadline" | "event" | "after" | "operator"
        target?: string | null
        title?: string | null
      } | null
      /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
      held_by?: ("assignee" | "owner" | "reviewer")[]
      labels: string[]
      /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
      marks: string[]
      /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
      rank?: number | null
      /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
      done_at?: string | null
      /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
      derived_state?: "todo" | "doing" | "done_ready" | null
      /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
      progress?: {
        done?: number
        total?: number
        doing?: number
        waiting?: number
        review?: number
        todo?: number
        estimate_pct?: number | null
        actual_pct?: number | null
        projects?: {
          done?: number
          total?: number
        }
        tasks?: {
          done?: number
          total?: number
        }
      } | null
      /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
      situation?: {
        level?: "on_track" | "at_risk" | "late"
        why?: string[]
      } | null
      /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
      theme_counts?: {
        open: number
        late: number
      } | null
      /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
      theme_ids?: number[]
      /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
      milestone_ids?: number[]
      /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
      machine?: string
      /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
      open_url?: string
      /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
      talk_url?: string
    })[]
}

/** POST /deck/proposals/{book}/rows request body */
export interface PostDeckProposalsBookRowsRequest {
  tab: string
  /** the name of the bundle; the day when left out */
  proposal?: string | null
  /** one line that says why; it replaces the reason the bundle held; a new bundle is refused without it (`proposal_reason_missing`) */
  reason?: string | null
  /** one sentence that says what the proposal does; a new bundle is refused without it (`proposal_summary_missing`) */
  summary?: string | null
  /** the gist of the conversation the proposal came out of (the operator's words quoted, else why the tab saw it was needed); a new bundle is refused without it (`proposal_context_missing`) */
  context?: string | null
  /** what happened since the operator last touched this matter and why the proposal comes now (1 to 3 lines); a new bundle is refused without it (`proposal_since_last_missing`) */
  since_last?: string | null
  /** how things stand now, in words the operator reads; a new bundle is refused without it (`proposal_now_state_missing`) */
  now_state?: string | null
  /** what the operator would see happen if they pass it, in one sentence; a new bundle is refused without it (`proposal_if_passed_missing`) */
  if_passed?: string | null
  /** the fields of the row, as of `POST /deck/items`; its state is provisional whatever is given */
  fields: Record<string, unknown>
  at?: string | null
}

/** POST /deck/proposals/{book}/rows response */
export interface PostDeckProposalsBookRowsResponse {
  ok: boolean
  /** the id of the proposal the row is in */
  proposal: number
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
}

/** POST /deck/proposals/{book}/changes request body */
export interface PostDeckProposalsBookChangesRequest {
  tab: string
  item_id: number
  /** title, done_condition, parent_id, deadline, deadline_with, and `cancel` (the reason) to cancel the row */
  changes: Record<string, unknown>
  proposal?: string | null
  /** as of `POST /deck/proposals/{book}/rows`; a new bundle is refused without it */
  reason?: string | null
  /** as of `POST /deck/proposals/{book}/rows`; a new bundle is refused without it */
  summary?: string | null
  /** as of `POST /deck/proposals/{book}/rows`; a new bundle is refused without it */
  context?: string | null
  /** what happened since the operator last touched this matter and why the proposal comes now (1 to 3 lines); a new bundle is refused without it (`proposal_since_last_missing`) */
  since_last?: string | null
  /** how things stand now, in words the operator reads; a new bundle is refused without it (`proposal_now_state_missing`) */
  now_state?: string | null
  /** what the operator would see happen if they pass it, in one sentence; a new bundle is refused without it (`proposal_if_passed_missing`) */
  if_passed?: string | null
  at?: string | null
}

/** POST /deck/proposals/{book}/changes response */
export interface PostDeckProposalsBookChangesResponse {
  ok: boolean
  proposal: number
  entry: number
}

/** POST /deck/proposals/{book}/provisional request body */
export interface PostDeckProposalsBookProvisionalRequest {
  tab: string
  /** the rows to put back (hundreds in one call); one book, the one in the path */
  item_ids: number[]
  /** the name of the bundle they go into; the day when left out */
  proposal?: string | null
  /** as of `POST /deck/proposals/{book}/rows`; a new bundle is refused without it */
  reason?: string | null
  /** as of `POST /deck/proposals/{book}/rows`; a new bundle is refused without it */
  summary?: string | null
  /** as of `POST /deck/proposals/{book}/rows`; a new bundle is refused without it */
  context?: string | null
  /** what happened since the operator last touched this matter and why the proposal comes now (1 to 3 lines); a new bundle is refused without it (`proposal_since_last_missing`) */
  since_last?: string | null
  /** how things stand now, in words the operator reads; a new bundle is refused without it (`proposal_now_state_missing`) */
  now_state?: string | null
  /** what the operator would see happen if they pass it, in one sentence; a new bundle is refused without it (`proposal_if_passed_missing`) */
  if_passed?: string | null
  /** write on the operator's own words: the backend reads what the operator last typed in the tab's conversation (`no_operator_words` when it holds none) */
  operator_said?: boolean | null
  /** write on the operator's own words that the tab quotes: the backend looks for the quote in the conversation (`operator_quote_not_found` when it is not there) */
  operator_quote?: string | null
  at?: string | null
}

/** POST /deck/proposals/{book}/provisional response */
export interface PostDeckProposalsBookProvisionalResponse {
  ok: boolean
  /** the id of the first proposal the rows went into (the only one when the rows are of one tier); null when none moved */
  proposal?: number | null
  /** the ids of the proposals the rows went into, one for each tier that holds rows among them (the same name and three texts in each); empty when none moved */
  proposals: number[]
  /** the rows that were put back */
  moved: number[]
  /** the rows that were provisional already (left as they are) */
  already: number[]
  /** the open questions of the operator's (a task that waits on them, a request made for them): they stay on the operator's turn with their due days, not put back */
  kept: number[]
}

/** POST /deck/proposals/{book}/{proposal}/withdraw request body */
export interface PostDeckProposalsBookProposalWithdrawRequest {
  tab: string
  at?: string | null
  /** a sentence the operator wrote with the decision (empty or left out: none): kept as a line of the record of each row the proposal holds, and said to the tab that put the proposal forward in the notice that it was taken back */
  note?: string | null
}

/** POST /deck/proposals/{book}/{proposal}/withdraw response */
export interface PostDeckProposalsBookProposalWithdrawResponse {
  ok: boolean
  /** how many entries were taken back */
  taken: number
  /** the tabs told (the tab that put the proposal forward, when the tab that took it back is not that tab and wrote a sentence) */
  told: string[]
}

/** POST /deck/proposals/{book}/{proposal}/decide request body */
export interface PostDeckProposalsBookProposalDecideRequest {
  tab: string
  /** decide on the operator's own words: the backend reads what the operator last typed in the tab's conversation (`no_operator_words` when it holds none) */
  operator_said?: boolean | null
  /** decide on the operator's own words that the tab quotes: the backend looks for the quote in the conversation (`operator_quote_not_found` when it is not there) */
  operator_quote?: string | null
  at?: string | null
  /** a sentence the operator wrote with the decision (empty or left out: none): kept as a line of the record of each row the decision settled, and said to the tab that put the proposal forward in the notice that the proposal was decided */
  note?: string | null
}

/** POST /deck/proposals/{book}/{proposal}/decide response */
export interface PostDeckProposalsBookProposalDecideResponse {
  ok: boolean
  /** how many entries were written */
  settled: number
  /** how many entries of the proposal are still to be decided */
  left: number
  /** the tabs told (the tab that put the proposal forward, when nothing is left and it is not the deciding tab) */
  told: string[]
}

/** POST /deck/proposals/{book}/{proposal}/entries/{entry}/confirm request body */
export interface PostDeckProposalsBookProposalEntriesEntryConfirmRequest {
  tab: string
  /** decide on the operator's own words: the backend reads what the operator last typed in the tab's conversation (`no_operator_words` when it holds none) */
  operator_said?: boolean | null
  /** decide on the operator's own words that the tab quotes: the backend looks for the quote in the conversation (`operator_quote_not_found` when it is not there) */
  operator_quote?: string | null
  at?: string | null
  /** a sentence the operator wrote with the decision (empty or left out: none): kept as a line of the record of the row, and said to the tab that put the proposal forward (also while other entries of the proposal are left to decide) */
  note?: string | null
}

/** POST /deck/proposals/{book}/{proposal}/entries/{entry}/confirm response */
export interface PostDeckProposalsBookProposalEntriesEntryConfirmResponse {
  ok: boolean
  /** how many entries were written */
  settled: number
  /** how many entries of the proposal are still to be decided */
  left: number
  /** the tabs told (the tab that put the proposal forward, when nothing is left and it is not the deciding tab) */
  told: string[]
}

/** GET /deck/proposals response */
export interface GetDeckProposalsResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  /** each bundle as `GET /deck/operator/your-turn` gives it (entries with `problems`, the bundle with `blocked`) */
  proposals: (Record<string, unknown>)[]
  /** whether only the entries that would be refused are in `proposals` */
  check: boolean
}

/** GET /deck/proposals/missing-summary-count response */
export interface GetDeckProposalsMissingSummaryCountResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  count: number
}

/** POST /deck/links request body */
export interface PostDeckLinksRequest {
  tab: string
  book?: string | null
  /** for a dependency, the row that waits */
  item_id: number
  kind: "depends" | "related" | "duplicate" | "milestone" | "theme"
  /** the row it needs first (or is tied to) */
  other_id?: number | null
  /** instead of other_id: the name of another book the row waits on; its title is never written */
  external_db?: string | null
  at?: string | null
}

/** POST /deck/links response */
export interface PostDeckLinksResponse {
  ok: boolean
  book: string
  link: {
    id: number
    kind: string
    item_id: number
    other_id?: number | null
    external_db?: string | null
  }
}

/** DELETE /deck/links/{book}/{link} response */
export interface DeleteDeckLinksBookLinkResponse {
  ok: boolean
  /** the tabs (their ids) the backend has to tell: the holder of a row that waits for nothing now */
  told: string[]
}

/** POST /deck/items/{book}/{item}/labels request body */
export interface PostDeckItemsBookItemLabelsRequest {
  tab: string
  name: string
  at?: string | null
}

/** POST /deck/items/{book}/{item}/labels response */
export interface PostDeckItemsBookItemLabelsResponse {
  ok: boolean
  /** false when the label was tied already; nothing is recorded then */
  changed: boolean
}

/** DELETE /deck/items/{book}/{item}/labels/{name} response */
export interface DeleteDeckItemsBookItemLabelsNameResponse {
  ok: boolean
  /** false when the label was not tied */
  changed: boolean
}

/** GET /deck/labels response */
export interface GetDeckLabelsResponse {
  ok: boolean
  book: string
  labels: ({
      name: string
      /** what the label gathers */
      note?: string | null
      /** who put it on the list */
      added_by?: string | null
      added_at?: string | null
    })[]
}

/** POST /deck/labels/{book} request body */
export interface PostDeckLabelsBookRequest {
  tab: string
  name: string
  /** what the label gathers */
  note: string
  /** the row the change is told on in the operator's changes (a line of the record is a row's), when the tab names one; an addition that names none is on the list and in no line */
  on_row?: number | null
  at?: string | null
}

/** POST /deck/labels/{book} response */
export interface PostDeckLabelsBookResponse {
  ok: boolean
  /** false when the name was on the list already; nothing is changed then */
  added: boolean
}

/** GET /deck/outlook response */
export interface GetDeckOutlookResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  accounts: ({
      account: string
      /** ISO 8601: seven days before the reset; null when the account's reset time is not known */
      window_start?: string | null
      /** ISO 8601: when the account's 7-day window resets (its seven_day_resets_at) */
      window_end?: string | null
      /** how much of the window is used now */
      used_pct?: number | null
      /** 100 less used_pct */
      remaining_pct?: number | null
      /** {head_pct, children_pct, hours, pct}: in % of the account's window, the estimates of the rows with a due in the window, cancelled ones left out */
      planned: Record<string, unknown>
      /** the same for the rows not done yet: what is still to be spent */
      planned_open: Record<string, unknown>
      /** {head_pct, children_pct, hours, pct}: in % of the account's window, what the same rows have cost so far */
      actual: Record<string, unknown>
      /** true when planned_open is more than remaining_pct; null when that cannot be said */
      over?: boolean | null
      /** how many rows count in the window */
      rows: number
    })[]
  /** the day on this machine, YYYY-MM-DD */
  today: string
}

/** GET /deck/calendar response */
export interface GetDeckCalendarResponse {
  /** id, color, title, start, end, all_day and what the calendar holds of the event: location (text or null), description (plain text or null), guests ([{name, email, response}], empty for none), calendar_name, html_link (the address of the event in the calendar's own page; null for none), organizer ({name, email} or null), meeting_url (the address that joins its video meeting; null for none) and attachments ([{title, url}], empty for none). Every address begins with https://. An event only Deck has holds none of them */
  events: (Record<string, unknown>)[]
  unread_calendars: number
}

/** POST /deck/calendar request body */
export interface PostDeckCalendarRequest {
  tab: string
  /** the book the event is kept in; the tab's own book when left out */
  book?: string | null
  title: string
  /** an ISO 8601 time with its offset, or `YYYY-MM-DD` for an all-day event */
  starts_at: string
  /** an ISO 8601 time with its offset not before `starts_at`, or for an all-day event the day after the last one */
  ends_at: string
  /** true when both times are dates (false when left out) */
  all_day?: boolean | null
}

/** POST /deck/calendar response */
export interface PostDeckCalendarResponse {
  ok: boolean
  book: string
  event: {
    id: string
    title: string
    start: string
    end: string
    all_day: boolean
  }
}

/** GET /deck/operator/books response */
export interface GetDeckOperatorBooksResponse {
  ok: boolean
  books: ({
      name: string
      boundary?: string | null
    })[]
  problems: string[]
}

/** GET /agent-messages/deck/your-turn response */
export interface GetAgentMessagesDeckYourTurnResponse {
  ok: boolean
  /** this machine's name */
  machine: string
  /** as `GET /deck/operator/your-turn` gives `open`, for those books only */
  open: ({
      item: {
        id: number
        book: string
        level: "milestone" | "goal" | "project" | "task" | "subtask"
        parent_id?: number | null
        title: string
        description?: string | null
        purpose?: string | null
        /** the tier id of the tab that owns a project */
        owner?: string | null
        /** `operator`, a tier id or a person's name */
        assignee?: string | null
        /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
        counterpart_tab?: string | null
        waiting_on?: string | null
        wait_condition?: string | null
        deliverable?: string | null
        done_condition?: string | null
        done_evidence?: string | null
        state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
        cancel_reason?: string | null
        /** YYYY-MM-DD */
        start_planned?: string | null
        /** YYYY-MM-DD */
        start_actual?: string | null
        /** YYYY-MM-DD */
        due?: string | null
        /** YYYY-MM-DD */
        deadline?: string | null
        deadline_with?: string | null
        health?: "on_track" | "at_risk" | "late" | null
        /** the place among the rows of the same parent */
        position: number
        estimate_head_pct?: number | null
        estimate_children_pct?: number | null
        estimate_hours?: number | null
        actual_head_pct?: number | null
        actual_children_pct?: number | null
        actual_hours?: number | null
        needs_human?: boolean
        conclusion?: string | null
        recommendation?: string | null
        candidates?: string[]
        answer?: string | null
        permanent_key?: string | null
        source_name?: string | null
        source_id?: string | null
        created_at?: string
        updated_at?: string
        /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
        request_text?: string | null
        /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
        next_step?: string | null
        /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
        work_path?: string | null
        /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
        question_due?: string | null
        /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
        done_check?: string | null
        /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
        since_last?: string | null
        /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
        now_state?: string | null
        /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
        outcomes?: string[]
        /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
        origin?: string | null
        /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
        for_whom?: string | null
        /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
        why?: {
          origin?: string | null
          purpose?: string | null
          for_whom?: string | null
          from_above?: string[]
          for_whom_is_operator?: boolean
        }
        /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
        next_check?: string | null
        /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
        due_follows?: string | null
        /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
        overview?: string | null
        /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
        operator_waits?: number[]
        /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
        reviewer?: string | null
        /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
        review_note?: string | null
        /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
        review_passed_at?: string | null
        /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
        state_at?: string | null
        /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
        due_kind?: "sure" | "estimate" | null
        /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
        due_follow?: {
          kind?: "deadline" | "event" | "after" | "operator"
          target?: string | null
          title?: string | null
        } | null
        /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
        held_by?: ("assignee" | "owner" | "reviewer")[]
        labels: string[]
        /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
        marks: string[]
        /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
        rank?: number | null
        /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
        done_at?: string | null
        /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
        derived_state?: "todo" | "doing" | "done_ready" | null
        /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
        progress?: {
          done?: number
          total?: number
          doing?: number
          waiting?: number
          review?: number
          todo?: number
          estimate_pct?: number | null
          actual_pct?: number | null
          projects?: {
            done?: number
            total?: number
          }
          tasks?: {
            done?: number
            total?: number
          }
        } | null
        /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
        situation?: {
          level?: "on_track" | "at_risk" | "late"
          why?: string[]
        } | null
        /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
        theme_counts?: {
          open: number
          late: number
        } | null
        /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
        theme_ids?: number[]
        /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
        milestone_ids?: number[]
        /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
        machine?: string
        /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
        open_url?: string
        /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
        talk_url?: string
      }
      path: (Record<string, unknown>)[]
      order_key: (number | string)[]
      waiting_since?: string | null
      milestones?: (Record<string, unknown>)[]
      recheck?: boolean
      /** the last line of the operator's own (their answer, a sentence with a decision, words a tab carried with `--operator-said`) in the record of the row and of the row above it, read by Deck: when, and the words (the whole sentence; the screen shortens it); null when the operator has not touched it */
      last_touch?: {
        at: string
        words: string
      } | null
    })[]
  /** as `GET /deck/operator/your-turn` gives `answered`, for those books only */
  answered: ({
      item: {
        id: number
        book: string
        level: "milestone" | "goal" | "project" | "task" | "subtask"
        parent_id?: number | null
        title: string
        description?: string | null
        purpose?: string | null
        /** the tier id of the tab that owns a project */
        owner?: string | null
        /** `operator`, a tier id or a person's name */
        assignee?: string | null
        /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
        counterpart_tab?: string | null
        waiting_on?: string | null
        wait_condition?: string | null
        deliverable?: string | null
        done_condition?: string | null
        done_evidence?: string | null
        state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
        cancel_reason?: string | null
        /** YYYY-MM-DD */
        start_planned?: string | null
        /** YYYY-MM-DD */
        start_actual?: string | null
        /** YYYY-MM-DD */
        due?: string | null
        /** YYYY-MM-DD */
        deadline?: string | null
        deadline_with?: string | null
        health?: "on_track" | "at_risk" | "late" | null
        /** the place among the rows of the same parent */
        position: number
        estimate_head_pct?: number | null
        estimate_children_pct?: number | null
        estimate_hours?: number | null
        actual_head_pct?: number | null
        actual_children_pct?: number | null
        actual_hours?: number | null
        needs_human?: boolean
        conclusion?: string | null
        recommendation?: string | null
        candidates?: string[]
        answer?: string | null
        permanent_key?: string | null
        source_name?: string | null
        source_id?: string | null
        created_at?: string
        updated_at?: string
        /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
        request_text?: string | null
        /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
        next_step?: string | null
        /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
        work_path?: string | null
        /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
        question_due?: string | null
        /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
        done_check?: string | null
        /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
        since_last?: string | null
        /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
        now_state?: string | null
        /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
        outcomes?: string[]
        /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
        origin?: string | null
        /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
        for_whom?: string | null
        /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
        why?: {
          origin?: string | null
          purpose?: string | null
          for_whom?: string | null
          from_above?: string[]
          for_whom_is_operator?: boolean
        }
        /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
        next_check?: string | null
        /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
        due_follows?: string | null
        /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
        overview?: string | null
        /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
        operator_waits?: number[]
        /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
        reviewer?: string | null
        /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
        review_note?: string | null
        /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
        review_passed_at?: string | null
        /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
        state_at?: string | null
        /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
        due_kind?: "sure" | "estimate" | null
        /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
        due_follow?: {
          kind?: "deadline" | "event" | "after" | "operator"
          target?: string | null
          title?: string | null
        } | null
        /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
        held_by?: ("assignee" | "owner" | "reviewer")[]
        labels: string[]
        /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
        marks: string[]
        /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
        rank?: number | null
        /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
        done_at?: string | null
        /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
        derived_state?: "todo" | "doing" | "done_ready" | null
        /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
        progress?: {
          done?: number
          total?: number
          doing?: number
          waiting?: number
          review?: number
          todo?: number
          estimate_pct?: number | null
          actual_pct?: number | null
          projects?: {
            done?: number
            total?: number
          }
          tasks?: {
            done?: number
            total?: number
          }
        } | null
        /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
        situation?: {
          level?: "on_track" | "at_risk" | "late"
          why?: string[]
        } | null
        /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
        theme_counts?: {
          open: number
          late: number
        } | null
        /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
        theme_ids?: number[]
        /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
        milestone_ids?: number[]
        /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
        machine?: string
        /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
        open_url?: string
        /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
        talk_url?: string
      }
      path: (Record<string, unknown>)[]
    })[]
  /** as `GET /deck/operator/your-turn` gives `proposals`, for those books only: what the tabs of this machine put forward, for the other machine's screen to read (it decides none of them) */
  proposals: (Record<string, unknown>)[]
  /** the name the other machine's screen writes for this machine (`machine_display_name` of the settings, else `machine_name`; a version before this gave none: the screen then writes the machine's name) */
  machine_display_name?: string
  /** by the id of each agent of this machine's settings: the name the other machine's screen writes for it (a version before this gave none: the screen then says it does not know the agent) */
  agents?: Record<string, string>
}

/** GET /agent-messages/deck/items response */
export interface GetAgentMessagesDeckItemsResponse {
  ok: boolean
  /** this machine's name */
  machine: string
  /** the day on this machine, YYYY-MM-DD */
  today: string
  books: ({
      name: string
      /** company for a book that declares a boundary, personal for one that declares none */
      kind: "company" | "personal"
      items: ({
          id: number
          book: string
          level: "milestone" | "goal" | "project" | "task" | "subtask"
          parent_id?: number | null
          title: string
          description?: string | null
          purpose?: string | null
          /** the tier id of the tab that owns a project */
          owner?: string | null
          /** `operator`, a tier id or a person's name */
          assignee?: string | null
          /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
          counterpart_tab?: string | null
          waiting_on?: string | null
          wait_condition?: string | null
          deliverable?: string | null
          done_condition?: string | null
          done_evidence?: string | null
          state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
          cancel_reason?: string | null
          /** YYYY-MM-DD */
          start_planned?: string | null
          /** YYYY-MM-DD */
          start_actual?: string | null
          /** YYYY-MM-DD */
          due?: string | null
          /** YYYY-MM-DD */
          deadline?: string | null
          deadline_with?: string | null
          health?: "on_track" | "at_risk" | "late" | null
          /** the place among the rows of the same parent */
          position: number
          estimate_head_pct?: number | null
          estimate_children_pct?: number | null
          estimate_hours?: number | null
          actual_head_pct?: number | null
          actual_children_pct?: number | null
          actual_hours?: number | null
          needs_human?: boolean
          conclusion?: string | null
          recommendation?: string | null
          candidates?: string[]
          answer?: string | null
          permanent_key?: string | null
          source_name?: string | null
          source_id?: string | null
          created_at?: string
          updated_at?: string
          /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
          request_text?: string | null
          /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
          next_step?: string | null
          /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
          work_path?: string | null
          /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
          question_due?: string | null
          /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
          done_check?: string | null
          /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
          since_last?: string | null
          /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
          now_state?: string | null
          /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
          outcomes?: string[]
          /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
          origin?: string | null
          /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
          for_whom?: string | null
          /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
          why?: {
            origin?: string | null
            purpose?: string | null
            for_whom?: string | null
            from_above?: string[]
            for_whom_is_operator?: boolean
          }
          /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
          next_check?: string | null
          /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
          due_follows?: string | null
          /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
          overview?: string | null
          /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
          operator_waits?: number[]
          /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
          reviewer?: string | null
          /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
          review_note?: string | null
          /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
          review_passed_at?: string | null
          /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
          state_at?: string | null
          /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
          due_kind?: "sure" | "estimate" | null
          /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
          due_follow?: {
            kind?: "deadline" | "event" | "after" | "operator"
            target?: string | null
            title?: string | null
          } | null
          /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
          held_by?: ("assignee" | "owner" | "reviewer")[]
          labels: string[]
          /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
          marks: string[]
          /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
          rank?: number | null
          /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
          done_at?: string | null
          /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
          derived_state?: "todo" | "doing" | "done_ready" | null
          /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
          progress?: {
            done?: number
            total?: number
            doing?: number
            waiting?: number
            review?: number
            todo?: number
            estimate_pct?: number | null
            actual_pct?: number | null
            projects?: {
              done?: number
              total?: number
            }
            tasks?: {
              done?: number
              total?: number
            }
          } | null
          /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
          situation?: {
            level?: "on_track" | "at_risk" | "late"
            why?: string[]
          } | null
          /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
          theme_counts?: {
            open: number
            late: number
          } | null
          /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
          theme_ids?: number[]
          /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
          milestone_ids?: number[]
          /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
          machine?: string
          /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
          open_url?: string
          /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
          talk_url?: string
        })[]
      links: (Record<string, unknown>)[]
      health_advice: Record<string, string>
      obstacles: Record<string, string[]>
      working_children: Record<string, number>
    })[]
  /** the name the other machine's screen writes for this machine (`machine_display_name` of the settings, else `machine_name`; a version before this gave none: the screen then writes the machine's name) */
  machine_display_name?: string
  /** by the id of each agent of this machine's settings: the name the other machine's screen writes for it (a version before this gave none: the screen then says it does not know the agent) */
  agents?: Record<string, string>
}

/** GET /agent-messages/deck/export/{book} response */
export interface GetAgentMessagesDeckExportBookResponse {
  ok: boolean
  /** this machine's name */
  machine: string
  book: string
  /** the last step of the tables this book has taken */
  schema_version: number
  /** the rows of each carried table, by the table's name, each row by its column names */
  tables: Record<string, (Record<string, unknown>)[]>
}

/** GET /deck/merge-map response */
export interface GetDeckMergeMapResponse {
  ok: boolean
  moves: ({
      machine: string
      book: string
      into: string
      at: string
      /** old number → new number */
      map: Record<string, number>
    })[]
  /** by the key of the setting: {request, ok, at, result} (an `error` code and `detail` in place of `result` for a run the move refused) */
  runs: Record<string, Record<string, unknown>>
  /** by the key of the setting that has not run yet: {why, tried_at} */
  pending: Record<string, Record<string, unknown>>
}

/** POST /agent-messages/deck/change-notices request body */
export interface PostAgentMessagesDeckChangeNoticesRequest {
  /** the key of the note: the same id is never told twice */
  id: string
  title: string
  /** what changed */
  what: string
  /** what the tab does */
  do: string
}

/** POST /agent-messages/deck/change-notices response */
export interface PostAgentMessagesDeckChangeNoticesResponse {
  ok: boolean
  /** this machine's name */
  machine: string
  /** how many running tabs were told now */
  told: number
}

/** POST /agent-messages/deck/decide request body */
export interface PostAgentMessagesDeckDecideRequest {
  /** the id the sending machine wrote the decision down under (uuid4 hex), which this machine asks back */
  decision_id: string
  /** decide the whole proposal, decide one entry, take the proposal back, confirm a row of no proposal */
  kind: "decide" | "entry" | "withdraw" | "confirm"
  book: string
  /** the proposal, for decide, entry and withdraw */
  proposal?: number | null
  /** the entry, for entry */
  entry?: number | null
  /** the row, for confirm */
  item?: number | null
  /** the sentence the operator wrote with the decision (empty: none) */
  note?: string | null
  /** the sending machine's own name for itself (not read: the record names the machine by this machine's own entry of agent_message_peers) */
  from_machine?: string | null
}

/** POST /agent-messages/deck/decide response */
export interface PostAgentMessagesDeckDecideResponse {
  ok: boolean
  /** this machine's name */
  machine: string
  /** decide and entry: how many entries were written */
  settled?: number
  /** decide and entry: how many entries of the proposal are still to be decided */
  left?: number
  /** withdraw: how many entries were taken back */
  taken?: number
  /** the tabs told */
  told?: string[]
  /** confirm: the row as it is now */
  item?: Record<string, unknown>
}

/** GET /agent-messages/deck/decided/{decision_id} response */
export interface GetAgentMessagesDeckDecidedDecisionIdResponse {
  decision_id: string
  kind: string
  book: string
  proposal?: number | null
  entry?: number | null
  item?: number | null
  note: string
}

/** POST /agent-messages/deck/actuals request body */
export interface PostAgentMessagesDeckActualsRequest {
  /** the tier id that holds the row, whose accounts' windows the % is of */
  holder?: string | null
  /** the stretches to count, times with a zone */
  spans: ({
      /** the tab's id on this machine */
      tab: string
      start: string
      end: string
    })[]
}

/** POST /agent-messages/deck/actuals response */
export interface PostAgentMessagesDeckActualsResponse {
  ok: boolean
  /** actual field to its value (% of a 7-day window of this machine's accounts, or hours); null when it could not be counted */
  values: Record<string, unknown>
  /** actual field to the reason code it could not be counted */
  why: Record<string, unknown>
  /** actual field to the models counted at another's price (model to that one) */
  substituted: Record<string, unknown>
  /** the reason code when nothing at all could be counted (the values then mean nothing) */
  blocked?: string | null
}

/** POST /agent-messages/deck/relay request body */
export interface PostAgentMessagesDeckRelayRequest {
  /** the id the sending machine wrote the call down under (uuid4 hex), which this machine asks back */
  relay_id: string
  book: string
  method: "GET" | "POST" | "PATCH" | "PUT" | "DELETE"
  /** the door: `/deck/...` for a tab's call, `/deck/operator/...` for the screen's */
  path: string
  /** the query of the call, text to text */
  query: Record<string, unknown>
  /** the body of the call (null for none) */
  body?: unknown
  caller: {
    /** the tab of the sending machine, null for its operator at the screen */
    tab?: string | null
    tier?: string | null
    machine: string
  }
  /** the operator's words a tab's write rests on, as the sending machine read them from its record of the tab's conversation */
  operator_words?: {
    kind?: "said" | "quote"
    text?: string
  } | null
}

/** POST /agent-messages/deck/relay response */
export type PostAgentMessagesDeckRelayResponse = Record<string, unknown>

/** GET /agent-messages/deck/relayed/{relay_id} response */
export interface GetAgentMessagesDeckRelayedRelayIdResponse {
  relay_id: string
  book: string
  method: string
  path: string
  query: Record<string, unknown>
  /** the body carried */
  body?: unknown
  caller: Record<string, unknown>
  operator_words?: Record<string, unknown> | null
}

/** POST /agent-messages/deck/notice request body */
export interface PostAgentMessagesDeckNoticeRequest {
  /** the book the notice is about */
  book: string
  /** the id of the line the sending machine kept the notice under (`pending_notices`), which this machine asks back */
  notice: number
  /** the kind of the notice (assigned, answered, did, ...) */
  kind: string
  /** the row the notice is about */
  item: number
  /** the words the kind carries */
  detail: string
  /** the tab of this machine to tell (exactly one of tab and tier) */
  tab?: string | null
  /** the tier whose tab on this machine is to be told */
  tier?: string | null
}

/** POST /agent-messages/deck/notice response */
export interface PostAgentMessagesDeckNoticeResponse {
  ok: boolean
  /** the tab that was told */
  to: string
  /** true: the notice was delivered before and nothing was typed */
  duplicate?: boolean
}

/** GET /agent-messages/deck/notice-sent/{book}/{notice_id} response */
export interface GetAgentMessagesDeckNoticeSentBookNoticeIdResponse {
  ok: boolean
  kind: string
  item: number
  detail: string
  /** whom the notice is owed to as it was kept: the tab as `<machine>:<tab id>`, or the tier */
  to: string
}

/** GET /deck/operator/your-turn response */
export interface GetDeckOperatorYourTurnResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  /** not done and not cancelled, in the one order of what to do: sorted by `order_key` (a blocked row below every row that is not blocked, a row with a deadline within 3 days above the rest, then the hand order of its own book, then the nearer due day, the name of the book and the id), whatever the book; a row put away for someday has no place in its book and comes last. The open rows of the other machines' books that have no boundary are in it too, each with `item.machine` and an `order_key` that ends with the machine */
  open: ({
      item: {
        id: number
        book: string
        level: "milestone" | "goal" | "project" | "task" | "subtask"
        parent_id?: number | null
        title: string
        description?: string | null
        purpose?: string | null
        /** the tier id of the tab that owns a project */
        owner?: string | null
        /** `operator`, a tier id or a person's name */
        assignee?: string | null
        /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
        counterpart_tab?: string | null
        waiting_on?: string | null
        wait_condition?: string | null
        deliverable?: string | null
        done_condition?: string | null
        done_evidence?: string | null
        state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
        cancel_reason?: string | null
        /** YYYY-MM-DD */
        start_planned?: string | null
        /** YYYY-MM-DD */
        start_actual?: string | null
        /** YYYY-MM-DD */
        due?: string | null
        /** YYYY-MM-DD */
        deadline?: string | null
        deadline_with?: string | null
        health?: "on_track" | "at_risk" | "late" | null
        /** the place among the rows of the same parent */
        position: number
        estimate_head_pct?: number | null
        estimate_children_pct?: number | null
        estimate_hours?: number | null
        actual_head_pct?: number | null
        actual_children_pct?: number | null
        actual_hours?: number | null
        needs_human?: boolean
        conclusion?: string | null
        recommendation?: string | null
        candidates?: string[]
        answer?: string | null
        permanent_key?: string | null
        source_name?: string | null
        source_id?: string | null
        created_at?: string
        updated_at?: string
        /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
        request_text?: string | null
        /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
        next_step?: string | null
        /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
        work_path?: string | null
        /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
        question_due?: string | null
        /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
        done_check?: string | null
        /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
        since_last?: string | null
        /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
        now_state?: string | null
        /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
        outcomes?: string[]
        /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
        origin?: string | null
        /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
        for_whom?: string | null
        /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
        why?: {
          origin?: string | null
          purpose?: string | null
          for_whom?: string | null
          from_above?: string[]
          for_whom_is_operator?: boolean
        }
        /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
        next_check?: string | null
        /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
        due_follows?: string | null
        /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
        overview?: string | null
        /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
        operator_waits?: number[]
        /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
        reviewer?: string | null
        /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
        review_note?: string | null
        /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
        review_passed_at?: string | null
        /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
        state_at?: string | null
        /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
        due_kind?: "sure" | "estimate" | null
        /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
        due_follow?: {
          kind?: "deadline" | "event" | "after" | "operator"
          target?: string | null
          title?: string | null
        } | null
        /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
        held_by?: ("assignee" | "owner" | "reviewer")[]
        labels: string[]
        /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
        marks: string[]
        /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
        rank?: number | null
        /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
        done_at?: string | null
        /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
        derived_state?: "todo" | "doing" | "done_ready" | null
        /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
        progress?: {
          done?: number
          total?: number
          doing?: number
          waiting?: number
          review?: number
          todo?: number
          estimate_pct?: number | null
          actual_pct?: number | null
          projects?: {
            done?: number
            total?: number
          }
          tasks?: {
            done?: number
            total?: number
          }
        } | null
        /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
        situation?: {
          level?: "on_track" | "at_risk" | "late"
          why?: string[]
        } | null
        /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
        theme_counts?: {
          open: number
          late: number
        } | null
        /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
        theme_ids?: number[]
        /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
        milestone_ids?: number[]
        /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
        machine?: string
        /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
        open_url?: string
        /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
        talk_url?: string
      }
      /** goal, project, task above the subtask, the goal first */
      path: ({
          id: number
          level: string
          title: string
          /** the key of a standing row, null for any other row */
          permanent_key?: string | null
          /** who the row is given to (a tier id, `operator`, a person); the screen finds the tier of a row from the rows above it */
          assignee?: string | null
          /** the row's owner (a tier id for a project) */
          owner?: string | null
        })[]
      /** [blocked (0 or 1), no deadline within 3 days (0 or 1), the place (`rank`) in its own book, the due day (9999-12-31 when none), the book, the id]: compared part by part, it puts the rows of every book in the one order of what to do, and the screen puts rows read at different times together by it */
      order_key: (number | string)[]
      /** when the row began to wait for the operator, read from its record (the last line that put `waiting_on` on the operator, gave the row to them, or made it for them; the row's own `created_at` when the record says none): the screen's order of who has waited longest */
      waiting_since?: string | null
      /** the milestones not yet closed that the project above the row works toward (the nearest project of its `path`), by their day: the screen groups the questions by them */
      milestones?: ({
          id: number
          title: string
          due?: string | null
        })[]
      /** what the row asks of the operator: `question` (a task that waits on them, or a request that holds a recommendation: they answer it), `review` (a row in review whose reviewer is the operator: they pass it or send it back) or `do` (a request with no recommendation: they do it with their own hands and press "did it"); a row of an older machine carries none and is a question unless it is a request with no recommendation */
      kind?: "question" | "do" | "review"
      /** true when the tab that made this request is checking whether it is still needed: the request is open past its due day and that tab was asked once for that due day (`recheck` line of the record); the screen marks the card "the maker is checking" and keeps the row in the list. False when the due day was moved, or for a row that is not a request */
      recheck?: boolean
      /** the last line of the operator's own (their answer, a sentence with a decision, words a tab carried with `--operator-said`) in the record of the row and of the row above it, read by Deck: when, and the words (the whole sentence; the screen shortens it); null when the operator has not touched it */
      last_touch?: {
        at: string
        words: string
      } | null
    })[]
  /** answered within the last 7 days, newest first, with the answer in the row (the screen shows them under `answered`): a request done (counted from its last move to done) and a task whose question was answered (counted from the line of the record that wrote the answer). The answered rows of the other machines' books that have no boundary are in it too, each with `item.machine` */
  answered: ({
      item: {
        id: number
        book: string
        level: "milestone" | "goal" | "project" | "task" | "subtask"
        parent_id?: number | null
        title: string
        description?: string | null
        purpose?: string | null
        /** the tier id of the tab that owns a project */
        owner?: string | null
        /** `operator`, a tier id or a person's name */
        assignee?: string | null
        /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
        counterpart_tab?: string | null
        waiting_on?: string | null
        wait_condition?: string | null
        deliverable?: string | null
        done_condition?: string | null
        done_evidence?: string | null
        state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
        cancel_reason?: string | null
        /** YYYY-MM-DD */
        start_planned?: string | null
        /** YYYY-MM-DD */
        start_actual?: string | null
        /** YYYY-MM-DD */
        due?: string | null
        /** YYYY-MM-DD */
        deadline?: string | null
        deadline_with?: string | null
        health?: "on_track" | "at_risk" | "late" | null
        /** the place among the rows of the same parent */
        position: number
        estimate_head_pct?: number | null
        estimate_children_pct?: number | null
        estimate_hours?: number | null
        actual_head_pct?: number | null
        actual_children_pct?: number | null
        actual_hours?: number | null
        needs_human?: boolean
        conclusion?: string | null
        recommendation?: string | null
        candidates?: string[]
        answer?: string | null
        permanent_key?: string | null
        source_name?: string | null
        source_id?: string | null
        created_at?: string
        updated_at?: string
        /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
        request_text?: string | null
        /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
        next_step?: string | null
        /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
        work_path?: string | null
        /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
        question_due?: string | null
        /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
        done_check?: string | null
        /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
        since_last?: string | null
        /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
        now_state?: string | null
        /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
        outcomes?: string[]
        /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
        origin?: string | null
        /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
        for_whom?: string | null
        /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
        why?: {
          origin?: string | null
          purpose?: string | null
          for_whom?: string | null
          from_above?: string[]
          for_whom_is_operator?: boolean
        }
        /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
        next_check?: string | null
        /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
        due_follows?: string | null
        /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
        overview?: string | null
        /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
        operator_waits?: number[]
        /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
        reviewer?: string | null
        /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
        review_note?: string | null
        /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
        review_passed_at?: string | null
        /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
        state_at?: string | null
        /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
        due_kind?: "sure" | "estimate" | null
        /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
        due_follow?: {
          kind?: "deadline" | "event" | "after" | "operator"
          target?: string | null
          title?: string | null
        } | null
        /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
        held_by?: ("assignee" | "owner" | "reviewer")[]
        labels: string[]
        /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
        marks: string[]
        /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
        rank?: number | null
        /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
        done_at?: string | null
        /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
        derived_state?: "todo" | "doing" | "done_ready" | null
        /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
        progress?: {
          done?: number
          total?: number
          doing?: number
          waiting?: number
          review?: number
          todo?: number
          estimate_pct?: number | null
          actual_pct?: number | null
          projects?: {
            done?: number
            total?: number
          }
          tasks?: {
            done?: number
            total?: number
          }
        } | null
        /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
        situation?: {
          level?: "on_track" | "at_risk" | "late"
          why?: string[]
        } | null
        /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
        theme_counts?: {
          open: number
          late: number
        } | null
        /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
        theme_ids?: number[]
        /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
        milestone_ids?: number[]
        /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
        machine?: string
        /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
        open_url?: string
        /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
        talk_url?: string
      }
      path: ({
          id: number
          level: string
          title: string
          /** the key of a standing row, null for any other row */
          permanent_key?: string | null
          /** who the row is given to (a tier id, `operator`, a person); the screen finds the tier of a row from the rows above it */
          assignee?: string | null
          /** the row's owner (a tier id for a project) */
          owner?: string | null
        })[]
      /** the dos that stand under the answered task and are not closed (what the operator still does after this answer), in the order they were made */
      dos?: ({
          id: number
          title: string
          state: string
        })[]
    })[]
  /** the rows the operator asked for (they keep the words of the request, `request_text`) that were done by someone else within the last 14 days and that the operator has not marked seen, newest first (the screen shows them in the watch group of your turn; seeing one takes it off) */
  news: ({
      /** the line of the record that moved the row to done: what the operator marks seen (`POST /deck/operator/changes/seen`), as for a change */
      event_id: number
      at: string
      /** the tab that closed the row */
      writer_id: string
      item: {
        id: number
        book: string
        level: "milestone" | "goal" | "project" | "task" | "subtask"
        parent_id?: number | null
        title: string
        description?: string | null
        purpose?: string | null
        /** the tier id of the tab that owns a project */
        owner?: string | null
        /** `operator`, a tier id or a person's name */
        assignee?: string | null
        /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
        counterpart_tab?: string | null
        waiting_on?: string | null
        wait_condition?: string | null
        deliverable?: string | null
        done_condition?: string | null
        done_evidence?: string | null
        state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
        cancel_reason?: string | null
        /** YYYY-MM-DD */
        start_planned?: string | null
        /** YYYY-MM-DD */
        start_actual?: string | null
        /** YYYY-MM-DD */
        due?: string | null
        /** YYYY-MM-DD */
        deadline?: string | null
        deadline_with?: string | null
        health?: "on_track" | "at_risk" | "late" | null
        /** the place among the rows of the same parent */
        position: number
        estimate_head_pct?: number | null
        estimate_children_pct?: number | null
        estimate_hours?: number | null
        actual_head_pct?: number | null
        actual_children_pct?: number | null
        actual_hours?: number | null
        needs_human?: boolean
        conclusion?: string | null
        recommendation?: string | null
        candidates?: string[]
        answer?: string | null
        permanent_key?: string | null
        source_name?: string | null
        source_id?: string | null
        created_at?: string
        updated_at?: string
        /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
        request_text?: string | null
        /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
        next_step?: string | null
        /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
        work_path?: string | null
        /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
        question_due?: string | null
        /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
        done_check?: string | null
        /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
        since_last?: string | null
        /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
        now_state?: string | null
        /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
        outcomes?: string[]
        /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
        origin?: string | null
        /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
        for_whom?: string | null
        /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
        why?: {
          origin?: string | null
          purpose?: string | null
          for_whom?: string | null
          from_above?: string[]
          for_whom_is_operator?: boolean
        }
        /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
        next_check?: string | null
        /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
        due_follows?: string | null
        /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
        overview?: string | null
        /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
        operator_waits?: number[]
        /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
        reviewer?: string | null
        /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
        review_note?: string | null
        /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
        review_passed_at?: string | null
        /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
        state_at?: string | null
        /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
        due_kind?: "sure" | "estimate" | null
        /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
        due_follow?: {
          kind?: "deadline" | "event" | "after" | "operator"
          target?: string | null
          title?: string | null
        } | null
        /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
        held_by?: ("assignee" | "owner" | "reviewer")[]
        labels: string[]
        /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
        marks: string[]
        /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
        rank?: number | null
        /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
        done_at?: string | null
        /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
        derived_state?: "todo" | "doing" | "done_ready" | null
        /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
        progress?: {
          done?: number
          total?: number
          doing?: number
          waiting?: number
          review?: number
          todo?: number
          estimate_pct?: number | null
          actual_pct?: number | null
          projects?: {
            done?: number
            total?: number
          }
          tasks?: {
            done?: number
            total?: number
          }
        } | null
        /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
        situation?: {
          level?: "on_track" | "at_risk" | "late"
          why?: string[]
        } | null
        /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
        theme_counts?: {
          open: number
          late: number
        } | null
        /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
        theme_ids?: number[]
        /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
        milestone_ids?: number[]
        /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
        machine?: string
        /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
        open_url?: string
        /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
        talk_url?: string
      }
    })[]
  /** what the tabs put forward for the operator to decide: a bundle for each tab and name, with its live entries (a row that is still provisional, a change not decided yet); a bundle with nothing left is not here */
  proposals: ({
      /** null for the bundle of provisional rows that are in no proposal */
      id?: number | null
      book: string
      /** the name the tab gave the bundle, else its day */
      name: string
      /** the tab that put forward last (a bundle is one of a tier and a name, whichever of the tier's tabs put rows in it): the conversation the screen goes to */
      tab?: string | null
      /** whether that tab is still there (a sleeping one is); the screen shows "to the conversation" for a bundle whose tab is alive and the button that takes the proposal back for one whose tab is gone (false for the bundle of no proposal) */
      tab_alive: boolean
      /** the one line that says why */
      reason: string
      /** the one sentence that says what the proposal does; empty for a bundle made before it was kept, and for the bundle of provisional rows that are in no proposal */
      summary: string
      /** the gist of the conversation the proposal came out of; empty for a bundle made before it was kept */
      context: string
      /** what happened since the operator last touched this matter and why the proposal comes now; empty for a bundle made before it was kept */
      since_last?: string
      /** how things stand now; empty as `since_last` is */
      now_state?: string
      /** what the operator would see happen if they pass it; empty as `since_last` is */
      if_passed?: string
      /** the last line of the operator's own (their answer, a sentence with a decision, words a tab carried with `--operator-said`) in the records of the rows the bundle holds and of the rows above them, read by Deck; null when they have not touched it */
      last_touch?: {
        at: string
        words: string
      } | null
      /** the id of the tier of the tab that put it forward (written when the bundle was made); for a bundle made before it was kept and for the bundle of no proposal, the tier of the owner of its first row; null when there is none */
      tier?: string | null
      created_at: string
      /** only for a bundle of another machine (its books that have no boundary): the machine it is kept on, as this machine's configuration names it; the screen reads it and decides none of it here */
      machine?: string
      /** only with `machine`: the page that takes the operator to the conversation of the proposal in the other machine's client (`<url>/?deck=talk&book=<book>&proposal=<id>&summary=<summary>`), which the screen opens for "Talk ›" */
      talk_url?: string
      entries: ({
          /** the id of the entry, null for a provisional row that is in no proposal */
          id?: number | null
          /** add = a row put forward as provisional; change = a change to a row that is there, not written until it is confirmed */
          kind: "add" | "change"
          item: {
            id: number
            book: string
            level: "milestone" | "goal" | "project" | "task" | "subtask"
            parent_id?: number | null
            title: string
            description?: string | null
            purpose?: string | null
            /** the tier id of the tab that owns a project */
            owner?: string | null
            /** `operator`, a tier id or a person's name */
            assignee?: string | null
            /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
            counterpart_tab?: string | null
            waiting_on?: string | null
            wait_condition?: string | null
            deliverable?: string | null
            done_condition?: string | null
            done_evidence?: string | null
            state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
            cancel_reason?: string | null
            /** YYYY-MM-DD */
            start_planned?: string | null
            /** YYYY-MM-DD */
            start_actual?: string | null
            /** YYYY-MM-DD */
            due?: string | null
            /** YYYY-MM-DD */
            deadline?: string | null
            deadline_with?: string | null
            health?: "on_track" | "at_risk" | "late" | null
            /** the place among the rows of the same parent */
            position: number
            estimate_head_pct?: number | null
            estimate_children_pct?: number | null
            estimate_hours?: number | null
            actual_head_pct?: number | null
            actual_children_pct?: number | null
            actual_hours?: number | null
            needs_human?: boolean
            conclusion?: string | null
            recommendation?: string | null
            candidates?: string[]
            answer?: string | null
            permanent_key?: string | null
            source_name?: string | null
            source_id?: string | null
            created_at?: string
            updated_at?: string
            /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
            request_text?: string | null
            /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
            next_step?: string | null
            /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
            work_path?: string | null
            /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
            question_due?: string | null
            /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
            done_check?: string | null
            /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
            since_last?: string | null
            /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
            now_state?: string | null
            /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
            outcomes?: string[]
            /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
            origin?: string | null
            /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
            for_whom?: string | null
            /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
            why?: {
              origin?: string | null
              purpose?: string | null
              for_whom?: string | null
              from_above?: string[]
              for_whom_is_operator?: boolean
            }
            /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
            next_check?: string | null
            /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
            due_follows?: string | null
            /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
            overview?: string | null
            /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
            operator_waits?: number[]
            /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
            reviewer?: string | null
            /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
            review_note?: string | null
            /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
            review_passed_at?: string | null
            /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
            state_at?: string | null
            /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
            due_kind?: "sure" | "estimate" | null
            /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
            due_follow?: {
              kind?: "deadline" | "event" | "after" | "operator"
              target?: string | null
              title?: string | null
            } | null
            /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
            held_by?: ("assignee" | "owner" | "reviewer")[]
            labels: string[]
            /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
            marks: string[]
            /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
            rank?: number | null
            /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
            done_at?: string | null
            /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
            derived_state?: "todo" | "doing" | "done_ready" | null
            /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
            progress?: {
              done?: number
              total?: number
              doing?: number
              waiting?: number
              review?: number
              todo?: number
              estimate_pct?: number | null
              actual_pct?: number | null
              projects?: {
                done?: number
                total?: number
              }
              tasks?: {
                done?: number
                total?: number
              }
            } | null
            /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
            situation?: {
              level?: "on_track" | "at_risk" | "late"
              why?: string[]
            } | null
            /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
            theme_counts?: {
              open: number
              late: number
            } | null
            /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
            theme_ids?: number[]
            /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
            milestone_ids?: number[]
            /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
            machine?: string
            /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
            open_url?: string
            /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
            talk_url?: string
          }
          /** the rows above the row, the goal first */
          path: ({
              id: number
              level: string
              title: string
              /** the key of a standing row, null for any other row */
              permanent_key?: string | null
              /** who the row is given to (a tier id, `operator`, a person); the screen finds the tier of a row from the rows above it */
              assignee?: string | null
              /** the row's owner (a tier id for a project) */
              owner?: string | null
            })[]
          /** for a change: `{field: {from, to}}` of title, done_condition, deadline and deadline_with (from and to as written), and of parent_id (from and to as `{id, level, title}` or null) */
          changes: Record<string, unknown>
          /** for a change: the reason, when the row is to be cancelled */
          cancel?: string | null
          /** for an add of a row that was put back to provisional (`tabs deck provisional`): the state it was in, which confirming writes back (todo, doing, waiting or someday); null for a row that was made provisional */
          back_to?: string | null
          /** what the decision of this entry would be refused for now, as the codes the refusal would carry (`missing_field:<name>`, `parent_must_be:project`, `parent_closed:<number>`, `open_row_below:<number>`...), by the one function that says what a confirming is refused for; empty when it would pass. The screen marks the entry that has some and decides the others */
          problems?: string[]
        })[]
      /** how many of the bundle's entries have `problems`; a bundle that has some waits for its tab to mend it and is not in `count` */
      blocked?: number
    })[]
  /** how many sittings the changes a tab made on its own and the operator has not seen make (one for each tab and day: the pairs of `writer_id` and the day on this machine of `at` (the time moved to the machine's own zone, as the name of a bundle is) over `GET /deck/operator/changes`) */
  changed_count: number
  /** how many things wait on this machine for the operator to act: its rows in `open` and the bundles in `proposals` that have no entry with `problems` (the number on the screen's band; `changed_count` and `news` are only looked at and are not in it, and the other machines' rows are not counted) */
  count: number
  /** by the name of every declared book of this machine: `company` for a book that declares a boundary, `personal` for one that declares none (the screen splits the rows and the proposals by it; every row of another machine is of a book with no boundary, so personal) */
  book_kinds: Record<string, "company" | "personal">
  /** every other machine this machine's configuration names (`agent_message_peers`), whether it answered or not; empty when there is none */
  peer_machines: string[]
  /** the machines that gave no picture this time (the rows of such a machine are not shown, whatever was read from it before), as the tickets name them */
  peer_unreachable: string[]
  /** by machine in `peer_unreachable`: why it gave no picture */
  peer_down: Record<string, {
      /** asleep = off the tailnet (asleep, no power or no network); backend_stopped = on the tailnet and its backend does not answer; not_given = it answers but not with this picture (a version without the doors, or one that does not list this machine) */
      reason: "asleep" | "backend_stopped" | "not_given"
      /** an ISO time: when the tailnet last saw the machine (only for `asleep`, and only when it says) */
      last_seen?: string | null
    }>
  /** this machine's own name (`machine_name` of the settings), which the screen heads the rows of this machine with when it puts every machine's rows in one list */
  machine: string
  /** the name the operator reads for this machine (`machine_display_name` of the settings, else `machine_name`): the heading and the tag of this machine's rows are written with it */
  machine_display_name: string
  /** by the id of each agent of this machine's settings (`agents.<id>`, the first part of a tier id): the name the screen writes for it (`display_name`, the id in capitals when none is set) */
  agents: Record<string, string>
  /** by machine that gave its picture: that machine's table of agent names, as `agents` (an agent id is that machine's own, so a row of that machine is named by this table, never by this machine's) */
  peer_agents: Record<string, Record<string, string>>
  /** by machine that gave its picture: the name that machine gave for itself (`machine_display_name`); a machine that gave none is left out, and the screen writes its name */
  peer_machine_names: Record<string, string>
}

/** GET /deck/operator/changes response */
export interface GetDeckOperatorChangesResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  /** the lines marked `review` that no `reviewed` line names yet, newest first */
  changes: ({
      book: string
      /** the id of the line of the record (what `seen` takes) */
      event_id: number
      /** the row the line is about (for `reordered`, the row that moved: its siblings are in `GET /deck/operator/items`) */
      item_id: number
      /** the time of the line, ISO 8601 with its offset */
      at: string
      /** the tab that wrote it */
      writer_id: string
      /** whether that tab is still there (a sleeping one is); the screen shows "to the conversation" on the card of a tab that is alive and none on one whose tab is gone */
      writer_alive: boolean
      /** what the line says happened */
      kind: "created" | "fields_changed" | "state_changed" | "reordered"
      /** `created`: `{level, title, parent_id, state, review: true}` (and `by_tier`, `operator_said` when the tab wrote them); `fields_changed`: `{<field>: {from, to}, review: true}` for one field (`title`, `done_condition` or `deliverable`), a line for each field; `state_changed`: `{from, to: "cancelled", reason, review: true}` (`reason` is the words the tab gave for the cancel); `reordered`: `{from, to, review: true}` where `from` and `to` are the row's places among its siblings (integers), a line for each row that moved */
      payload: Record<string, unknown>
      item: {
        id: number
        book: string
        level: "milestone" | "goal" | "project" | "task" | "subtask"
        parent_id?: number | null
        title: string
        description?: string | null
        purpose?: string | null
        /** the tier id of the tab that owns a project */
        owner?: string | null
        /** `operator`, a tier id or a person's name */
        assignee?: string | null
        /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
        counterpart_tab?: string | null
        waiting_on?: string | null
        wait_condition?: string | null
        deliverable?: string | null
        done_condition?: string | null
        done_evidence?: string | null
        state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
        cancel_reason?: string | null
        /** YYYY-MM-DD */
        start_planned?: string | null
        /** YYYY-MM-DD */
        start_actual?: string | null
        /** YYYY-MM-DD */
        due?: string | null
        /** YYYY-MM-DD */
        deadline?: string | null
        deadline_with?: string | null
        health?: "on_track" | "at_risk" | "late" | null
        /** the place among the rows of the same parent */
        position: number
        estimate_head_pct?: number | null
        estimate_children_pct?: number | null
        estimate_hours?: number | null
        actual_head_pct?: number | null
        actual_children_pct?: number | null
        actual_hours?: number | null
        needs_human?: boolean
        conclusion?: string | null
        recommendation?: string | null
        candidates?: string[]
        answer?: string | null
        permanent_key?: string | null
        source_name?: string | null
        source_id?: string | null
        created_at?: string
        updated_at?: string
        /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
        request_text?: string | null
        /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
        next_step?: string | null
        /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
        work_path?: string | null
        /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
        question_due?: string | null
        /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
        done_check?: string | null
        /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
        since_last?: string | null
        /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
        now_state?: string | null
        /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
        outcomes?: string[]
        /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
        origin?: string | null
        /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
        for_whom?: string | null
        /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
        why?: {
          origin?: string | null
          purpose?: string | null
          for_whom?: string | null
          from_above?: string[]
          for_whom_is_operator?: boolean
        }
        /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
        next_check?: string | null
        /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
        due_follows?: string | null
        /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
        overview?: string | null
        /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
        operator_waits?: number[]
        /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
        reviewer?: string | null
        /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
        review_note?: string | null
        /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
        review_passed_at?: string | null
        /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
        state_at?: string | null
        /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
        due_kind?: "sure" | "estimate" | null
        /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
        due_follow?: {
          kind?: "deadline" | "event" | "after" | "operator"
          target?: string | null
          title?: string | null
        } | null
        /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
        held_by?: ("assignee" | "owner" | "reviewer")[]
        labels: string[]
        /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
        marks: string[]
        /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
        rank?: number | null
        /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
        done_at?: string | null
        /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
        derived_state?: "todo" | "doing" | "done_ready" | null
        /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
        progress?: {
          done?: number
          total?: number
          doing?: number
          waiting?: number
          review?: number
          todo?: number
          estimate_pct?: number | null
          actual_pct?: number | null
          projects?: {
            done?: number
            total?: number
          }
          tasks?: {
            done?: number
            total?: number
          }
        } | null
        /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
        situation?: {
          level?: "on_track" | "at_risk" | "late"
          why?: string[]
        } | null
        /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
        theme_counts?: {
          open: number
          late: number
        } | null
        /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
        theme_ids?: number[]
        /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
        milestone_ids?: number[]
        /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
        machine?: string
        /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
        open_url?: string
        /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
        talk_url?: string
      }
    })[]
}

/** POST /deck/operator/changes/seen request body */
export interface PostDeckOperatorChangesSeenRequest {
  book: string
  /** the `event_id` of each change seen */
  event_ids: number[]
  /** how the operator looked at them (left out: seen): `reverted` when they put the changes back first, which the tab that wrote them is always told */
  decision?: "seen" | "reverted" | null
  /** a sentence the operator wrote with it (empty or left out: none): kept as a line of the record of each row the lines are of, and said to the tab that wrote them */
  note?: string | null
  /** what the card of these changes is called, in the notice to the tab (left out: the day and how many rows) */
  label?: string | null
}

/** POST /deck/operator/changes/seen response */
export interface PostDeckOperatorChangesSeenResponse {
  ok: boolean
  /** how many lines were marked (an id that is not a change not yet seen is left out) */
  seen: number
  /** the tabs told (the tab that wrote the changes, when it is still there and there was a sentence to say or the changes were put back) */
  told: string[]
}

/** GET /deck/operator/items response */
export interface GetDeckOperatorItemsResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  /** the day on this machine, YYYY-MM-DD */
  today: string
  books: ({
      name: string
      /** company for a book that declares a boundary, personal for one that declares none */
      kind: "company" | "personal"
      items: ({
          id: number
          book: string
          level: "milestone" | "goal" | "project" | "task" | "subtask"
          parent_id?: number | null
          title: string
          description?: string | null
          purpose?: string | null
          /** the tier id of the tab that owns a project */
          owner?: string | null
          /** `operator`, a tier id or a person's name */
          assignee?: string | null
          /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
          counterpart_tab?: string | null
          waiting_on?: string | null
          wait_condition?: string | null
          deliverable?: string | null
          done_condition?: string | null
          done_evidence?: string | null
          state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
          cancel_reason?: string | null
          /** YYYY-MM-DD */
          start_planned?: string | null
          /** YYYY-MM-DD */
          start_actual?: string | null
          /** YYYY-MM-DD */
          due?: string | null
          /** YYYY-MM-DD */
          deadline?: string | null
          deadline_with?: string | null
          health?: "on_track" | "at_risk" | "late" | null
          /** the place among the rows of the same parent */
          position: number
          estimate_head_pct?: number | null
          estimate_children_pct?: number | null
          estimate_hours?: number | null
          actual_head_pct?: number | null
          actual_children_pct?: number | null
          actual_hours?: number | null
          needs_human?: boolean
          conclusion?: string | null
          recommendation?: string | null
          candidates?: string[]
          answer?: string | null
          permanent_key?: string | null
          source_name?: string | null
          source_id?: string | null
          created_at?: string
          updated_at?: string
          /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
          request_text?: string | null
          /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
          next_step?: string | null
          /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
          work_path?: string | null
          /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
          question_due?: string | null
          /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
          done_check?: string | null
          /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
          since_last?: string | null
          /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
          now_state?: string | null
          /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
          outcomes?: string[]
          /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
          origin?: string | null
          /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
          for_whom?: string | null
          /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
          why?: {
            origin?: string | null
            purpose?: string | null
            for_whom?: string | null
            from_above?: string[]
            for_whom_is_operator?: boolean
          }
          /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
          next_check?: string | null
          /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
          due_follows?: string | null
          /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
          overview?: string | null
          /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
          operator_waits?: number[]
          /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
          reviewer?: string | null
          /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
          review_note?: string | null
          /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
          review_passed_at?: string | null
          /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
          state_at?: string | null
          /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
          due_kind?: "sure" | "estimate" | null
          /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
          due_follow?: {
            kind?: "deadline" | "event" | "after" | "operator"
            target?: string | null
            title?: string | null
          } | null
          /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
          held_by?: ("assignee" | "owner" | "reviewer")[]
          labels: string[]
          /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
          marks: string[]
          /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
          rank?: number | null
          /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
          done_at?: string | null
          /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
          derived_state?: "todo" | "doing" | "done_ready" | null
          /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
          progress?: {
            done?: number
            total?: number
            doing?: number
            waiting?: number
            review?: number
            todo?: number
            estimate_pct?: number | null
            actual_pct?: number | null
            projects?: {
              done?: number
              total?: number
            }
            tasks?: {
              done?: number
              total?: number
            }
          } | null
          /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
          situation?: {
            level?: "on_track" | "at_risk" | "late"
            why?: string[]
          } | null
          /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
          theme_counts?: {
            open: number
            late: number
          } | null
          /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
          theme_ids?: number[]
          /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
          milestone_ids?: number[]
          /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
          machine?: string
          /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
          open_url?: string
          /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
          talk_url?: string
        })[]
      links: ({
          id: number
          kind: "depends" | "related" | "duplicate" | "milestone" | "theme"
          item_id: number
          other_id?: number | null
          external_db?: string | null
        })[]
      /** by row id: the health Deck advises for a goal or project where it differs from what the owner set */
      health_advice: Record<string, string>
      /** by row id of a goal or project that has late tasks (open, past their due) under it: their titles, by the ids of the tasks */
      obstacles: Record<string, string[]>
      /** by row id of an open subtask: how many child tabs that took it up (a `started` line of its record) are working now; a subtask with none is left out */
      working_children: Record<string, number>
    })[]
  /** a block for each other machine that gave its picture this time, read each time the screen asks and kept nowhere; read only (the screen offers no write for these rows) */
  machines: ({
      /** the other machine, as this machine's configuration names it */
      machine: string
      books: ({
          name: string
          /** always personal: a book with no boundary is the only kind another machine gives */
          kind?: "company" | "personal"
          machine: string
          items: ({
              id: number
              book: string
              level: "milestone" | "goal" | "project" | "task" | "subtask"
              parent_id?: number | null
              title: string
              description?: string | null
              purpose?: string | null
              /** the tier id of the tab that owns a project */
              owner?: string | null
              /** `operator`, a tier id or a person's name */
              assignee?: string | null
              /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
              counterpart_tab?: string | null
              waiting_on?: string | null
              wait_condition?: string | null
              deliverable?: string | null
              done_condition?: string | null
              done_evidence?: string | null
              state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
              cancel_reason?: string | null
              /** YYYY-MM-DD */
              start_planned?: string | null
              /** YYYY-MM-DD */
              start_actual?: string | null
              /** YYYY-MM-DD */
              due?: string | null
              /** YYYY-MM-DD */
              deadline?: string | null
              deadline_with?: string | null
              health?: "on_track" | "at_risk" | "late" | null
              /** the place among the rows of the same parent */
              position: number
              estimate_head_pct?: number | null
              estimate_children_pct?: number | null
              estimate_hours?: number | null
              actual_head_pct?: number | null
              actual_children_pct?: number | null
              actual_hours?: number | null
              needs_human?: boolean
              conclusion?: string | null
              recommendation?: string | null
              candidates?: string[]
              answer?: string | null
              permanent_key?: string | null
              source_name?: string | null
              source_id?: string | null
              created_at?: string
              updated_at?: string
              /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
              request_text?: string | null
              /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
              next_step?: string | null
              /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
              work_path?: string | null
              /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
              question_due?: string | null
              /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
              done_check?: string | null
              /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
              since_last?: string | null
              /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
              now_state?: string | null
              /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
              outcomes?: string[]
              /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
              origin?: string | null
              /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
              for_whom?: string | null
              /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
              why?: {
                origin?: string | null
                purpose?: string | null
                for_whom?: string | null
                from_above?: string[]
                for_whom_is_operator?: boolean
              }
              /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
              next_check?: string | null
              /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
              due_follows?: string | null
              /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
              overview?: string | null
              /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
              operator_waits?: number[]
              /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
              reviewer?: string | null
              /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
              review_note?: string | null
              /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
              review_passed_at?: string | null
              /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
              state_at?: string | null
              /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
              due_kind?: "sure" | "estimate" | null
              /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
              due_follow?: {
                kind?: "deadline" | "event" | "after" | "operator"
                target?: string | null
                title?: string | null
              } | null
              /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
              held_by?: ("assignee" | "owner" | "reviewer")[]
              labels: string[]
              /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
              marks: string[]
              /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
              rank?: number | null
              /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
              done_at?: string | null
              /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
              derived_state?: "todo" | "doing" | "done_ready" | null
              /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
              progress?: {
                done?: number
                total?: number
                doing?: number
                waiting?: number
                review?: number
                todo?: number
                estimate_pct?: number | null
                actual_pct?: number | null
                projects?: {
                  done?: number
                  total?: number
                }
                tasks?: {
                  done?: number
                  total?: number
                }
              } | null
              /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
              situation?: {
                level?: "on_track" | "at_risk" | "late"
                why?: string[]
              } | null
              /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
              theme_counts?: {
                open: number
                late: number
              } | null
              /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
              theme_ids?: number[]
              /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
              milestone_ids?: number[]
              /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
              machine: string
              /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
              open_url: string
              /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
              talk_url: string
            })[]
          links?: (Record<string, unknown>)[]
          health_advice?: Record<string, string>
          obstacles?: Record<string, string[]>
          working_children?: Record<string, number>
        })[]
    })[]
  /** as `book_kinds` of `GET /deck/operator/your-turn`: by the name of every declared book of this machine, the books kept on another machine included (one that does not answer too, so that `books` being short of a book does not change what the screen splits by) */
  book_kinds: Record<string, "company" | "personal">
  /** every other machine this machine's configuration names (`agent_message_peers`), whether it answered or not; empty when there is none */
  peer_machines: string[]
  /** the machines that gave no picture this time (the rows of such a machine are not shown, whatever was read from it before), as the tickets name them */
  peer_unreachable: string[]
  /** by machine in `peer_unreachable`: why it gave no picture */
  peer_down: Record<string, {
      /** asleep = off the tailnet (asleep, no power or no network); backend_stopped = on the tailnet and its backend does not answer; not_given = it answers but not with this picture (a version without the doors, or one that does not list this machine) */
      reason: "asleep" | "backend_stopped" | "not_given"
      /** an ISO time: when the tailnet last saw the machine (only for `asleep`, and only when it says) */
      last_seen?: string | null
    }>
  /** this machine's own name (`machine_name` of the settings), which the screen heads the rows of this machine with when it puts every machine's rows in one list */
  machine: string
  /** the name the operator reads for this machine (`machine_display_name` of the settings, else `machine_name`): the heading and the tag of this machine's rows are written with it */
  machine_display_name: string
  /** by the id of each agent of this machine's settings (`agents.<id>`, the first part of a tier id): the name the screen writes for it (`display_name`, the id in capitals when none is set) */
  agents: Record<string, string>
  /** by machine that gave its picture: that machine's table of agent names, as `agents` (an agent id is that machine's own, so a row of that machine is named by this table, never by this machine's) */
  peer_agents: Record<string, Record<string, string>>
  /** by machine that gave its picture: the name that machine gave for itself (`machine_display_name`); a machine that gave none is left out, and the screen writes its name */
  peer_machine_names: Record<string, string>
}

/** GET /deck/operator/items/{book}/{item}/record response */
export interface GetDeckOperatorItemsBookItemRecordResponse {
  ok: boolean
  events: ({
      id: number
      at: string
      writer_kind: "human" | "tab"
      writer_id: string
      kind: string
      payload: Record<string, unknown>
    })[]
  /** the entries of the `log.md` of the row's folder (`work_path`), in the order of the file; none for a row with no folder, or when the folder is not inside the agent's folder and the boundary of the book (a path with `..` or a link to the outside is not read). Text that does not fit the form of an entry is not dropped: what comes before the first heading is one entry with no `at`, and a line inside an entry that is none of the three is in its `body` */
  work_log: ({
      /** the heading of the entry (`## YYYY-MM-DD HH:MM`, Japan time) as an ISO 8601 time with its offset; null for the text before the first heading */
      at?: string | null
      /** the line `- 起きた事:` */
      what?: string | null
      /** the line `- 決め:` */
      decided?: string | null
      /** the line `- 次の 1 手:` */
      next?: string | null
      /** what in the entry is none of the three lines, as it was written */
      body?: string | null
    })[]
  /** the entries of the work done on the row (`tabs deck log`), newest first: a line of the record each, written whether the row has a folder or not (a row with a folder also has them in its `log.md`) */
  notes: ({
      at: string
      writer_id: string
      /** what happened */
      what?: string | null
      /** what was decided */
      decided?: string | null
      /** the next step */
      next?: string | null
    })[]
}

/** GET /deck/operator/items/{book}/{item}/questions response */
export interface GetDeckOperatorItemsBookItemQuestionsResponse {
  ok: boolean
  /** the newest first; none for a row that was never asked */
  questions: ({
      id: number
      item_id: number
      /** the question, in the words the operator reads */
      title: string
      since_last?: string | null
      now_state?: string | null
      /** one sentence for each candidate, in the order of `candidates` */
      outcomes: string[]
      candidates: string[]
      recommendation?: string | null
      conclusion?: string | null
      /** YYYY-MM-DD, the day the answer was due */
      question_due?: string | null
      /** true when only a human may answer it */
      needs_human: boolean
      /** the tab that asked */
      asked_by?: string | null
      /** an ISO 8601 time with its offset */
      asked_at: string
      /** null while the question waits */
      answer?: string | null
      answered_by?: string | null
      /** an ISO 8601 time with its offset */
      answered_at?: string | null
    })[]
}

/** GET /deck/operator/items/{book}/{item}/timeline response[i] */
export interface GetDeckOperatorItemsBookItemTimelineResponseItem {
  /** an ISO 8601 time with the offset `+09:00` */
  at: string
  /** `done`: the row was closed (`line` is the first paragraph of its proof of done, up to the first blank line), `decided`: a decision written in the work done on the row, `answered`: the operator answered a question of the row (`line` is the answer) */
  kind: "done" | "decided" | "answered"
  /** the row the entry is of */
  item_id: number
  /** the title of that row */
  title: string
  line: string
  /** for `done`: the lines of the proof after its first blank line, each a reference to what was made (a pull request, a commit, a path, a command); empty for the other kinds */
  refs: string[]
}

export type GetDeckOperatorItemsBookItemTimelineResponse = GetDeckOperatorItemsBookItemTimelineResponseItem[]

/** GET /deck/operator/outlook response */
export interface GetDeckOperatorOutlookResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  accounts: ({
      account: string
      /** ISO 8601: seven days before the reset; null when the account's reset time is not known */
      window_start?: string | null
      /** ISO 8601: when the account's 7-day window resets (its seven_day_resets_at) */
      window_end?: string | null
      /** how much of the window is used now */
      used_pct?: number | null
      /** 100 less used_pct */
      remaining_pct?: number | null
      /** {head_pct, children_pct, hours, pct}: in % of the account's window, the estimates of the rows with a due in the window, cancelled ones left out */
      planned: Record<string, unknown>
      /** the same for the rows not done yet: what is still to be spent */
      planned_open: Record<string, unknown>
      /** {head_pct, children_pct, hours, pct}: in % of the account's window, what the same rows have cost so far */
      actual: Record<string, unknown>
      /** true when planned_open is more than remaining_pct; null when that cannot be said */
      over?: boolean | null
      /** how many rows count in the window */
      rows: number
    })[]
  /** the day on this machine, YYYY-MM-DD */
  today: string
}

/** GET /deck/operator/labels response */
export interface GetDeckOperatorLabelsResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  ok: boolean
  /** by name, once each, in the order the names sort */
  labels: ({
      name: string
      /** what the label gathers */
      note?: string | null
    })[]
}

/** GET /deck/operator/view-presets response */
export interface GetDeckOperatorViewPresetsResponse {
  ok: boolean
  /** false on a machine with no platform root, which keeps none */
  available: boolean
  presets: ({
      /** the name the operator gave the view; it stands once for a screen */
      name: string
      /** the screen the view is for (`tasks` for the task seat, `page` for the page of a row, `turn` for the questions and the dos of your turn) */
      screen: string
      /** how the screen shows its rows: the kind (table, kanban, gantt; `turn` for your turn, whose view holds the filters, the headings stacked, the order stacked and the columns shown), the filters, the row kind (theme, milestone, project or task), the headings stacked, the order stacked, the columns shown, how done rows show, whether requests, provisional rows and cancelled rows show, whether a project's tasks are cut by label */
      view: Record<string, unknown>
    })[]
  /** the name of the preset each screen opens with, by screen */
  defaults: Record<string, string>
}

/** PUT /deck/operator/view-presets request body */
export interface PutDeckOperatorViewPresetsRequest {
  presets?: ({
      /** the name the operator gave the view; it stands once for a screen */
      name: string
      /** the screen the view is for (`tasks` for the task seat, `page` for the page of a row, `turn` for the questions and the dos of your turn) */
      screen: string
      /** how the screen shows its rows: the kind (table, kanban, gantt; `turn` for your turn, whose view holds the filters, the headings stacked, the order stacked and the columns shown), the filters, the row kind (theme, milestone, project or task), the headings stacked, the order stacked, the columns shown, how done rows show, whether requests, provisional rows and cancelled rows show, whether a project's tasks are cut by label */
      view: Record<string, unknown>
    })[]
  /** the name of the preset each screen opens with, by screen */
  defaults?: Record<string, string>
}

/** PUT /deck/operator/view-presets response */
export interface PutDeckOperatorViewPresetsResponse {
  ok: boolean
  available: boolean
  presets: ({
      /** the name the operator gave the view; it stands once for a screen */
      name: string
      /** the screen the view is for (`tasks` for the task seat, `page` for the page of a row, `turn` for the questions and the dos of your turn) */
      screen: string
      /** how the screen shows its rows: the kind (table, kanban, gantt; `turn` for your turn, whose view holds the filters, the headings stacked, the order stacked and the columns shown), the filters, the row kind (theme, milestone, project or task), the headings stacked, the order stacked, the columns shown, how done rows show, whether requests, provisional rows and cancelled rows show, whether a project's tasks are cut by label */
      view: Record<string, unknown>
    })[]
  /** the name of the preset each screen opens with, by screen */
  defaults: Record<string, string>
}

/** GET /deck/operator/calendar response */
export interface GetDeckOperatorCalendarResponse {
  /** the books of the read that the machine keeping them did not answer for (asleep, its backend stopped, or a version with no door for it), each with the machine, why (`asleep`, `backend_stopped`, `not_given`) and when it was last seen; the answer holds the books kept here only for them. Present only when the read names a book kept on the other machine (`peer:<machine>`) */
  unreachable_books?: ({
      book: string
      machine: string
      why?: string | null
      last_seen?: string | null
    })[]
  /** id, color, title, start, end, all_day, the book each is of and what the calendar holds of it: location, description, guests, calendar_name, html_link, organizer, meeting_url, attachments (as in GET /deck/calendar) */
  events: (Record<string, unknown>)[]
  /** the calendars that could not be read, over the books */
  unread_calendars: number
  /** one line for each book read: how many of its calendars could not be read, and the code its read failed with (null when it was read) */
  books: ({
      book: string
      unread_calendars: number
      /** calendar_not_configured or calendar_unreachable */
      error?: string | null
    })[]
}

/** POST /deck/operator/answer request body */
export interface PostDeckOperatorAnswerRequest {
  book: string
  item_id: number
  /** the operator's words (not read when recommend is true) */
  text?: string | null
  /** true takes the row's recommendation as the answer */
  recommend?: boolean | null
}

/** POST /deck/operator/answer response */
export interface PostDeckOperatorAnswerResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
  /** the tabs (their ids) the backend has to tell of the answer */
  told: string[]
}

/** POST /deck/operator/tabs/{tab}/open response */
export interface PostDeckOperatorTabsTabOpenResponse {
  ok: boolean
  tab: string
  title: string
  /** asleep = the tab was asleep or had no claude running (it starts the same way), running = it was open already */
  was: "asleep" | "running"
  /** true when a claude was started for the tab by this call */
  opened: boolean
}

/** POST /deck/operator/items/{book}/{item}/conversation response */
export interface PostDeckOperatorItemsBookItemConversationResponse {
  ok: boolean
  /** the tab the screen moves to */
  tab: string
  title: string
  /** asleep = the tab was asleep or had no claude running (it starts the same way), running = it was open already */
  was: "asleep" | "running"
  /** true when a claude was started for the tab by this call */
  opened: boolean
  /** true when the row is open, its own tab was gone or there was none, and the tab that holds the row took the row over (it is the row's counterpart tab from now on); false for an answered or cancelled row, which is handed to no one */
  taken_over: boolean
}

/** POST /deck/operator/items/{book}/{item}/message request body */
export interface PostDeckOperatorItemsBookItemMessageRequest {
  /** what the operator wrote; blank is refused as 400 deck_message_empty */
  text: string
}

/** POST /deck/operator/items/{book}/{item}/message response */
export interface PostDeckOperatorItemsBookItemMessageResponse {
  ok: boolean
  /** the tab the words were sent to */
  tab: string
  /** true when the tab was stopped by the account hold and the message waits for it; false when it was delivered */
  kept: boolean
}

/** POST /deck/operator/proposals/{book}/{proposal}/conversation response */
export interface PostDeckOperatorProposalsBookProposalConversationResponse {
  ok: boolean
  /** the tab the screen moves to */
  tab: string
  title: string
  was: "asleep" | "running"
  opened: boolean
}

/** POST /deck/operator/proposals/{book}/{proposal}/withdraw request body */
export interface PostDeckOperatorProposalsBookProposalWithdrawRequest {
  /** a sentence the operator wrote with the decision (empty or left out: none): kept as a line of the record of each row the proposal holds, and said to the tab that put the proposal forward in the notice that it was taken back */
  note?: string | null
}

/** POST /deck/operator/proposals/{book}/{proposal}/withdraw response */
export interface PostDeckOperatorProposalsBookProposalWithdrawResponse {
  ok: boolean
  /** how many entries were taken back */
  taken: number
  /** the tabs told (the tab that put the proposal forward, when it is still there) */
  told: string[]
}

/** POST /deck/operator/confirm request body */
export interface PostDeckOperatorConfirmRequest {
  book: string
  item_id: number
}

/** POST /deck/operator/confirm response */
export interface PostDeckOperatorConfirmResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
}

/** POST /deck/operator/proposals/{book}/{proposal}/decide request body */
export interface PostDeckOperatorProposalsBookProposalDecideRequest {
  /** a sentence the operator wrote with the decision (empty or left out: none): kept as a line of the record of each row the decision settled, and said to the tab that put the proposal forward in the notice that the proposal was decided */
  note?: string | null
}

/** POST /deck/operator/proposals/{book}/{proposal}/decide response */
export interface PostDeckOperatorProposalsBookProposalDecideResponse {
  ok: boolean
  /** how many entries were written */
  settled: number
  /** how many entries of the proposal are still to be decided */
  left: number
  /** the tabs told (the tab that put the proposal forward, when nothing is left) */
  told: string[]
}

/** POST /deck/operator/proposals/{book}/{proposal}/entries/{entry}/confirm request body */
export interface PostDeckOperatorProposalsBookProposalEntriesEntryConfirmRequest {
  /** a sentence the operator wrote with the decision (empty or left out: none): kept as a line of the record of the row, and said to the tab that put the proposal forward (also while other entries of the proposal are left to decide) */
  note?: string | null
}

/** POST /deck/operator/proposals/{book}/{proposal}/entries/{entry}/confirm response */
export interface PostDeckOperatorProposalsBookProposalEntriesEntryConfirmResponse {
  ok: boolean
  settled: number
  left: number
  told: string[]
}

/** POST /deck/operator/peers/{machine}/decide request body */
export interface PostDeckOperatorPeersMachineDecideRequest {
  /** decide the whole proposal, decide one entry, take the proposal back, confirm a row of no proposal */
  kind: "decide" | "entry" | "withdraw" | "confirm"
  book: string
  proposal?: number | null
  entry?: number | null
  item?: number | null
  /** the sentence the operator wrote with the decision (empty or left out: none) */
  note?: string | null
}

/** POST /deck/operator/peers/{machine}/decide response */
export interface PostDeckOperatorPeersMachineDecideResponse {
  ok: boolean
  /** the machine that wrote it */
  machine: string
  settled?: number
  left?: number
  taken?: number
  told?: string[]
  item?: Record<string, unknown>
}

/** POST /deck/operator/items request body */
export interface PostDeckOperatorItemsRequest {
  book: string
  /** the fields of the row, as on POST /deck/items; a state of provisional is allowed here */
  fields: Record<string, unknown>
  source?: string | null
  at?: string | null
}

/** POST /deck/operator/items response */
export interface PostDeckOperatorItemsResponse {
  ok: boolean
  created: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
}

/** PATCH /deck/operator/items/{book}/{item} request body */
export interface PatchDeckOperatorItemsBookItemRequest {
  changes: Record<string, unknown>
  at?: string | null
}

/** PATCH /deck/operator/items/{book}/{item} response */
export interface PatchDeckOperatorItemsBookItemResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
}

/** POST /deck/operator/items/{book}/{item}/review request body */
export interface PostDeckOperatorItemsBookItemReviewRequest {
  verdict: "pass" | "fix"
  /** why it is sent back (asked of `fix`) */
  reason?: string | null
}

/** POST /deck/operator/items/{book}/{item}/review response */
export interface PostDeckOperatorItemsBookItemReviewResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
  told: string[]
}

/** POST /deck/operator/items/{book}/{item}/state request body */
export interface PostDeckOperatorItemsBookItemStateRequest {
  to: "todo" | "doing" | "waiting" | "someday" | "done" | "cancelled"
  reason?: string | null
  evidence?: string | null
  /** the due day (YYYY-MM-DD) the move writes with it, for a row brought back from someday; not with a done (400 deck_refused `due_not_with_done`) */
  due?: string | null
  at?: string | null
}

/** POST /deck/operator/items/{book}/{item}/state response */
export interface PostDeckOperatorItemsBookItemStateResponse {
  ok: boolean
  item: {
    id: number
    book: string
    level: "milestone" | "goal" | "project" | "task" | "subtask"
    parent_id?: number | null
    title: string
    description?: string | null
    purpose?: string | null
    /** the tier id of the tab that owns a project */
    owner?: string | null
    /** `operator`, a tier id or a person's name */
    assignee?: string | null
    /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
    counterpart_tab?: string | null
    waiting_on?: string | null
    wait_condition?: string | null
    deliverable?: string | null
    done_condition?: string | null
    done_evidence?: string | null
    state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
    cancel_reason?: string | null
    /** YYYY-MM-DD */
    start_planned?: string | null
    /** YYYY-MM-DD */
    start_actual?: string | null
    /** YYYY-MM-DD */
    due?: string | null
    /** YYYY-MM-DD */
    deadline?: string | null
    deadline_with?: string | null
    health?: "on_track" | "at_risk" | "late" | null
    /** the place among the rows of the same parent */
    position: number
    estimate_head_pct?: number | null
    estimate_children_pct?: number | null
    estimate_hours?: number | null
    actual_head_pct?: number | null
    actual_children_pct?: number | null
    actual_hours?: number | null
    needs_human?: boolean
    conclusion?: string | null
    recommendation?: string | null
    candidates?: string[]
    answer?: string | null
    permanent_key?: string | null
    source_name?: string | null
    source_id?: string | null
    created_at?: string
    updated_at?: string
    /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
    request_text?: string | null
    /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
    next_step?: string | null
    /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
    work_path?: string | null
    /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
    question_due?: string | null
    /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
    done_check?: string | null
    /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
    since_last?: string | null
    /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
    now_state?: string | null
    /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
    outcomes?: string[]
    /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
    origin?: string | null
    /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
    for_whom?: string | null
    /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
    why?: {
      origin?: string | null
      purpose?: string | null
      for_whom?: string | null
      from_above?: string[]
      for_whom_is_operator?: boolean
    }
    /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
    next_check?: string | null
    /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
    due_follows?: string | null
    /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
    overview?: string | null
    /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
    operator_waits?: number[]
    /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
    reviewer?: string | null
    /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
    review_note?: string | null
    /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
    review_passed_at?: string | null
    /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
    state_at?: string | null
    /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
    due_kind?: "sure" | "estimate" | null
    /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
    due_follow?: {
      kind?: "deadline" | "event" | "after" | "operator"
      target?: string | null
      title?: string | null
    } | null
    /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
    held_by?: ("assignee" | "owner" | "reviewer")[]
    labels: string[]
    /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
    marks: string[]
    /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
    rank?: number | null
    /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
    done_at?: string | null
    /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
    derived_state?: "todo" | "doing" | "done_ready" | null
    /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
    progress?: {
      done?: number
      total?: number
      doing?: number
      waiting?: number
      review?: number
      todo?: number
      estimate_pct?: number | null
      actual_pct?: number | null
      projects?: {
        done?: number
        total?: number
      }
      tasks?: {
        done?: number
        total?: number
      }
    } | null
    /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
    situation?: {
      level?: "on_track" | "at_risk" | "late"
      why?: string[]
    } | null
    /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
    theme_counts?: {
      open: number
      late: number
    } | null
    /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
    theme_ids?: number[]
    /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
    milestone_ids?: number[]
    /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
    machine?: string
    /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
    open_url?: string
    /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
    talk_url?: string
  }
  told: string[]
}

/** POST /deck/operator/links request body */
export interface PostDeckOperatorLinksRequest {
  book: string
  /** for a milestone line, the project */
  item_id: number
  kind: "depends" | "related" | "duplicate" | "milestone" | "theme"
  /** the row it is tied to (for a milestone line, the milestone) */
  other_id: number
  at?: string | null
}

/** POST /deck/operator/links response */
export interface PostDeckOperatorLinksResponse {
  ok: boolean
  book: string
  link: {
    id: number
    kind: string
    item_id: number
    other_id?: number | null
    external_db?: string | null
  }
}

/** DELETE /deck/operator/links/{book}/{link} response */
export interface DeleteDeckOperatorLinksBookLinkResponse {
  ok: boolean
  told: string[]
}

/** POST /deck/operator/items/{book}/reorder request body */
export interface PostDeckOperatorItemsBookReorderRequest {
  parent_id?: number | null
  ids: number[]
}

/** POST /deck/operator/items/{book}/reorder response */
export interface PostDeckOperatorItemsBookReorderResponse {
  ok: boolean
  items: ({
      id: number
      book: string
      level: "milestone" | "goal" | "project" | "task" | "subtask"
      parent_id?: number | null
      title: string
      description?: string | null
      purpose?: string | null
      /** the tier id of the tab that owns a project */
      owner?: string | null
      /** `operator`, a tier id or a person's name */
      assignee?: string | null
      /** of a row of the operator's, or of a task that waits on the operator: the tab that holds the question, talks with the operator and writes the answer */
      counterpart_tab?: string | null
      waiting_on?: string | null
      wait_condition?: string | null
      deliverable?: string | null
      done_condition?: string | null
      done_evidence?: string | null
      state: "provisional" | "todo" | "doing" | "waiting" | "review" | "someday" | "done" | "cancelled"
      cancel_reason?: string | null
      /** YYYY-MM-DD */
      start_planned?: string | null
      /** YYYY-MM-DD */
      start_actual?: string | null
      /** YYYY-MM-DD */
      due?: string | null
      /** YYYY-MM-DD */
      deadline?: string | null
      deadline_with?: string | null
      health?: "on_track" | "at_risk" | "late" | null
      /** the place among the rows of the same parent */
      position: number
      estimate_head_pct?: number | null
      estimate_children_pct?: number | null
      estimate_hours?: number | null
      actual_head_pct?: number | null
      actual_children_pct?: number | null
      actual_hours?: number | null
      needs_human?: boolean
      conclusion?: string | null
      recommendation?: string | null
      candidates?: string[]
      answer?: string | null
      permanent_key?: string | null
      source_name?: string | null
      source_id?: string | null
      created_at?: string
      updated_at?: string
      /** the first words of a request as they were said: written when the row is made and never changed after (`request_text_fixed`); null for a row made without it */
      request_text?: string | null
      /** the one sentence that says what is done next on a task: its owner rewrites it as the work moves; null for a row with none */
      next_step?: string | null
      /** where the row keeps its writing (its `log.md`): a folder path from the folder of the agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`; written by `tabs deck work` only (no write sets it); null for a row with none */
      work_path?: string | null
      /** YYYY-MM-DD: the day the question a task waits on (`waiting_on` operator) is to be answered by; written by `tabs deck ask --due` and emptied by the answer (no other write sets it); the task's own `due` is not moved by it; null for a row that asks nothing */
      question_due?: string | null
      /** how the machine sees a request made for the operator is done: `<kind> <arguments>` with a kind of `vm_stopped <name or UUID>`, `process_gone <pid file>`, `port_closed <port>` or `branch_gone <repo> <branch>` (judged over the repository's own references, the network is never asked) (never a command: the line is read, not run); the backend of the machine that holds the book looks every ten minutes and closes the row, with the check and what it saw as the proof, when it holds; a line that is not one of these is refused (`invalid_check:<reason>`); null for a row with none */
      done_check?: string | null
      /** what happened since the operator last touched the question and why it is asked again (1 to 3 lines); written by `tabs deck ask` (`--since-last`), null for a row that asks none and for a question asked before it was kept */
      since_last?: string | null
      /** how things stand now, in words the operator reads; written by `tabs deck ask` (`--now`), null as `since_last` is */
      now_state?: string | null
      /** for each candidate, in the order of `candidates`, what the operator would see happen if they chose it; written by `tabs deck ask` (`--outcome`), empty as `since_last` is null */
      outcomes?: string[]
      /** where the row came from, the proof of why it was made: `/?ses=<tab id>&at=<time>` (the link to the conversation the operator said it in, written by Deck for a row made with `--request` or on the operator's words) or the address of the meeting or thread the tab names (`--origin`); a project is refused without one (`missing_field:origin`); null for a row made before it was kept */
      origin?: string | null
      /** who receives what a project makes (`--for-whom`); asked of a project made in a book of a company (`missing_field:for_whom`); null for a row that names none */
      for_whom?: string | null
      /** the origin, the purpose and whom the row is for as the screens show them: a task and a request that hold none show the ones of the row above (`from_above` names them), and a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`); only on the rows of a book read (`GET /deck/items`, `GET /deck/items/{book}/{item}`) */
      why?: {
        origin?: string | null
        purpose?: string | null
        for_whom?: string | null
        from_above?: string[]
        for_whom_is_operator?: boolean
      }
      /** YYYY-MM-DD: the day a waiting row is looked at next (`--next-check`); asked when a tab puts a project, a task or a request into waiting (`missing_field:next_check`) and emptied when it leaves waiting; when the day is past the holder is told and the row carries the mark `next_check_passed`; null for a row that does not wait */
      next_check?: string | null
      /** what the due day was fitted to (`--due-follows`): `deadline:<row>`, `event:<event id>`, `after:<row>` or `operator` (a due day the operator's words gave, which Deck writes itself); null for a due day that is only an estimate */
      due_follows?: string | null
      /** the overview of a theme (`--overview`): what there is under it and what it was put up to aim at; the screens call it 概要 */
      overview?: string | null
      /** the rows the row waits behind (down its `depends` lines) that wait for the operator: it then carries the mark `waits_on_operator`; only on the rows of a book read */
      operator_waits?: number[]
      /** who must look at a task or request before it is done (`--reviewer`): a tier id or `operator`, never the tier that holds the row (`reviewer_is_assignee`); null for a row nobody reviews */
      reviewer?: string | null
      /** what the reviewer is asked to look at: one sentence and a link, written by `tabs deck submit --show` only; null for a row never put out */
      review_note?: string | null
      /** when the reviewer passed the row; null until then, emptied when it is put out again or the reviewer changes. A row with a reviewer and none is not done (`review_not_passed`) */
      review_passed_at?: string | null
      /** when the last line of the record that moved the row into its state was written; only on the rows of a book read */
      state_at?: string | null
      /** `sure` for a due day that follows something (`due_follows` is set), `estimate` for the rest (every due day written before it was kept); null for a row with no due day; only on the rows of a book read */
      due_kind?: "sure" | "estimate" | null
      /** what the due day follows as the screens show it: `kind` (`deadline`, `event`, `after` or `operator`), `target` (the row number or the event id, null for `operator`) and `title` (the title of that row or event, null when it is the operator's word or the target is gone); null for an estimate; only on the rows of a book read */
      due_follow?: {
        kind?: "deadline" | "event" | "after" | "operator"
        target?: string | null
        title?: string | null
      } | null
      /** only in `mine`: how the row is the tab's: `assignee` (it is assigned to the tier) `owner` (it is a task under a project the tier owns) and `reviewer` (it is in review and the tier is its reviewer); each that holds */
      held_by?: ("assignee" | "owner" | "reviewer")[]
      labels: string[]
      /** the marks of the row: late_start, overdue, due_passed, date_soon, due_after_deadline, open_too_long, size_off_guide, wait_has_condition, wait_stale, someday_stale, next_check_passed */
      marks: string[]
      /** the place in the one order of what to do (0 first); null for a row the order leaves out (a goal, a project, a closed or someday row) */
      rank?: number | null
      /** when the record last moved the row into done (the time of that line, not `updated_at`, which any later change moves); null for a row that is not done */
      done_at?: string | null
      /** only a project: where it stands by the rows just under it, worked out and never kept (`state` is what the owner wrote and stays as it is): `todo` nothing under it has begun, `doing` one has begun, waits or is done, `done_ready` nothing under it is open and at least one is done, so its owner may close it; a cancelled row is not counted; null for any other level; only on the rows of a book read */
      derived_state?: "todo" | "doing" | "done_ready" | null
      /** only a project and a milestone. A milestone's is `{projects, tasks}` and nothing else: `projects` counts the projects tied to it (and to the milestones under it), `tasks` the tasks put directly under it by `parent_id` (and directly under the milestones under it), each as `done` of `total`; a task inside a project is not in `tasks` (the project counts it, so nothing is counted twice); a cancelled row is in neither number, a provisional or `someday` row counts as not done. A project's: the rows just under it (its tasks), a cancelled row left out, so `total` is `done + doing + waiting + review + todo`; a provisional or `someday` row is in `todo`, a row in review is in `review`, a project that is not closed counts as what its own tasks came to; `estimate_pct` and `actual_pct` are the head's and the children's shares of the 7-day window added up from the leaves in and under the row (null where nothing is estimated, or done); null for any other level; only on the rows of a book read */
      progress?: {
        done?: number
        total?: number
        doing?: number
        waiting?: number
        review?: number
        todo?: number
        estimate_pct?: number | null
        actual_pct?: number | null
        projects?: {
          done?: number
          total?: number
        }
        tasks?: {
          done?: number
          total?: number
        }
      } | null
      /** only a project and a milestone: how it is going, judged and never set by hand; `level` is `late` when an open row (itself included) is past its due day or deadline, `at_risk` when its end day is 3 days away or less while rows under it are open, when a waiting row's next-check day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (8 hours a day), else `on_track`; `why` is a sentence for each reason, empty for `on_track`; null for any other level; only on the rows of a book read */
      situation?: {
        level?: "on_track" | "at_risk" | "late"
        why?: string[]
      } | null
      /** only a theme: it has no state, no progress and no situation, only how many rows under it are open (not done or cancelled) and how many of those are past their due day or deadline, counting every row under it (by its parent, by theme lines, and through milestones to their projects) once; null for any other level */
      theme_counts?: {
        open: number
        late: number
      } | null
      /** the themes the row sits under: for a theme, a project and a milestone the one of its `parent_id` first and then its theme lines (`kind` theme) in the order they were made; for a task the theme it sits directly under; empty for the rest */
      theme_ids?: number[]
      /** the milestones a project or a milestone works toward directly (its milestone lines, `item_id` the row); empty for the rest */
      milestone_ids?: number[]
      /** only in a row of another machine's Deck that the screen's `GET /deck/operator/your-turn` and `GET /deck/operator/items` carry: the machine it is kept on, as this machine's configuration names it (a row of this machine has none) */
      machine?: string
      /** only with `machine`: the page of the row in the other machine's client (`<url>/?deck=item&book=<book>&id=<id>`), which the screen opens for "open there" */
      open_url?: string
      /** only with `machine`: the page that takes the operator to the row's conversation in the other machine's client (`<url>/?deck=talk&book=<book>&id=<id>&title=<title>`), which the screen opens for "Talk ›"; that client asks its own backend which tab holds the row */
      talk_url?: string
    })[]
}

/** POST /agent-messages/relayed request body */
export interface PostAgentMessagesRelayedRequest {
  /** 宛先のタブの id か名前 (= この機械のタブ) */
  to: string
  /** 送り主のタブの名前 */
  from_title: string
  /** 送り主のタブの id (= 相手の機械での id) */
  from_session: string
  /** 本文 */
  text: string
  /** 送り主のタブで人が最後に打った発話 (= 送り手の backend が記録から読んだ物。 任意)。 文字列でない物・空白だけの物・20000 字を超える物は 400 にせず本文だけ届け、 理由 bad_operator_said を返す */
  operator_said_text?: string
}

/** POST /agent-messages/relayed response */
export interface PostAgentMessagesRelayedResponse {
  ok: boolean
  delivered?: boolean
  /** 届け先のタブの id */
  to: string
  /** 届いた発話を封筒に入れたか (= 発話が無い連絡は false) */
  operator_said: boolean
  /** 発話が届いたのに入れなかった時の理由: bad_operator_said・peer_not_trusted (= 相手の設定 operator_said が false)・peer_unverified (= 相手が問い返しで認めなかった)・receiver_unknown・check_failed・boundary_not_read・refused */
  operator_said_left_out?: string
  /** 宛先が口座の止める線で止まっていて動ける口座が無いので、 起こさずに預かったか */
  kept?: boolean
}

/** GET /agent-messages/tabs response */
export interface GetAgentMessagesTabsResponse {
  tabs: ({
      id: string
      title: string
      /** そのタブへ連絡が届くか (= claude が動いているか、 連絡で起動できる) */
      running: boolean
      /** 動いている claude の状態 (= Claude Code の記録の status)。 居なければ null。 相手の tabs list の状態の欄になる */
      status?: string | null
      /** 眠らせてあるか (= backend/sleep/)。 claude が居ない時の状態の欄が `眠り` になる */
      asleep?: boolean
    })[]
}

/** GET /agent-messages/peer-said/{message_id} response */
export interface GetAgentMessagesPeerSaidMessageIdResponse {
  /** 連絡の id (= relay の message_id) */
  message_id: string
  /** 宛先のタブ (= relay の to。 相手の名前を外した部分) */
  to: string
  /** 送り主のタブの id (= relay の from_session) */
  from_session: string
  /** 本文の UTF-8 の sha256 (= 小文字の hex) */
  text_sha256: string
  /** 運んだ人の発話 */
  operator_said_text: string
}

/** GET /usage-cost response */
export interface GetUsageCostResponse {
  account: string
  /** epoch seconds; an answer written at it is counted */
  since: number
  /** epoch seconds, not included; the time of counting when none was asked */
  until: number
  /** what the answers cost by the table of model prices (= the settings' model_prices) */
  usd: number
  /** the conversation records with at least one answer in the span */
  sessions: number
  answers: number
  /** the tokens of the answers whose model the table does not hold; their cost is in no sum */
  unpriced_tokens: number
  /** model to its USD */
  usd_by_model: Record<string, unknown>
  /** the other accounts that write their records into the same folder, so that the sums are theirs too */
  shared_with: string[]
  /** model to the model whose price it was counted at, for each model the table does not hold that was counted at the newest price of its family (empty: none) */
  substituted_models: Record<string, unknown>
}

/** GET /agent-messages/usage-cost response */
export interface GetAgentMessagesUsageCostResponse {
  account: string
  /** epoch seconds; an answer written at it is counted */
  since: number
  /** epoch seconds, not included; the time of counting when none was asked */
  until: number
  /** what the answers cost by the table of model prices (= the settings' model_prices) */
  usd: number
  /** the conversation records with at least one answer in the span */
  sessions: number
  answers: number
  /** the tokens of the answers whose model the table does not hold; their cost is in no sum */
  unpriced_tokens: number
  /** model to its USD */
  usd_by_model: Record<string, unknown>
  /** the other accounts that write their records into the same folder, so that the sums are theirs too */
  shared_with: string[]
  /** model to the model whose price it was counted at, for each model the table does not hold that was counted at the newest price of its family (empty: none) */
  substituted_models: Record<string, unknown>
}

/** GET /agent-messages/local-tabs response */
export interface GetAgentMessagesLocalTabsResponse {
  tabs: ({
      id: string
      /** claude が動いているか、 連絡で起動できる */
      reachable: boolean
      /** 最後の会話の claude の session id */
      conversation?: string | null
    })[]
}

/** GET /agent-messages/peers response */
export interface GetAgentMessagesPeersResponse {
  peers: ({
      name: string
      /** 繋がらない相手は null */
      tabs?: unknown[] | null
      error?: string | null
      /** why the asking tab may not talk to that machine; absent when it may */
      refusal?: string
    })[]
}

/** POST /pty/{sid}/send-raw-key request body */
export interface PostPtySidSendRawKeyRequest {
  /** 単一 printable char は literal、 Up/Down/Enter 等は tmux キー名 */
  key: string
  /** key 送信後に Enter を続けるか (= shell prompt 用、 Ink dialog は不要) */
  enter?: boolean
}

/** POST /pty/{sid}/send-raw-key response */
export interface PostPtySidSendRawKeyResponse {
  ok: boolean
}

/** POST /hooks/event request body */
export interface PostHooksEventRequest {
  hook_event_name: string
  session_id: string
  /** UserPromptSubmit の発話 */
  prompt?: string
}

/** POST /hooks/event response */
export interface PostHooksEventResponse {
  ok: boolean
  /** agent へ渡す 1 行 (= 在る時だけ) */
  context?: string
}

/** GET /push/vapid-public-key response */
export interface GetPushVapidPublicKeyResponse {
  public_key: string
}

/** POST /push/subscribe request body */
export interface PostPushSubscribeRequest {
  /** PushSubscription dict (= endpoint / keys / expirationTime) */
  subscription: Record<string, unknown>
}

/** POST /push/subscribe response */
export interface PostPushSubscribeResponse {
  ok: boolean
}

/** POST /push/unsubscribe request body */
export interface PostPushUnsubscribeRequest {
  endpoint: string
}

/** POST /push/unsubscribe response */
export interface PostPushUnsubscribeResponse {
  ok: boolean
}

/** POST /notifications/read-all response */
export interface PostNotificationsReadAllResponse {
  ok: boolean
}

/** POST /notifications/sync response */
export interface PostNotificationsSyncResponse {
  unread_count: number
}

/** POST /log/sw request body */
export interface PostLogSwRequest {
  event: string
}

/** POST /log/sw response */
export interface PostLogSwResponse {
  ok: boolean
}

/** GET /jsonl/history/{session_id} response */
export interface GetJsonlHistorySessionIdResponse {
  events: unknown[]
  positions: unknown[]
  pos: number
  reached: boolean
  oldest?: number | null
}

/** GET /jsonl/_debug/bindings response */
export type GetJsonlDebugBindingsResponse = Record<string, {
    jsonl_path: string
    confirmed: boolean
  }>

/** POST /stream/unified/{conn}/control request body */
export interface PostStreamUnifiedConnControlRequest {
  op: "jsonl" | "view" | "voice" | "stop" | "subagents"
  sid?: string | null
  sids?: unknown[]
  /** op=voice: the tabs whose 🔊 is on in this screen */
  speakers?: unknown[]
  /** op=voice: the tabs whose 🎙 is on in this screen */
  mics?: unknown[]
}

/** POST /stream/unified/{conn}/control response */
export interface PostStreamUnifiedConnControlResponse {
  ok?: boolean
  subscribed?: unknown[]
  speakers?: unknown[]
  mics?: unknown[]
}

/** POST /device/ops request body */
export interface PostDeviceOpsRequest {
  /** <種類>.<操作> (= app の一覧の名前) */
  op: string
  /** 操作の引数 (= 一覧の params に従う) */
  args?: Record<string, unknown>
  /** 答えを待つ秒 (= 省けば操作が名乗る長さ、 名乗らなければ 30) */
  timeout_s?: number
}

/** POST /device/ops response */
export interface PostDeviceOpsResponse {
  ok: boolean
  /** app の答え (= 大きい答えは files に path の並びで入る) */
  result?: unknown
}

/** POST /device/screen response */
export interface PostDeviceScreenResponse {
  bytes: number
}

/** POST /device/screen/state request body */
export interface PostDeviceScreenStateRequest {
  live: boolean
}

/** POST /device/screen/state response */
export interface PostDeviceScreenStateResponse {
  live: boolean
}

/** GET /device/screen/settings response */
export interface GetDeviceScreenSettingsResponse {
  /** 1 枚を送る間隔 (秒) */
  interval_s: number
  /** 長辺の上限 (px) */
  max_side: number
  /** JPEG の質 (= 0 より大きく 1 以下) */
  quality: number
}

/** GET /device/screen response */
export interface GetDeviceScreenResponse {
  /** 配信中で、 最後の 1 枚が 5 秒より新しい */
  live: boolean
  path?: string | null
  /** 最後の 1 枚の時刻 (= unix 秒) */
  at?: number | null
  age_s?: number | null
  bytes?: number | null
}

/** GET /device/catalog response */
export interface GetDeviceCatalogResponse {
  connected: boolean
  device?: string
  /** app の版 */
  app?: string
  /** つないだ時刻 (= unix 秒) */
  since?: number
  /** 操作の並び (= name / kind / summary / params / timeout_s / foreground) */
  catalog: unknown[]
}

/** GET /calendar/events response */
export interface GetCalendarEventsResponse {
  events: ({
      /** Google's id of the event */
      id: string
      /** the color of the calendar the event is in (#rrggbb) */
      color?: string | null
      /** empty for an event with no title */
      title: string
      /** a time with its offset; for an event of whole days a date */
      start: string
      /** as start; for an event of whole days the day after the last one */
      end: string
      all_day: boolean
    })[]
  /** how many calendars could not be read; their events are not in events */
  unread_calendars: number
}

/** POST /link-preview request body */
export interface PostLinkPreviewRequest {
  /** an http or https URL of the open internet, 2048 characters at most (in the body, so that no log writes it) */
  url: string
}

/** POST /link-preview response */
export interface PostLinkPreviewResponse {
  /** og:title, else <title>; null when the page is not read or names neither */
  title?: string | null
  /** og:image, else twitter:image, as an absolute URL that passed the same address rules; null otherwise */
  image?: string | null
}

/** POST /tiers/close request body */
export interface PostTiersCloseRequest {
  /** the id or title of the tab placed for the tier */
  tab: string
  /** operator-door (the screen) or operator-said (a command the operator ordered); the guard's script checks it */
  evidence: string
  /** only look: nothing is changed */
  dry_run?: boolean
  /** the tab that asks (its PWA_SID); refused when it is a child tab */
  sender?: string
}

/** POST /tiers/close response */
export interface PostTiersCloseResponse {
  dry_run: boolean
  /** how many tabs the close takes out of the list (the tier and below, children and forks too) */
  tabs: number
  /** how many rows of the tier's books are hidden */
  hidden: number
  /** how many standing rows are among them */
  permanent: number
  /** `<book>#<number>` of the rows outside the tier that the tier is assigned; they stay shown, only named here */
  assigned_elsewhere: string[]
  /** how many claudes run under the folder now; the close stops them first (counted by the guard's look, which does not refuse for them) */
  stops_first: number
  /** how many tiers below this one were closed earlier; their folders go along, and they stay closed when this one is reopened */
  closed_below: number
  /** how many lines name the old folder path */
  lines_naming_old_path: number
  /** where the folder goes (from the platform root); null when the move is skipped */
  destination?: string | null
  /** where the tier's folder is: present (the guard moves it), archived (in the parent's _archive already) or missing (nowhere) */
  folder_state: string
  /** true when the folder is archived or missing: the guard is not asked and the tab and rows close without a move */
  move_skipped: boolean
  /** the mark the closed tier is reopened by; null for dry_run */
  mark?: string | null
  /** how the summary tier was told: none_needed, sent, kept, no_receiver or failed */
  notice: string
}

/** POST /tiers/reopen request body */
export interface PostTiersReopenRequest {
  /** the mark `tabs tier-closed` shows */
  mark: string
  /** operator-door or operator-said */
  evidence: string
  /** the tab that asks (its PWA_SID); refused when it is a child tab */
  sender?: string
}

/** POST /tiers/reopen response */
export interface PostTiersReopenResponse {
  mark: string
  /** how many tabs were listed again */
  tabs: number
  /** how many rows of the books were shown again */
  rows: number
  /** false for a tier closed with no folder to move: only its rows and tabs came back */
  folder_put_back: boolean
  /** how many tiers below it, closed earlier, stay closed (each is reopened by its own mark) */
  still_closed_below: number
}

/** GET /tiers/closed response */
export interface GetTiersClosedResponse {
  closed: ({
      mark: string
      /** the title of the tier's tab */
      title: string
      /** epoch seconds */
      closed_at: number
      tabs: number
      /** true when a reopening put the folder back and stopped later */
      folder_restored: boolean
    })[]
}
