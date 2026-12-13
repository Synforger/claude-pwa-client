"""Fills the notebook of the test backend with the proposals the operator reads on "your turn" ▸ proposals, for the scenario that draws them
(`scenarios/_golden/deck-proposals.spec.js`, through `helpers/deck-sample.js`).

    python load_proposals_deck_sample.py <notebook file> <id of the tab that puts the first bundle forward> [<a tier the folder lost>]

A goal over three projects with the tasks of each; four kinds of what a tab hands over: a bundle of a tab that is open (a sentence, a reason and a
conversation; rows put forward, one that moves to another project, one whose title changes, one cancelled), a bundle of a tab that is gone, a bundle made
before the three texts were kept (empty ones, no tier), and a provisional row that is in no bundle; and a question of the operator's whose tab is gone.
With a tier the folder lost, one more bundle: that of a tab that is gone, made by that tier, whose rows that tier owns (the press has to go up to a tier above it).
A notebook that already has rows is left as it is.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from backend.deck.item import Item  # noqa: E402
from backend.deck.proposal import EntryKind, ProposalWords  # noqa: E402
from backend.deck.sample.ticking_clock import TickingClock  # noqa: E402
from backend.deck.service import item_service, proposal_service, read_service  # noqa: E402
from backend.deck.store import proposal_rows  # noqa: E402
from backend.deck.store.deck_database import DeckDatabase  # noqa: E402
from backend.deck.vocabulary import OPERATOR, Level, State, WriterKind  # noqa: E402
from backend.deck.writer import Writer  # noqa: E402

DECK_TIER = "agent_e2e:tiers/AP/tiers/Deck"
CLIENT_TIER = "agent_e2e:tiers/AP/tiers/Client"
GONE_TAB = "ses_gonetab00001"
OLD_GONE_TAB = "ses_gonetab00002"
OPERATOR_WRITER = Writer(WriterKind.HUMAN, "operator")


def _day(offset: int) -> str:
    return (date.today() + timedelta(days=offset)).isoformat()


def build_proposals_sample(database: DeckDatabase, open_tab: str, retired_tier: str | None = None) -> None:
    """Fill an empty file (see the module docstring); `open_tab` is the id of a tab the screen lists, `retired_tier` the tier of the extra bundle."""
    deck = Writer(WriterKind.TAB, open_tab, tier=DECK_TIER)
    client = Writer(WriterKind.TAB, GONE_TAB, tier=CLIENT_TIER)
    make = lambda writer, **fields: item_service.create_item(database, writer, Item(**fields)).id or 0  # noqa: E731
    goal = make(OPERATOR_WRITER, level=Level.GOAL, title="Deck を 1 つの画面で回せるようにする", deadline=_day(20), deadline_with="自分", due=_day(18),
                done_condition="目標からサブまでを Deck だけで進められる")
    core = make(OPERATOR_WRITER, level=Level.PROJECT, parent_id=goal, title="Deck を作る", owner=DECK_TIER, deliverable="Deck の画面と口",
                done_condition="全部の画面が本番で動く", purpose="票と Vikunja をやめる", due=_day(14))
    views = make(OPERATOR_WRITER, level=Level.PROJECT, parent_id=goal, title="Deck の見え方", owner=DECK_TIER, deliverable="各画面の見本",
                 done_condition="見本と画面が同じになる", purpose="操作者が読める形にする", due=_day(10))
    deploy = make(OPERATOR_WRITER, level=Level.PROJECT, parent_id=goal, title="配備", owner=CLIENT_TIER, deliverable="本番への入れ替え",
                  done_condition="本番で動く", purpose="操作者が使えるようにする", due=_day(16))
    for title, offset in (("帳面の表と規則", 1), ("タブの口", 2), ("あなたの番の列", 3), ("一覧と週と月", 4), ("票からの移し", 6)):
        make(deck, level=Level.TASK, parent_id=core if title != "票からの移し" else views, title=title, assignee=DECK_TIER,
             done_condition=f"{title}が入って試験が通る", due=_day(offset), estimate_hours=3.0, estimate_head_usd=1.0, estimate_children_usd=2.0)
    week = make(deck, level=Level.TASK, parent_id=views, title="週の画面", assignee=DECK_TIER, done_condition="週の画面が見本と同じになる", due=_day(5))
    moved = [i.id for i in read_service.list_items(database) if i.title == "票からの移し"][0]
    old_idea = make(deck, level=Level.TASK, parent_id=views, title="古い試作の画面", assignee=DECK_TIER, done_condition="試作を残す", due=_day(7))
    make(client, level=Level.TASK, parent_id=deploy, title="署名の期限を見る", assignee=CLIENT_TIER, done_condition="期限が分かる", due=_day(3))

    # a bundle of a tab that is open: what it does, why, and the conversation it came out of
    open_words = ProposalWords(
        reason="提案が束の名と件数だけで、何が入るか読めないため",
        summary="提案の画面を「見出し・理由・木」の形に直す仕事を 2 本足し、「票からの移し」を『Deck を作る』へ移す",
        context="操作者: 「予定作成 PR 的なやつを俺が見れる画面にして、確定したいリスト構造がどこに何で入るかと、理由や会話の内容が入ってる形」\n"
                "タブは、今の画面が束の名と件数しか出さず、何の提案かも中身も読めないと見た",
    )
    for title, condition in (("提案の見出しを 1 文にする", "見出しが束の欄の 1 文になる"), ("提案のドロワーを一覧の部品で描く", "一覧と同じ線・名札・列で出る")):
        item_service.make_item(database, deck, Item(level=Level.TASK, parent_id=core, title=title, assignee=DECK_TIER, owner=DECK_TIER,
                                                    done_condition=condition, due=_day(4), state=State.PROVISIONAL),
                               proposal="提案の画面", words=open_words)
    proposal_service.propose_change(database, deck, moved, {"parent_id": core}, proposal="提案の画面")
    proposal_service.propose_change(database, deck, week, {"title": "週と月の画面", "done_condition": "週と月が見本と同じになる"}, proposal="提案の画面")
    proposal_service.propose_change(database, deck, old_idea, {"cancel": "一覧の部品で置き換えるため"}, proposal="提案の画面")

    # a bundle of a tab that is gone
    gone_words = ProposalWords(reason="配備の前に確かめる物が抜けているため", summary="「配備」の下に、入れ替えの前に確かめる仕事を 2 本足す",
                               context="タブは、入れ替えの手順に署名と期限の確認が無いと見た")
    for title in ("署名の期限を数える", "入れ替えの前に backup を取る"):
        item_service.make_item(database, client, Item(level=Level.TASK, parent_id=deploy, title=title, assignee=CLIENT_TIER, owner=CLIENT_TIER,
                                                      done_condition=f"{title}が済む", due=_day(8), state=State.PROVISIONAL),
                               proposal="配備の前", words=gone_words)

    # a bundle of a tier the folder lost: no tab of it, none to place; the tiers above it have one
    if retired_tier is not None:
        retired = Writer(WriterKind.TAB, OLD_GONE_TAB, tier=retired_tier)
        retired_words = ProposalWords(reason="廃した段の仕事が束に残っているため", summary="廃した段の仕事を『配備』の下へ移す準備を 1 本足す",
                                      context="タブは、その段が無くなったと見た")
        item_service.make_item(database, retired, Item(level=Level.TASK, parent_id=deploy, title="廃した段の仕事を数える", assignee=retired_tier, owner=retired_tier,
                                                       done_condition="仕事が数えられる", due=_day(8), state=State.PROVISIONAL),
                               proposal="廃した段", words=retired_words)

    # a bundle made before the three texts were kept: no sentence, no conversation, no tier
    old_row = make(OPERATOR_WRITER, level=Level.TASK, parent_id=deploy, title="配備の手順書を作る", assignee=CLIENT_TIER, owner=CLIENT_TIER,
                   done_condition="手順書が置かれる", due=_day(9), state=State.PROVISIONAL)
    with database.transaction() as connection:
        old = proposal_rows.add_proposal(connection, OLD_GONE_TAB, "2026-12-01", "2026-12-01T09:00:00+09:00", reason="手順が頭の中にしか無いため")
        proposal_rows.add_entry(connection, old.id, EntryKind.ADD, old_row, {}, "2026-12-01T09:00:00+09:00")

    # a provisional row of no bundle: the operator's own
    make(OPERATOR_WRITER, level=Level.TASK, parent_id=core, title="自分で思いついた仮の仕事", assignee=DECK_TIER, owner=DECK_TIER,
         done_condition="形が決まる", due=_day(12), state=State.PROVISIONAL)

    # a question of the operator's whose tab is gone
    make(deck, level=Level.SUBTASK, parent_id=week, title="週の画面の幅は何本にするか", assignee=OPERATOR, counterpart_tab=GONE_TAB, needs_human=False,
         due=_day(1), conclusion="7 日にするか 5 日にするか", recommendation="7 日", candidates=("7 日", "5 日"), done_condition="本数が決まる")


def main(argv: list[str]) -> int:
    """Fill the notebook file named in `argv` when it is empty (see the module docstring)."""
    with DeckDatabase.open(Path(argv[0]), clock=TickingClock()) as database:
        if not read_service.list_items(database):
            build_proposals_sample(database, argv[1], argv[2] if len(argv) > 2 else None)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
