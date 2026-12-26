"""What a refusal about the kinds of rows says to a tab: the themes a row sits under, the milestones nested in each other, the projects that depend on each other, and
the two things only the operator's screen does (move a theme's state, close a milestone). A sentence for each code, in the words `tabs deck` prints. Pure. Used by
`doors/refusal.py`.
"""
from __future__ import annotations

_KIND_WORDS = {
    "operator_only:goal": "テーマには状態を持たせず、 しまう (済にする) のも取りやめるのも操作者の画面だけです。 操作者の言葉を添えても通りません。 "
                          "取りやめたい時は `cancel <番号> --reason <理由> --proposal <束の名>` で提案にして、 操作者があなたの番で決めるのを待ってください "
                          "(仮のテーマは、 取り下げか `cancel` で取りやめられます)",
    "operator_only:milestone": "マイルストーンを済や取りやめにできるのは操作者の画面だけです。 結んだ PJ と直に付いたタスクが全部済むと、 Deck が操作者に「済にしますか」と訊きます。 "
                               "まだ仕事が残っていると見た時は、 その PJ を足して `link <PJ の番号> milestone <マイルストーンの番号>` で結ぶか、 タスクを `--parent <マイルストーンの番号>` で足してください",
    "theme_cycle": "テーマが自分の下に入る輪になります。 `show <番号>` で、 入れようとしたテーマの上のテーマを確かめてください。 上下を逆にするか、 結ぶ先を変えます",
    "theme_link_not_for_task": "タスクと依頼は、 親の 1 つの下にしか置けません (タスクは PJ・テーマ・マイルストーン、 依頼はタスク)。 `link <番号> theme <テーマ>` を付けられるのは、 テーマ・PJ・マイルストーンだけです。 "
                               "タスクを別のテーマの下へも置きたい時は、 そのテーマの下に PJ を作るか、 タスクの親を付け替えてください",
    "theme_link_to_theme_only": "`link <番号> theme <相手>` の相手はテーマだけです。 PJ やマイルストーンの下には、 `parent_id` でも theme の線でも入れません "
                                "(マイルストーンどうしは `link <下> milestone <上>`、 PJ をマイルストーンへは `link <PJ> milestone <マイルストーン>`)",
    "theme_already_parent": "そのテーマは、 この行の親としてもう付いています (1 つ目のテーマは親の欄で持つので、 線は 2 つ目から引きます)",
    "milestone_after_upper": "下のマイルストーンの期日が、 上のマイルストーンの期日より後です。 上の期日までに下が済む形にしてください "
                             "(下の期日を前へ直すか、 上の期日を後ろへ直します)",
    "task_after_milestone": "タスクの期日が、 親のマイルストーンの期日より後です。 マイルストーンの期日までに済む形にしてください "
                            "(タスクの期日を前へ直すか、 マイルストーンの期日が違うなら先にそちらを直します)",
    "milestone_cycle": "マイルストーンが自分の下に入る輪になります。 `show <番号>` で、 結ぼうとした上のマイルストーンの上を確かめてください",
    "milestone_line_project_or_milestone_to_milestone": "`link <番号> milestone <相手>` は、 PJ かマイルストーンを (相手の) マイルストーンへ結ぶ線です。 相手はマイルストーンだけで、 "
                                                       "タスクやテーマは結べません (テーマには `link <番号> theme <テーマ>`、 タスクは `--parent <マイルストーンの番号>` で 1 つの親として置きます)",
    "depends_same_level": "依存は同じ段どうしだけです (タスクと依頼は互いに、 PJ は PJ に)。 違う段は結べません。 待ちたい先と同じ段の行を選ぶか、 "
                          "その段の行を立ててから結んでください",
    "depends_only_task_subtask_or_project": "依存を引けるのは、 タスク・依頼・PJ だけです。 テーマとマイルストーンには待ちを引けません",
    "external_only_depends_of_task_subtask_or_project": "別の帳面を待つ線は、 タスク・依頼・PJ の `depends` にだけ引けます",
}


_WAIT_LINE_WORDS = ("待つ相手の行への depends の線がありません (番号はその相手の行です)。 `tabs deck wait <番号> --next-check <日> --depends <相手の番号>` で線も同じ書きで引いてください "
                    "(`--waiting-on`・`--wait-condition` も一緒に付けられます)。 相手の行が無い時は `--no-row \"<理由>\"` を付けてください (理由は行の記録に残ります)")


def kind_words(codes: list[str]) -> str:
    """` (…)` that says what to do for each refusal of the kinds of rows among `codes`, else nothing."""
    words = [_KIND_WORDS[code] for code in dict.fromkeys(codes) if code in _KIND_WORDS]
    if any(code.partition(":")[0] == "wait_line_missing" for code in codes):  # the code may carry the number of the row
        words.append(_WAIT_LINE_WORDS)
    return f" ({'。 '.join(words)})" if words else ""
