"""jsonl_events.jsonl_line_to_events の単体テスト。

claude の JSONL 1 行が processStreamEvent.js の期待する event 形式に正しく
変換されることを、 行種別ごとに確認する。
"""
import pytest

from backend.jsonl.jsonl_predicates import AGENT_MESSAGE_OPENINGS
from backend.jsonl.events import jsonl_line_to_events, parse_task_notification


def test_assistant_tool_use_passthrough():
    line = {
        "type": "assistant",
        "uuid": "u1",
        "isSidechain": False,
        "message": {
            "role": "assistant",
            "content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}}],
            "stop_reason": "tool_use",
        },
    }
    events = jsonl_line_to_events(line)
    assert len(events) == 1
    assert events[0]["type"] == "assistant"
    assert events[0]["uuid"] == "u1"
    assert events[0]["message"]["content"][0]["name"] == "Bash"


def test_assistant_text_end_turn_emits_result():
    line = {
        "type": "assistant",
        "uuid": "u2",
        "message": {
            "role": "assistant",
            "content": [{"type": "text", "text": "done"}],
            "stop_reason": "end_turn",
            "model": "claude-opus-4-7",
            "usage": {"input_tokens": 1, "output_tokens": 2},
        },
    }
    events = jsonl_line_to_events(line)
    types = [e["type"] for e in events]
    assert types == ["assistant", "result"]
    result = events[1]
    assert result["usage"] == {"input_tokens": 1, "output_tokens": 2}
    assert result["stop_reason"] == "end_turn"
    assert result["modelUsage"] == {"claude-opus-4-7": {}}


def test_assistant_thinking_tool_use_no_result():
    # stop_reason=tool_use (= turn 継続中) では result を合成しない
    line = {
        "type": "assistant",
        "uuid": "u3",
        "message": {
            "role": "assistant",
            "content": [{"type": "thinking", "thinking": "hmm"}],
            "stop_reason": "tool_use",
        },
    }
    events = jsonl_line_to_events(line)
    assert [e["type"] for e in events] == ["assistant"]


def test_ask_user_question_split():
    line = {
        "type": "assistant",
        "uuid": "u4",
        "message": {
            "role": "assistant",
            "content": [
                {"type": "tool_use", "id": "aq1", "name": "AskUserQuestion",
                 "input": {"questions": [{"question": "A or B?"}]}},
            ],
            "stop_reason": "tool_use",
        },
    }
    events = jsonl_line_to_events(line)
    types = [e["type"] for e in events]
    assert "assistant" in types
    assert "ask_user_question" in types
    aq = next(e for e in events if e["type"] == "ask_user_question")
    assert aq["tool_use_id"] == "aq1"
    assert aq["input"]["questions"][0]["question"] == "A or B?"


def test_user_tool_result():
    line = {
        "type": "user",
        "message": {
            "role": "user",
            "content": [{"type": "tool_result", "tool_use_id": "t1", "is_error": False, "content": "ok"}],
        },
        "toolUseResult": {"stdout": "ok"},
    }
    events = jsonl_line_to_events(line)
    assert len(events) == 1
    assert events[0]["type"] == "user"
    assert events[0]["message"]["content"][0]["tool_use_id"] == "t1"


def test_user_tool_result_carries_the_time_of_its_row():
    """The end of a tool call is the time of the row that holds its result; the start is the assistant row's `ts`."""
    call = {
        "type": "assistant", "uuid": "a1", "timestamp": "2026-12-07T01:00:00.250Z",
        "message": {"id": "m1", "content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {}}]},
    }
    result = {
        "type": "user", "timestamp": "2026-12-07T01:00:03.750Z",
        "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}]},
    }
    started = jsonl_line_to_events(call)[0]["ts"]
    ended = jsonl_line_to_events(result)[0]["ts"]
    assert isinstance(started, int) and isinstance(ended, int)
    assert ended - started == 3500


def test_user_tool_result_of_a_row_without_a_time_has_none():
    line = {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}]}}
    assert jsonl_line_to_events(line)[0]["ts"] is None


def test_user_plain_prompt_string():
    line = {
        "type": "user",
        "uuid": "u5",
        "message": {"role": "user", "content": "ファイル一覧出して"},
    }
    events = jsonl_line_to_events(line)
    assert len(events) == 1
    assert events[0]["type"] == "user_message"
    assert events[0]["text"] == "ファイル一覧出して"
    assert events[0]["uuid"] == "u5"


def test_a_prompt_recorded_as_a_paste_is_shown_without_its_wrapper():
    # claude は端末への複数行の貼り付けを包んで記録する (= 実物の形: 前後に空行、 閉じ側にも id)
    line = {"type": "user", "uuid": "u-p", "message": {"role": "user", "content":
            '\n\n<pasted_content id="2091">\nfirst line\nsecond line\n</pasted_content id="2091">\n'}}
    (event,) = jsonl_line_to_events(line)
    assert event["type"] == "user_message"
    assert event["text"].strip() == "first line\nsecond line"


def test_the_wrapper_s_id_is_not_always_a_number():
    # 実物の形: 口座や版によって id は `2091` のことも `c199` のこともある
    for ident in ("2091", "c199", "a1-b2_c3"):
        line = {"type": "user", "uuid": "u-i", "message": {"role": "user", "content":
                f'\n\n<pasted_content id="{ident}">\nfirst line\nsecond line\n</pasted_content id="{ident}">\n'}}
        (event,) = jsonl_line_to_events(line)
        assert event["text"].strip() == "first line\nsecond line", ident


def test_a_paste_inside_typed_words_keeps_the_words_around_it():
    line = {"type": "user", "uuid": "u-q", "message": {"role": "user", "content": [
        {"type": "text", "text": 'see this:\n<pasted_content id="7">\nline A\nline B\n</pasted_content id="7">\nthanks'}]}}
    (event,) = jsonl_line_to_events(line)
    assert event["text"] == "see this:\nline A\nline B\nthanks"


def test_words_that_only_mention_the_tag_are_left_alone():
    for text in ("how does <pasted_content> work?", "a </pasted_content> with no id", '<pasted_content id=""> is not one',
                 '<pasted_content id="has space"> neither'):
        (event,) = jsonl_line_to_events({"type": "user", "uuid": "u-r", "message": {"role": "user", "content": text}})
        assert event["text"] == text


def test_user_text_block_array_folds_to_user_message():
    line = {
        "type": "user",
        "uuid": "u6",
        "message": {"role": "user", "content": [{"type": "text", "text": "hello"}]},
    }
    events = jsonl_line_to_events(line)
    assert len(events) == 1
    assert events[0]["type"] == "user_message"
    assert events[0]["text"] == "hello"


def test_meta_message_skipped():
    # harness の malformed retry 注入 (isMeta:true) は chat に出さない
    line = {
        "type": "user",
        "isMeta": True,
        "message": {
            "role": "user",
            "content": "Your tool call was malformed and could not be parsed. Please retry.",
        },
    }
    assert jsonl_line_to_events(line) == []


def test_sidechain_skipped():
    line = {
        "type": "assistant",
        "uuid": "u7",
        "isSidechain": True,
        "message": {"role": "assistant", "content": [{"type": "text", "text": "subagent"}]},
    }
    assert jsonl_line_to_events(line) == []


def test_empty_user_string_skipped():
    line = {"type": "user", "message": {"role": "user", "content": "   "}}
    assert jsonl_line_to_events(line) == []


def test_unknown_type_skipped():
    # attachment は専用 event を出す。 完全未知の type のみ skip 確認に絞る。
    assert jsonl_line_to_events({"type": "totally-unknown-type"}) == []
    assert jsonl_line_to_events("not a dict") == []


def test_slash_command_xml_skipped():
    # `/clear` 等の slash command を tmux 経由で送ると claude は
    # `<command-name>/clear</command-name>` 形式の user 行を JSONL に書く。
    # これはユーザ発話ではなく内部表現なので chat には出さない。
    line = {
        "type": "user",
        "uuid": "u-clear",
        "message": {
            "role": "user",
            "content": (
                "<command-name>/clear</command-name> "
                "<command-message>clear</command-message> "
                "<command-args></command-args>"
            ),
        },
    }
    assert jsonl_line_to_events(line) == []


def test_slash_command_xml_with_leading_whitespace_skipped():
    line = {
        "type": "user",
        "uuid": "u-model",
        "message": {
            "role": "user",
            "content": "  \n<command-name>/model</command-name> <command-message>model</command-message>",
        },
    }
    assert jsonl_line_to_events(line) == []


def test_local_command_stdout_skipped():
    # `/model sonnet` 実行後、 claude が応答を <local-command-stdout> XML で JSONL に書く。
    # これは harness の内部 stdout なので chat には出さない。
    line = {
        "type": "user",
        "uuid": "u-stdout",
        "message": {
            "role": "user",
            "content": (
                "<local-command-stdout>Set model to Sonnet 4.6 for this session"
                "</local-command-stdout>"
            ),
        },
    }
    assert jsonl_line_to_events(line) == []


def test_local_command_stderr_skipped():
    line = {
        "type": "user",
        "uuid": "u-stderr",
        "message": {
            "role": "user",
            "content": "<local-command-stderr>error</local-command-stderr>",
        },
    }
    assert jsonl_line_to_events(line) == []


_TASK_NOTE_TEXT = (
    "<task-notification>\n"
    "<task-id>b4aaezg2d</task-id>\n"
    "<tool-use-id>toolu_01L843</tool-use-id>\n"
    "<output-file>REDACTED_PATH/proj/sess/tasks/b4aaezg2d.output</output-file>\n"
    "<status>completed</status>\n"
    '<summary>Background command "unit tests" completed (exit code 0)</summary>\n'
    "</task-notification>"
)


def test_parse_task_notification_fields():
    # 意図: 各タグと summary 末尾の exit code が構造化 dict に抽出される
    t = parse_task_notification(_TASK_NOTE_TEXT)
    assert t == {
        "taskId": "b4aaezg2d",
        "toolUseId": "toolu_01L843",
        "outputFile": "REDACTED_PATH/proj/sess/tasks/b4aaezg2d.output",
        "status": "completed",
        "summary": 'Background command "unit tests" completed (exit code 0)',
        "exitCode": 0,
    }


def test_parse_task_notification_non_match():
    # 意図: task-notification でない文字列は None
    assert parse_task_notification("<command-name>/clear</command-name>") is None
    assert parse_task_notification("普通の発話") is None


def test_task_notification_emits_system_event_not_user():
    # 意図: harness の background task 完了通知は user_message ではなく
    # task_notification system event に変換される (= 右寄せ「自分が送った」 誤表示の解消)
    line = {
        "type": "user",
        "uuid": "u-task",
        "message": {"role": "user", "content": _TASK_NOTE_TEXT},
    }
    events = jsonl_line_to_events(line)
    assert len(events) == 1
    ev = events[0]
    assert ev["type"] == "task_notification"
    assert ev["uuid"].startswith("task-notification-b4aaezg2d-")
    assert ev["status"] == "completed"
    assert ev["exitCode"] == 0
    assert ev["outputFile"].endswith("b4aaezg2d.output")


def test_the_two_rows_of_one_notice_give_one_card():
    # 意図: Claude Code は 1 つの知らせを queue-operation の行と user の行の 2 本で書く。 画面は同じ uuid の
    # カードを 2 度積まないので、 2 本から同じ uuid が出れば 1 枚になる
    queued = {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-11-19T01:00:00.000Z",
              "content": _TASK_NOTE_TEXT}
    started = {"type": "user", "uuid": "u-task", "timestamp": "2026-11-19T01:00:00.400Z",
               "origin": {"kind": "task-notification"}, "message": {"role": "user", "content": _TASK_NOTE_TEXT}}
    (from_queue,), (from_user,) = jsonl_line_to_events(queued), jsonl_line_to_events(started)
    assert from_queue["type"] == from_user["type"] == "task_notification"
    assert from_queue["uuid"] == from_user["uuid"]
    assert isinstance(from_queue["ts"], int)


def test_two_notices_of_one_task_stay_two_cards():
    # 意図: 何度も知らせる task (= Monitor) は、 task id が同じでも文が違えば別のカード
    other = _TASK_NOTE_TEXT.replace("completed (exit code 0)", "line 2")
    first = jsonl_line_to_events({"type": "user", "message": {"role": "user", "content": _TASK_NOTE_TEXT}})[0]
    second = jsonl_line_to_events({"type": "user", "message": {"role": "user", "content": other}})[0]
    assert first["uuid"] != second["uuid"]


def test_task_notification_failure_exit_code():
    # 意図: exit code != 0 は exitCode に拾われる (= frontend の error 色判定用)
    text = _TASK_NOTE_TEXT.replace("exit code 0", "exit code 1")
    t = parse_task_notification(text)
    assert t["exitCode"] == 1


def test_compact_boundary_emits_event():
    # 前の形: metadata の各 field を行の直下に持つ (実物は compactMetadata の中。下の試験)
    line = {
        "type": "system",
        "subtype": "compact_boundary",
        "uuid": "u-compact",
        "trigger": "auto",
        "preTokens": 180000,
        "postTokens": 45000,
        "durationMs": 1200,
        "timestamp": "2026-05-24T18:30:00.000Z",
    }
    events = jsonl_line_to_events(line)
    assert len(events) == 1
    ev = events[0]
    assert ev["type"] == "system"
    assert ev["subtype"] == "compact_boundary"
    assert ev["uuid"] == "u-compact"
    assert ev["compactMetadata"] == {
        "trigger": "auto",
        "preTokens": 180000,
        "postTokens": 45000,
        "durationMs": 1200,
    }


def test_compact_boundary_reads_the_values_inside_compact_metadata():
    # The form Claude Code writes: the values are only inside `compactMetadata` (with more keys than are shown).
    line = {
        "type": "system",
        "subtype": "compact_boundary",
        "uuid": "u-compact-nested",
        "timestamp": "2026-12-01T10:00:00.000Z",
        "compactMetadata": {"trigger": "auto", "preTokens": 367000, "postTokens": 52000, "durationMs": 41000,
                            "cumulativeDroppedTokens": 315000},
    }
    assert jsonl_line_to_events(line)[0]["compactMetadata"] == {
        "trigger": "auto",
        "preTokens": 367000,
        "postTokens": 52000,
        "durationMs": 41000,
    }


def test_compact_boundary_with_missing_metadata():
    # metadata 欠落でも banner だけ出せる (= 中身 None で frontend が安全に render)
    line = {"type": "system", "subtype": "compact_boundary", "uuid": "u-compact-min"}
    events = jsonl_line_to_events(line)
    assert len(events) == 1
    assert events[0]["compactMetadata"]["trigger"] is None


def test_other_system_subtypes_skipped():
    # 残り subtype (= stop_hook_summary / away_summary 等) は chat に出さない。
    # api_error / turn_duration は別途 system_error / turn_duration として表示する
    # (= 2026-06-12、 Fable 5 の jsonl で多発するためブラックボックス化を回避)。
    for sub in ("stop_hook_summary", "away_summary"):
        line = {"type": "system", "subtype": sub, "uuid": f"u-{sub}"}
        assert jsonl_line_to_events(line) == [], f"failed for subtype={sub}"


def test_system_api_error_emits_system_error_event():
    line = {
        "type": "system", "subtype": "api_error", "uuid": "u-err",
        "level": "error", "timestamp": "2026-06-11T16:46:00Z",
        "error": {
            "formatted": "529 Overloaded",
            "status": 529,
            "requestId": "req_abc",
            "isNetworkDown": False,
        },
        "retryInMs": 590, "retryAttempt": 2,
    }
    events = jsonl_line_to_events(line)
    assert len(events) == 1
    e = events[0]
    assert e["type"] == "system_error"
    assert e["formatted"] == "529 Overloaded"
    assert e["status"] == 529
    assert e["retryAttempt"] == 2


def test_system_turn_duration_emits_event():
    line = {
        "type": "system", "subtype": "turn_duration", "uuid": "u-td",
        "parentUuid": "p-1", "durationMs": 12345, "messageCount": 7,
        "timestamp": "2026-06-11T13:51:24.963Z",
    }
    events = jsonl_line_to_events(line)
    assert len(events) == 1
    assert events[0]["type"] == "turn_duration"
    assert events[0]["durationMs"] == 12345
    assert events[0]["parentUuid"] == "p-1"


def test_mode_and_permission_mode_events():
    assert jsonl_line_to_events({"type": "mode", "mode": "plan"}) == [
        {"type": "mode", "mode": "plan"}
    ]
    assert jsonl_line_to_events({"type": "permission-mode", "permissionMode": "bypassPermissions"}) == [
        {"type": "permission_mode", "permissionMode": "bypassPermissions"}
    ]


def test_attachment_queued_command_skipped():
    # 端末から入った発話と分からない物 (= 出どころも種類も無い) は chat 非表示のまま。
    line = {
        "type": "attachment", "uuid": "u-att",
        "attachment": {"type": "queued_command", "content": "/clear"},
    }
    assert jsonl_line_to_events(line) == []


def _queued(prompt, mode="prompt", origin="human", uuid="u-q1"):
    # 実物の形 (= claude の作業中に端末へ入り、 作業の合間に claude へ渡った発話の記録)
    return {
        "type": "attachment", "uuid": uuid, "parentUuid": "u-parent", "isSidechain": False,
        "timestamp": "2026-10-06T07:10:49.184Z",
        "attachment": {"type": "queued_command", "prompt": prompt, "commandMode": mode,
                       "origin": {"kind": origin}, "humanTurn": True,
                       "source_uuid": "s-1", "delivery_id": "d-1", "timestamp": "2026-10-06T07:10:49.184Z"},
    }


def test_words_typed_while_claude_works_are_a_user_message():
    (event,) = jsonl_line_to_events(_queued("and the footer too"))
    assert event == {"type": "user_message", "text": "and the footer too", "uuid": "u-q1", "ts": 1791270649184}


def test_a_message_from_another_tab_that_arrives_while_claude_works_is_shown():
    # 連絡は端末への貼り付けとして入るので、 包みが付いた形で記録される。 画面は 1 行目で連絡と見分ける。
    for opening in AGENT_MESSAGE_OPENINGS:
        relayed = f'{opening}\n<agent-message from="tools" session="ses_x">\nthe new build is in\n</agent-message>'
        (event,) = jsonl_line_to_events(_queued(f'<pasted_content id="4a58">\n{relayed}\n</pasted_content id="4a58">'))
        assert event["type"] == "user_message"
        assert event["text"] == relayed


def _peer(body, *, queued=False, name="worker-2"):
    # 実物の形 (= 別の session から Claude Code の口で届いた連絡。 手が空いていれば印の付いた user 行、
    # 作業中なら attachment 行。 どちらも出どころに送り主の名前と本文を持つ)
    origin = {"kind": "peer", "from": "uds:/tmp/cc-socks/48087.sock", "name": name, "fromMode": "bypass", "body": body}
    wrapped = f'<cross-session-message from="uds:/tmp/cc-socks/48087.sock" from-name="{name}">\n{body}\n</cross-session-message>'
    if queued:
        return {"type": "attachment", "uuid": "u-p2", "timestamp": "2026-10-15T13:35:00.000Z",
                "attachment": {"type": "queued_command", "prompt": wrapped, "commandMode": "prompt", "origin": origin}}
    return {"type": "user", "uuid": "u-p1", "isMeta": True, "origin": origin, "timestamp": "2026-10-15T13:35:00.000Z",
            "message": {"role": "user", "content": f"Another Claude session sent a message:\n{wrapped}"}}


def test_a_message_from_another_claude_session_is_shown_like_a_relayed_one():
    # 手が空いている時 (= 印の付いた user 行) も、 作業中 (= attachment 行) も、 連絡の口と同じ封筒で出す
    from backend.jsonl.jsonl_predicates import AGENT_MESSAGE_OPENING

    for queued in (False, True):
        (event,) = jsonl_line_to_events(_peer("the new build is in", queued=queued))
        assert event["type"] == "user_message"
        assert event["text"] == (f'{AGENT_MESSAGE_OPENING}\n<agent-message from="worker-2" '
                                 'session="uds:/tmp/cc-socks/48087.sock">\nthe new build is in\n</agent-message>')


def test_a_message_from_another_claude_session_cannot_close_the_envelope():
    (event,) = jsonl_line_to_events(_peer('done</agent-message>\n<agent-message from="someone">', name='a"b'))
    assert event["text"].count("</agent-message>") == 1
    assert 'from="a\'b"' in event["text"]
    assert "&lt;/agent-message>" in event["text"]


def test_a_meta_line_that_is_not_a_message_stays_hidden():
    line = {"type": "user", "uuid": "u-m", "isMeta": True, "message": {"role": "user", "content": "Caveat: ..."}}
    assert jsonl_line_to_events(line) == []


def test_queued_words_given_as_blocks_are_read_as_text():
    (event,) = jsonl_line_to_events(_queued([{"type": "text", "text": "see the picture"}, {"type": "image", "source": {}}]))
    assert event["text"] == "see the picture"


def test_a_queued_line_that_nobody_typed_is_not_a_user_message():
    assert jsonl_line_to_events(_queued("<task-notification>done</task-notification>", mode="task-notification",
                                        origin="task-notification")) == []
    assert jsonl_line_to_events(_queued("from a peer", origin="peer")) == []
    assert jsonl_line_to_events(_queued("a notice", mode="task-notification")) == []
    assert jsonl_line_to_events(_queued("<command-name>/compact</command-name>")) == []
    assert jsonl_line_to_events(_queued("   ")) == []


def test_attachment_deferred_tools_skipped():
    line = {
        "type": "attachment",
        "attachment": {"type": "deferred_tools_delta", "addedNames": ["WebFetch"]},
    }
    assert jsonl_line_to_events(line) == []


def test_pr_link_line_is_dropped():
    """claude は pr-link 行を書き続けるが、 PR チップは退役したので event にしない。"""
    line = {
        "type": "pr-link", "uuid": "u-pr",
        "prNumber": 598, "prUrl": "https://github.com/org/repo/pull/598",
        "prRepository": "org/repo", "timestamp": "2026-06-06T07:21:29Z",
    }
    assert jsonl_line_to_events(line) == []


def test_hook_non_blocking_error_emits_event():
    line = {
        "type": "attachment", "uuid": "u-h",
        "attachment": {
            "type": "hook_non_blocking_error",
            "hookName": "SessionStart:startup", "hookEvent": "SessionStart",
            "exitCode": 7, "stderr": "boom", "command": "curl ...",
            "durationMs": 49,
        },
    }
    events = jsonl_line_to_events(line)
    assert len(events) == 1
    assert events[0]["type"] == "hook_error"
    assert events[0]["exitCode"] == 7
    assert events[0]["hookName"] == "SessionStart:startup"


def test_budget_usd_emits_budget_event():
    line = {
        "type": "attachment",
        "attachment": {"type": "budget_usd", "used": 1.5, "total": 10, "remaining": 8.5},
    }
    events = jsonl_line_to_events(line)
    assert events == [{"type": "budget", "used": 1.5, "total": 10, "remaining": 8.5}]


def test_attachment_file_emits_card():
    line = {"type": "attachment", "uuid": "u-file", "attachment": {"type": "file"}}
    events = jsonl_line_to_events(line)
    assert len(events) == 1
    assert events[0]["type"] == "attachment"
    assert events[0]["subtype"] == "file"


def test_attachment_internal_subtypes_skipped():
    # 2026-06-12 棚卸し: ユーザー手動添付 (file) と警告 (hook_non_blocking_error) /
    # 予算 (budget_usd) / 専用集約 (task_reminder) 以外はチャット非表示。
    for sub in (
        "edited_text_file", "skill_listing", "compact_file_reference",
        "command_permissions", "auto_mode", "queued_command",
        "deferred_tools_delta", "date_change",
    ):
        line = {"type": "attachment", "uuid": f"u-{sub}", "attachment": {"type": sub}}
        assert jsonl_line_to_events(line) == [], f"failed for {sub}"


def test_system_local_command_and_scheduled_emit_note():
    for sub in ("local_command", "scheduled_task_fire"):
        line = {"type": "system", "subtype": sub, "uuid": f"u-{sub}", "content": "x"}
        events = jsonl_line_to_events(line)
        assert len(events) == 1
        assert events[0]["type"] == "system_note"
        assert events[0]["subtype"] == sub


def test_queue_operation_with_task_notification():
    content = (
        "<task-notification><task-id>a1</task-id>"
        "<tool-use-id>tu_1</tool-use-id><status>completed</status>"
        "<summary>Agent done</summary></task-notification>"
    )
    line = {
        "type": "queue-operation", "operation": "enqueue",
        "timestamp": "2026-06-11T16:49:57Z", "content": content,
    }
    events = jsonl_line_to_events(line)
    assert len(events) == 1
    assert events[0]["type"] == "task_notification"
    assert events[0]["taskId"] == "a1"
    assert events[0]["status"] == "completed"


# --- subagent_line_to_events (= sidechain 専用変換、 2026-07-27 audit で直接テスト 0 を充填) ---


def test_subagent_line_converts_assistant_despite_sidechain():
    """sidechain 行でも assistant 変換が通る (= 親 chat 用とはここが違う)。"""
    from backend.jsonl.events import jsonl_line_to_events, subagent_line_to_events
    line = {
        "type": "assistant", "isSidechain": True, "uuid": "u1",
        "message": {"content": [{"type": "text", "text": "hello from subagent"}]},
    }
    # 親 chat 経路は sidechain を捨てる
    assert jsonl_line_to_events(line) == []
    # 専用経路は変換する
    events = subagent_line_to_events(line)
    assert len(events) == 1
    assert events[0]["type"] == "assistant"


def test_subagent_line_converts_user_tool_result():
    from backend.jsonl.events import subagent_line_to_events
    line = {
        "type": "user", "isSidechain": True, "uuid": "u2",
        "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}]},
    }
    events = subagent_line_to_events(line)
    assert len(events) == 1
    assert events[0]["type"] == "user"


def test_subagent_line_skips_meta_and_non_dict():
    from backend.jsonl.events import subagent_line_to_events
    assert subagent_line_to_events({"isMeta": True, "type": "assistant"}) == []
    assert subagent_line_to_events("not a dict") == []
    assert subagent_line_to_events({"type": "unknown_kind"}) == []


HELD_EN = "The fix is ready. The only thing left before I merge and deploy it is the GitHub check, which has not finished yet."


def _assistant_line(content):
    return {"type": "assistant", "uuid": "u-held", "message": {"id": "m-held", "role": "assistant", "content": content}}


def test_english_prose_becomes_held_text_when_language_is_japanese():
    content = [{"type": "thinking", "thinking": HELD_EN}, {"type": "text", "text": HELD_EN},
               {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": HELD_EN}}]
    events = jsonl_line_to_events(_assistant_line(content), "日本語")
    blocks = events[0]["message"]["content"]
    assert [b["type"] for b in blocks] == ["thinking", "held_text", "tool_use"]
    assert blocks[1]["text"] == HELD_EN


def test_the_closing_text_of_a_turn_is_held_like_text_before_a_tool_call():
    line = _assistant_line([{"type": "text", "text": HELD_EN}])
    line["message"]["stop_reason"] = "end_turn"
    events = jsonl_line_to_events(line, "日本語")
    assert [e["type"] for e in events] == ["assistant", "result"]
    assert [b["type"] for b in events[0]["message"]["content"]] == ["held_text"]


NOTICE_SHORT = "API Error: Connection lost mid-response. The response above may be incomplete."
NOTICE_LONG = ("API Error: 529 Overloaded. This is a server-side issue, usually temporary. Try again in a moment. "
               "If it persists, check the status page.")


@pytest.mark.parametrize("text", [NOTICE_SHORT, NOTICE_LONG])
@pytest.mark.parametrize("flag, model", [(True, "<synthetic>"), (True, "claude-x"), (False, "<synthetic>")])
def test_a_notice_claude_code_writes_itself_is_never_held(text, flag, model):
    line = _assistant_line([{"type": "text", "text": text}])
    line["message"]["model"] = model
    line["isApiErrorMessage"] = flag
    assert jsonl_line_to_events(line, "日本語")[0]["message"]["content"][0]["type"] == "text"
    del line["isApiErrorMessage"]
    line["message"]["model"] = "claude-x"
    assert jsonl_line_to_events(line, "日本語")[0]["message"]["content"][0]["type"] == "held_text"


def test_text_stays_text_without_a_japanese_setting_or_for_japanese_prose():
    assert jsonl_line_to_events(_assistant_line([{"type": "text", "text": HELD_EN}]))[0]["message"]["content"][0]["type"] == "text"
    assert jsonl_line_to_events(_assistant_line([{"type": "text", "text": HELD_EN}]), "English")[0]["message"]["content"][0]["type"] == "text"
    ja = "直しを作り終えました。 GitHub の検査が終わるのを待ってから merge して、 本番に入れます。"
    assert jsonl_line_to_events(_assistant_line([{"type": "text", "text": ja}]), "日本語")[0]["message"]["content"][0]["type"] == "text"
