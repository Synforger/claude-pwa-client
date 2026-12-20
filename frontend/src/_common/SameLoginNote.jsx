// The ⚠ line under an account that is logged in to the same login as another account of the settings (`same_login_as`
// of `GET /accounts`): two such accounts share one usage limit, so a move between them gains nothing. Shown where an
// account is chosen (the new-conversation list) and on the account's card of the settings screen.
import { createElement } from 'react'
import { useT } from '../i18n/t.js'

const JOINER = ' / '

/** @param {{ids?: string[]|null, accounts: Array<{id: string, display_name?: string}>, className?: string, as?: string}} props
 *  ids = the other accounts that share the login; nothing is drawn when there are none. `as` = the element (a `span`
 *  inside a button, where a `div` is not allowed). */
export default function SameLoginNote({ ids, accounts, className, as: tag = 'div' }) {
  const t = useT()
  if (!Array.isArray(ids) || ids.length === 0) return null
  const names = ids.map((id) => accounts.find((a) => a.id === id)?.display_name || id).join(JOINER)
  return createElement(tag, { className, 'data-testid': 'same-login-note' }, `⚠ ${t('account.same_login', { account: names })}`)
}
