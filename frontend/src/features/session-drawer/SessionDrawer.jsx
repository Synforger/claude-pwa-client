import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { apiFetch } from '../../_common/api.js'
import { useOutsideClick } from '../../_common/useOutsideClick.js'
import {
  subscribe as subscribeSessions,
  getSnapshot as getSessionsSnapshot,
  selectTab,
} from '../../state/sessions.js'
import {
  subscribe as subscribeMessages,
  getSnapshot as getMessagesSnapshot,
} from '../../state/messages.js'
import {
  subscribe as subscribeEphemeral,
  getSnapshot as getEphemeralSnapshot,
} from '../../state/ephemeral.js'
import {
  subscribe as subscribeUi,
  getSnapshot as getUiSnapshot,
  setOverlay,
} from '../../state/ui.js'
import {
  changePin,
  moveToAccount,
  createSession,
  hasServerRows,
  renameSession,
  setAccountPinned,
  setChildAccount,
  setListInOther,
  setNotifyMode,
} from './useSessions.js'
import { deriveSessionBadges } from '../push-notify/useSessionBadges.js'
import { AccountPinMark, AccountPinMenuItem } from './AccountPin.jsx'
import { TabAccountMenuItems } from './TabAccountMenuItems.jsx'
import { useTabTierAccounts } from './useTabTierAccounts.js'
import { keepMenuInReach } from './keepMenuInReach.js'
import { OtherFolderMenuItem } from './OtherFolderMenuItem.jsx'
import { PinMenuItems } from './PinMenuItems.jsx'
import { TierCloseMenuItem } from './TierCloseMenuItem.jsx'
import { TierCloseCard } from './TierCloseCard.jsx'
import { orderFieldsOf } from './landingOrder.js'
import { useHeldWhileTouching } from './useHeldWhileTouching.js'
import { useDockedDrawer } from './useDockedDrawer.js'
import { setDrawerOpen } from './dockedDrawerOpen.js'
import { accountLabelOf, pinTargetOf, unpinTargetOf } from './sessionAccounts.js'
import SameLoginNote from '../../_common/SameLoginNote.jsx'
import { formatContext, isApiTab } from '../../_common/apiTab.js'
import { childrenKey, loadOpened, toggleOpened } from './sessionTree.js'
import { OTHER_FOLDER_KEY, folderTree, loadToggledFolders, toggleFolder } from './folderTree.js'
import { sendTreeReport, treeReport } from './treeReport.js'
import {
  TEXT_ZOOM_MAX,
  TEXT_ZOOM_MIN,
  getSnapshot as getTextZoomSnapshot,
  setTextZoom,
  stepTextZoom,
  subscribe as subscribeTextZoom,
} from '../../state/textZoom.js'
import {
  subscribe as subscribeLocale,
  getSnapshot as getLocaleSnapshot,
  setLang,
} from '../../state/locale.js'
import { useT } from '../../i18n/t.js'
import { useOpenPermissionWindows } from '../permission-window/useOpenPermissionWindows.js'
import { runningBuildId } from '../../_common/appUpdate.js'
import './SessionDrawer.css'

// ⋯ メニューを押した時、 viewport 下端からどれくらい離れていれば「上方向に展開する」 と
// 判定するか (= px)。 近すぎると下に展開した popup が画面外に出るので flip-up に切替。
const MENU_FLIP_UP_THRESHOLD_PX = 140

// 左サイドからスライドインする会話一覧ドロワー (ChatGPT 風)。
// - 上部: 「+ 新規会話」 → agent を選ぶ → createSession
// - リスト: 会話項目をタップで activeSession 切替、 ⋯ メニューでリネーム / 削除
// - badges: pending(?)、 processing(●青)、 new(●赤) を項目右に表示
// - ヘッダの ⚙ : ドロワー総合メニュー (設定の画面を開く、 文字の大きさ、 言語)
//
// W2 Phase E-2 (= 2026-06-29): props 自己解決化。 OverlayHost が引数なしで lazy + Suspense で
// render し、 本 component は state/sessions.js + state/messages.js + state/ephemeral.js +
// state/ui.js を直接 subscribe する。 mutation API (= createSession / renameSession /
// setNotifyMode) は useSessions.js export を直呼出。 push 系は usePushSubscription を内蔵。
export default function SessionDrawer() {
  // store 直接 subscribe (= sessions list / activeId / agents / sessionActivity / unreadDone)
  const sessionsSnap = useSyncExternalStore(subscribeSessions, getSessionsSnapshot)
  // 承認の窓が開いているタブ (= 行に 🔐 を出す)
  const permissionWindowSids = useOpenPermissionWindows()
  const messages = useSyncExternalStore(subscribeMessages, getMessagesSnapshot)
  const ephem = useSyncExternalStore(subscribeEphemeral, getEphemeralSnapshot)
  // メモと markdown のプレビューの字の大きさ (= 本文の上のピンチと同じ 1 つの値)
  const textZoom = useSyncExternalStore(subscribeTextZoom, getTextZoomSnapshot).zoom
  // ui state: overlays.drawer は OverlayHost が gating するので render 時点で常に truthy。
  // ただし内部 effect (= popup 閉じる等) は本来の open prop と同じ意味付けで使うため、 別名で持つ。
  const uiSnap = useSyncExternalStore(subscribeUi, getUiSnapshot)
  const open = !!uiSnap.overlays.drawer
  // On a wide screen with a mouse the list stays on the left: no curtain, and it stays after a tab is chosen (only ✕ and ☰ shut it)
  const docked = useDockedDrawer()
  const currentLang = useSyncExternalStore(subscribeLocale, getLocaleSnapshot).lang
  const t = useT()

  const sessions = sessionsSnap.sessions
  const activeId = sessionsSnap.activeId
  const agents = sessionsSnap.agents
  const sessionActivity = sessionsSnap.sessionActivity
  const unreadDone = sessionsSnap.unreadDone
  // `|| {}` は毎 render 新 object で useMemo deps を無効化する (= eslint 警告)。 identity 安定化。
  const waitingInput = useMemo(() => sessionsSnap.waitingInput || {}, [sessionsSnap.waitingInput])
  const loading = ephem.loading

  // 並び順: 「最終活動時刻」 降順、 未活動は created_at fallback (= useSessionActivity から移送)
  const sortedSessions = useMemo(
    () => [...sessions].sort((a, b) => {
      const ta = (sessionActivity[a.id]?.ts) || ((a.created_at || 0) * 1000)
      const tb = (sessionActivity[b.id]?.ts) || ((b.created_at || 0) * 1000)
      return tb - ta
    }),
    [sessions, sessionActivity]
  )

  // The order of a folder follows when each tab landed and what the operator pinned. While a finger is on the list or it
  // scrolls, the rows keep their places; what changed shows once it has been left alone for a second.
  const listRef = useRef(null)
  const liveOrder = useMemo(() => orderFieldsOf(sessions), [sessions])
  const [order, showLiveOrder] = useHeldWhileTouching(liveOrder, listRef)

  // sessionBadges: AppShell の useSessionBadges が持つ副作用 (= POST seen / loading→flip /
  // localStorage 永続化 / boot settle) は AppShell 側で実行され続けるため、 ここでは派生のみ。
  const sids = useMemo(() => sortedSessions.map(s => s.id), [sortedSessions])
  const sessionBadges = useMemo(
    () => deriveSessionBadges({ sids, activeSid: activeId, messages, loading, unreadDone, waitingInput }).sessionBadges,
    [sids, activeId, messages, loading, unreadDone, waitingInput]
  )

  // 各種 callback (= 旧 AppShell からの props を内蔵化)
  const onClose = useCallback(() => setDrawerOpen(false, { docked }), [docked])
  // What follows choosing or making a tab, or opening settings: the overlay form shuts, the docked form stays open
  const closeAfterAction = useCallback(() => { if (!docked) onClose() }, [docked, onClose])
  const onSelect = selectTab
  const onCreate = useCallback((agentId, accountId) => createSession(agentId, accountId), [])
  const onRename = useCallback((id, title) => renameSession(id, title), [])
  const onMoveToAccount = useCallback((id, accountId) => moveToAccount(id, accountId), [])
  const onSetNotifyMode = useCallback((id, mode) => setNotifyMode(id, mode), [])
  const onSetAccountPinned = useCallback((id, pinned) => setAccountPinned(id, pinned), [])
  const onSetListInOther = useCallback((id, inOther) => setListInOther(id, inOther), [])
  // A pin is the operator's own change, so the list shows it at once instead of after the wait that follows a touch
  const onChangePin = useCallback(async (id, action, folderKey) => {
    if (await changePin(id, action, folderKey)) showLiveOrder()
  }, [showLiveOrder])
  const onDelete = useCallback((sid) => setOverlay('confirmDelete', sid), [])

  const [globalMenuOpen, setGlobalMenuOpen] = useState(false)  // ヘッダ ⋯ の総合メニュー

  const [agentPicker, setAgentPicker] = useState(false) // + ボタン押下後の agent 選択メニュー
  const [accounts, setAccounts] = useState([])
  // accounts fetch の失敗状態 (= F-40)。 null = まだ試してない / 'loading' / 'error' / 'ok'。
  // 失敗時に retry ボタンを出し、 30 秒経過したら自動 1 回 retry する。
  const [accountsStatus, setAccountsStatus] = useState(null)
  const [menuFor, setMenuFor] = useState(null)          // ⋯ メニュー出してる session_id
  const [menuFlipUp, setMenuFlipUp] = useState(false)   // 画面下端なら上方向に展開
  const [renameFor, setRenameFor] = useState(null)      // リネーム inline 編集中の session_id
  const [renameValue, setRenameValue] = useState('')
  const renameInputRef = useRef(null)
  const globalMenuRef = useRef(null)
  // The last Claude tab cannot be removed (an API tab is no tab to work in: it has no menu and is removed in the configuration)
  const isLastSession = sessions.filter(s => !isApiTab(s)).length <= 1
  // 総合メニュー (= ⚙) に出す項目は、 設定を開く・文字の大きさ・言語で、 常にあるので ⚙ は常に表示される。
  const hasGlobalMenuItems = true

  useEffect(() => {
    if (renameFor && renameInputRef.current) {
      renameInputRef.current.focus()
      renameInputRef.current.select()
    }
  }, [renameFor])

  // ドロワー閉じる時にメニュー類もクリア
  useEffect(() => {
    if (!open) {
      setAgentPicker(false)
      setMenuFor(null)
      setRenameFor(null)
      setGlobalMenuOpen(false)
    }
  }, [open])

  // 総合メニュー外クリックで閉じる (= F-29 集約)
  useOutsideClick(globalMenuRef, () => setGlobalMenuOpen(false), { enabled: globalMenuOpen })

  const [pickedAgent, setPickedAgent] = useState(null)

  // 新規会話ダイアログを開いた時にアカウント候補を取得 (= /accounts、 通常 personal 1 つ
  // しか無ければ選択肢自体をスキップして agent → 即作成のフロー)。
  // F-40: 失敗時は error 状態を残し、 ユーザに retry ボタンを出す。 同時に 30 秒経過で
  // 1 回だけ自動 retry を試みる (= 一時的な network 切れを救う)。
  // useCallback で参照固定 → useEffect deps に安全に入れられる。
  const fetchAccounts = useCallback((signal) => {
    setAccountsStatus('loading')
    return apiFetch('/accounts', signal ? { signal } : undefined)
      .then(r => r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`)))
      .then(a => {
        if (signal?.aborted) return
        setAccounts(Array.isArray(a) ? a : [])
        setAccountsStatus('ok')
      })
      .catch(e => {
        if (e?.name === 'AbortError') return
        setAccounts([])
        setAccountsStatus('error')
      })
  }, [])
  useEffect(() => {
    // 初回 (= 未試行) だけここで fetch する。 error からの再試行は (a) 30 秒 timer or
    // (b) ユーザの再試行ボタン (= picker UI) で別経路から呼ぶ。
    if (accountsStatus !== null) return undefined
    const controller = new AbortController()
    fetchAccounts(controller.signal)
    return () => controller.abort()
    // deps は空。 accountsStatus を入れると fetchAccounts 内の setAccountsStatus('loading')
    // でこの effect が再実行され、 cleanup の abort() が fetch 自身を中断 → status が
    // 'loading' で固定し「アカウント取得中…」 から進めなくなる (= 2026-06-22 実機で発覚した
    // abort race)。 旧版は agentPicker が開いた瞬間を trigger にしていたが、 一覧の
    // アカウント表示と ⋯ メニューの「別アカウントで続ける」 でも候補が要るので mount 時に
    // 1 回取る (= GET 1 本、 以降は状態を使い回す)。
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  // 失敗から 30 秒経ったら自動 retry を 1 回だけ。 連続失敗時は手動 retry に委ねる。
  useEffect(() => {
    if (accountsStatus !== 'error') return undefined
    const id = setTimeout(() => {
      const controller = new AbortController()
      fetchAccounts(controller.signal)
    }, 30000)
    return () => clearTimeout(id)
  }, [accountsStatus, fetchAccounts])

  const handleAgentPick = (agentId) => {
    // account 選択を省いて即作成するのは「fetch 完了済 (= 'ok') かつ候補 0/1 件」 の時だけ。
    // loading / 未試行 (null) / error / 複数候補は picker 画面に進める。 これにより、 fetch が
    // まだ完了してない状態で agent をタップした時に accounts=[] を「候補 0 件」 と誤判定して
    // 即作成してしまう race を防ぐ (= account が複数あるのに選択が出ない原因だった。 agent が
    // 1 つだと開いた直後にタップするので特に起きやすい)。 picker 進入後の自動判定は下の useEffect。
    if (accountsStatus === 'ok' && accounts.length <= 1) {
      handleCreate(agentId, null)
      return
    }
    setPickedAgent(agentId)
  }
  const handleCreate = (agentId, accountId) => {
    setAgentPicker(false)
    setPickedAgent(null)
    onCreate(agentId, accountId)
    closeAfterAction()
  }
  // picker 画面に進んだ後 (= loading 中にタップした) で accounts fetch が完了し、 候補が
  // 0/1 件だった場合は account 選択を出さず自動で作成する (= race 救済)。 候補が複数なら
  // 何もせず picker のアカウント一覧を見せる。
  useEffect(() => {
    if (pickedAgent !== null && accountsStatus === 'ok' && accounts.length <= 1) {
      handleCreate(pickedAgent, null)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pickedAgent, accountsStatus, accounts.length])

  const handleSelect = (sid) => {
    if (renameFor) return // リネーム中は切替させない
    onSelect(sid)
    closeAfterAction()
  }

  const startRename = (sid, currentTitle) => {
    setMenuFor(null)
    setRenameFor(sid)
    setRenameValue(currentTitle || '')
  }

  const commitRename = () => {
    if (renameFor) {
      const name = renameValue.trim()
      if (name) onRename(renameFor, name)
    }
    setRenameFor(null)
  }

  // account_id を持たない session が実際に動いている account (= backend が is_default で示す)。
  const defaultAccountId = useMemo(
    () => accounts.find(a => a.is_default)?.id || null,
    [accounts],
  )

  // What the open ⋯ menu needs of the table of accounts by tier (its tab's children's forced account, where unpinning goes).
  const menuTierAccounts = useTabTierAccounts(menuFor, accounts.length > 1)

  // Tabs sit in the folder of their tier, forks and child tabs under their parent; nothing below a folded
  // folder or parent is shown (= `folderTree.js`). F-38: rebuilt only when the tabs, badges or folds change.
  const [openedSessions, setOpenedSessions] = useState(loadOpened)
  const [toggledFolders, setToggledFolders] = useState(loadToggledFolders)
  const orderedSessions = useMemo(
    () => folderTree(sortedSessions, { agents, toggledFolders, openedSessions, badges: sessionBadges, order }),
    [sortedSessions, agents, toggledFolders, openedSessions, sessionBadges, order],
  )
  // 畳む印の列は、 畳める行が 1 つでも在る時だけ空ける (= 無ければ題の位置を今までと変えない)
  const hasTree = orderedSessions.some(row => row.kind === 'folder' || row.tierHead || row.children > 0)

  // 開くたびに、 木の組み上がりを記録へ 1 行 (= treeReport.js)。 開いた時の 1 回だけで、 開いている間の
  // 変化では送らない
  // The report for the page coming back to the front is sent by useSessions.
  const treeRef = useRef({ sortedSessions, orderedSessions, agentCount: agents.length })
  treeRef.current = { sortedSessions, orderedSessions, agentCount: agents.length }
  useEffect(() => {
    if (!open) return
    const tree = treeRef.current
    sendTreeReport(treeReport({
      build: runningBuildId(),
      sessions: tree.sortedSessions,
      rows: tree.orderedSessions,
      agentCount: tree.agentCount,
      serverAnswered: hasServerRows(),
    }))
  }, [open])

  return (
    <>
      {open && !docked && <div className="drawer-overlay" onClick={onClose} />}
      <aside className={`drawer ${open ? 'open' : ''}${docked ? ' docked' : ''}`} data-testid="session-drawer">
        <div className="drawer-header">
          <span className="drawer-title">{t('drawer.title')}</span>
          <div className="drawer-header-actions" ref={globalMenuRef}>
            {hasGlobalMenuItems && (
              <button
                className="drawer-global-menu"
                onClick={() => setGlobalMenuOpen(prev => !prev)}
                aria-label={t('drawer.settings')}
                title={t('drawer.settings')}
                data-testid="drawer-settings"
              >
                {/* U+FE0E = 絵文字ではなく文字の形で出す (= 他の操作の記号と同じ色と太さ) */}
                {'\u2699\uFE0E'}
              </button>
            )}
            <button className="drawer-close" onClick={onClose} aria-label={t('drawer.close')} data-testid="drawer-close">×</button>
            {globalMenuOpen && hasGlobalMenuItems && (
              <div className="drawer-global-popup" onClick={e => e.stopPropagation()}>
                {/* 設定の画面 (= 口座の線・眠りと入れ替え・通知・アプリの更新と backend の再起動) を開く */}
                <button
                  onClick={() => { setGlobalMenuOpen(false); closeAfterAction(); setOverlay('settings', true) }}
                  data-testid="open-settings"
                >
                  {t('drawer.menu.settings')}
                </button>
                {/* メモと markdown のプレビューの字の大きさ。 − / ＋ は 10% ずつ、 % を押すと 100% に戻る。
                    押しても閉じない (= 何度か押して決める) */}
                <div className="drawer-global-size-row" data-testid="text-size">
                  <span className="drawer-global-size-label" title={t('drawer.text_size.title')}>
                    {t('drawer.text_size.label')}
                  </span>
                  <button
                    type="button"
                    onClick={() => setTextZoom(stepTextZoom(textZoom, -1))}
                    disabled={textZoom <= TEXT_ZOOM_MIN}
                    aria-label={t('drawer.text_size.smaller')}
                    data-testid="text-size-smaller"
                  >
                    −
                  </button>
                  <button
                    type="button"
                    className="drawer-global-size-value"
                    onClick={() => setTextZoom(1)}
                    title={t('drawer.text_size.reset')}
                    data-testid="text-size-value"
                  >
                    {Math.round(textZoom * 100)}%
                  </button>
                  <button
                    type="button"
                    onClick={() => setTextZoom(stepTextZoom(textZoom, 1))}
                    disabled={textZoom >= TEXT_ZOOM_MAX}
                    aria-label={t('drawer.text_size.larger')}
                    data-testid="text-size-larger"
                  >
                    ＋
                  </button>
                </div>
                {/* 2026-07-03: Language toggle を Topbar ⋯ から SessionDrawer ⋯ に移設。
                    通知 / アプリ更新と同じ「PWA レベル設定」 の並びの方が意味的に自然。 */}
                <div className="drawer-global-lang-row">
                  <button
                    type="button"
                    className={currentLang === 'ja' ? 'drawer-global-lang-active' : ''}
                    onClick={() => { setLang('ja'); setGlobalMenuOpen(false) }}
                    data-testid="lang-ja"
                  >
                    {t('topbar.menu.language_ja')}
                  </button>
                  <button
                    type="button"
                    className={currentLang === 'en' ? 'drawer-global-lang-active' : ''}
                    onClick={() => { setLang('en'); setGlobalMenuOpen(false) }}
                    data-testid="lang-en"
                  >
                    {t('topbar.menu.language_en')}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="drawer-create">
          {!agentPicker ? (
            <button className="drawer-new" onClick={() => setAgentPicker(true)} data-testid="new-session-button">
              {t('drawer.new_conversation')}
            </button>
          ) : pickedAgent === null ? (
            <div className="agent-picker">
              <div className="agent-picker-label">{t('drawer.pick_agent')}</div>
              {agents.filter(a => a.offered_for_new_tab !== false).map(a => (
                <button
                  key={a.id}
                  className="agent-picker-item"
                  onClick={() => handleAgentPick(a.id)}
                >
                  {a.display_name}
                </button>
              ))}
              <button className="agent-picker-cancel" onClick={() => setAgentPicker(false)}>
                {t('drawer.cancel')}
              </button>
            </div>
          ) : (
            <div className="agent-picker">
              <div className="agent-picker-label">{t('drawer.pick_account')}</div>
              {(accountsStatus === 'loading' || accountsStatus === null) && (
                <div className="agent-picker-loading">{t('drawer.account.loading')}</div>
              )}
              {accountsStatus === 'error' && (
                <div className="agent-picker-error">
                  <span>{t('drawer.account.load_failed')}</span>
                  <button
                    className="agent-picker-retry"
                    onClick={() => {
                      const controller = new AbortController()
                      fetchAccounts(controller.signal)
                    }}
                    disabled={accountsStatus === 'loading'}
                  >
                    {accountsStatus === 'loading' ? t('drawer.account.load_short') : t('drawer.account.retry')}
                  </button>
                </div>
              )}
              {accounts.map(acc => (
                <button
                  key={acc.id}
                  className="agent-picker-item"
                  onClick={() => handleCreate(pickedAgent, acc.id)}
                >
                  {acc.display_name}
                  <SameLoginNote ids={acc.same_login_as} accounts={accounts} className="agent-picker-warn" as="span" />
                </button>
              ))}
              {accountsStatus === 'error' && (
                <button
                  className="agent-picker-item"
                  onClick={() => handleCreate(pickedAgent, null)}
                  title={t('drawer.account.default_hint')}
                >
                  {t('drawer.account.default_button')}
                </button>
              )}
              <button className="agent-picker-cancel" onClick={() => setPickedAgent(null)}>
                {t('drawer.back')}
              </button>
            </div>
          )}
        </div>

        <div className="drawer-list" ref={listRef}>
          {sessions.length === 0 && (
            <div className="drawer-empty">{t('drawer.empty')}</div>
          )}
          {orderedSessions.map(row => {
            if (row.kind === 'folder') {
              return (
                <button
                  key={`folder:${row.key}`}
                  className="drawer-folder"
                  style={row.depth > 0 ? { paddingLeft: `${row.depth * 16}px` } : undefined}
                  onClick={() => setToggledFolders(prev => toggleFolder(prev, row.key, sessions, agents))}
                  aria-expanded={!row.folded}
                  title={row.folded ? t('drawer.unfold') : t('drawer.fold')}
                  data-testid="session-folder"
                  data-cpc-folder={row.key}
                >
                  <span className="drawer-item-fold" aria-hidden="true">{row.folded ? '▸' : '▾'}</span>
                  <span className="drawer-folder-name">{row.key === OTHER_FOLDER_KEY ? t('drawer.other.folder') : row.name}</span>
                  {row.folded && <span className="drawer-item-hidden">{row.count}</span>}
                  {row.badge && <span className={`tab-badge ${row.badge.kind}`}>{row.badge.label}</span>}
                </button>
              )
            }
            const { session: s, depth, children, folded: isFolded, hidden, nested: isFork, inOther, badge, folderKey, pinned: isPinned, pinFirst, pinLast, tierHead: isTierHead, heldCount, forkCount, forksFolded, kidCount, kidsFolded } = row
            const isActive = s.id === activeId
            const isMenuOpen = menuFor === s.id
            const isRenaming = renameFor === s.id
            // account_id が空のタブ (= 古い時期に作られた) は既定アカウントで動いている。
            // backend が /accounts の is_default で「未設定と等価な account」 を教えてくれる。
            const effectiveAccount = s.account_id || defaultAccountId
            // No label with a single account (= every row would say the same). A sleeping tab shows the account it wakes on,
            // with the account it last ran on in brackets only when the two differ.
            const accountLabel = accountLabelOf(s, accounts, defaultAccountId)
            // 移し先候補 = 今と違うアカウント。 1 つなら選択させず直接その名前のボタンを出す。
            const moveTargets = accounts.filter(a => a.id !== effectiveAccount)
            // An API tab (no Claude Code behind it, `backend/api_tabs/`) shows its name and how much of the context its
            // conversation holds (in percent when its program says the window's size), and nothing else: no marks of work, sleep, account or unread, and no menu (it is
            // renamed and removed in the configuration).
            const isApi = isApiTab(s)
            const contextLabel = isApi ? formatContext(s.context_tokens, s.context_window) : null
            return (
              <div
                key={s.id}
                className={`drawer-item ${isActive ? 'active' : ''} ${isFork ? 'fork' : ''} ${isPinned ? 'pinned-top' : ''}`}
                style={depth > 0 ? { paddingLeft: `${depth * 16}px` } : undefined}
                data-testid="session-list-item"
                data-cpc-sid={s.id}
                data-cpc-active={isActive ? '1' : '0'}
                data-cpc-pinned={isPinned ? '1' : '0'}
              >
                {hasTree && ((isTierHead ? heldCount > 0 : children > 0) ? (
                  <button
                    className="drawer-item-fold"
                    onClick={() => (isTierHead
                      ? setToggledFolders(prev => toggleFolder(prev, folderKey, sessions, agents))
                      : setOpenedSessions(prev => toggleOpened(prev, s.id, sessions)))}
                    aria-expanded={!isFolded}
                    aria-label={isFolded ? t('drawer.unfold') : t('drawer.fold')}
                    title={isFolded ? t('drawer.unfold') : t('drawer.fold')}
                    data-testid="session-fold"
                  >
                    {isFolded ? '▸' : '▾'}
                  </button>
                ) : <span className="drawer-item-fold" aria-hidden="true" />)}
                {isRenaming ? (
                  <input
                    ref={renameInputRef}
                    className="drawer-rename-input"
                    value={renameValue}
                    onChange={e => setRenameValue(e.target.value)}
                    onBlur={commitRename}
                    onKeyDown={e => {
                      if (e.key === 'Enter') commitRename()
                      else if (e.key === 'Escape') setRenameFor(null)
                    }}
                    data-testid="session-rename-input"
                  />
                ) : (
                  <button
                    className="drawer-item-main"
                    onClick={() => handleSelect(s.id)}
                    data-testid="session-list-item-select"
                  >
                    {isFork && (s.child
                      ? <span className="drawer-item-fork-mark" title={t('drawer.child')}>↳</span>
                      : (
                        <span
                          className={`drawer-item-fork-mark${s.deck_fork ? ' drawer-item-fork-mark-deck' : ''}`}
                          title={t(s.deck_fork ? 'drawer.deck_fork' : 'drawer.fork')}
                          data-testid={s.deck_fork ? 'session-deck-fork-mark' : 'session-fork-mark'}
                        >⑂</span>
                      ))}
                    <span className="drawer-item-title">{s.title}</span>
                    {/* The tab of a tier folds its forks (⑂N) and its child tabs (↳N) each on its own and apart from its
                        folder, so either opens with one press whatever else is folded. The marks sit in the button that
                        opens the tab, so a press on one stops there and opens nothing. */}
                    {isTierHead && (forkCount > 0 || kidCount > 0) && (
                      <span className="drawer-item-folds">
                        {forkCount > 0 && (
                          <span
                            className="drawer-item-forks"
                            role="button"
                            onClick={e => {
                              e.stopPropagation()
                              setOpenedSessions(prev => toggleOpened(prev, s.id, sessions))
                            }}
                            aria-expanded={!forksFolded}
                            aria-label={forksFolded ? t('drawer.forks.unfold') : t('drawer.forks.fold')}
                            title={forksFolded ? t('drawer.forks.unfold') : t('drawer.forks.fold')}
                            data-testid="session-forks-fold"
                          >
                            ⑂{forkCount}
                          </span>
                        )}
                        {kidCount > 0 && (
                          <span
                            className="drawer-item-forks"
                            role="button"
                            onClick={e => {
                              e.stopPropagation()
                              setOpenedSessions(prev => toggleOpened(prev, childrenKey(s.id), sessions))
                            }}
                            aria-expanded={!kidsFolded}
                            aria-label={kidsFolded ? t('drawer.children.unfold') : t('drawer.children.fold')}
                            title={kidsFolded ? t('drawer.children.unfold') : t('drawer.children.fold')}
                            data-testid="session-children-fold"
                          >
                            ↳{kidCount}
                          </span>
                        )}
                      </span>
                    )}
                    {!isApi && s.asleep && <span className="drawer-item-asleep" data-testid="session-asleep">💤</span>}
                    {!isApi && permissionWindowSids.has(s.id) && (
                      <span className="drawer-item-permission" data-testid="session-permission-window" title={t('drawer.permission_window')}>🔐</span>
                    )}
                    {isFolded && <span className="drawer-item-hidden" title={t('drawer.hidden', { count: hidden })}>+{hidden}</span>}
                    <AccountPinMark session={s} accountCount={accounts.length} />
                    {accountLabel && <span className="drawer-item-account">{accountLabel}</span>}
                    {contextLabel && <span className="drawer-item-context" data-testid="session-context">{contextLabel}</span>}
                    {badge && <span className={`tab-badge ${badge.kind}`}>{badge.label}</span>}
                  </button>
                )}

                {!isRenaming && !isApi && (
                  <button
                    className="drawer-item-menu"
                    onClick={(e) => {
                      e.stopPropagation()
                      if (isMenuOpen) {
                        setMenuFor(null)
                        return
                      }
                      // 画面下端に近い場合は上方向に展開
                      const rect = e.currentTarget.getBoundingClientRect()
                      const spaceBelow = window.innerHeight - rect.bottom
                      setMenuFlipUp(spaceBelow < MENU_FLIP_UP_THRESHOLD_PX)
                      setMenuFor(s.id)
                    }}
                    aria-label={t('drawer.menu')}
                  >
                    ⋯
                  </button>
                )}

                {isMenuOpen && !isApi && (
                  <div
                    ref={keepMenuInReach}
                    className={`drawer-item-popup ${menuFlipUp ? 'flip-up' : ''}`}
                    onClick={e => e.stopPropagation()}
                  >
                    <button onClick={() => startRename(s.id, s.title)}>{t('drawer.rename')}</button>
                    {moveTargets.length > 0 && (
                      <>
                        <div className="drawer-popup-sep" />
                        <div className="drawer-popup-label">{t('drawer.move_account.label')}</div>
                        {moveTargets.map(acc => (
                          <button
                            key={acc.id}
                            onClick={() => { setMenuFor(null); onMoveToAccount(s.id, acc.id) }}
                          >
                            {t('drawer.move_account.action', { account: acc.display_name })}
                          </button>
                        ))}
                      </>
                    )}
                    <AccountPinMenuItem
                      session={s}
                      accountCount={accounts.length}
                      unpinTo={unpinTargetOf(s, menuTierAccounts, accounts, defaultAccountId)}
                      pinTo={pinTargetOf(menuTierAccounts, accounts)}
                      onSetPinned={(id, pinned) => { setMenuFor(null); onSetAccountPinned(id, pinned) }}
                    />
                    <TabAccountMenuItems
                      session={s}
                      accounts={accounts}
                      defaultAccountId={defaultAccountId}
                      tierAccounts={isMenuOpen ? menuTierAccounts : null}
                      onSetChildAccount={(id, accountId) => { setMenuFor(null); setChildAccount(id, accountId) }}
                    />
                    {/* A tab under a parent goes where its parent is, so only the top of a line is moved */}
                    {!isFork && (
                      <OtherFolderMenuItem
                        session={s}
                        inOther={inOther}
                        onSetInOther={(id, value) => { setMenuFor(null); onSetListInOther(id, value) }}
                      />
                    )}
                    {/* The tab of a tier stands for its folder and is always the first there, so it is not pinned */}
                    {!isFork && !isTierHead && (
                      <PinMenuItems
                        session={s}
                        folderKey={folderKey}
                        pinned={isPinned}
                        pinFirst={pinFirst}
                        pinLast={pinLast}
                        onChange={(id, action, key) => { setMenuFor(null); onChangePin(id, action, key) }}
                      />
                    )}
                    <TierCloseMenuItem session={s} onOpen={() => setMenuFor(null)} />
                    {onSetNotifyMode && (
                      <>
                        <div className="drawer-popup-sep" />
                        <div className="drawer-popup-label">{t('drawer.notify.label')}</div>
                        {[
                          ['both', t('drawer.notify.mode.both')],
                          ['banner', t('drawer.notify.mode.banner')],
                          ['off', t('drawer.notify.mode.off')],
                        ].map(([mode, label]) => {
                          const cur = s.notify_mode || 'both'
                          return (
                            <button
                              key={mode}
                              className={`drawer-popup-radio ${cur === mode ? 'on' : ''}`}
                              onClick={() => { onSetNotifyMode(s.id, mode); setMenuFor(null) }}
                            >
                              <span className="drawer-popup-check">{cur === mode ? '✓' : ''}</span>
                              {label}
                            </button>
                          )
                        })}
                        <div className="drawer-popup-sep" />
                      </>
                    )}
                    <button
                      className="danger"
                      disabled={isLastSession}
                      onClick={() => {
                        if (isLastSession) return
                        setMenuFor(null)
                        onDelete(s.id)
                      }}
                      title={isLastSession ? t('drawer.delete_last_hint') : ''}
                    >
                      {isLastSession ? t('drawer.delete_last') : t('drawer.delete')}
                    </button>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </aside>
      <TierCloseCard />
    </>
  )
}
