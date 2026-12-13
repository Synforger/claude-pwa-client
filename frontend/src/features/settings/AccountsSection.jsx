// 設定の画面の「口座」。 口座ごとに 1 つの card を並べ、 その後に API の財布 (= 読むだけ) と、 API のタブを並べる
// プログラムの設定 (= そのプログラムが宣言した欄) を並べる。
import { useT } from '../../i18n/t.js'
import AccountCard from './AccountCard.jsx'
import ApiSourceCard from './ApiSourceCard.jsx'
import ApiWalletCard from './ApiWalletCard.jsx'

export default function AccountsSection({ view, sameLogins, nowSeconds, onSave, onSaveApiSource, onContinue, onUnpin }) {
  const t = useT()
  return (
    <section className="settings-section" data-testid="settings-accounts">
      <h3>{t('settings.accounts.title')}</h3>
      {view.accounts.map(account => (
        <AccountCard
          key={account.id}
          account={account} accounts={view.accounts} sameLoginAs={sameLogins?.[account.id]} limits={view.limits} nowSeconds={nowSeconds}
          tabAccounts={view.tier_accounts?.tab_accounts}
          onSave={onSave} onContinue={onContinue} onUnpin={onUnpin}
        />
      ))}
      {(view.api_accounts || []).map(wallet => <ApiWalletCard key={wallet.id} wallet={wallet} />)}
      {(view.api_sources || []).map(source => <ApiSourceCard key={source.id} source={source} onSave={onSaveApiSource} />)}
    </section>
  )
}
