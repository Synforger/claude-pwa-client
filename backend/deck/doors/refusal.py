"""What a refused write answers: the codes of `Refused` as one HTTP error. A row or a book that is not there is a 404; a
write that only a human may make (or only another tab) is a 403; a move or a change the state does not allow is a 409; the rest,
a fault in what was written, is a 400. The codes are in `params.codes` for the screen and the command to say. Used by
`routes/deck.py` and `routes/deck_operator.py`.
"""
from __future__ import annotations

from typing import NoReturn

from backend._common.errors import raise_error
from backend.deck.doors.kind_words import kind_words
from backend.deck.refused import Refused

_NOT_FOUND = {"not_found": "deck_not_found", "unknown_book": "deck_unknown_book"}
# Why the actuals of a done were not filled in from the cost records (`actual_fill.py`), said in words after the codes.
_NOT_FILLED = {
    "no_stretch": "着手の記録が無い、または着手から済までの間が無い",
    "no_price_table": "cost の単価の表が読めなかった",
    "no_record": "着手したタブの会話の記録が読めなかった",
    "unpriced_answers": "単価の無い応答があり cost を数えきれなかった ({n} 件、 model: {model})",
    "unplaced_records": "区間の中に親の分からない会話の記録がある ({n} 本)",
    "machine_unreachable": "着手したタブの在る {n} の機械が答えなかった",
    "machine_version_old": "着手したタブの在る {n} の機械の版が古く、 数える口が無い",
}
_FORBIDDEN_PREFIXES = ("operator_only", "operator_words_required", "human_answer_required", "human_only", "not_the_closer", "needs_approval", "not_the_requester", "not_the_proposer", "not_the_asker", "not_your_row", "not_the_reviewer", "reviewer_locked")
_CONFLICT_PREFIXES = ("move_not_allowed", "already_in_state", "permanent_cannot_close", "not_exactly_the_children",
                      "dependency_loop", "theme_cycle", "milestone_cycle", "dependency_open", "wait_loop", "no_recommendation", "not_the_operators", "no_operator_words",
                      "operator_quote_not_found", "assignee_cannot_read_book", "operator_does_only_on_a_task", "ask_under_not_task", "already_asking", "already_waiting", "not_askable",
                      "not_asking", "work_target_exists", "not_in_review", "review_not_passed")


def status_of(codes: list[str]) -> int:
    """The HTTP status of a refusal with these codes (the heaviest one decides)."""
    heads = [code.partition(":")[0] for code in codes]
    if any(head in _NOT_FOUND for head in heads):
        return 404
    if any(head.startswith(_FORBIDDEN_PREFIXES) for head in heads):
        return 403
    if any(head.startswith(_CONFLICT_PREFIXES) for head in heads):
        return 409
    return 400


def raise_refused(error: Refused) -> NoReturn:
    """Answer the refusal `error` as an HTTP error."""
    codes = list(error.codes)
    rows = {code: list(where) for code, where in error.rows.items()}
    if len(codes) == 1 and codes[0] in _NOT_FOUND:
        raise_error(404, _NOT_FOUND[codes[0]], "その行はありません" if codes[0] == "not_found" else "その帳面はありません", codes=codes)
    raise_error(status_of(codes), "deck_refused",
                f"Deck が書きを断りました: {', '.join(error.said())}{_rows_words(rows)}{_not_filled_words(codes)}{_no_words_hint(codes)}{_approval_words(codes)}{_move_words(codes)}{_proposal_words(codes)}{_unreadable_words(codes)}{_entry_words(codes)}{_assignee_words(codes)}{_estimate_words(codes)}{_span_words(codes)}{_work_words(codes)}{_task_parent_words(codes)}{kind_words(codes)}{_label_words(codes)}{_required_words(codes)}{_why_end_words(codes)}",
                codes=codes, **({"rows": rows} if rows else {}))
    raise AssertionError("raise_error always raises")


def _rows_words(rows: dict[str, list[str]]) -> str:
    """` (…)` that says, for a decision of a bundle refused for some of its entries, what the numbers after the codes are and what to do:
    mend the rows, or decide the entries that pass one by one."""
    if not rows:
        return ""
    if not any("項目" in where for hits in rows.values() for where in hits):
        return (" (カッコの中は、 その断りに当たった行の番号です。 仮へ戻す命令は 1 行でも断られると全部戻りません。 "
                "その行を外すか直してから、 もう一度打ってください)")
    return (" (カッコの中は、 その断りに当たった行の番号と、 束の項目の番号です。 束は 1 つでも断られた項目があると、 全部書かれません。 "
            "行を直してからもう一度 decide するか、 通る項目だけ `decide <束の番号> --entry <項目の番号>` で決めてください。 "
            "項目の番号は `proposals` の各行の先頭に出ます)")


def _no_words_hint(codes: list[str]) -> str:
    """What to do when `--operator-said` found no words of the operator in the conversation, or `--operator-quote` found no such words
    there, else nothing."""
    if "no_operator_words" in codes:
        return " (この会話に、 今の作業を始めた操作者の発話がありません。 別のタブの連絡や自動の入れ替えで始まった作業は、 操作者に会話で答えてもらってから書いてください)"
    if "operator_quote_not_found" in codes:
        return " (引いた発話が、 この会話の操作者の発話にも、 `tabs send --operator-said` や入れ替えで運ばれた発話にもありません。 発話の原文をそのまま引いてください。 3 文字未満の引用は、 発話の全体と同じ時だけ通ります)"
    return ""


def _not_filled_words(codes: list[str]) -> str:
    """` (cost が読めなかった: <why>)` for the codes that say the actuals could not be filled from the records, else nothing."""
    reasons = []
    for code in codes:
        head, _, rest = code.partition(":")
        if head != "actuals_not_filled":
            continue
        reason, _, detail = rest.partition(":")
        number, _, model = detail.partition(":")
        reasons.append(_NOT_FILLED.get(reason, reason).format(n=number, model=model))
    return f" (実績を記録から入れられませんでした: {'、'.join(dict.fromkeys(reasons))})" if reasons else ""


def _approval_words(codes: list[str]) -> str:
    """` (…)` that says what to do instead for the codes of the approval line: write the operator's own words with it, or put it forward as a proposal."""
    heads = {code.partition(":")[0] for code in codes}
    words = []
    if "needs_approval:decide" in codes:
        words.append("提案を決めるのは操作者です。 操作者がこの会話で推奨どおりと言った時だけ、 その発話を添えて決めてください (--operator-said で最後の発話、 --operator-quote <原文> で会話に在る発話の一部)。 "
                     "言われていなければ、 操作者があなたの番で決めるのを待ってください")
        if all(code == "needs_approval:decide" for code in codes if code.startswith("needs_approval")):
            heads.discard("needs_approval")
    if "needs_approval:back_to_provisional" in codes:
        words.append("確定した行を仮へ戻すのは操作者の言葉が要ります。 操作者がこの会話で戻してよいと言った時だけ、 その発話を添えて戻してください "
                     "(--operator-said で最後の発話、 --operator-quote <原文> で会話に在る発話の一部)。 言われていなければ、 戻さずに操作者の言葉を待ってください")
        if all(code == "needs_approval:back_to_provisional" for code in codes if code.startswith("needs_approval")):
            heads.discard("needs_approval")
    if "needs_approval" in heads:
        words.append("これは操作者の言葉が要る物です (締切・操作者が頼んだ行の題と完了の条件と取りやめ・テーマ)。 頼まれていれば発話を添えて書いてください (--operator-said で最後の発話、 --operator-quote <原文> で会話に在る発話の一部)。 "
                     "自分から変えたい時は、 同じ命令に `--proposal <束の名>` を付けて提案にしてください (取りやめは `cancel <番号> --reason <理由> --proposal <束の名>`)。 操作者があなたの番で決めるまで、 行は書き換わりません")
    if "not_the_requester" in heads:
        words.append("頼まれた行は取りやめにできません。 理由を書いて、頼んだ側に返してください")
    return f" ({'。 '.join(words)})" if words else ""


# What a bundle that is not there yet needs to be made, said for each text it came without.
_PROPOSAL_TEXTS = {
    "proposal_summary_missing": "--summary (この提案が何をするかの日本語の 1 文。 操作者が見出しとして読みます)",
    "proposal_reason_missing": "--reason (なぜ要るかの 1 行)",
    "proposal_context_missing": "--context (提案に至った会話の要点。 操作者の言葉があれば原文の引用、 無ければなぜ要ると見たかの 2〜3 行。 長ければ @ファイル)",
    "proposal_since_last_missing": "--since-last (操作者が前にこの件へ触れてから何が起きて、 なぜ今出すのかの 1〜3 行)",
    "proposal_now_state_missing": "--now (今どうなっているか。 操作者が読める普通の文で)",
    "proposal_if_passed_missing": "--if-passed (通すと操作者から見て何が起きるかの 1 文)",
}


def _proposal_words(codes: list[str]) -> str:
    """` (…)` that names the texts a new bundle was refused for, else nothing."""
    missing = [_PROPOSAL_TEXTS[code] for code in codes if code in _PROPOSAL_TEXTS]
    return f" (新しい束は次の 6 つを全部付けて作ります。 足りないのは {' と '.join(missing)} です。 今ある束に足す時は要りません)" if missing else ""


def _unreadable_words(codes: list[str]) -> str:
    """` (…)` that names, for each field of a question or a proposal that holds words the operator cannot read, the field and the words, and what to write instead."""
    found = [code.split(":", 2) for code in codes if code.startswith("unreadable_words:")]
    if not found:
        return ""
    named = "、 ".join(f"{field} の『{words}』" for _, field, words in found)
    return (f" (操作者が読めない語が入っています: {named}。 操作者は行の番号・commit の hash・棚卸しの番号・票の名前を知りません。 それらで説明せず、 何の話かを普通の文で書き直してください)")


def _entry_words(codes: list[str]) -> str:
    """` (…)` that says where the number `--entry` takes is, for a bundle that has no such entry."""
    if "not_found:proposal_entry" not in codes:
        return ""
    return " (--entry に渡すのは、 束の中の並びの順ではなく項目の番号です。 `proposals` の各行の「項目 N」の N を渡してください。 決めた項目は束から消えるので、 番号は毎回 `proposals` で確かめます)"


# Who may close a row of each level, said for `not_the_closer:<level>`.
_CLOSERS = {
    "project": "プロジェクトを済にできるのは、 持ち主 (owner) の段のタブだけです",
    "task": "タスクを済にできるのは、 担当 (assignee) の段のタブだけです",
    "subtask": "依頼を済にできるのは、 担当の段のタブか、 操作者の問いを持っているタブだけです",
}


def _move_words(codes: list[str]) -> str:
    """` (…)` that says what to do for a move a tab was refused: the operator's words that confirm a provisional row, the quote of them that answers a question
    only a human answers, the proposal that asks the operator to cancel a goal, a standing row that still has open rows below it, and who may close a row. Also the row that a `parent` names
    and is not there."""
    words = []
    if "operator_only:confirm_provisional" in codes:
        words.append("仮の行を確定できるのは操作者です。 操作者がこの会話で確定してよいと言った時は、 その発話を添えて動かしてください "
                     "(`todo <番号> --operator-said`、 束なら `decide <束の番号> --operator-said`。 原文を引くなら --operator-quote <原文>)。 "
                     "言われていなければ、 操作者があなたの番の「この行を確定」か「推奨で決める」で決めるのを待ってください")
    if "operator_request_is_a_do" in codes:
        words.append("操作者の手でやる事 (担当が操作者の依頼) は、 推奨も候補も付けずに作ります "
                     "(`add subtask <題> --parent <タスク> --assignee operator --done-condition <済の条件> --due <日>`)。 "
                     "操作者に決めてもらう事は、 依頼ではなく `ask <題> --under <タスク> ...` で問いにしてください")
    if "operator_words_required:do" in codes:
        words.append("操作者の手でやる事は、 操作者が画面の「やった」を押すか、 `--check` が当たるか、 操作者がこの会話で「やった」と言った時だけ閉じられます。 "
                     "言われた時は `done <番号> --operator-said` (原文を引くなら `--operator-quote <原文>`) で閉じてください")
    if "operator_does_only_on_a_task" in codes:
        words.append("`--operator-does` は、 タスクの問いへの答え (`answer <タスクの番号> ...`) にだけ付けられます")
    if "human_answer_required" in codes:
        words.append("人の答えが要る行です。 操作者がこの会話で答えた時だけ、 `answer <番号> <答え> --operator-quote <操作者が答えた発話の原文>` で書いて閉じられます。 "
                     "答えが無ければ、 操作者があなたの番で答えるのを待ってください")
    for code in codes:
        head, _, level = code.partition(":")
        if head == "not_the_closer":
            words.append(f"{_CLOSERS.get(level, '済にできるのは、 持ち主か担当のタブだけです')}。 `show <番号>` で持ち主と担当が見えます。 そのタブに頼んでください")
    if "permanent_cannot_close" in codes:
        words.append("常設の行は、 下に開いた行が 1 本でも残る間は閉じられません。 下の開いた行を先に移してください "
                     "(別の親の下へ付け替える提案にするか、 済・取りやめにします。 `list` で下の行を確かめられます)。 "
                     "下に開いた行が無くなれば、 `cancel` で取りやめられます")
    if "back_row_closed" in codes:
        words.append("済と取りやめの行は仮へ戻せません。 戻す番号から外してください (`list --state open` で開いている行が見えます)")
    if "permanent_cannot_go_back" in codes:
        words.append("常設の行は仮へ戻せません (操作者が決める物ではありません)。 戻す番号から外してください")
    if "proposal_back_empty" in codes:
        words.append("戻す行の番号が 1 つもありません")
    if "not_found:parent" in codes:
        words.append("親に書いた行 (--parent・--under) がこの帳面にありません。 `list` で番号を確かめ、 別の帳面の行なら --book を付けてください")
    return f" ({'。 '.join(words)})" if words else ""


def _estimate_words(codes: list[str]) -> str:
    """` (…)` that says an estimate is written under the row, not on it, while rows under it hold one."""
    if "estimate_from_children" not in codes:
        return ""
    return (" (下の行に見積もりがある間、 この行の見積もりは下の合計で、 手では直せません。 直すのは下の行の見積もりです。 "
            "下の行を直すと、 この行の見積もりが自動で書き換わります。 前の値は `record <番号>` に残ります)")


# What each code that keeps a row inside the span above it asks for.
_SPAN_WORDS = {
    "missing_field:start_planned": "上の行に開始か期日か締切があるので、 この行も開始 (--start-planned) を持ちます",
    "missing_field:due": "上にテーマがあるか、 上の行に開始か期日か締切があるので、 この行も期日 (--due) を持ちます (期日を持たないのはテーマだけです)",
    "start_before_parent_start": "開始が上の行の開始より前です。 上の期間の中に収めてください",
    "start_after_parent_deadline": "開始が上の行の締切より後です。 上の期間の中に収めてください",
    "due_before_parent_start": "期日が上の行の開始より前です。 上の期間の中に収めてください",
    "due_after_parent_deadline": "期日が上の行の締切より後です。 上の期間の中に収めてください",
}


def _span_words(codes: list[str]) -> str:
    """` (…)` that says what the row must hold to sit inside the span of the rows above it, for the codes that ask for it."""
    words = [_SPAN_WORDS[code] for code in dict.fromkeys(codes) if code in _SPAN_WORDS]
    return f" ({'。 '.join(words)})" if words else ""


def _assignee_words(codes: list[str]) -> str:
    """` (…)` that says a tier named as the assignee cannot read the book, and to ask it with a message instead of a row."""
    tiers = [code.partition(":")[2] for code in codes if code.partition(":")[0] == "assignee_cannot_read_book"]
    return "".join(f" (担当の段 {tier} はこの帳面を読めません。 行を作らずに `tabs send <段> <本文の file>` の伝言で頼んでください)" for tier in tiers)


# What to do for each refusal of the folder a row writes in (`work_door.py`).
_WORK_WORDS = {
    "work_not_for_level": "置き場を持つのはプロジェクトとタスクだけです (依頼は親のタスクの log.md に書き、 テーマは持ちません)",
    "work_name_required": "題に日本語があるので短い名前を作れません。 --name <英小文字と数字を - でつないだ名前> で渡してください",
    "work_name_invalid": "--name は英小文字と数字を - でつないだ 40 字までの名前にしてください (例 c1-c2)",
    "work_holder_not_here": "この行を持つ段 (タスクは担当、 プロジェクトは持ち主) がこの機械の段ではありません。 担当か持ち主を、 この機械にある段にしてから打ってください",
    "work_folder_outside": "置き場の path が、 エージェントの folder か帳面の境界の外です",
    "not_your_row": "置き場を作るのも名前を直すのも、 その行を持つ段 (タスクは担当、 プロジェクトは持ち主) のタブだけです。 番号を `show <番号>` で確かめてください。 "
                    "その段に頼みたい時は、 行の担当か持ち主のタブへ伝言を送ってください",
    "work_target_exists": "その名前の置き場がもう在ります。 別の名前にするか、 在る folder を先に片付けてください (中身は上書きしません)",
}


def _work_words(codes: list[str]) -> str:
    """` (…)` that says what to do for a refusal of the folder a row writes in, else nothing."""
    return "".join(f" ({_WORK_WORDS[code]})" for code in codes if code in _WORK_WORDS)


_PROJECT_PARENT_WORDS = ("PJ は必ずテーマかマイルストーンの 1 つ以上に入れます。 1 つ目は --parent にテーマかマイルストーンを渡し、 2 つ目からは "
                         "`tabs deck link <PJ> theme <テーマ>` か `tabs deck link <PJ> milestone <マイルストーン>` で結びます")
_TASK_PARENT_WORDS = ("タスクは必ずプロジェクト・テーマ・マイルストーンのどれか 1 つの下に置きます。 成果物のあるタスクは本物のプロジェクトを探して、 保守や運用のような終わりの無い置き場の仕事はテーマを探して、 "
                      "成果物が無く期日だけある用事 (申請など) はマイルストーンを探して、 --parent に渡してください。 どれも無ければ、 成果物 1 つのプロジェクトを作って (テーマの下に) その下に置きます")


# What each field a row is confirmed with is, said to a tab that left it empty (the option of the field is its name with `-`).
_REQUIRED_MEANING = {
    "done_condition": "何が出来たら終わりかの 1 文",
    "owner": "持ち主の段か me か operator (テーマも持ち主が要ります)",
    "deliverable": "成果物 1 つ",
    "purpose": "何のためかの 1 文",
    "assignee": "担当の段か me",
    "recommendation": "あなたの推奨 1 つ",
    "candidates": "候補を , でつないだ並び",
    "since_last": "操作者が前にこの件へ触れてから何が起きて、 なぜ今また訊くのかの 1〜3 行 (番号や hash で説明しない)",
    "conclusion": "推奨の理由の 1 文",
    "origin": "この行の出どころ。 会議やスレッドの URL (操作者の言葉から作る行は Deck が会話のリンクを自分で入れるので、 --request <操作者の原文> を付ければ要りません)",
    "for_whom": "この成果を受け取る人 (上長・客先・チームの名前)",
}
# The option of a field of a question that is not its name with `-`, with what goes in it.
_QUESTION_OPTIONS = {
    "now_state": "--now <今どうなっているか。 操作者が読める普通の文で>",
    "outcomes": "--outcome \"<候補>: <それを選ぶと操作者から見て何が起きるか>\" (候補の数だけ、 候補と同じ順で)",
}


def _required_words(codes: list[str]) -> str:
    """` (…)` that names, for each required field a row lacks, the option to write it with and what goes in it, so that a tab mends the row in one more call:
    a provisional row is asked for them when it is put forward, as the operator's confirming asks for them."""
    words = []
    for code in dict.fromkeys(codes):
        name = code.partition(":")[2] if code.startswith("missing_field:") else ""
        if name in _QUESTION_OPTIONS:
            words.append(_QUESTION_OPTIONS[name])
        elif name in _REQUIRED_MEANING:
            words.append(f"--{name.replace('_', '-')} <{_REQUIRED_MEANING[name]}>")
        elif code == "deadline_needs_due":
            words.append("--due <期日 (YYYY-MM-DD)> (締切があれば期日も要ります)")
    if not words:
        return ""
    return (f" (この行を確定する時に要る欄が空です。 次の欄を同じ呼びに足して、 もう一度打ってください: {'、 '.join(words)}。 "
            "仮の行も、 出す時に確定の時と同じ欄を持ちます)")


def _task_parent_words(codes: list[str]) -> str:
    """` (…)` that says a task goes under a real project (or theme), for a task with no parent or under a row that is not one, and a project goes under a theme or a milestone."""
    if "parent_must_be:goal_or_milestone" in codes:
        return f" ({_PROJECT_PARENT_WORDS})"
    return f" ({_TASK_PARENT_WORDS})" if "missing_field:parent" in codes or "parent_must_be:project_or_goal_or_milestone" in codes else ""


def _label_words(codes: list[str]) -> str:
    """` (…)` that says how a label that is not on the book's list gets there: the list is read with `tabs deck labels` and a label is put on it with `tabs deck labels add`."""
    return " (一覧のラベルは `tabs deck labels` で読めます。 無ければ `tabs deck labels add <名> --note <何をまとめるか>` で足してから貼ります)" if any(code.startswith("label_not_listed:") for code in codes) else ""


def _why_end_words(codes: list[str]) -> str:
    """` (…)` that says, for the codes of why and end, what to write instead: a purpose that only says again what the row says, a done condition that names no place and no
    receiver, and a proof of a task that names no place the work can be found at."""
    words = []
    for code in dict.fromkeys(codes):
        head, _, rest = code.partition(":")
        if head == "purpose_restates":
            words.append(f"目的が {rest} の言い直しです。 目的は「なぜ作るのか・誰が何に困っているのか」を書く欄で、 題・成果物・済の条件を言い換えても答えになりません。 "
                         "この行が無いと誰がどう困るか、 を 1 文で書き直してください (--purpose)")
        elif code == "done_condition_formal":
            words.append("済の条件が「操作者が済と言う」「下が全部済」「完了する」の類の形だけの文です。 「何が・どこに置かれ・誰が受け取れば済か」を書いてください "
                         "(例: 『PR が merge され、 本番に載り、 頼んだタブへ版を返してある』)。 置き場か受け取り手のどちらかが入れば通ります (--done-condition)")
        elif code == "evidence_without_place":
            words.append("済の証拠に置き場がありません。 URL・path・commit の hash・PR の番号のどれか 1 つを証拠の文に入れてください (--evidence)")
    return f" ({'。 '.join(words)})" if words else ""
