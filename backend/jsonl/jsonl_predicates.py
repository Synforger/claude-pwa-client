"""JSONL 1 行の性質を判定する純粋 predicate 集約 (= backend-F-05)。

同じ判定が session_status.py / events.py / terminal/confirm.py で**それぞれ別実装**で
重複していた問題 (= `is_user_prompt` vs `_is_plain_user_prompt` の 2 経路、 判定がズレると
busy / unread / count が静かに食い違う) を 1 module に集約する。

純粋関数のみ、 backend state には触らない。 1 行 dict (= json.loads 済) を受け取って
bool を返すだけなので test も fixture 不要。

core/ 配置の理由 (= 層一方向化): jsonl / terminal 両 subsystem が使う行レベル純粋
プリミティブは共有底層に置く。 依存方向は jsonl → terminal → core の一方向のみ
(= 機械 gate = tests/architecture/test_layering.py)。
"""
from __future__ import annotations

import re

from backend.ide.ide_line import without_ide_line

# claude が JSONL の user 行に書く harness 内部表現を検出するための regex (= 公開)。
# 該当行はユーザ発話ではないので chat には出さない + busy 判定でも除外する。
# 既知パターン (= 2026-05-24 実機 dump で確認):
#   <command-name>/clear</command-name>           ← slash command 起動
#   <command-message>clear</command-message>      ← 上記の続き
#   <command-args>sonnet</command-args>           ← 上記の続き (引数)
#   <local-command-stdout>...ANSI...</local-command-stdout>  ← slash command の応答
#   <local-command-stderr>...</local-command-stderr>         ← 上記の error 版 (将来用)
# 後発の `<local-command-*>` を catch-all で潰すため、 prefix で広めに wildcard 一致。
HARNESS_XML_RE = re.compile(
    r"^\s*<(command-name|command-message|command-args|local-command-[a-z-]+)\b"
)

# claude TUI が「停止ボタン押下」「Esc」 等で turn を中断した時に user 行として書く marker。
# 公式 claude CLI が string content / list 内 text どちらでも書きうる固定文字列。 これはユーザの
# 発話ではなく「中断が完了した」 という終端 marker。 busy 判定でユーザ発話扱いすると claude プロセスは
# 既に止まっていて応答 (= 終端 stop_reason 行) が来ないため、 busy=True が永遠に落ちず停止ボタンが
# 送信ボタンに戻らない (2026-06-04 真因確定、 これまでの単一権威化 / probe 観測でも消えなかった元凶)。
# ツールの実行中に止めた時は `[Request interrupted by user for tool use]` と書く (= 実測、 Claude Code 2.1.299:
# ツールの結果 (= is_error) の行に続けて、 この文だけの user 行)。 どちらも中断の印で、 発話ではない。
# 後方 / 前方の空白だけ許容、 大小無視。
INTERRUPT_USER_RE = re.compile(r"^\s*\[request interrupted by user(?: for tool use)?\]\s*$", re.IGNORECASE)


# claude は端末への複数行の貼り付けを `<pasted_content id="N">` 〜 `</pasted_content id="N">` で包んで
# 記録する (= 閉じ側にも id が付く、 claude 固有の形)。 人が打った文そのものではないので、 表示にも
# 本文の突き合わせにも使わない。 id の字の種類は決めつけない (= 実物に `2091` も `c199` も在る)。
_PASTED_OPEN_RE = re.compile(r'<pasted_content id="[^"\s>]+">\n?')
_PASTED_CLOSE_RE = re.compile(r'\n?</pasted_content id="[^"\s>]+">')


def unwrap_pasted(text: str) -> str:
    """貼り付けの包みを外した本文 (= 中身と前後の文はそのまま残す)。"""
    if not isinstance(text, str) or "<pasted_content" not in text and "</pasted_content" not in text:
        return text
    return _PASTED_CLOSE_RE.sub("", _PASTED_OPEN_RE.sub("", text))


# 別のタブの claude から届いた連絡の 1 行目。 宛先の claude も、 端末の入力を読む外の道具も、 この行で
# 「人が打った文ではない」 と見分ける。 変えると見分けが外れるので固定 (= docs/reference/agent-messages.md
# に同じ行を載せている)。 封筒を作るのは routes/agent_messages.py。
AGENT_MESSAGE_OPENING = "Message from another session, relayed by the client (the operator did not type this):"
# 別の機械のタブから届いた連絡の 1 行目。 こちらも固定で、 同じ機械の中の連絡とは別の文にする
# (= 1 行目だけで「この機械の外から来た」 と分かる)。
AGENT_MESSAGE_REMOTE_OPENING = "Message from a session on another machine, relayed by the client (the operator did not type this):"
AGENT_MESSAGE_OPENINGS = (AGENT_MESSAGE_OPENING, AGENT_MESSAGE_REMOTE_OPENING)
# 連絡の封筒のタグと、 送り主のタブで人が最後に打った発話を入れる場所 (= backend だけが書く)。
AGENT_MESSAGE_TAG = "agent-message"
OPERATOR_SAID_TAG = "operator-said"
# 票への人の答えを持つタブへ届ける封筒のタグ (= 1 行目は `CLIENT_NOTICE_OPENING`)。
TICKET_ANSWER_TAG = "ticket-answer"
# The tag of the client's message that asks a tab to carry on after an API error ended its turn (`backend/error_resume/`).
API_ERROR_RESUME_TAG = "api-error-resume"
# 封筒のタグと同じ形の文字列を、 中身の側から書けなくする (= 本文で封筒を閉じる / 人の発話を装う / 票の答えを装う)。
_TAG_LIKE = re.compile(rf"<(/?)({AGENT_MESSAGE_TAG}|{OPERATOR_SAID_TAG}|{TICKET_ANSWER_TAG}|{API_ERROR_RESUME_TAG})")


def _plain(text: str) -> str:
    return _TAG_LIKE.sub(r"&lt;\1\2", text.strip())


def _attr(value: str) -> str:
    """封筒の欄に入れる値。 欄を閉じる文字と改行を潰し、 封筒のタグと同じ形の文字列も本文と同じに潰す。"""
    return _TAG_LIKE.sub(r"&lt;\1\2", value.replace('"', "'").replace("\n", " "))


def agent_envelope(opening: str, title: str, session: str, text: str, operator_said: str | None = None) -> str:
    """連絡の封筒 (= 1 行目・送り主のタブ名・返事の宛先・本文。 画面は「From <タブ名>」 の吹き出しにする)。"""
    said = f"<{OPERATOR_SAID_TAG}>\n{_plain(operator_said)}\n</{OPERATOR_SAID_TAG}>\n" if operator_said else ""
    return (f'{opening}\n<{AGENT_MESSAGE_TAG} from="{_attr(title)}" session="{_attr(session)}">\n'
            f"{said}{_plain(text)}\n</{AGENT_MESSAGE_TAG}>")


_ENVELOPE_TAG_RE = re.compile(r"<([a-z][a-z0-9-]*)\b[^>\n]*>\n?")
_OPERATOR_SAID_RE = re.compile(rf"<{OPERATOR_SAID_TAG}>.*?</{OPERATOR_SAID_TAG}>\n?", re.S)


def message_body(text: str) -> str:
    """The words of a message without its envelope (= the pair of `agent_envelope`, and of the client's own notices): its
    first line (`CLIENT_OPENINGS`), the tag line that follows and, for a message of another tab, the operator's words
    the sender added. A text that is not an envelope is returned as it is. The opening line is the same in every
    message of a kind, so only what follows it tells one message from another."""
    rest = unwrap_pasted(text).lstrip()
    opening, _, after = rest.partition("\n")
    if opening.strip() not in CLIENT_OPENINGS:
        return rest
    tag = _ENVELOPE_TAG_RE.match(after)
    if tag is None:
        return after.strip()
    body = after[tag.end():]
    if tag.group(1) == AGENT_MESSAGE_TAG and (said := _OPERATOR_SAID_RE.match(body)):
        body = body[said.end():]
    return body.strip()


def message_tag(text: str) -> str:
    """The tag line of a message's envelope, which names the sender of a message of another tab and the child or tab a
    notice of the client's is about (`child="…"`), "" for a text that is not an envelope or has no tag line. Two notices
    of one kind can have the same words and differ only here."""
    rest = unwrap_pasted(text).lstrip()
    opening, _, after = rest.partition("\n")
    if opening.strip() not in CLIENT_OPENINGS:
        return ""
    tag = _ENVELOPE_TAG_RE.match(after)
    return tag.group(0).strip() if tag is not None else ""


def peer_message_text(line: dict) -> str | None:
    """Claude Code の口 (= SendMessage) で別の session から届いた連絡なら、 連絡の封筒に包んだ本文。 違えば None。

    claude はこの連絡を、 手が空いている時は印 (= isMeta) の付いた user 行に、 作業中は `attachment` 行
    (= `queued_command`) に書き、 どちらも出どころに `origin.kind: "peer"` と送り主の名前・本文を持たせる。
    印の付いた行は harness の注入と同じ扱いで捨てていたので、 画面に出なかった。 backend の連絡の口を通った
    連絡と同じ封筒にして、 同じ吹き出しで出す。
    """
    origin = None
    if line.get("type") == "user":
        origin = line.get("origin")
    elif line.get("type") == "attachment":
        queued = line.get("attachment")
        if isinstance(queued, dict) and queued.get("type") == "queued_command":
            origin = queued.get("origin")
    if not isinstance(origin, dict) or origin.get("kind") != "peer":
        return None
    body = origin.get("body")
    if not isinstance(body, str) or not body.strip():
        return None
    sender = origin.get("from") or ""
    return agent_envelope(AGENT_MESSAGE_OPENING, origin.get("name") or sender or "another session", sender, body)


def is_agent_message(text) -> bool:
    """別のタブの claude から届いた連絡の本文か (= 端末から入るが、 人が打った物でも画面が送った物でもない)。"""
    return isinstance(text, str) and unwrap_pasted(text).lstrip().startswith(AGENT_MESSAGE_OPENINGS)


# 自動の入れ替え (= 会話を締めて、 同じタブで新しい会話を起動し直す) で backend が打つ発話の 1 行目。
# 締めを頼む発話と、 起動し直した会話の最初の発話の両方がこの行で始まる (= 封筒を作るのは
# routes/rollover.py、 同じ行を docs/reference/rollover.md に載せている)。
ROLLOVER_OPENING = "Automatic session rollover, sent by the client (the operator did not type this):"
# The tag of the rollover's block (its ask to close, its start and the notice ahead of the close), and its phases.
ROLLOVER_TAG = "session-rollover"
_PHASE_RE = re.compile(r'\bphase="([^"]*)"')
# backend がエージェントの階層ごとに立てたタブの、 最初の発話の 1 行目 (= 封筒を作るのは
# backend/tier_tabs/envelope.py、 同じ行を docs/reference/tier-tabs.md に載せている)。
TAB_OPEN_OPENING = "Tab opened by the client for its tier (the operator did not type this):"
# backend が自分で書いて端末へ打つ連絡 (= 口座を移した時の続けての連絡、 上限が戻った時の連絡) の 1 行目。
# 連絡の種類は、 この行の次の block (= `<account-move …>` `<limit-resume …>`) が言う。
CLIENT_NOTICE_OPENING = "Sent by the client (the operator did not type this):"
# 端末から入るが、 人が打っていない発話の 1 行目の全部。
CLIENT_OPENINGS = (*AGENT_MESSAGE_OPENINGS, ROLLOVER_OPENING, TAB_OPEN_OPENING, CLIENT_NOTICE_OPENING)


def is_client_message(text) -> bool:
    """端末から入ったが人が打っていない発話か (= 別のタブからの連絡、 自動の入れ替えの発話、 階層のタブの最初の発話)。"""
    return isinstance(text, str) and unwrap_pasted(text).lstrip().startswith(CLIENT_OPENINGS)


# The rows of a command the operator ran in the terminal with `!`: its input and what it printed. The operator typed the
# input, but it is a command for the terminal, not words to the tab, and Claude does not answer it.
TERMINAL_COMMAND_RE = re.compile(r"^\s*<(bash-input|bash-stdout|bash-stderr)\b")
# The head of the block that follows a client's first line: `<name …>` up to `</name>`, or `<name …/>`.
_BLOCK_HEAD_RE = re.compile(r"<([a-z][a-z0-9-]*)\b[^>]*?(/?)>")
# The operator's answer inside a ticket's answer (= the `<ticket-answer>` block that earlier conversations hold).
_TICKET_SAID_RE = re.compile(rf"<{OPERATOR_SAID_TAG}>\n?(.*?)\n?</{OPERATOR_SAID_TAG}>", re.S)


def is_terminal_command(text) -> bool:
    """Whether a prompt is a row of a command run in the terminal with `!` (its input or its output)."""
    return isinstance(text, str) and bool(TERMINAL_COMMAND_RE.match(unwrap_pasted(text)))


def operator_words_in(text) -> str:
    """The words the operator said in a prompt that came in at the terminal, "" when it holds none. The one reading of
    the operator's words: the envelope of a rollover (`routes/operator_last.py`), `--operator-said`
    (`routes/agent_messages.py`) and the rollover's watch (`rollover/rollover.py`) all read them here.

    The client's envelopes at the head of a prompt (another tab's message, a rollover's ask or start, a notice) are not
    the operator's, and what follows them is: Claude Code puts what waited in the input back into it when a turn is
    stopped, and the operator's next words are typed after it, so one prompt can hold an envelope and then the
    operator's words. The operator's answer to a ticket (`<operator-said>` inside `<ticket-answer>`) is theirs. A
    command run with `!` is not words, and neither is the line the client adds to a message sent from VS Code. The first
    closing tag of a block is the block's own, since a body cannot write one (the envelopes make such strings
    harmless)."""
    if isinstance(text, str) and TERMINAL_COMMAND_RE.match(unwrap_pasted(text).strip()):
        return ""
    blocks, rest = client_blocks_in(text)
    words = [said.group(1).strip() for _, tag, block in blocks
             if tag == TICKET_ANSWER_TAG and (said := _TICKET_SAID_RE.search(block))]
    words.append(without_ide_line(rest))
    return "\n".join(word for word in words if word)


def client_blocks_in(text) -> tuple[list[tuple[str, str, str]], str]:
    """The client's envelopes at the head of a prompt, oldest first, as `(first line, tag of the block, block up to its
    closing tag)`, and what follows them. The one walk over the envelopes: `operator_words_in`, the ask to close and the
    notice (`rollover_phases_in`) are read from it. An envelope quoted inside another one (a message that quotes an ask to
    close) is part of that block and is not walked. An envelope that does not close ends the walk, and nothing after it
    is read (it cannot be told apart)."""
    rest = unwrap_pasted(text).strip() if isinstance(text, str) else ""
    blocks: list[tuple[str, str, str]] = []
    while rest.startswith(CLIENT_OPENINGS):
        opening = next(head for head in CLIENT_OPENINGS if rest.startswith(head))
        body = rest[len(opening):].lstrip()
        head = _BLOCK_HEAD_RE.match(body)
        closing = f"</{head.group(1)}>" if head is not None and not head.group(2) else None
        if head is None or closing is not None and closing not in body:
            return blocks, ""
        block, rest = (body[:head.end()], body[head.end():]) if closing is None else body.split(closing, 1)
        blocks.append((opening, head.group(1), block))
        rest = rest.strip()
    return blocks, rest


def rollover_phases_in(text) -> list[tuple[str, str]]:
    """The rollover's envelopes at the head of a prompt, as `(first line, phase)`: an ask to close is
    `(ROLLOVER_OPENING, "close")`, a notice ahead of it `(CLIENT_NOTICE_OPENING, "notice")`, the start of a new
    conversation `(ROLLOVER_OPENING, "start")`. One quoted inside another tab's message is not read."""
    phases: list[tuple[str, str]] = []
    for opening, tag, block in client_blocks_in(text)[0]:
        head = _BLOCK_HEAD_RE.match(block)
        phase = _PHASE_RE.search(head.group(0)) if tag == ROLLOVER_TAG and head is not None else None
        if phase is not None:
            phases.append((opening, phase.group(1)))
    return phases


def plain_text(text: str) -> str:
    """`text` with anything that looks like one of the client's envelope tags made harmless, for a text the client did
    not write (an answer, an error's words) that goes inside an envelope."""
    return _plain(text)


def plain_attr(value: str) -> str:
    """`value` made safe for an attribute of an envelope tag (no quote, no line break, no envelope tag)."""
    return _attr(value)


def is_api_error_resume(text) -> bool:
    """Whether a prompt is the client's message that asks the tab to carry on after an API error (`backend/error_resume/`)."""
    return is_client_message(text) and f"<{API_ERROR_RESUME_TAG}" in unwrap_pasted(text)


# The `apiError` of a `server_error` that comes from the setup of the network (a certificate, a gateway), which a
# message to carry on meets again.
_SETUP_FAULT_PREFIX = "tls_"
_SETUP_FAULTS = frozenset({"gateway_content_type"})


def is_continuable_error_row(line: dict) -> bool:
    """Whether `line` is what Claude Code writes when a passing fault ended the turn, so that a message to carry on can
    succeed: an assistant error message (`isApiErrorMessage`) whose `error` is `server_error` (a connection lost, a
    reply cut off, a time-out, a 5xx, the API at capacity), save the faults of the network's setup, or a 429 that Claude
    Code marks as passing (`apiErrorIsTransient`). A usage limit (`fork.is_limit_stop_row`) and the errors a message
    to carry on meets again (a bad request, the sign-in, the model, the output limit) are not."""
    if line.get("type") != "assistant" or line.get("isApiErrorMessage") is not True or is_sidechain(line):
        return False
    error = line.get("error")
    if error == "rate_limit":
        return line.get("apiErrorIsTransient") is True
    if error != "server_error":
        return False
    cause = line.get("apiError")
    return not (isinstance(cause, str) and (cause.startswith(_SETUP_FAULT_PREFIX) or cause in _SETUP_FAULTS))


def is_human_origin(origin) -> bool:
    """端末から入った発話に claude が付ける出どころ (= 人が打った物と、 端末へ打ち込まれた連絡)。"""
    return isinstance(origin, dict) and origin.get("kind") == "human"


def blocks_text(content) -> str:
    """発話の本文 (= 文字列ならそのまま、 block の並びなら text の block を改行で繋ぐ)。"""
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def queued_prompt_text(line: dict) -> str | None:
    """claude の作業中に端末から入った発話なら、 その本文。 違えば None。

    claude は作業の途中に入った発話を積んでおき、 作業の合間に渡せた分を user 行ではなく
    `attachment` 行 (= `queued_command`) として記録する。 後から user 行には書き直さない。 手が空く
    まで渡らなかった分だけが普通の user 行になる (= 同じ発話が両方に載ることは無い)。 同じ行の形で
    background task の完了通知 (= `commandMode: "task-notification"`) も来るので、 端末から入った物は
    `commandMode` と `origin` で見分ける。
    """
    queued = line.get("attachment") if line.get("type") == "attachment" else None
    if not isinstance(queued, dict) or queued.get("type") != "queued_command":
        return None
    if queued.get("commandMode") != "prompt" or not is_human_origin(queued.get("origin")):
        return None
    return blocks_text(queued.get("prompt"))


def is_sidechain(line: dict) -> bool:
    """サブエージェント (= Task で起動した子 agent) の行か。 親 chat には混ぜない。"""
    return bool(line.get("isSidechain"))


def is_meta(line: dict) -> bool:
    """harness が注入するメタメッセージ (= caveat / malformed retry 指示等)。 chat 非表示。"""
    return bool(line.get("isMeta"))


def is_harness_xml_text(text: str) -> bool:
    """claude TUI が user 行として書く harness 内部表現 (= `<command-name>` 等 + interrupt
    marker `[Request interrupted by user]`) か。 該当ならユーザ発話扱いしない。"""
    if not isinstance(text, str):
        return False
    s = text.strip()
    if not s:
        return False
    return bool(HARNESS_XML_RE.match(s) or INTERRUPT_USER_RE.match(s))


def is_user_prompt(line: dict) -> bool:
    """素プロンプト (= 実ユーザ発言の user 行) か。 tool_result の user 行 / isMeta /
    isSidechain は除外する。 harness XML / interrupt marker も除外する
    (= 旧 session_status.is_user_prompt と同じ semantics、 こちらが正本)。

    `[Request interrupted by user]` は claude が中断完了を marker として user 行に書く
    もので、 新プロンプトではない (2026-06-04 真因)。 ユーザ発話扱いすると busy=True が
    再点火し、 終端 stop_reason 行が来ないため停止ボタンが送信ボタンに戻らなくなる。

    `<command-name>/clear</command-name>` 等の slash command / shell stdout も同じ理由で除外
    (2026-05-31 修正)。
    """
    if line.get("type") != "user" or is_sidechain(line) or is_meta(line):
        return False
    content = (line.get("message") or {}).get("content")
    if isinstance(content, str):
        s = content.strip()
        if not s:
            return False
        if is_harness_xml_text(s):
            return False
        return True
    if isinstance(content, list):
        for b in content:
            if not isinstance(b, dict) or b.get("type") != "text":
                continue
            t = (b.get("text") or "").strip()
            if not t:
                continue
            if is_harness_xml_text(t):
                continue
            return True
        return False
    return False
