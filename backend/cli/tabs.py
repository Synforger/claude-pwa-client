#!/usr/bin/env python3
"""別のタブのエージェントとの連絡: 宛先の一覧と送信。

    tabs [--agent-dir <エージェントの folder>] <以下の命令>
    tabs    list               連絡できるタブの一覧 (= id / 階層 / 口座 / 状態 / 境界 / 名前。 階層はこのエージェントのタブの物で、
                                 別の agent のタブは「別の agent」 と出る)。 claude が動いていないタブは状態が
                                 「未起動」 で、 送った連絡がそのタブの claude を起動する。 静かなので眠らせたタブ
                                 (= 設定の `sleep`) は「眠り」 で、 連絡が同じ会話で起こす。 起動できないタブは「起こせない」。
                                 このタブが知らない境界のタブは、 階層が「別の境界」 で、 名前の欄は `(別の境界のタブ)`。
                                 番人がそのタブの階層に外へ見せてよい名前があると答えた時 (= `--roles`) は、 名前の欄に
                                 その外向きの名前が出る。 別の機械のタブは、 末尾に `<相手の名前>:<id>  別の機械  <状態>  <名前>` の形で、
                                 眠っているタブ・claude の居ないタブも含めて並ぶ (= 状態の語はこの機械のタブと同じ)
    tabs    send <to> <file>     <file> の中身を <to> へ送る。 <to> は、 タブの id > 外向きの名前 > タブの名前 の順に解く
                                 (= 外向きの名前は、 その名前の階層で働くタブへ。 複数ならその階層に置かれたタブ、 無ければ子でない
                                 ただ 1 つのタブ、 決まらなければ id を並べて断る)。
                                 別の機械のタブは `<相手の名前>:<タブの id か名前>`。 backend が答えない間は、 宛先が id なら
                                 預けて (= `backend/cli_spool/`) 終了コード 0 で返り、 backend が戻ったら届く。 タブの名前の宛先と
                                 `--operator-said` つきは預けずに誤りで返す
    tabs    send <to> <file> --operator-said
                                 同じ送信に、 このタブで操作者が最後に打った発話を付ける
    tabs    send <to> <file> --no-work
                                 仕事を渡さない連絡として送る (= 受け取り・返事の要らない知らせ)。 報告を終えた自分の子へ
                                 送っても、 子のメモを `作業中` に戻さない (= 印の無い連絡は、 子への次の仕事として数える)
    tabs    rollover <continue|wait> [--tier <階層>]
                                 このタブを終了して起動し直す (= 自動の入れ替え。 締めを終えた最後の 1 手)。
                                 この会話が Write / Edit で書いた journal に `## 今の状態と次の 1 手` (旧い形は `## 入れ替えの時点`) が在り、 commit が
                                 済んでいる時だけ頼む (= 欠けていれば、 欠けた段を名指して止まる。 push は見ない)。
                                 continue は起動の後に引き継いだ作業を続け、 wait はブリーフィングで待つ。
                                 階層は --tier、 無ければ `AGENT_TIER`、 それも無い会話 (= 再開や fork で始まった
                                 会話) は、 一覧と同じにその会話の最初の発話から導く。
                                 子のタブ (= `AGENT_CHILD=1`) は journal の代わりに、 この会話がタブのメモに
                                 `## 引き継ぎ` を書いた時だけ頼む。
                                 この会話の道具が裏で走らせている命令 (= Bash の run_in_background・Monitor) が在る間は
                                 頼まない (= 会話の終わりで止まる)。 pid・経過・命令と次の手を出して止まる
    tabs    open <階層>          このエージェントの <階層> (= `normal` / `tiers/<A>/tiers/<B>`、 下の段は何段でも)
                                 のタブを一覧に置く (= 閉じた階層のタブを戻す時。 新しい階層のタブは、 設定で
                                 `tier_tabs` を入れたエージェントなら backend が自分で置く)。 claude は、 そのタブへ
                                 最初の発話 (= 人の送信か `tabs send`) が届いた時に、 その階層で起動する。
                                 その階層のタブが既にあれば止まる
    tabs    ask <to> <file> ...  聞かれる設定 (= `"ask": true`) のエージェントのタブに文を打ち、 そのターンの最後の答えを出す
                                 (= タブの外の program からも打てる。 使い方: `backend/cli/ask.py`)
    tabs    capacity [--machine] [--json]
                                 この機械が今どれだけ持ち、 あとどれだけ立てられるか (= 子の上限・タブ・Claude 1 本の
                                 メモリ・機械のメモリ・口座の使用量) と、 機械の負荷 (= load・メモリの圧・重い束と持ち主のタブ)。
                                 the load line is the settings file `load-line.toml`'s, and its state is the one the
                                 client's load watch decided and wrote; this command only reads it.
                                 --machine は機械の負荷だけを backend に訊かずに出す。 使い方: `backend/cli/capacity.py`)
    tabs    remote-run <machine> --repo <name> --ref <commit> --label <label> [--timeout-minutes N] [--cwd <folder>] -- <command...>
                                 run a command on the other machine at a commit that is pushed, and wait; ends with its exit code, or 75 (not started), 77 (refused) or 70 (lost) (usage: `backend/cli/remote_run.py`)
    tabs    wait-load "<線の下に戻ったら何をするか>"
                                 負荷が線の下に戻ったら、 その文でこのタブを起こしてもらう (= backend が止まっていても頼める。
                                 使い方: `backend/cli/wait_load.py`)
    tabs    ticket <show|mine> ...
                                 read the tickets kept before Deck took the requests over (usage: `backend/cli/ticket.py`); the words that wrote (new, add, ask, pass, withdraw, close) are refused
    tabs    status             one line on this tab's child tabs, counted now (usage: `backend/cli/tab_status.py`)
    tabs    deck <books|mine|add|set|done|ask|answer|review|...> ...
                                 the tasks and the calendar of the tabs and the operator, in books (usage: `backend/cli/deck.py`)
    tabs    ide <command> ...
                                 read, mark and ask the VS Code window the operator last spoke to this tab from (the commands are the table of `backend/cli/ide.py`; with no word it prints them)
    tabs    tier-account <タブ> --label <名前> --parent <口座> --child <口座> | <タブ> --remove | --default ... [--only-parent|--only-child <口座|none>]
                                 the accounts of the tab of a tier and of its child tabs, and `only` (usage: `backend/cli/tier_account.py`)
    tabs    tier-close <タブ> --operator-said [--dry-run] | tier-reopen <印> --operator-said | tier-closed
                                 段を閉じる (= その段と下の段のタブが子・フォークも含めて一覧から消え、 帳面の行が隠れ、 folder が親の
                                 `_archive/` へ動く) / 閉じた段を戻す / 閉じた段の一覧。 操作者の言葉があった時だけ打つ。 子のタブからは打てない
                                 (使い方: `backend/cli/tier_close.py`)
    tabs    page-url <file>      ページの origin (= client の設定の `page_origin`) の folder の中の <file> を、 操作者の端末で
                                 開ける tailnet の URL にして出す (= `tailscale serve` がページの port を出している口から組む)。
                                 folder の外の file・serve が無い時は、 理由を出して止まる。 操作者へページを渡す時の URL はこれ
    tabs    usage-cost [--peer <名前>] --account <口座> --since <epoch 秒> [--until <epoch 秒>]
                                 what the account's conversations cost in USD on this machine, or on another one
                                 (--peer), as one line of JSON; exit 3 when that machine does not answer
                                 (usage: `backend/usage/cost_command.py`)

    子のタブ (= このタブが仕事を渡すために立てるタブ。 手順は skill `pwa-client:tabs-children`):
    tabs    new <題> <本文の file> [--model <名前>] [--effort <段>] [--account <口座>]
                                 子のタブを立て、 本文を最初の発話として渡す (= --model・--effort は子の model と effort。
                                 起動の script がエージェントの設定に在る値だけを採る。 使い方: `backend/cli/child_start.py`)。 子はこのタブと同じ階層で起動し、
                                 このタブの id を親として覚える。 子の口座は親から継がない (= --account > このタブの
                                 子の口座の設定 > 段の口座の表。 答えに立った口座が出る)。 渡した本文は子のタブのメモ (= 階層の
                                 `pages/<子の id>/memo.md`) にも残る (= 子が入れ替わった後に読み直す)。 子のタブからは立てられない
    tabs    child-account [--account <口座>]
                                 今 `tabs new [--account <口座>]` で子を立てたら、 その子が走る口座の名前を 1 行で出す
                                 (= タブは立てない。 使い方: `backend/cli/child_account.py`)
    tabs    children [--summary] このタブが立てた子の一覧 (= id / メモの状態 / claude の欄 / 題)。 claude の欄は
                                 `作業中` (答えの途中) / `入力待ち` (claude は動いていて答えていない) / `眠り` / `Claude なし`。
                                 メモが作業中のまま入力待ちの子には `← 報告なしで止まっている` が付く。 --summary は 1 行
                                 (= その子の数を `静か` と数える)
    tabs    report <done|stuck> <本文の file>
                                 子のタブから親のタブへ結果を返し、 メモの状態を「完了」 か「詰まり」 にする。 backend が答えない
                                 間は報告を預けて (= 親の id は `PWA_PARENT_SID`、 無ければメモの `- 親のタブ:` の行) 終了コード 0 で返り、
                                 backend が戻ったら親へ届く
    tabs    close <子の id | fork の id> [--force]
                                 このタブが立てた子を閉じ、 そのメモを消す。 作業中の子は --force の時だけ閉じる。
                                 前に Deck がこのタブの問いのために作った fork (= 今の `tabs deck ask` は作らない) も閉じる:
                                 持つ行が閉じている (済・取りやめ・消えた) fork はそのまま、 開いている行の fork は
                                 --force の時だけ (= 会話の記録は残る)
    tabs    rename <子の id> <題>
                                 このタブが立てた子の題を、 今の仕事の物に替える (= 使い方: `backend/cli/rename.py`)
    tabs    sleep <子の id>      このタブが立てた子の claude を今すぐ眠らせる (= 静かなタブを眠らせる見回りと同じ眠り。
                                 届いた連絡で同じ会話のまま起きる)。 報告を受けて、 続きの仕事まで待たせる子に打つ。
                                 子が答えを書き終えるまで最大 60 秒待ち、 眠らせられない時は理由を出す

運ぶのは PWA の backend (= `POST /agent-messages`)、 通すかどうかを決めるのは番人。 この script は
呼び出しを 1 つにまとめるだけで、 判定は持たない。 port は `pwa-hook.sh` と同じ決め方
(= `PWA_PORT`、 無ければ常駐の LaunchAgent の port、 checkout の `.env` の `PORT`、 既定 8765 の順。 `backend/cli/backend_port.py`)、 送り主は自分のタブの `PWA_SID`。

エージェントの folder は、 `--agent-dir` > 環境変数 `AGENT_ROOT` > 器の根 (= `AGENT_PLATFORM_ROOT`) の `agents/` の下で
起動 script (= `.tooling/lib/claude-launch.py`) を持つ物、 の順に決める。 器の根の下に 2 つ以上ある時は、 作業 folder を
中に含む 1 つを選ぶ (= どれでも決まらなければ止まる)。 起動 script はエージェントの場所を自分の file の置き場から決める。 番人の印の置き場は、 `AREA_GUARD_STATE` > 器の根の `state/guard/marks` > `~/.cache/area-guard`。

別の機械 (= backend の設定の `agent_message_peers` に書いた相手) のタブへは、 こちらの backend が番人の検査を
通してから相手の backend へ渡し、 相手の backend が自分の番人を通して届ける。 相手の機械に見えるのも、
こちらから送れるのも、 その相手と連絡してよい口座のタブだけ (= backend の設定が決める)。

操作者の発話は、 付けると言った時だけ付く (= 既定は本文だけ)。 付く文面は backend が記録から読むので、
ここからは書けない。 付けるのは、 その発話がこの連絡を出させた時だけ ― 用件と関係の無い発話を付けると、
受け手はそれを自分のタブへの指示として読む。

階層は起動 script と同じ関数で、 その会話の最初の発話から導く (= 記録を別に持たない)。
手順と受けた時の扱いは、 エージェントの folder の `.claude/skills/tab-messages/SKILL.md`。

エージェントの側の `.tooling/work/tabs.py` をそのまま移した file (= 役割が混ざったまま。 割るのは別の変更でする)。
階層の決め方 (`claude-launch.py`) はエージェントの持ち物で、 import できない名前の file なので、 その folder から path で読む。
"""

from __future__ import annotations

import http.client
import importlib.util
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date
from pathlib import Path
from typing import NamedTuple

# 子のタブのメモの状態の行の読み方は backend と同じ file (= 標準ライブラリだけ)。 repo の根から読む
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend._common.child_role import CARRY, HANDED  # noqa: E402
from backend.child_watch.child_memo import (  # noqa: E402
    DONE, STATE_LINE as STATE, STUCK, UNKNOWN, WORKING, memo_state, save_memo_state)
from backend.rollover.tool_shells import (  # noqa: E402
    ProcessRow, ToolShell, elapsed_text, own_tool_shell, seconds_of_elapsed, tool_shells)
from backend.cli import ask as ask_command  # noqa: E402
from backend.cli_spool.spool_judgement import REPORT, SEND  # noqa: E402
from backend.cli_spool.spool_keep import keep_unanswered, names_a_tab_by_id  # noqa: E402
from backend.cli.body_file import BodyFileUnreadable, read_body_file  # noqa: E402
from backend.cli import capacity as capacity_command  # noqa: E402
from backend.cli import wait_load as wait_load_command  # noqa: E402
from backend.cli import child_account as child_account_command  # noqa: E402
from backend.cli import remote_run as remote_run_command  # noqa: E402
from backend.cli import rename as rename_command  # noqa: E402
from backend.cli import tab_status as tab_status_command  # noqa: E402
from backend.cli import child_start  # noqa: E402
from backend.cli import deck as deck_command  # noqa: E402
from backend.cli import ticket as ticket_command  # noqa: E402
from backend.cli import tier_account as tier_account_command  # noqa: E402
from backend.cli import tier_close as tier_close_command  # noqa: E402
from backend.cli.backend_port import backend_port  # noqa: E402
from backend.cli.peer_tab_lines import peer_tab_lines  # noqa: E402
from backend.cli.claude_sessions import running_claudes as running, status_of  # noqa: E402
from backend.cli.tab_state import state_word  # noqa: E402
from backend.cli.hidden_tabs import (  # noqa: E402
    HIDDEN, MARKS, OTHER_AGENT, PEERS, Place, Sight, ask_outward_names, hidden_name, read_areas, visible)
from backend.usage import cost_command as usage_cost_command  # noqa: E402

HOME = Path.home()
BASE = f"http://127.0.0.1:{backend_port()}"
PLATFORM_ROOT = Path(os.environ["AGENT_PLATFORM_ROOT"]).expanduser() if os.environ.get("AGENT_PLATFORM_ROOT") else None
#: `--agent-dir` で渡されたエージェントの folder
agent_dir_option: Path | None = None
#: 起動し直しの口が、 操作者がタブに話しかけている間に返す断りの code (= `backend/rollover/operator_waiting.py` の `REFUSED`。
#: この file は標準ライブラリだけで動くので、 backend の module を読まずに同じ文字列を持つ)
OPERATOR_WAITING = "rollover_operator_waiting"
# backend の検査は番人の上限 (= 180 秒) まで待つことがある。
TIMEOUT_SEC = 240
#: The two codes for a send that failed with no reason from the backend. They differ in whether the message may have
#: reached the receiver, which decides if sending it again is safe (the backend gives the same two for its own
#: unforeseen errors).
NOT_SENT_CODE = "agent_message_not_sent"
UNCONFIRMED_CODE = "agent_message_unconfirmed"
#: The code for a send whose body file could not be read (= nothing was sent; the file has to be written again).
BODY_UNREADABLE_CODE = "agent_message_body_unreadable"
#: What a call that failed before any answer is, when it may have reached the backend's handler (= the connection broke
#: or timed out after the request was sent). A refused connection did not.
MAY_HAVE_ARRIVED = (TimeoutError, ConnectionResetError, ConnectionAbortedError, http.client.HTTPException, ValueError)


def agent_dir() -> Path:
    """エージェントの folder (= `--agent-dir` > `AGENT_ROOT` > 器の根の `agents/` の下で起動 script を持つ物のうち、
    1 つしか無ければそれ、 2 つ以上なら作業 folder を中に含む 1 つ)。"""
    if agent_dir_option is not None:
        return agent_dir_option
    if os.environ.get("AGENT_ROOT"):
        return Path(os.environ["AGENT_ROOT"]).expanduser()
    if PLATFORM_ROOT is None:
        raise SystemExit("tabs: エージェントの folder が分かりません。 --agent-dir か AGENT_PLATFORM_ROOT で渡してください")
    found = sorted(script.parents[2] for script in PLATFORM_ROOT.glob("agents/*/.tooling/lib/claude-launch.py"))
    if len(found) > 1:
        # タブの claude はエージェントの根か、 その下の階層で動くので、 作業 folder を含む 1 つがそのタブのエージェント
        here = Path.cwd().resolve()
        found = [agent for agent in found if here.is_relative_to(agent.resolve())] or found
    if len(found) != 1:
        raise SystemExit(f"tabs: {PLATFORM_ROOT / 'agents'} の下に起動 script を持つ folder が{len(found)}個あります。 --agent-dir で 1 つを渡してください")
    return found[0]


def launcher():
    agent = agent_dir()
    script = agent / ".tooling/lib/claude-launch.py"
    if not script.is_file():
        raise SystemExit(f"tabs: エージェントの起動 script が見つかりません ({script})。 --agent-dir か AGENT_PLATFORM_ROOT で場所を渡してください")
    spec = importlib.util.spec_from_file_location("claude_launch", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def call(path: str, form: dict | None = None, method: str | None = None,
         timeout: float = TIMEOUT_SEC, body: object | None = None) -> tuple[int, object]:
    """backend を 1 回呼ぶ。 → (HTTP の status、 JSON の中身)。 繋がらなければ status 0。 `body` は JSON で送る (form とは併用しない)。"""
    data = urllib.parse.urlencode(form).encode() if form is not None else None
    headers = {}
    if body is not None:
        data, headers = json.dumps(body).encode(), {"Content-Type": "application/json"}
    try:
        request = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
        with urllib.request.urlopen(request, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read().decode("utf-8"))
        except ValueError:
            return error.code, {}
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as error:
        cause = error.reason if isinstance(error, urllib.error.URLError) else error
        return 0, {"detail": {"message": f"backend に繋がりません ({BASE}): {error}",
                              "may_have_arrived": isinstance(cause, MAY_HAVE_ARRIVED)}}


def running_tier(launch, message: str, stored: str | None) -> tuple[str, Path | None]:
    """The tier of a running claude: the one the launcher reads from the conversation's first message `message`. When
    that message hands over a tier whose folder is gone (= the folder was renamed after the conversation began, `cpc
    retier`; the record of a conversation is not rewritten), the tier `stored` (= the one the backend remembers for the
    tab, which `retier` moved) is used. The launcher would guess one from the words of the message and print a line
    for it each time."""
    handed = launch.handed_tier(message)
    folder = launch.tier_folder(stored) if stored else None
    if handed is not None and launch.tier_folder(handed) is None and folder is not None:
        return stored, folder
    return launch.tier_of(message)


def place_of(launch, tab: dict, claude: dict | None, my_agent: str | None, status: dict) -> Place:
    """タブの階層と folder と会話。 `claude` はそのタブで動いている claude (= 無ければ None)、 `status` は backend の
    答え (= claude が動いていないタブの、 起動できるか・最後の会話)。 その folder で動いていない claude は別の agent で、
    封筒が運ぶ階層もその agent の物。"""
    if claude is not None:
        conversation = claude["sessionId"]
        ours = Path(os.path.realpath(str(claude.get("cwd") or ""))) == Path(os.path.realpath(agent_dir()))
        stored = tab.get("tier") or tab.get("tier_tab")
        tier, folder = (running_tier(launch, launch.first_message(claude["account_dir"], conversation), stored)
                        if ours else (OTHER_AGENT, None))
    else:
        conversation = status.get("conversation")
        ours = my_agent is not None and tab.get("agent_id") == my_agent
        tier = (tab.get("tier_tab") or tab.get("tier")) if ours else OTHER_AGENT
        folder = launch.tier_folder(tier) if ours and tier else None
    return Place(tier, folder, conversation, read_areas(conversation) if conversation else 0)


def viewer_outward_names(launch, mine: str | None) -> dict[str, str]:
    """このタブに見せてよい外向きの名前 (= 名前 → folder)。 見る側は、 このタブの階層の folder と claude の session。"""
    tier = my_tier()
    return ask_outward_names(launch.tier_folder(tier) if tier else None, mine)


#: The `kind` the backend gives the rows of API tabs (= tabs with no Claude Code, `backend/api_tabs/`).
API_KIND = "api"
#: The state and the tier cells of an API tab: it has no Claude to be awake or asleep, and no tier.
API_STATE = "API"
API_TIER = "-"


def api_tab_line(tab: dict) -> str:
    """The line of an API tab in the list. Nothing is hidden or asked of the guard: its name is its title and no
    conversation of Claude's holds a boundary."""
    cells = [tab["id"], API_TIER, account_cell(tab), API_STATE, "境界=なし", tab.get("title") or ""]
    return "  ".join(cells).rstrip()


class Listed(NamedTuple):
    """What the listing judges the tabs with: the backend's tabs, the claudes that run, this tab's id and agent, the
    backend's answer about the tabs without a running claude, and this tab's claude session (the viewer)."""
    tabs: list[dict]
    live: dict
    me: str | None
    my_agent: str | None
    asleep: dict[str, dict]
    mine: str | None


def listed(tabs: list[dict]) -> Listed:
    """The backend's tabs `tabs` (its answer of `GET /sessions`) and what they are judged with."""
    live, me = running(), os.environ.get("PWA_SID")
    local_status, local = call("/agent-messages/local-tabs")
    return Listed(tabs, live, me, next((tab.get("agent_id") for tab in tabs if tab["id"] == me), None),
                  {row["id"]: row for row in local["tabs"]} if local_status == 200 and isinstance(local, dict) else {},
                  (live.get(me) or {}).get("sessionId"))


def is_own_tab(tab: dict, seen: Listed) -> bool:
    """Whether `tab` is the tab that asks: the one of `PWA_SID`, while a claude of it runs."""
    return seen.live.get(tab["id"]) is not None and tab["id"] == seen.me


def hidden_tab_names(tab_ids: set[str]) -> dict[str, str | None] | None:
    """For `tabs capacity`: each of `tab_ids` the backend lists → None when this tab sees it as `tabs list` shows it,
    else the name cell the list gives it hidden. A tab the backend does not list is left out; None when nothing can
    be judged (the backend gives no list, or the agent's launcher cannot be found)."""
    if not tab_ids:
        return {}
    try:
        launch = launcher()
    except SystemExit:
        return None
    status, tabs = call("/sessions")
    if status != 200 or not isinstance(tabs, list):
        return None
    seen, outward, names = listed(tabs), None, {}
    judged = [tab for tab in seen.tabs if tab["id"] in tab_ids and tab.get("kind") != API_KIND]
    sight = Sight(seen.mine)
    places = {tab["id"]: place_of(launch, tab, seen.live.get(tab["id"]), seen.my_agent, seen.asleep.get(tab["id"]) or {})
              for tab in judged}
    sight.prefetch(places[tab["id"]].conversation for tab in judged
                   if sight.asks_guard(places[tab["id"]], is_self=is_own_tab(tab, seen)))
    for tab in judged:
        place = places[tab["id"]]
        if sight.is_seen(place, is_self=is_own_tab(tab, seen)):
            names[tab["id"]] = None
            continue
        outward = viewer_outward_names(launch, seen.mine) if outward is None else outward
        names[tab["id"]] = hidden_name(outward, place.folder)
    return names


def viewer_session() -> str | None:
    """This tab's claude session (the viewer of `tabs list`), None when no claude of this tab runs."""
    return (running().get(os.environ.get("PWA_SID")) or {}).get("sessionId")


def listing() -> int:
    status, tabs = call("/sessions")
    if status != 200 or not isinstance(tabs, list):
        print(f"tabs: 一覧を取れません: {(tabs.get('detail') or {}).get('message', status) if isinstance(tabs, dict) else status}",
              file=sys.stderr)
        return 1
    seen = listed(tabs)
    launch, live, me = launcher(), seen.live, seen.me
    outward = viewer_outward_names(launch, seen.mine)
    sight = Sight(seen.mine)
    places = {tab["id"]: place_of(launch, tab, live.get(tab["id"]), seen.my_agent, seen.asleep.get(tab["id"]) or {})
              for tab in seen.tabs if tab.get("kind") != API_KIND}
    # Ask the guard about every tab it decides on before the first line is printed: one by one costs a wait per tab.
    sight.prefetch(places[tab["id"]].conversation for tab in seen.tabs
                   if tab["id"] in places and sight.asks_guard(places[tab["id"]], is_self=is_own_tab(tab, seen)))
    for tab in seen.tabs:
        if tab.get("kind") == API_KIND:
            print(api_tab_line(tab))
            continue
        claude, answer = live.get(tab["id"]), seen.asleep.get(tab["id"]) or {}
        place = places[tab["id"]]
        # このタブが知らない境界で働くタブ (と、 階層の分からないこのエージェントのタブ) は、 階層と名前を伏せる
        # (= 宛先は id で指す)。 伏せたタブが外向きの名前の folder で働いていれば、 名前の欄にその名前を出す
        shown = sight.is_seen(place, is_self=is_own_tab(tab, seen))
        state = state_word(status_of(claude), asleep=bool(answer.get("asleep")), reachable=bool(answer.get("reachable")))
        cells = [
            tab["id"],
            place.tier if shown else HIDDEN,
            account_cell(tab),
            state,
            f"境界={place.marks}" if place.marks else "境界=なし",
            (tab.get("title") or "") if shown else hidden_name(outward, place.folder),
        ]
        if claude is not None:
            cells.append("(= このタブ)" if tab["id"] == me else "")
        cells.append(f"(= 子のタブ、 親 {tab.get('parent_id')})" if tab.get("child") else "")
        print("  ".join(cells).rstrip())
    others()
    return 0


def others() -> None:
    """別の機械のタブを並べる (= 相手が設定されていない backend、 その口を持たない古い backend では何も出さない)。"""
    me = os.environ.get("PWA_SID")
    status, body = call("/agent-messages/peers" + (f"?{urllib.parse.urlencode({'from': me})}" if me else ""))
    if status == 200 and isinstance(body, dict):
        for line in peer_tab_lines(body.get("peers") or []):
            print(line)


def not_delivered_headline(code: str) -> str:
    """The first words of a failed send: a send whose arrival could not be checked is not said to have not arrived."""
    return "届いたか確かめられていません" if code == UNCONFIRMED_CODE else "届いていません"


#: The line that follows a send whose arrival could not be checked: the backend checks for at most 60 seconds, and a send
#: the shell's own time limit cut off before it heard the answer is the same case.
UNCONFIRMED_NOTE = ("Bash の時間切れなどで答えを受け取れなかった時も同じです。 宛先の会話に届いているかを確かめてから、 "
                    "届いていなければ送り直してください")


def not_delivered(code: str, message: str) -> int:
    print(f"tabs: {not_delivered_headline(code)} [{code}]: {message}", file=sys.stderr)
    if code == UNCONFIRMED_CODE:
        print(f"tabs: {UNCONFIRMED_NOTE}", file=sys.stderr)
    return 1


def send_failure(status: int, body: object) -> tuple[str, str]:
    """The code and the sentence for an answer of `/agent-messages` that was not a delivery. The backend's own when it
    gave a code; otherwise one made here from what is known about the call, so that no failure is printed as a bare
    number: nothing was sent (a connection that was refused, a request the backend turned down), or the message may
    have arrived (a broken or timed-out call, an error of the backend, an answer without `ok`)."""
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, dict) and detail.get("code"):
        return str(detail["code"]), str(detail.get("message", ""))
    raw = str(detail.get("message")) if isinstance(detail, dict) and detail.get("message") else (
        str(detail) if detail else str(body)[:200])
    if status == 0 and not (isinstance(detail, dict) and detail.get("may_have_arrived")):
        return NOT_SENT_CODE, f"{raw}。 何も送っていません。 backend が起動し直している間かもしれません。 少し待って、 もう一度送ってください"
    if 400 <= status < 500:
        return NOT_SENT_CODE, (f"backend が理由を付けずに断りました (HTTP {status}): {raw}。 何も送っていません。 繰り返す時は、 "
                               "このコマンドと時刻を client のタブへ不具合として送ってください")
    return UNCONFIRMED_CODE, (f"backend から連絡の結果を受け取れませんでした (HTTP {status}): {raw}。 届いているかもしれません。 "
                              "もう一度送る前に、 宛先の会話に届いているかを確かめてください (= 2 通届くのを避けるため)。 繰り返す時は、 "
                              "このコマンドと時刻を client のタブへ不具合として送ってください")


def account_cell(tab: dict) -> str:
    """The account of a listed tab. A sleeping tab shows only the account it runs on once woken (= `account_on_wake`,
    which the account fallback decides when it wakes the tab); its state cell already says it sleeps."""
    return f"口座={tab.get('account_on_wake') or tab.get('account_id') or 'personal'}"


def same_folder(left: Path | str | None, right: Path | str | None) -> bool:
    return left is not None and right is not None and os.path.realpath(left) == os.path.realpath(right)


def outward_receiver(to: str) -> tuple[str, tuple[str, str] | None]:
    """宛先 `to` が、 このタブに見せてよい外向きの名前なら、 その名前のタブの id。 → (送り先, 断る理由 (= 番号と文))。
    タブの id と、 外向きの名前でない名前は `to` のまま返す (= backend が解く)。 その名前のタブは `outward_holder` が
    決める。 外向きの名前が、 このタブに見えているタブの名前と同じ時は、 どちらにも送らない。"""
    status, tabs = call("/sessions")
    if status != 200 or not isinstance(tabs, list) or any(tab["id"] == to for tab in tabs):
        return to, None
    launch, live, me = launcher(), running(), os.environ.get("PWA_SID")
    mine = (live.get(me) or {}).get("sessionId")
    folder = viewer_outward_names(launch, mine).get(to)
    if folder is None:
        return to, None
    my_agent = next((tab.get("agent_id") for tab in tabs if tab["id"] == me), None)
    local_status, local = call("/agent-messages/local-tabs")
    asleep = {row["id"]: row for row in local["tabs"]} if local_status == 200 and isinstance(local, dict) else {}
    places = {tab["id"]: place_of(launch, tab, live.get(tab["id"]), my_agent, asleep.get(tab["id"]) or {}) for tab in tabs}
    there = [tab for tab in tabs if same_folder(places[tab["id"]].folder, folder)]
    if not there:
        return to, ("agent_message_unknown_receiver", f"その名前のタブが見つかりません: {to}")
    named = [tab["id"] for tab in tabs
             if tab.get("title") == to and tab not in there and visible(mine, places[tab["id"]])]
    if named:
        return to, ("agent_message_ambiguous_receiver",
                    f"外向きの名前と同じ名前のタブがあります。 id で指定してください: {', '.join([tab['id'] for tab in there] + named)}")
    placed = [tab for tab in there if tab.get("tier_tab") and same_folder(launch.tier_folder(tab["tier_tab"]), folder)]
    return outward_holder(there, placed)


def outward_holder(there: list[dict], placed: list[dict]) -> tuple[str, tuple[str, str] | None]:
    """外向きの名前で届けるタブ。 `there` はその名前の folder で働くタブ、 `placed` はそのうちその階層に置かれた階層のタブ。
    → (送り先の id, 断る理由)。 1 つならそれ、 置かれたタブが 1 つならそれ、 置かれたタブが無ければ子でないタブが
    1 つの時はそれ (= 子のタブは親の階層で立つので、 親が受ける)。 決まらない時は、 なぜ決まらないかと候補の id で断る
    (= 古い方・新しい方では選ばない。 違う会話へ黙って届き、 外の送り主にはどれの中身も見えない)。"""
    if len(there) == 1:
        return there[0]["id"], None
    if len(placed) == 1:
        return placed[0]["id"], None
    if placed:
        return "", ("agent_message_ambiguous_receiver",
                    f"その名前の階層に置かれたタブが {len(placed)} 個あります。 id で指定してください: "
                    f"{', '.join(tab['id'] for tab in placed)}")
    grown = [tab for tab in there if not tab.get("child")]
    if len(grown) == 1:
        return grown[0]["id"], None
    candidates = grown or there
    return "", ("agent_message_ambiguous_receiver",
                f"その名前の階層で働くタブが {len(candidates)} 個あり、 その階層に置かれたタブがありません (= 子のタブは数えない)。 "
                f"その境界の持ち主が 1 つに整えるまで、 id で指定してください: {', '.join(tab['id'] for tab in candidates)}")


#: `send` が受ける印 (= どちらも 1 回まで、 順は問わない)
SEND_FLAGS = {"--operator-said", "--no-work"}
# Why the operator's words did not go with a message that asked for them (= the backend's `operator_said_left_out`).
OPERATOR_SAID_LEFT_OUT = {
    "no_operator_words": "今の作業を始めたのが操作者の発話ではありません (別のタブの連絡・入れ替え・記録に無い)",
    "boundary_not_read": "送ったタブが読んだ境界を宛先が読んでいないため (本文は届きました)",
    "refused": "宛先の境界の語か資料の写しに当たったため (本文は届きました)",
    "check_failed": "検査が判定できなかったため (本文は届きました)",
    "receiver_unknown": "宛先の会話がまだ始まっていないため (本文は届きました)",
    "other_machine": "別の機械への連絡には付けません",
}


def send(to: str, file: Path, operator_said: bool = False, hands_work: bool = True) -> int:
    me = os.environ.get("PWA_SID")
    if not me:
        print("tabs: このタブの id (= PWA_SID) がありません。 PWA のタブの中から打ってください", file=sys.stderr)
        return 1
    try:
        text = read_body_file(file)
    except BodyFileUnreadable as error:
        return not_delivered(BODY_UNREADABLE_CODE, f"{error}。 何も送っていません")
    receiver, refusal = outward_receiver(to)
    if refusal is not None:
        return not_delivered(*refusal)
    # one id per run: the receiving backend delivers a message with an id once, however many times it is handed over
    form = {"to": receiver, "from": me, "text": text, "message_id": uuid.uuid4().hex}
    if operator_said:
        form["operator_said"] = "true"
    if not hands_work:
        form["hands_work"] = "false"
    status, body = call("/agent-messages", form)
    if status == 0:
        return keep_send(form, body, hands_work)
    if status == 200 and isinstance(body, dict) and body.get("ok"):
        said = "操作者の発話つき" if body.get("operator_said") else "操作者の発話なし"
        if body.get("outbox"):
            print(f"預かりました: {body.get('to')} ({said}。 相手の機械が戻ったら届けます: {body.get('message')})")
        elif body.get("kept"):
            print(f"預かりました: {body.get('to')} ({said}。 宛先は口座の線で止まっています。 動ける口座ができた時に届けます)")
        elif body.get("queued"):
            print(f"預かりました: {body.get('to')} ({said}。 宛先には先に預かった連絡があるので、 その後ろに付けました。 順に届けます)")
        elif body.get("held") == "window":
            print(f"預かりました: {body.get('to')} ({said}。 宛先は承認の窓などが開いているので、 窓が閉じたら届けます)")
        elif body.get("duplicate"):
            print(f"届きました: {body.get('to')} (同じ連絡が既に届いていたので、 打ち直していません)")
        else:
            print(f"届きました: {body.get('to')} ({said})")
        if operator_said and body.get("operator_said_left_out"):
            reason = OPERATOR_SAID_LEFT_OUT.get(body["operator_said_left_out"], body["operator_said_left_out"])
            print(f"操作者の発話は付きませんでした: {reason}。 要るなら、 操作者の言葉を本文に「」で写して送り直してください")
        return 0
    return not_delivered(*send_failure(status, body))


def keep_send(form: dict, body: object, hands_work: bool) -> int:
    """`send` when the backend gave no answer: the message is kept for the backend to deliver once it is back. Not kept: one
    with the operator's words (they are the words of the moment), and one to a tab named by its name (the backend resolves
    names, and does not answer)."""
    code, message = send_failure(0, body)
    if "operator_said" in form:
        return not_delivered(code, f"操作者の発話はその時の物なので預けません。 {message}")
    if not names_a_tab_by_id(form["to"]):
        return not_delivered(code, f"backend が止まっている間は id で送ってください。 {message}")
    kept = keep_unanswered(SEND, form["from"], form["to"], form["text"], message_id=form["message_id"], hands_work=hands_work)
    if kept is None:
        return not_delivered(code, message)
    print(kept)
    return 0


def own_record() -> Path | None:
    """この会話の記録 (= `CLAUDE_CODE_SESSION_ID` の `.jsonl`)。 見つからなければ None。"""
    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    return next(iter(HOME.glob(f".claude*/projects/*/{session}.jsonl")), None) if session else None


def own_tier() -> str | None:
    """この会話の階層を、 一覧と同じ決め方で導く (= 会話の最初の発話から)。 会話の記録が見つからなければ None。"""
    record = own_record()
    return launcher().tier_of(launcher().first_message(record.parents[2], record.stem))[0] if record else None


# --- 子のタブ ----------------------------------------------------------------------

#: 子のタブのメモの状態の行 (= `report` が書き換え、 `children` と起動の検査が読む。 読み方は `STATE` と `WORKING`)
STATES = {"done": DONE, "stuck": STUCK}
#: `children` の claude の欄の 4 つの語 (= 答えの途中 / claude は動いているが答えていない / 眠らせた / 動いていない)
CLAUDE_ANSWERING = "作業中"
CLAUDE_WAITING = "入力待ち"
CLAUDE_BACKGROUND = "裏の仕事待ち"
CLAUDE_ASLEEP = "眠り"
CLAUDE_NONE = "Claude なし"
#: 作業中のメモのまま入力待ちの子 (= 報告せずに止まった) の印。 `--summary` ではこの子の数を `静か` と数える (= 起動の検査の形)
QUIET = "静か"
STOPPED_MARK = "← 報告なしで止まっている"
#: 子のタブのメモの引き継ぎの節 (= `CARRY`。 子が自分の入れ替えの前に書き、 起き直した子が読む) が空の時の中身
CARRY_EMPTY = "(まだ無し)"


def my_tier() -> str | None:
    return os.environ.get("AGENT_TIER") or own_tier()


def child_note(tier: str, child: str) -> Path | None:
    """子のタブのメモ (= 📋 が開く所と同じ、 階層の `pages/<タブの id>/memo.md`)。"""
    folder = launcher().tier_folder(tier)
    return folder / "pages" / child / "memo.md" if folder is not None else None


def own_note() -> Path | None:
    """The memo of this tab: the one `children` and the 📋 read (= the tier's `pages/<tab id>/memo.md`) when it
    exists, else the `PWA_NOTE` this tab was started with (= a tab started before memos moved to `pages/`).
    `None` when neither exists."""
    me, tier = os.environ.get("PWA_SID"), my_tier()
    placed = child_note(tier, me) if me and tier else None
    if placed is not None and placed.is_file():
        return placed
    given = os.environ.get("PWA_NOTE")
    return Path(given) if given and Path(given).is_file() else None


def fail(message: str) -> int:
    print(f"tabs: {message}", file=sys.stderr)
    return 1


def refused(status: int, body: object) -> str:
    detail = (body.get("detail") if isinstance(body, dict) else None) or {}
    detail = detail if isinstance(detail, dict) else {"message": str(detail)}
    return f"[{detail.get('code', status)}]: {detail.get('message', body)}"


def page_url(file: Path) -> int:
    """ページの file の tailnet の URL を出す (= 組み立ては backend の `GET /page-url`)。"""
    query = urllib.parse.urlencode({"path": str(file.expanduser().resolve())})
    status, body = call(f"/page-url?{query}")
    url = body.get("url") if status == 200 and isinstance(body, dict) else None
    if not isinstance(url, str) or not url:
        return fail(f"URL を作れません {refused(status, body)}")
    print(url)
    return 0


def new_child(title: str, file: Path, settings: dict[str, str] | None = None, account: str | None = None) -> int:
    """子のタブを立て、 本文を最初の発話として渡す。 子はこのタブと同じ階層で起動する (= 本文の検査は、 子が
    このタブと同じ境界を読む前提で通る。 違う階層に立てると、 このタブだけが読んだ物が子へ通る)。"""
    me = os.environ.get("PWA_SID")
    if not me:
        return fail("このタブの id (= PWA_SID) がありません。 PWA のタブの中から打ってください")
    if os.environ.get("AGENT_CHILD"):
        return fail("子のタブからは子のタブを立てません。 分けたい仕事は親へ report で返してください")
    tier = my_tier()
    if not tier or launcher().tier_folder(tier) is None:
        return fail(f"このタブの階層が分かりません ({tier or 'AGENT_TIER も会話の記録も無い'})")
    try:
        task = read_body_file(file).strip()
    except BodyFileUnreadable as error:
        return fail(str(error))
    if not task:
        return fail(f"{file} が空です")
    text = child_start.child_start_text(tier, settings or {}, task)
    form = {"text": text, "title": title, **({"account": account} if account else {})}
    status, body = call(f"/sessions/{urllib.parse.quote(me)}/children", form)
    if status != 200 or not isinstance(body, dict) or not body.get("id"):
        return fail(f"子のタブを立てられません {refused(status, body)}")
    child = body["id"]
    note = child_note(tier, child)
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(f"# {title}\n\n- 親のタブ: {me}\n- 状態: {WORKING}\n- 階層: {tier}\n\n"
                    f"{HANDED}\n\n{task}\n\n{CARRY}\n\n{CARRY_EMPTY}\n", encoding="utf-8")
    started = "" if body.get("started") else " (= 最初の発話を渡せていません。 子のタブを開いて確かめてください)"
    print(f"立てました: {child} ({title}){started}{child_start.account_lines(body)}\n  メモ: {note}")
    return 0


def open_tier(tier: str) -> int:
    """このエージェントの階層のタブを一覧に置く (= claude は最初の発話が届いた時に、 その階層で起動する)。"""
    status, body = call("/tier-tabs", {"agent_dir": str(agent_dir()), "tier": tier})
    if status != 200 or not isinstance(body, dict) or not body.get("id"):
        return fail(f"階層のタブを置けません {refused(status, body)}")
    print(f"置きました: {body['id']} ({body.get('title') or tier})")
    return 0


def my_tabs() -> tuple[list[dict] | None, str]:
    """このタブの下のタブ全部 (= 立てた子と、 Deck が問いのために作った fork)。 取れなければ (None, 理由)。"""
    me = os.environ.get("PWA_SID")
    if not me:
        return None, "PWA のタブの外"
    status, tabs = call("/sessions")
    if status != 200 or not isinstance(tabs, list):
        return None, f"backend に繋がりません ({status})"
    return [t for t in tabs if t.get("parent_id") == me], ""


def my_children() -> tuple[list[dict] | None, str]:
    """このタブが立てた子 (= 立てた順)。 取れなければ (None, 理由)。"""
    tabs, why = my_tabs()
    return (None if tabs is None else [t for t in tabs if t.get("child")]), why


#: 区切りの判定で、 答えの途中を示す理由 (= backend の `sleep_judgement.TURN_OPEN`)。
TURN_OPEN = "turn_open"


def claude_word(tab: dict, claude: dict | None, blocked_by: list[str] | None = None) -> str:
    """`children` の claude の欄の語。 動いている claude は、 答えの途中 (= 状態が `busy` か、 区切りの判定が答えの途中と
    言う)、 裏の仕事待ち (= 区切りの判定に他の理由がある: 裏のコマンド・起こす予約・定期の予約・結果待ちなど)、
    入力待ち (= 区切りに居る) のどれか。 `blocked_by` は backend の区切りの判定 (= 取れなかった時は None で、
    答えていない claude を裏の仕事待ちとして扱う。 止まったと言い切れないため)。"""
    if not claude:
        return CLAUDE_ASLEEP if tab.get("asleep") else CLAUDE_NONE
    if claude.get("status") == "busy" or TURN_OPEN in (blocked_by or ()):
        return CLAUDE_ANSWERING
    return CLAUDE_BACKGROUND if blocked_by is None or blocked_by else CLAUDE_WAITING


def holds(me: str) -> dict[str, list[str] | None]:
    """子のタブの id → 今その子を区切りから外している理由 (= backend の `GET /sessions/{親}/children`)。 取れなければ空。"""
    status, body = call(f"/sessions/{urllib.parse.quote(me)}/children")
    if status != 200 or not isinstance(body, dict):
        return {}
    return {c.get("id"): c.get("blocked_by") for c in body.get("children") or [] if isinstance(c, dict)}


def children(summary: bool) -> int:
    found, why = my_children()
    if found is None:
        print(f"children: UNKNOWN ({why})" if summary else f"tabs: 子の一覧を取れません: {why}",
              file=sys.stdout if summary else sys.stderr)
        return 0 if summary else 1
    tier, live, held = my_tier(), running(), holds(os.environ.get("PWA_SID") or "")
    rows = [(t, memo_state(child_note(tier, t["id"]) if tier else None), claude_word(t, live.get(t["id"]), held.get(t["id"])))
            for t in found]
    # メモは作業中なのに claude が区切りで入力を待っている子 (= 報告せずに止まった。 止まった子の見回りと同じ判定。
    # 裏のコマンドの終わりを待つ子は、 終われば claude が自分で起きるので数えない)
    stopped = {t["id"] for t, state, word in rows if state == WORKING and word == CLAUDE_WAITING}
    if summary:
        counts = {name: sum(1 for _, state, _ in rows if state == name) for name in (WORKING, *STATES.values())}
        counts[QUIET] = len(stopped)
        print(f"children: {len(found)}" + (" (" + " / ".join(f"{k} {v}" for k, v in counts.items()) + ")" if found else ""))
        return 0
    for tab, state, word in rows:
        print("  ".join([tab["id"], state, word, tab.get("title") or "", STOPPED_MARK if tab["id"] in stopped else ""]).rstrip())
    return 0


#: The line of a child's memo that names its parent (`new_child` writes it)
PARENT_LINE = re.compile(r"^- 親のタブ: (\S+)", re.M)


def offline_parent() -> str | None:
    """The id of this child's parent when the backend cannot say: `PWA_PARENT_SID`, else the memo's `- 親のタブ:` line."""
    if os.environ.get("PWA_PARENT_SID"):
        return os.environ["PWA_PARENT_SID"]
    try:
        note = own_note()
        found = PARENT_LINE.search(note.read_text(encoding="utf-8")) if note is not None else None
    except (SystemExit, OSError, UnicodeDecodeError):
        return None
    return found.group(1) if found else None


def report(kind: str, file: Path) -> int:
    """子のタブから親へ結果を返し、 メモの状態を書き換える (= 先に書き、 届かなければ元へ戻す)。"""
    me = os.environ.get("PWA_SID")
    if not me or not os.environ.get("AGENT_CHILD"):
        return fail("report は子のタブ (= AGENT_CHILD=1) の中から打ちます")
    status, tabs = call("/sessions")
    mine = next((t for t in tabs if t.get("id") == me), None) if status == 200 and isinstance(tabs, list) else None
    parent_id = mine.get("parent_id") if mine is not None else offline_parent() if status == 0 else None
    if not parent_id:
        return fail(f"親のタブが分かりません ({status})")
    try:
        text = read_body_file(file).strip()
    except BodyFileUnreadable as error:
        return fail(str(error))
    body = f"子のタブ {me} の報告 ({STATES[kind]})\n\n{text}"
    # The state is written before the report is sent: a parent that answers at once with more work has the backend set
    # the memo back to working, and a state written after the send would overwrite that and leave the child unwatched.
    note = own_note()
    before = memo_state(note)
    if note is not None:
        save_memo_state(note, STATES[kind])
    message_id = uuid.uuid4().hex
    status, answer = call("/agent-messages", {"to": parent_id, "from": me, "text": body, "message_id": message_id})
    if not (status == 200 and isinstance(answer, dict) and answer.get("ok")):
        if status == 0 and (kept := keep_unanswered(REPORT, me, parent_id, body, message_id=message_id, parent_state_before=before,
                                                    reported_state=STATES[kind])) is not None:
            print(kept)         # the memo keeps the state of the report: the backend puts it back if the parent never gets it
            return 0
        # Put the state back, unless something else set it meanwhile: a report that did not arrive must not leave the
        # child marked as done, and a state the backend or the agent wrote since is not ours to undo.
        if note is not None and before != UNKNOWN and memo_state(note) == STATES[kind]:
            save_memo_state(note, before)
        code, message = send_failure(status, answer)
        return fail(f"親へ{not_delivered_headline(code)} [{code}]: {message}")
    print(f"届きました: 親のタブ {parent_id} ({STATES[kind]})")
    return 0


def split_fork_mark(mark: str) -> tuple[str, int] | None:
    """Deck が作った fork の印 `deck_fork` (= `<帳面>:<行の番号>`) の分け方。 backend の `fork_patrol.split_fork_mark` と同じ
    (= 試験が同じ答えを返すことを確かめる。 CLI は backend の口の module を import しない)。 印でなければ None。"""
    book, _, number = mark.rpartition(":")
    return (book, int(number)) if book and number.isdigit() else None


#: 閉じた行の状態 (= backend の `vocabulary.CLOSED_STATES`)
CLOSED_ROW_STATES = ("done", "cancelled")
#: 行が帳面から消えた時の `GET /deck/items/...` の符号 (= backend の `refusal._NOT_FOUND["not_found"]`)
ROW_GONE_CODE = "deck_not_found"


def fork_row_state(book: str, row: int) -> tuple[str | None, str]:
    """fork が持つ行の今の状態 (= `GET /deck/items/<帳面>/<行>`)。 → (状態, 読めない理由)。 行が消えていれば状態は
    `gone` で、 fork の見回りも消えた行の fork は閉じる。 読めなければ (None, 理由)。"""
    me = urllib.parse.quote(os.environ.get("PWA_SID") or "", safe="")
    status, body = call(f"/deck/items/{urllib.parse.quote(book, safe='')}/{row}?tab={me}", None, "GET")
    detail = body.get("detail") if isinstance(body, dict) else None
    if status == 404 and isinstance(detail, dict) and detail.get("code") == ROW_GONE_CODE:
        return "gone", ""
    item = body.get("item") if status == 200 and isinstance(body, dict) else None
    if not isinstance(item, dict) or not isinstance(item.get("state"), str):
        return None, refused(status, body)
    return item["state"], ""


def decide_fork_close(fork: str, mark: str, force: bool) -> tuple[str | None, str]:
    """閉じてよい fork かを決める。 → (閉じる理由の語, 断る文)。 行が閉じている (済・取りやめ・消えた) fork は閉じ、
    開いている行の fork は --force の時だけ閉じる (= 開いた問いの会話を持つ相手が消えるため)。"""
    if force:
        return "--force", ""
    marked = split_fork_mark(mark)
    if marked is None:
        return None, f"{fork} は Deck の fork ですが、 持つ行が分かりません (印 {mark})。 --force で閉じてください"
    row = f"{marked[0]}#{marked[1]}"
    state, why = fork_row_state(*marked)
    if state is None:
        return None, f"{fork} が持つ行 {row} の状態を読めません {why}。 --force で閉じてください"
    if state in (*CLOSED_ROW_STATES, "gone"):
        return f"行 {row} {state}", ""
    return None, (f"{fork} はまだ開いている行 {row} (状態 {state}) の問いを持つ fork です。 答えを受け取ってから閉じるか、"
                  " --force で閉じてください")


def close_child(child: str, force: bool) -> int:
    """このタブが立てた子か、 前に Deck がこのタブの問いのために作った fork を閉じる (= `DELETE /sessions/<id>`。 会話の記録は残る)。"""
    tabs, why = my_tabs()
    if tabs is None:
        return fail(f"子の一覧を取れません: {why}")
    tab = next((t for t in tabs if t["id"] == child), None)
    if tab is None or not (tab.get("child") or tab.get("deck_fork")):
        return fail(f"{child} はこのタブが立てた子ではありません (= 閉じられるのは自分の子と、 前に Deck が自分の問いのために作った fork だけ)")
    if tab.get("child"):
        tier = my_tier()
        closed_as = memo_state(child_note(tier, child) if tier else None)
        if closed_as == WORKING and not force:
            return fail(f"{child} はまだ作業中です。 結果を受け取ってから閉じるか、 --force で閉じてください")
    else:
        reason, refusal = decide_fork_close(child, tab["deck_fork"], force)
        if reason is None:
            return fail(refusal)
        closed_as = f"fork: {reason}"
    status, body = call(f"/sessions/{urllib.parse.quote(child)}", method="DELETE")
    if status != 200:
        return fail(f"閉じられません {refused(status, body)}")
    # メモとトップページは backend が閉じる時に片付ける (= `backend/terminal/child_folder.py`)
    print(f"閉じました: {child} ({closed_as})")
    return 0


#: 子を眠らせられなかった理由 (= backend の `reasons`) の読み方
SLEEP_REASONS = {
    "claude_not_running": "claude が動いていません",
    "starting": "claude が起動の途中です",
    "turn_open": "まだ答えを書いています",
    "processes_running": "裏のコマンドが走っています",
    "awaiting_tool_result": "道具の結果を待っています",
    "no_record": "会話の記録が見つかりません",
    "wakeup_scheduled": "起こす予約があります",
    "cron_scheduled": "定期の予約があります",
    "voice_call": "声の通話の最中です",
    "rolling_over": "入れ替えの最中です",
    "partial_record": "会話の記録の最後の行が書きかけです",
    "claude_did_not_end": "claude が終わりませんでした",
    "claimed": "ほかの機能 (口座の振り分けか、別の眠らせ) がこのタブを扱っています",
}


def sleep_child(child: str) -> int:
    """このタブが立てた子の claude を今すぐ眠らせる (= backend が条件を見て、 普通に終わらせて端末を閉じる)。"""
    me = os.environ.get("PWA_SID")
    found, why = my_children()
    if found is None or not me:
        return fail(f"子の一覧を取れません: {why or 'PWA のタブの外'}")
    if child not in {t["id"] for t in found}:
        return fail(f"{child} はこのタブが立てた子ではありません (= 眠らせられるのは自分の子だけ)")
    status, body = call(f"/sessions/{urllib.parse.quote(me)}/children/{urllib.parse.quote(child)}/sleep", {})
    if status == 200 and isinstance(body, dict) and body.get("ok"):
        print(f"眠っています: {child} (前から)" if body.get("already") else f"眠らせました: {child}")
        return 0
    params = ((body.get("detail") or {}).get("params") or {}) if isinstance(body, dict) else {}
    reasons = [r for r in str(params.get("reasons") or "").split(",") if r]
    if reasons:
        return fail(f"{child} を眠らせられません: " + " / ".join(SLEEP_REASONS.get(r, r) for r in reasons))
    return fail(f"眠らせられません {refused(status, body)}")


#: journal の file の path の形
JOURNAL = re.compile(r"/journal/\d{4}-\d{2}-\d{2}/session-\d+\.md$")
#: file を書く道具 (= 読む道具と Bash の path は数えない。 起動の時に前の journal を読むので、 読んだ path を数えると
#: 前の会話の journal で素通りする。 Bash で書いた journal は拾えず、 止まる側に倒れる)
WRITERS = ("Write", "Edit", "MultiEdit")
#: 締めの journal が持つ節 (= 次の会話がブリーフィングで読み上げる所)
HANDOVER = "## 今の状態と次の 1 手"
#: The headings a closed journal may hand over under (= the current one first; the older one still passes)
HANDOVERS = (HANDOVER, "## 入れ替えの時点")


def hands_over(text: str) -> bool:
    """Whether a journal holds a handover heading at the start of a line (= a heading may go on with `(= …)`)."""
    return any(line.startswith(heading) for line in text.splitlines() for heading in HANDOVERS)


#: 段の log.md の名前 (= 段の folder の直下で、 隣に journal/ が在る。 タスクの work/<id>/log.md は隣に journal/ を持たない)
TIER_LOG = "log.md"
#: 段の log.md の 1 件の見出し (= `## YYYY-MM-DD HH:MM`)
LOG_ENTRY = re.compile(r"^## (\d{4}-\d{2}-\d{2}) \d{2}:\d{2}")
#: 段の log.md の 1 件が引き継ぎになる行 (= 締めの回の番号と、 次の会話が読み上げる次の 1 手)
LOG_TURN = "- 回:"
LOG_NEXT = "- 次の 1 手:"


def is_tier_log(path: Path) -> bool:
    """Whether `path` is a tier's log.md (= the folder beside it holds `journal/`)."""
    return path.name == TIER_LOG and (path.parent / "journal").is_dir()


def log_hands_over(text: str, today: str) -> bool:
    """Whether a tier's log.md holds an entry headed with `today` (`YYYY-MM-DD`) that has both `- 回:` and `- 次の 1 手:`."""
    entries: list[list[str]] = []
    for line in text.splitlines():
        heading = LOG_ENTRY.match(line)
        if heading:
            entries.append([heading.group(1)])
        elif entries:
            entries[-1].append(line.strip())
    return any(entry[0] == today and any(line.startswith(LOG_TURN) for line in entry[1:])
               and any(line.startswith(LOG_NEXT) for line in entry[1:]) for entry in entries)


def written_paths(record: Path) -> list[Path]:
    """この会話が file を書く道具で書いた path (= 書いた順、 重なりなし)。"""
    found: list[Path] = []
    with record.open(encoding="utf-8") as lines:
        for line in lines:
            if "tool_use" not in line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            content = (row.get("message") or {}).get("content")
            for block in content if isinstance(content, list) else []:
                if not isinstance(block, dict) or block.get("type") != "tool_use" or block.get("name") not in WRITERS:
                    continue
                written = str((block.get("input") or {}).get("file_path") or "")
                if written:
                    path = Path(written).expanduser()
                    if path not in found:
                        found.append(path)
    return found


def written_journals(record: Path) -> list[Path]:
    """この会話が書いた journal (= 会話の記録の、 file を書く道具の呼び出しに出た path)。 書いた順、 重なりなし。

    ⚠ **file の更新時刻では見分けない。**別の PC から pull した journal も、 取り込んだ時刻の新しい file になる。
    """
    return [path for path in written_paths(record) if JOURNAL.search(str(path))]


def git(folder: Path, *args: str) -> tuple[int, str]:
    done = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True)
    return done.returncode, done.stdout.strip()


def not_handed_over() -> str | None:
    """この会話の締めが済んでいない理由 (= 済んでいれば None)。

    見るのは 2 つ ― この会話が書いた journal に `## 今の状態と次の 1 手` (旧い形は `## 入れ替えの時点`) が在るか、
    この会話が書いた段の log.md に今日の見出しで `- 回:` と `- 次の 1 手:` を持つ 1 件が在る (= 締めを log.md へ移す間は
    両方を数える) / その file に commit していない変更が無い。 作業木全体の汚れは見ない (= 同じ clone を使う別のタブの書きかけで、 このタブの締めが止まらないように)。
    push は見ない: 起動し直すのは同じ機械の同じ clone なので、 commit した journal は次の会話がそのまま読み、
    push は次の会話の締めが運ぶ。 push の失敗や push 先の無い repo で起動し直しを止めると、 60% を超えた会話が
    人の手を待って動かなくなる。
    """
    record = own_record()
    if record is None:
        return "この会話の記録が見つかりません (= CLAUDE_CODE_SESSION_ID)。 締めが済んだかを確かめられません"
    if os.environ.get("AGENT_CHILD"):
        return child_not_handed_over(record)
    today = date.today().isoformat()
    written = [path for path in written_paths(record) if path.is_file()]
    journals = [path for path in written if JOURNAL.search(str(path))]
    logs = [path for path in written if is_tier_log(path)]
    handed = [path for path in written
              if (path in journals and hands_over(path.read_text(encoding="utf-8", errors="replace")))
              or (path in logs and log_hands_over(path.read_text(encoding="utf-8", errors="replace"), today))]
    if not handed:
        shown = journals + logs
        return (f"この会話が書いた journal に `{HANDOVER}` が無く、 段の log.md に今日の `{LOG_TURN}` と `{LOG_NEXT}` を持つ 1 件もありません"
                + (f" (= 書いた物: {', '.join(str(p) for p in shown)})" if shown else " (= journal も段の log.md もまだ書いていない)")
                + "。 締めの Step 2 で書いてから打ってください")
    journal = handed[-1]
    code, dirty = git(journal.parent, "status", "--porcelain", "--", journal.name)
    if code != 0:
        return f"引き継ぎの file の repo を読めません: {journal}"
    if dirty:
        return f"引き継ぎの file を commit していません: {journal} (= 締めの Step 3)"
    return None


def child_not_handed_over(record: Path) -> str | None:
    """子のタブの締めが済んでいない理由 (= この会話がタブのメモの `## 引き継ぎ` を書いたか)。 済んでいれば None。

    子は journal を書かない。 起き直した子は、 メモの「渡された仕事」 と「引き継ぎ」 だけを読んで続ける。
    """
    note = own_note()
    if note is None:
        return "このタブのメモが見つかりません (= 階層の pages/<タブの id>/memo.md も PWA_NOTE も無い)"
    real = Path(os.path.realpath(note))
    if not any(Path(os.path.realpath(path)) == real for path in written_paths(record)):
        return f"この会話はタブのメモ ({note}) を書いていません。 `{CARRY}` に続きを書いてから打ってください"
    text = real.read_text(encoding="utf-8", errors="replace")
    carried = text.split(CARRY, 1)[1].strip() if CARRY in text else ""
    if not carried or carried == CARRY_EMPTY:
        return f"タブのメモの `{CARRY}` が空です。 次の会話が続ける所を書いてから打ってください"
    return None


def process_table() -> list[ProcessRow]:
    """この機械の process の表 (= `ps`。 機械の python3 に psutil は無い)。 読めなければ空。"""
    try:
        out = subprocess.run(["ps", "-A", "-ww", "-o", "pid=,ppid=,etime=,command="], capture_output=True,
                             text=True, timeout=10, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    rows = []
    for line in out.splitlines():
        fields = line.split(None, 3)
        if len(fields) == 4 and fields[0].isdigit() and fields[1].isdigit():
            rows.append(ProcessRow(pid=int(fields[0]), parent_pid=int(fields[1]), command_line=fields[3],
                                   elapsed_seconds=seconds_of_elapsed(fields[2])))
    return rows


def commands_ending_with_this_conversation() -> list[ToolShell]:
    """この会話の道具が走らせている shell のうち、 この命令を打った shell を除いた物 (= 会話の終わりで止まる)。
    Claude は、 Claude Code が道具の環境に入れる `CLAUDE_PID` で決める。 無い時 (= 道具の外から打った) は確かめない。"""
    claude = os.environ.get("CLAUDE_PID", "")
    if not claude.isdigit():
        return []
    rows = process_table()
    mine = own_tool_shell(rows, os.getpid())
    return tool_shells(rows, int(claude), leaving_out=mine.pid if mine else None)


def background_refusal(running: list[ToolShell]) -> str:
    """裏の命令が在るので起動し直さない、 と言う文 (= 止まる命令と次の手)。"""
    lines = ["tabs: まだ起動し直せません: この会話の道具が裏で命令を走らせています。 会話が終わると Claude Code が止めます"]
    lines += [f"  pid {shell.pid} ({elapsed_text(shell.elapsed_seconds)}): {shell.command}" for shell in running]
    lines += [
        "次のどれかの後に、 もう一度打ってください:",
        "  - 終わるのを待つ (= run_in_background と Monitor の命令は、 終われば知らせが届く)",
        "  - 止めてよければ、 KillShell (TaskStop) か `kill <pid>` で止める",
        "  - 会話より長く走らせる命令は、 普通の Bash で `nohup <命令> > <log> 2>&1 &` として起こし直す (= 会話が終わっても残る)",
        "待った後は、 引き継ぎ (= journal の `## 今の状態と次の 1 手`、 子のタブはメモの `## 引き継ぎ`) を今に合わせて書き直し、"
        " commit してから打つ",
    ]
    return "\n".join(lines)


def rollover(mode: str, tier: str | None) -> int:
    """このタブの起動し直しを backend に頼む。 起動器が読む 2 行 (= 階層と、 続けるか待つか) を本文にして渡す。"""
    me = os.environ.get("PWA_SID")
    if not me:
        print("tabs: このタブの id (= PWA_SID) がありません。 PWA のタブの中から打ってください", file=sys.stderr)
        return 1
    tier = tier or os.environ.get("AGENT_TIER") or own_tier()
    if not tier:
        print("tabs: 階層が分かりません (= AGENT_TIER も会話の記録も無い)。 --tier normal のように渡してください", file=sys.stderr)
        return 1
    # 終了された後では直せないので、 起動器が受け取れる階層かを先に見る
    if launcher().tier_folder(tier) is None:
        print(f"tabs: 階層が見つかりません: {tier} (= normal / tiers/<A>/tiers/<B>、 下の段は何段でも)", file=sys.stderr)
        return 1
    # 終了された後では書けないので、 締め (= journal と commit) が済んだかを先に見る
    missing = not_handed_over()
    if missing:
        print(f"tabs: まだ起動し直せません: {missing}", file=sys.stderr)
        return 1
    # 会話の終わりで Claude Code が裏の命令を止めるので、 走っている間は頼まない
    running = commands_ending_with_this_conversation()
    if running:
        print(background_refusal(running), file=sys.stderr)
        return 1
    # 自分の会話の id: backend はそれがタブの今の記録の時だけ、 答えていない操作者の発話を数える
    form = {"text": f"tier={tier}\nmode={mode}\n", "conversation": os.environ.get("CLAUDE_CODE_SESSION_ID") or ""}
    status, body = call(f"/sessions/{urllib.parse.quote(me)}/rollover", form)
    if status == 202 and isinstance(body, dict) and body.get("rolling"):
        print(f"受け付けました: このタブは終了され、 {tier} で起動し直されます ({mode})")
        return 0
    detail = (body.get("detail") if isinstance(body, dict) else None) or {}
    detail = detail if isinstance(detail, dict) else {"message": str(detail)}
    if detail.get("code") == OPERATOR_WAITING:
        # 断りの文が次の手 (= この会話で答えて turn を返す) を言うので、 そのまま出す
        print(f"tabs: {detail.get('message')}", file=sys.stderr)
        return 1
    print(f"tabs: 起動し直せません [{detail.get('code', status)}]: {detail.get('message', body)}", file=sys.stderr)
    return 1


def main(argv: list[str]) -> int:
    global agent_dir_option
    if argv[:1] == ["--agent-dir"] and len(argv) >= 2:
        agent_dir_option, argv = Path(argv[1]).expanduser(), argv[2:]
    if argv == ["list"]:
        return listing()
    if len(argv) == 2 and argv[0] == "open":
        return open_tier(argv[1])
    if argv[:1] == ["new"] and (asked := child_start.parse_new(argv[1:])) is not None:
        return fail(asked) if isinstance(asked, str) else new_child(*asked)
    if argv[:1] == ["child-account"]:
        return child_account_command.run(argv[1:], call)
    if argv[:1] == ["children"] and argv[1:] in ([], ["--summary"]):
        return children(summary=len(argv) == 2)
    if len(argv) == 3 and argv[0] == "report" and argv[1] in STATES:
        return report(argv[1], Path(argv[2]))
    if len(argv) in (2, 3) and argv[0] == "close" and argv[2:] in ([], ["--force"]):
        return close_child(argv[1], force=len(argv) == 3)
    if argv[:1] == ["ask"]:
        return ask_command.run(argv[1:], call, BASE)
    if argv[:1] == ["capacity"]:
        return capacity_command.run(argv[1:], call, hidden_tab_names, viewer_session)
    if argv[:1] == ["remote-run"]:
        return remote_run_command.run(argv[1:], call)
    if argv[:1] == ["wait-load"]:
        return wait_load_command.run(argv[1:])
    if argv[:1] == ["rename"]:
        return rename_command.run(argv[1:], call)
    if argv[:1] == ["ide"]:
        # The table of `tabs ide` is the longest import of the command; it is read only when this command is typed.
        from backend.cli import ide as ide_command
        return ide_command.run(argv[1:], call)
    if argv[:1] == ["status"]:
        return tab_status_command.run(argv[1:], call)
    if argv[:1] == ["usage-cost"]:
        return usage_cost_command.run(argv[1:], call)
    if argv[:1] == ["tier-account"]:
        return tier_account_command.run(argv[1:], call)
    if argv[:1] in (["tier-close"], ["tier-reopen"], ["tier-closed"]):
        return tier_close_command.run(argv[0], argv[1:], call)
    if argv[:1] == ["ticket"]:
        return ticket_command.run(argv[1:], call, own_record)
    if argv[:1] == ["deck"]:
        return deck_command.run(argv[1:], call)
    if len(argv) == 2 and argv[0] == "page-url":
        return page_url(Path(argv[1]))
    if len(argv) == 2 and argv[0] == "sleep":
        return sleep_child(argv[1])
    if len(argv) in (2, 4) and argv[0] == "rollover" and argv[1] in ("continue", "wait") and argv[2:3] in ([], ["--tier"]):
        return rollover(argv[1], argv[3] if len(argv) == 4 else None)
    if len(argv) >= 3 and argv[0] == "send" and set(argv[3:]) <= SEND_FLAGS and len(set(argv[3:])) == len(argv[3:]):
        return send(argv[1], Path(argv[2]), operator_said="--operator-said" in argv[3:], hands_work="--no-work" not in argv[3:])
    print("\n\n".join(__doc__.split("\n\n")[1:3]), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
