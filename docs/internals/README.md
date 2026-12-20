# Internals (= contributor / 開発参加者向け)

PWA を**使うだけ**なら読む必要はありません。 [../README.md](../README.md) に戻ってください。

開発に参加する / コードに手を入れる場合の参照資料。

| 内容 | file |
|---|---|
| backend サブパッケージ責務 / 依存方向 / frontend の構成 (= layout / features / state / registry の役割) | [architecture/overview.md](architecture/overview.md) |
| frontend の state store の責務 + どの component が subscribe するか | [architecture/state-stores.md](architecture/state-stores.md) |
| 新しい tool / SSE event / overlay / account / push channel を足す手順 | [architecture/extending.md](architecture/extending.md) |
| SSE / WebSocket 経路の責任分担 + event の wire shape | [protocol/streams.md](protocol/streams.md) |

## 開発フロー (= ローカルが真値、 CI は鏡)

品質ゲートの実体は全部ローカル (= `.githooks/` + Taskfile + `.tooling/`) にあり、 offline で完結する。 GitHub Actions は [`ci.yml`](../../.github/workflows/ci.yml) 1 本だけで、 同じ `task ci` を pull request で走らせる薄い trigger (= 外部 contributor がゲート一式を持たなくても status check が付く)。 CI にしか無い検査は作らない。 clone 後の活性化は `task setup` に含まれる。

**`git config --local core.hooksPath .githooks` は実行しない。** git が使う `core.hooksPath` は 1 つだけで、ローカル指定はマシン全体のガード (= global `core.hooksPath`) を丸ごと上書きする。 `.githooks/` はガード側が委譲実行するので、ローカル指定すると得るものが無いまま commit message の個人識別子スキャンだけを失う。 マシン全体のガードが無い環境では `task setup` が自動でローカルにフォールバックし、その旨を警告する。

これで commit 時に、 型の hook (= `.githooks/pre-commit`、 型の repo が配る) が以下を順に走らせる (= 手動で全件回したい時は `task lint` / `task test` / `task anon:scan` / `task audit`):

1. **anon-scan** (= 個人識別子の混入チェック、 全 commit。 マシン全体のガードが走らせる)
2. **branch の断り** (= branch の名前の最後の区切りが `main` か `develop` なら断る)
3. **gitleaks** (= staged 分の secret パターン検知、 RSA / SSH 秘密鍵 / token 形式)
4. **型の file のずれ** (= `.tooling/template/check_drift.py`。 型が配る file を手で書き換えたら断る。 配る file の一覧は `.tooling/template/paths.base.txt`、 写した版は `.tooling/repo/template-lock.txt`)
5. **この repo の段** (= `.githooks/pre-commit.repo`、 staged 範囲に応じて):
   - **flake8** (= staged Python のみ、 構文 / 未定義名 / f-string 等の致命チェック)
   - **eslint** (= staged JS/JSX/TS/TSX のみ、 `frontend/node_modules/eslint` 存在時)
   - **audit-w2-residue** (= `frontend/src/state/` `features/` `layout/` `*.css` のいずれかが staged の時のみ、 状態二重管理 / orphan setter / CSS absolute anchor を検出。 `task lint` でも走る)
   - **ios-privacy-check** (= `frontend/src/` か `shell/ios/App/App/` が staged の時のみ、 iPhone の app が使う機能 (= カメラ・マイクなど) の許可の文が `Info.plist` に在るかを確かめる。 iOS は文の無い機能に触った瞬間に app を終わらせる。 種類と書き方は script の `USES`。 `task lint` でも走る)

型が配る file (= 上の hook・`ci.yml`・`.tooling/Taskfile.yml` の共通の task・`.tooling/local-ci/` の共通の script) はこの repo で直さず、 型の repo ([Synforger/personal-template](https://github.com/Synforger/personal-template)) へ PR を出し、 `task template:sync` で取り込む。 `task ci` は型の段 (= 型の file のずれ → 約束の表 → docs → 道具の版) の後に、 この repo の段 `ci:repo` (= lint → test → contracts:check) を流す。

`task ci` が使う依存 (= backend の Python と、 `frontend/` ・ `contracts/` の pnpm) は `task setup` が全部入れる。 macOS では `task test` が `engines/apple-speech/` も build して部品のテストを回す (= Swift の compiler が要る。 他の OS では飛ばす)。 e2e (= `tests/e2e/`) は `task ci` に入っておらず、 版を切る時に develop → main の昇格 PR の CI (= `.github/workflows/e2e.yml`) が GitHub の機械で全部を流す。 手元では流さない (= 例外は、 その CI の赤を直す頭のタブが当たる 1 本だけ。 手順は `skills/client-operations/SKILL.md`)。

試験は 1 本ごとに時間の上限を持ち、 越えた 1 本はその場で落ちて、 全体を待たせ続けない。 上限は普段の一番遅い 1 本の 3 倍で、 pytest は `pytest.ini` の `timeout`、 vitest は `frontend/vitest.config.js` の `testTimeout`、 e2e は `tests/e2e/playwright.config.js` の `timeout`。 毎回の出力の末尾には遅い所が名前と時間つきで並ぶ (= pytest と vitest は遅い 10 本、 e2e は遅い file 10 本。 vitest の一覧は `frontend/testing/slowestTests.js` が足し、 エージェントが流して通った試験が伏せられる時も出る)。 一番遅い 1 本が変わったら、 その出力で測り直して値を直す。 `engines/apple-speech/` の部品のテストは待つ処理の無い 1 本の実行 file なので、 どちらも持たない。

audit-w2-residue の偽陽性は `.tooling/local-ci/audit-w2-residue-allowlist.txt` に理由つきで追記。 この repo だけの確かめ方 (= `task ci` に入っていない物) は [verification.md](verification.md)。
