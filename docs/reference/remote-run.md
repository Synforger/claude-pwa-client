# 試験や build をもう 1 台の機械で流す (`tabs remote-run`)

設定した別の機械 (= `agent_message_peers` の相手) の backend に、 origin へ push 済みの commit で命令を流させ、 終了コードと log の
最後の 200 行を受け取ります。 重い試験を 2 台に分けたい時に使います。 呼ぶ側は、 repo の型の受付の命令を通して使うのが普通です。

## 受ける機械の設定

命令を流す側 (= 受ける機械) の client の設定に、 番人の命令 `remote_run_check` (= 語のリスト) を書いた機械だけが受けます。 書かない機械は、
どの頼みも 403 `remote_run_not_accepted` (= 呼ぶ側は 77) で断ります。 読み方は `agent_message_check` と同じで、 語の先頭の `~` は home に置き換わります。

```json
"remote_run_check": ["python3", "~/.git-hooks/agent-hooks/claude-code/area-guard.py"]
```

向こうの命令は、 流す前に、 この命令に 1 回だけ判定させます。 流れる命令は受ける機械のほかの番人を通らないので、 判定を通らなければ何も流れません。
判定は、 worktree を切って `--cwd` の folder を確かめた後に行い、 通らなければ worktree を消します。

| 渡す物 | 中身 |
|---|---|
| 標準入力 | JSON 1 つ。 `{"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": <頼まれた命令の語を 1 行にした物>, "description": "remote-run <label>"}, "cwd": <worktree の根。 `--cwd` があればその folder の絶対 path>, "session_id": "remote-run-<run id>"}`。 `transcript_path` は入れない |
| 環境変数 | backend の環境に `GUARD_WORK_FOLDER=<上の cwd と同じ絶対 path。 link をたどった実の path>` を足した物 |
| 上限 | 30 秒 |

判定には頼まれた命令だけを渡します (= `nice` と `heavy_run.py` は命令に入れません)。 答えは番人の hook の答えと同じに読みます。

| 番人の答え | 結果 |
|---|---|
| 終了コード 0 で、 標準出力が空、 または JSON で `hookSpecificOutput` に `permissionDecision` も `updatedInput` も無い | 命令を流す |
| `hookSpecificOutput.permissionDecision` が `deny` (理由は `permissionDecisionReason`)、 または終了コード 2 (理由は標準エラーの最後の行) | 403 `remote_run_guard_refused` |
| `hookSpecificOutput.updatedInput` が返った (番人が命令を書き換えようとした。 書き換えて流す形は取りません) | 403 `remote_run_guard_refused` |
| ほかの終了コード、 30 秒で終わらない、 起動できない、 JSON として読めない標準出力、 `deny` 以外の `permissionDecision` | 503 `remote_run_guard_failed` |

断りの理由は、 呼ぶ側へ返す message に入ります。

## 使う

```sh
tabs remote-run <machine> --repo <name> --ref <commit> --label <label> [--timeout-minutes N] [--cwd <folder>] -- <command...>
```

| 引数 | 意味 |
|---|---|
| `<machine>` | `agent_message_peers` の鍵 (= 相手の機械の名前) |
| `--repo` | 器の共有の一覧 (`<器の根>/manifest/repos.toml`) の `name` |
| `--ref` | commit。 40 桁、 または 7 桁以上の 16 進 (= 向こうが fetch した枝から、 頭の桁で commit を引く)。 origin へ push 済みであること |
| `--label` | 流しの名前。 `[a-z0-9][a-z0-9:_-]{0,39}`。 向こうの worktree の名前と、 受付の命令の枠に使う |
| `--cwd` | 命令を流す folder。 repo の根からの相対で書く。 省けば根。 `frontend` のように、 根でない folder で流す試験に使う |
| `--timeout-minutes` | 待つ上限 (分)。 既定は 120。 超えると 70 で終わる。 向こうの命令は止めない |
| `<command...>` | `--` の後ろ。 shell は通さず、 そのまま実行する |

終わると、 向こうの命令の終了コードで終わります。 標準出力に log の最後の 200 行、 最後の 1 行に `remote-run log: <machine>:<向こうの log の絶対 path>` を出します。
待つ間は、 この機械の backend の口を 10 秒ごとに読みます (= 命令が相手の機械を直に叩くことはありません)。

## 流せなかった時の終了コード

流せなかった時は、 標準エラーに `remote-run: <終了コード>: <理由>` を 1 行出して、 次の終了コードで終わります。 呼ぶ側はこれで、 手元で流し直すかを決めます。

| 終了コード | 意味 | 呼ぶ側 |
|---|---|---|
| 75 | 始められなかった。 相手の機械が落ちている・届かない・向こうに口が無い、 同じ label と commit が走っている、 向こうで fetch か worktree が失敗した、 clone が無い、 向こうの番人が答えない・答えを読めない (`remote_run_guard_failed`) | 手元で流してよい |
| 77 | 断られた。 受ける機械が `remote_run_check` を書いていない、 向こうの番人が断った (`remote_run_guard_refused`)、 repo が一覧に無い、 ref が 7〜40 桁の 16 進でない、 label が形に合わない、 命令が空、 `--cwd` が絶対 path か根の外へ出る形 (`..` を整えた後に外になる物を全部) か commit に無い folder、 `<machine>` が設定の相手でない、 向こうがこの機械を相手と認めない | 引数か設定を直す |
| 70 | 途中で失われた。 向こうの backend が再起動して流しが消えた、 向こうの機械が 2 分答えない、 待つ上限を超えた | 手元で流し直してよい |

向こうの命令が自分で 70・75・77 を返した時は、 流せなかった時と同じ数になります。 見分けるのは標準エラーの `remote-run:` の行の有無です。

## 口

新しい port も Tailscale の口も開けません。 会社の Mac の `:8443` は `/agent-messages` で始まる path だけを通すので、 機械どうしの口はその下にあります。

| 口 | 呼ぶ人 | 中身 |
|---|---|---|
| `POST /agent-messages/remote-runs` | 設定した相手の backend だけ | 体 `{repo, ref, label, command}` (と、 あれば `cwd`)。 commit を checkout して命令が走り出したら 202 `{run_id}` |
| `GET /agent-messages/remote-runs/{run_id}` | 同上 | `{state: running\|done\|lost, exit_code, tail, log_path}`。 `tail` は `done` と `lost` の時だけ入る |
| `POST /remote-runs/{machine}` | この機械の program だけ | 上の口へ渡す (体の 4 項目だけを送る) |
| `GET /remote-runs/{machine}/{run_id}` | この機械の program だけ | 上の口を読んで返す |

断りは `detail.code` に入ります。

| code | status | 意味 |
|---|---|---|
| `remote_run_unknown_repo` / `remote_run_bad_ref` / `remote_run_bad_label` / `remote_run_bad_command` / `remote_run_bad_cwd` | 400 | 上の 77 の理由。 形の誤りは何も取りに行かず、 何も流さない。 commit に無い folder だけは、 worktree を切ってから見て、 消して断る |
| `remote_run_not_accepted` | 403 | 受ける機械が `remote_run_check` を書いていない |
| `remote_run_guard_refused` | 403 | 受ける機械の番人が命令を断った・書き換えようとした。 worktree を切った後に判定するので、 切った worktree は消す。 何も流さない |
| `remote_run_guard_failed` | 503 | 受ける機械の番人が答えない・30 秒で終わらない・答えが読めない。 worktree は消す。 何も流さない |
| `remote_run_duplicate` | 409 | 同じ label と commit が走っている |
| `remote_run_not_started` | 502 | fetch か worktree が失敗した、 clone が無い |
| `remote_run_unknown` | 404 | その id の流しが無い |
| `remote_run_unknown_machine` | 400 | `<machine>` が設定の相手でない |
| `remote_run_peer_down` | 503 | 相手の機械に繋がらない |
| `remote_run_unconfirmed` | 504 | 始める口の答えが届かなかった (= 向こうで始まっているかもしれない) |
| `remote_run_local_only` | 403 | この機械の program 以外からの呼び出し |

## 向こうで流す手順

1. repo は `<器の根>/manifest/repos.toml` の `name` だけを受けます。 機械ごとの `<器の根>/config/platform/repos.toml` は読みません。 会社の境界の repo は一覧に載らないので、 一覧の作りで断れます。 clone は一覧の `path` で、 器の根の外に出る行は無かった物にします。
2. clone で `git fetch origin` (40 桁の時は `git fetch origin <ref>`) をして commit を決め、 `<clone>.worktrees/remote-run/<label の : を - にした物>-<commit の頭 7 字>` に `git worktree add --detach` で切ります。 配備の clone の作業木と branch は動かしません (= fetch と worktree だけ)。 同じ物がこの backend で走っていれば 409 で断ります。 前の backend が残した worktree は消してから切ります。
3. worktree の中で、 `--cwd` があれば worktree の根からその folder に入ります (worktree の外へ出る link の folder は断ります)。
4. 番人の命令 `remote_run_check` に、 頼まれた命令を 1 回判定させます (上の「受ける機械の設定」)。 断られた時と答えが読めない時は、 worktree を消して何も流しません。
5. 判定が通れば、 commit に `<repo>/.tooling/runners/heavy_run.py` が在れば、 worktree の根のその file を絶対 path で `python3 <worktree>/.tooling/runners/heavy_run.py --where local --label <label> -- <command>`、 無ければ `<command>` をそのまま、 `nice -n 10` で流します。 標準出力と標準エラーは 1 本の log に出します。
6. 終わると、 成否によらず `git worktree remove --force` で worktree を消し、 状態を `done` にします。

同時に流す数は限りません (= 重さの判定は受付の命令が持ちます)。

## 置き場

状態と log は、 client の運用 state の下の `remote-runs/` にあります (`<run_id>.json` と `<run_id>.log`、 器の根が在れば `<器の根>/state/claude-pwa-client/data/remote-runs/`)。 `lost` は、 状態の file が `running` のままで、 この backend の process が持っていない流しを読んだ時の答えです (= backend の再起動の後)。 一度 `lost` と読んだ流しは `lost` のままです。 状態と log は、 最後に書いてから 7 日たつと、 次の流しが始まる時に消えます (`running` のままの状態は残します)。 worktree は流しが終わると消えますが、 `lost` になった流しの worktree は、 同じ label と commit でもう一度流す時に消えます。

コードは `backend/remote_run/` (判定・一覧・状態・git・流す人・呼ぶ側の中継)、 口は `backend/routes/remote_run.py`、 命令は `backend/cli/remote_run.py` です。
