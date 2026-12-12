// The "your turn" view: what waits for the operator, the provisional rows to make firm, and the rows already answered.

import { useMemo, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { subscribe as subscribeSessions, getSnapshot as getSessionsSnapshot } from '../../state/sessions.js'
import AnsweredRow from './AnsweredRow.jsx'
import ProvisionalRow from './ProvisionalRow.jsx'
import YourTurnRow from './YourTurnRow.jsx'
import { useYourTurn } from './useYourTurn.js'
import { entryKey } from './yourTurnData.js'

function Group({ name, title, count, children }) {
  return (
    <section className="deck-group" data-testid={`deck-group-${name}`}>
      <div className="deck-group-title">{title} ({count})</div>
      <div className="deck-group-rows">{children}</div>
    </section>
  )
}

export default function YourTurn() {
  const t = useT()
  const { loaded, turn, readFailure, reload } = useYourTurn()
  const { sessions } = useSyncExternalStore(subscribeSessions, getSessionsSnapshot)
  const tabs = useMemo(() => Object.fromEntries(sessions.map((session) => [session.id, { id: session.id, title: session.title }])), [sessions])
  const tabOf = (entry) => tabs[entry.item.counterpart_tab] || null
  const { open, provisional, answered } = turn

  return (
    <div className="deck-pane deck-your-turn" data-testid="deck-your-turn">
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {loaded && open.length === 0 && <p className="dim" data-testid="deck-empty">{t('deck.empty')}</p>}
      {open.length > 0 && (
        <Group name="open" title={t('deck.group_open')} count={open.length}>
          {open.map((entry) => <YourTurnRow key={entryKey(entry)} entry={entry} tab={tabOf(entry)} t={t} />)}
        </Group>
      )}
      {provisional.length > 0 && (
        <Group name="provisional" title={t('deck.group_provisional')} count={provisional.length}>
          {provisional.map((entry) => <ProvisionalRow key={entryKey(entry)} entry={entry} tab={tabOf(entry)} t={t} />)}
        </Group>
      )}
      {answered.length > 0 && (
        <Group name="answered" title={t('deck.group_answered')} count={answered.length}>
          {answered.map((entry) => <AnsweredRow key={entryKey(entry)} entry={entry} tab={tabOf(entry)} t={t} />)}
        </Group>
      )}
    </div>
  )
}
