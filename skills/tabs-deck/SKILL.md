---
name: tabs-deck
description: Keep the tasks of this tab, and the questions it puts to the operator, in Deck with the `tabs deck` commands.
when_to_use: When a tab starts or ends its work / when it takes up, finishes or hands on a piece of work that outlasts the turn / when a decision is the operator's / when it is asked what is due or late.
---

## Work that outlasts a turn: `tabs deck`

Deck is where the work of every tab and the operator is kept, in rows of five kinds: a **theme** (a container with no state and no end, that holds themes, milestones, projects and tasks, and may sit under several themes), a **milestone** (a day and "by then, this state"; it ties projects and lower milestones to it), a **project** (one deliverable, with tasks under it; it always sits under a theme or a milestone, and a project, task or request under a theme holds a due day: only a theme holds none), a **task** (under a project, or straight under a theme or a milestone) and a **request** (a step of a task another tab takes); the commands and the database still say `goal` for a theme and `subtask` for a request. Each row says who holds it, when it is due and what shows it is done. A row
belongs to a **book** (one Deck file per boundary; `tabs deck books` says which this tab may read and which it uses when it
names none). A row is named by its book and its number, `personal#12`; every argument that takes a row number accepts that form and the bare
number `12` (its book is `--book`, else this tab's own). A `personal#12` whose book differs from `--book`, or from another number of the same command, is refused naming both books.

Put in Deck what does not end in this turn, or involves someone else (another tab, the operator, a person). What ends in the
turn stays in the journal. A request that another tab is to act on is a request row (level `subtask`) with that tab as its assignee (`tabs deck add subtask
... --assignee <tab>`) and a one-line `tabs send` that names its number (the assignee is not told by the row); a question for the
operator is kept on the task it is a decision of (below).

```
tabs deck mine [--book a,b]            the rows this tab's tier holds that are not done, in the one order of what to do: start here
                                       (the rows assigned to it, `[担当]`, and the tasks under a project it owns, `[持ち主]`). Provisional rows
                                       wait for the operator and are left out: the last line says how many (`仮 N 件`); `order` does the same
tabs deck review [--book a,b]          open rows with a mark: a date past or within 3 days, a wait with its condition, a wait quiet 5 days, "someday" quiet 14
tabs deck show <id> | record <id> | totals <id>     one row in full / what happened to it / its estimates and actuals
tabs deck list [--assignee me|operator|<tier>] [--level L] [--state open|all|<state>] [--parent N] [--label X]
tabs deck add <goal|project|task|subtask> <title> --parent N --assignee me --done-condition "..." [--due D] [--estimate-hours H] [--request <text|@file>] [--next-step "..."] [--label <name>[,<name>...]] ...
                                       a theme is `goal` here: `tabs deck add goal <title> --overview "<what is in it and what it aims at>" --done-condition "<the state it aims at>"`;
                                       `tabs deck set <theme id> --overview "..."` mends the overview (a theme takes no `--due` or `--deadline`; `--summary` is a proposal's sentence, not the theme's overview)
tabs deck set <id> --<field> <value> ...
tabs deck start <id> [--estimate-head-pct %] [--estimate-children-pct %] [--estimate-hours H]
                                       take it up: it becomes `doing` and this conversation is written down (the actuals are counted from here)
tabs deck done <id> --evidence <text|@file> [--actual-head-pct %] [--actual-children-pct %] [--actual-hours H]
                                       a task is done only with its proof (first paragraph: what can be done now; after a blank line a commit, a PR, a URL, a file, one on each line) and its three actuals
                                       (an actual left out is counted from the records of the tab, see below)
tabs deck submit <id> [--reviewer <tier>|operator] --show "<one sentence and a link>"
                                       put a task or request you hold out to its reviewer: `doing` becomes `review` (below)
tabs deck pass <id>  |  fix <id> --reason "<one sentence>"   [--operator-said | --operator-quote <words>]
                                       the reviewer's answer to a row in review (below)
tabs deck wait <id> --next-check <day> [--waiting-on <whom>] [--wait-condition <text>] [--depends <id>[,<id>]] [--no-row "<why>"]
                                       wait, with the line to the row it waits on (below)
tabs deck todo <id> | someday <id> | cancel <id> --reason "..."
tabs deck work <id> [--name <short name>]
                                       make the folder of a project or a task (`work/<number>-<short name>/`, with its `log.md`) and keep its path in the row (`work_path`); the work you wrote with `log` while the row had no folder is copied into the new `log.md`, oldest first
                                       only a tab of the tier that holds the row (a task's assignee, a project's owner) may: any other is refused (`not_your_row`),
                                       so check the number. A row that has a folder is answered with it; with --name the holder moves the folder to that
                                       name (its `log.md` goes with it) and its `work_path` is written again (refused when that name is a folder already)
tabs deck log <id> --what "..." [--decided "..."] [--next "..."] [--at <ISO 8601 time>]
                                       add one entry (the time, what happened, what was decided, the next step) to the row's `log.md`; a `done` adds its own;
                                       what you give to `--decided` shows as a decision on the timeline of the project and the theme above it (below)
                                       a theme has no folder: a tab of the tier that owns it writes, and the entry is kept in the row's record
tabs deck ask <question> --under <task id> --due D --since-last S --now N --outcome "<candidate>: <what happens>" (once for each candidate)
                  --recommendation R --conclusion C --candidates a,b [--rewrite] [--box3]
                                       put a question to the operator on the task: the task waits on them (below). All four things the operator reads are required
                                       (what happened since they last touched it, how it stands now, what each candidate would do, your recommendation and why)
tabs deck answer <id> <text|@file> [--operator-said | --operator-quote <words>] [--operator-does "<what they do>" --due D --done-condition C [--check "<kind> ..."]]
                                       write the answer the operator gave you in this conversation: the task goes back to work. A question that
                                       only a human may answer (--box3) takes it only with --operator-quote (see below). With --operator-does the same write
                                       also makes the thing they will do later, under the task (below); it needs --due and --done-condition
tabs deck actual <id> --head-pct % --children-pct % --hours H
tabs deck link <id> depends|related|duplicate <other id>     / unlink / unlabel / reorder
tabs deck link <theme|project|milestone id> theme <theme id>   sit the row under one more theme (its first theme or milestone is its --parent)
tabs deck link <project|milestone id> milestone <milestone id> tie a project, or a lower milestone, to a milestone
tabs deck labels  /  labels add <name> --note <what it gathers> [--on <the project it is for>]  /  label <id> <name>
                                       the book's list of labels; a name not on it is refused when put on a row (below)
tabs deck milestone add <title> --due D --done-condition C [--owner me] [--proposal <name> --summary S --reason R --context C]
                                       make a milestone (below); `tabs deck milestone [--state S]` lists them
tabs deck add ... | set <id> --<field> ... | cancel <id> --reason "..."   each with  --proposal <name> --summary "what it does" --reason "why" --context <text|@file>
                                       put it forward as a proposal for the operator to decide instead of writing it (below). A bundle that
                                       is not there yet needs all six texts (add `--since-last "what happened since they last touched it" --now "how it stands" --if-passed "what happens if they pass it"`);
                                       the second row put into it needs none
tabs deck proposals [--book B] [--check]
                                       the proposals of this tab that are not decided yet; each row shows its entry number (`+ 項目 43  personal#332 ...`), the N of `decide --entry N`,
                                       and `! 通らない項目: <codes>` under an entry the operator's confirming would be refused for now (mend it, or `withdraw` and put it forward again).
                                       `--check` lists only those entries
tabs deck withdraw <proposal id>       take back a proposal this tier put forward (`2` or `personal/2`, as `proposals` prints it)
tabs deck decide <proposal id> [--entry N] --operator-said | --operator-quote <words>   decide a proposal on the operator's own words
tabs deck provisional <id>... --proposal <name> --summary <s> --reason <r> --context <c> --since-last <l> --now <n> --if-passed <i> --operator-said | --operator-quote <words>   put open rows back to provisional
tabs deck outlook                      each account's 7-day window: what is due in it, what it costs, what is left
tabs deck calendar <from> <to> [--book B]   the events of the book (this tab's by default) between two ISO 8601 times (with their offset)
tabs deck calendar add <title> <start> <end> [--all-day] [--book B]
                                       keep an event in the calendar of the book (a meeting no calendar holds)
```

- **Start and end with `tabs deck mine`.** At the start it is the list of what this tab owes; at the end, anything you took up
  and left open is written back (`wait` with what it waits for, `set --waiting-on ... --wait-condition ...`, or `done`).
  Its last lines may carry two more things: `Deck の変更 <title>` (a change of Deck you have not been told: what changed and what you do, said once; a running tab got it as a message
  `<deck-notice kind="changed" ...>` when Deck was deployed) and `決まりに合わない行 N 本` (rows of yours, or entries of your proposals, that the rules would refuse now; mend them,
  they stay there until you do).
- **Deck derives the state, the progress and the standing of a project, and a theme has none. Do not move them to follow the rows below.** A project shows `derived_state`
  (`todo`: every row below is not started, or there is none; `doing`: one is under way or done; `done_ready`: no row below is open and one is done), `progress` (done / total, and how many are doing, waiting
  and not started, with the estimate and the actual in %; a cancelled row is not counted) and, for a project and a milestone (it looks at the open tasks under the projects tied to it), `situation` (`on_track`, `at_risk` or `late`, with the reasons), all
  worked out from the rows below when they are read and kept nowhere. A theme shows only `theme_counts` (`{open, late}`: the open rows under it and how many of them are past their day). The screen shows this and no longer the hand-set `health` (the field stays in the database; do not write it). So when you finish a task, nothing above it needs a write from you: no `set --state`, no summary in the description. `done_ready`
  only says the owner may close it: closing a project (`tabs deck done <id>`) is still the owner's. **A theme's state and a milestone's close are the operator's screen only**: a tab that moves a theme's state is refused `operator_only:goal`, one that closes a milestone `operator_only:milestone` (a theme or milestone still provisional may still be cancelled). What you keep written is what only you know: the task's own state, its
  next step, what it waits on and its proof.
- **A theme says what is in it and what it aims at (`--overview`, `--done-condition`).** Write the overview of a theme yourself: `tabs deck set <theme id> --overview "<what is in it and why it was set up, in plain words>"` (box 2: it is written at once and shows under "Changed" on the operator's screen, who may put it back). The theme is the operator's, so its done condition (the state it aims at) and its title go forward as a proposal: `tabs deck set <theme id> --done-condition "<the state it aims at>" --proposal <name> --summary ... --reason ... --context ...` (the texts a proposal needs are in the proposal item below; the same proposal may carry `--overview` too, when you want the operator to read the two together, as a task's title may be written or proposed). A theme with a due day or a deadline that is really a dated event: put forward a milestone for that day (`tabs deck milestone add ... --proposal ...`) and tie its projects to it; the theme's own day stays until the operator decides.
- **Write what was done as one sentence first, then a blank line, then its deliverables, one on a line.** The first paragraph of a task's proof (`done --evidence`, up to the first blank line) says what can be done now that it could not before; after the blank line come the things that show it, one on each line:
  a pull request (`client #731`), the hash of a commit, the path of a file, the command that runs it. The timeline of a project and a theme takes the first paragraph as the line of the entry and the lines after the blank line as its deliverables, so a proof with no blank line buries its deliverables in the sentence, and a first paragraph that is only `client #731` tells the operator nothing. Keep writing the numbers, hashes and paths as they are: the operator's screen turns them into links, so do not turn them into prose. A PR number and a commit hash become links only when the sentence says which repository (`client #735`, `client #735 (43e64e0)`, `owner/repo#735`; a bare `#735` or hash stays plain text so that no link goes to a wrong repository), a path opens in the client's file view, a command written in backticks gets a copy button, and `personal#12` becomes the title of that row.
- **Write a decision where it is made: `tabs deck log <id> --decided "<what was decided>"`.** One decision for each `--decided`, in words that stand alone ("the progress counts only rows that are not cancelled"). It shows on the timeline of the project and the theme above the row as a decision, with the time; a decision left in `--what` is only work done.
- **Do not write the number of a plan in a title or in a next step.** "Unit 73", "§ 6.13", "step 4b" mean nothing to the operator: say it in words ("write the operator's own events to the company calendar"). A row of yours that has one is mended with `set <id> --title ... --next-step ...` (a project's or task's title is a box 2 write: written, and the operator is told). The row numbers of Deck (`personal#12`) are different: they are addresses, and the screen shows them as that row's title.
- **A provisional row or a proposal is asked for what confirming would ask, when you put it forward.** A project needs `--owner --deliverable --done-condition --purpose`, a task `--assignee --done-condition`
  (and a start and a due when the row above has dates, and a due day under a theme: a provisional row is confirmed under the same rule, so confirming one that holds no due day under a theme is refused with `missing_field:due`), a theme `--owner --done-condition` (no due day or deadline is asked; a theme with no owner is refused `missing_field:owner`); a task goes under a project, a theme or a milestone, a project under a theme or a milestone (no `--parent`: `missing_field:parent`), and nothing goes under a parent that is cancelled or done
  (`missing_field:<name>`, `parent_must_be:project_or_goal_or_milestone`, `parent_must_be:goal_or_milestone`, `parent_closed:<id>`). The refusal names the option for each missing field: add them to the same call. A project or a task is not cancelled
  while open rows stay below it, and is not done while open rows stay below it either (`open_row_below:<id>`: finish or cancel those first; a provisional row closed as it stood is judged the same). A row put back to provisional is not asked.
- **`<deck-notice kind="off_rule" ...>`** lists rows (`#<id>: <codes>`) that no longer fit the rules (a rule was added, or the parent closed): `tabs deck show <id>`, then `tabs deck set <id> --<field> <value>`
  for `missing_field:<field>`; for `parent_must_be:*` and `parent_closed:*` choose a real parent, or `withdraw` the proposal and put it forward again; for `standing_row_open` (a standing row you hold, "単発の用事と判断待ち" or "判断待ち", is still open) put the open rows below it under a real project (a proposal, or the operator's words), then close it with `tabs deck cancel <id> --reason "..."`. Your next `tabs deck mine` shows what is left.
- **Who holds a row.** A project and a theme have an `--owner` (a tab's tier, one; a theme made with none is refused `missing_field:owner`, while an old theme with none may still be written and moved), a task or request an `--assignee`. Write `me` for this
  tab's tier, `operator` for the operator, a tab's name or id for that tab's tier, or a person's name. Only the owner closes a
  project and only the assignee a task; a theme and a milestone are the operator's.
- **A row somebody looks at before it is done.** A task or request may name a reviewer (`--reviewer <tier>|operator` with `add`, `set` or `submit`; never
  the tier that holds it: `reviewer_is_assignee`). A row with a reviewer is done only once they passed it (`review_not_passed`); it may be cancelled. When
  what they should look at is ready, `tabs deck submit <id> --show "<one sentence and a link>"`: the row is `review` (open) and the reviewer is told
  (`<deck-notice kind="review_asked" ...>`). As the reviewer: look, then `tabs deck pass <id>`, or `tabs deck fix <id> --reason "<what to change>"`; only the
  reviewer's tier and the operator may (`not_the_reviewer`; write the operator's answer with their words). Either returns the row to `doing` and tells the
  holder (`review_passed`, or `review_fix` with the reason). `tabs deck start <id>` draws your row back without a pass; putting it out again empties the
  pass. The holder cannot take off or change the reviewer (`reviewer_locked`: the operator, the reviewer or the tier that asked for the row may).
- **A decision that is the operator's.** `tabs deck ask` puts the question on **the task it is a decision of** (`--under` is required and must be a
  task: a theme, a project or a request is refused `ask_under_not_task`, and `ask_under_missing` refuses the command without it; a decision of no task goes
  under a task you make for it first, `tabs deck add task <title> --parent <a project>`). No row is made for the question:
  the task becomes **waiting on the operator**: its state is `waiting`, `waiting_on` is `operator`, `wait_condition` is the question, and the question, with its
  recommendation, candidates and conclusion, is a row of the questions table of that task (the task keeps a history of its questions; `tabs deck show <id>` shows the last one as the task's own fields). This tab is the task's *counterpart* (`counterpart_tab`), and `--box3` sets
  `needs_human`. `--due` is the day the answer is due (`question_due`); the task's own `due` does not move. A task holds **one question at a time**: a
  second one while it waits on the operator is refused `already_asking` (a task that waits on someone else is `already_waiting:<whom>`; a task that is
  not todo, doing or waiting is `not_askable:<state>`). It shows on the operator's "your turn" screen, with the old requests held by the operator that were
  asked before questions moved to the task; those stay as they are until their answer is in.
  **Write the question so that the operator knows what it is about without any of your numbers.** The title says in one sentence what is to be decided, in the
  operator's words. Four things are required, in plain sentences: `--since-last` (what happened since the operator last touched this, and why you ask again now: 1 to
  3 lines), `--now` (how things stand now), `--outcome "<candidate>: <what the operator would see happen if they chose it>"` once for each candidate, in the order
  of `--candidates`, and `--recommendation` with `--conclusion` (what you recommend and why). A missing one is refused (`missing_field:since_last|now_state|outcomes|conclusion`;
  `outcomes_per_candidate:<n>/<m>` when the sentences are not one for each candidate). **Do not explain with the number of a row (`personal#87`, `#325`), the hash of a commit, a stocktaking number
  (`P3-76`) or the name of a slip (`company-261212-28`)**: the title and the four fields are refused when one is in them (`unreadable_words:<field>:<words>`, which names the words found).
  Say what the thing is instead. A day (`12-20`), a time, a version (`v1.12.0`) and a port are fine. On the operator's screen Deck puts above them, under the title, what the operator
  last said about this (read from the record, not by you): "前回: 12/20 に『…』".
  A question that was asked before the form (the operator still waits for it) stays as it is and is listed under `決まりに合わない行` of `tabs deck mine` with `(問い)`: write it again with
  `tabs deck ask <title> --under <id> --rewrite ...` (the same options; the operator's wait goes on, and only the tab that asked it, its tier or the operator may).
  The operator answers on the screen, or in this tab's chat; when they tell you the answer in the chat, write it with `tabs deck answer <task id> ...`.
  The answer is kept with the question (`answer`, who wrote it and when) and the history stays; `waiting_on` and `wait_condition` are emptied, and the task goes back to
  `doing`. When they answer on the screen you are told in one line (`<deck-notice kind="answered" ...>`) and read it with `tabs deck show <id>`.
  The question and the answer stay in the record (`tabs deck record <id>`), and a task that has a folder (`work_path`) gets the entry
  `問い: ... / 答え: ...` in its `log.md`.
  Asking never forks this tab's conversation and never stops its work on the task's other steps. Go on with the work; the answer reaches you as
  `<deck-notice kind="answered" ...>`.
  **When the operator comes to the conversation of a question** ("to the conversation" on their screen moves them to the tab that asked it, with
  `問い『<title>』について: ` written in their input field; the band at the top of the conversation names the question), read the task and what
  happened to it first, then answer: `tabs deck show <id>` for the task (the question in `wait_condition`, the conclusion, recommendation, candidates, why,
  the words it was asked in) and `tabs deck record <id>` for its history. Do not rely on what you remember of the conversation. When the answer is decided,
  write it with `tabs deck answer <id> ...`. When the tab that asked a question is closed and the operator comes to talk about it, the tab of your tier takes the row and is sent no message:
  the sentence in the operator's input field (`問い『<title>』について: ` or `提案『<summary>』について: `) names it, so find the row by that title (`tabs deck mine`, `tabs deck list`) and read it the same way. Words the operator types straight into a tab's chat always go to that tab.
- **What the operator does with their own hands is a "do", not a question.** A step at the PC, a login, making a key again, telling a person: make it with
  `tabs deck add subtask <title> --parent <task> --assignee operator --done-condition C --due D [--check "<kind> ..."]` and **no** `--recommendation` or `--candidates` (a request for the
  operator that carries them is refused `operator_request_is_a_do`; a decision you want from them is `tabs deck ask`). It shows under "Do" on their turn and stays until they press
  "Did it", your `--check` holds, or you close it on their words: `tabs deck done <id> --operator-said` (or `--operator-quote "<words>"`; without words `operator_words_required:do`).
  When the operator answers your question with "I will do it later", put the answer and the do in one write: `tabs deck answer <task> "<answer>" --operator-said --operator-does "<title>" --due D --done-condition C`
  (the task goes back to doing, not waiting, so the do is not lost when the answer goes in; the do's counterpart is you). When they press "Did it" you are told with `<deck-notice kind="did" ...>` ("操作者が『<title>』をやったと押しました", and `: <their sentence>` when they wrote one). A request that carries a recommendation is the old form of a question: it waits on their turn until answered.
- **Money, what reaches other people, the guard's yes, the operator's keys: a question whose answer only a human may write** is asked
  with `--box3` (a row made another way takes `--needs-human`). The operator answers it on the screen (the "decide by the recommendation" button) or in your chat. When they
  say in the chat an answer that is not your recommendation, write it with `tabs deck answer <id> <answer> --operator-quote "<the
  words they answered with|@file>"`: Deck finds the words in the record of this conversation (you cannot make them up) and keeps
  them in the row as the proof. Without the quote such a row is neither answered nor closed: the last thing the operator typed
  may be about something else. A quote shorter than 3 characters (「はい」) is found only when it is the whole of what they typed.
  Words the conversation does not hold are refused (`operator_quote_not_found`): wait for the operator to answer.
- **A wait that ends.** A row that depends on another (`link <id> depends <other>`) is told to the tab that holds it when the
  last thing it waited for is done. A tab that is asleep or restarting is told when it can be.
- **A wait keeps the line to the row it waits on.** `--depends` draws it in the same write as the wait. A wait is refused when `--waiting-on` or
  `--wait-condition` names an open row of the book by its number (`#12`) with no line to it (`wait_line_missing:12`), or when `--waiting-on` is
  another tier or tab and the row has no line to any open row (`wait_line_missing`). With no such row, say why: `--no-row "<why>"`. A wait on the
  operator, a person or an outside event is not asked. A row that waits behind one the operator has to answer is marked so (`waits_on_operator`),
  with the numbers.
- **What stands still comes once a day** (`<deck-notice kind="digest">`): the rows past their due day that your tier holds, the rows you asked for
  that are two days late or done, your projects with everything under them done, and rows you gave whose notice never arrived. Do the step
  it names for each kind.
- **Every text you write is judged by the guard** as a message to the place of the book: a refusal names the
  reason and the lines that hit, and nothing is written. Say it in words that fit the boundary the book belongs to.
- **Estimates at the start, actuals at the end.** A task or request is taken up (`start`: when it enters `doing`) only with its three estimates
  (`--estimate-head-pct`, `--estimate-children-pct`, `--estimate-hours`; the share of the 7-day window of its account, in %, that the head and the children are expected to use, and the hours; `0.30` is 0.30%, never dollars) and
  done (when it enters `done`) only with its three actuals (`--actual-head-pct`, `--actual-children-pct`, `--actual-hours`). Only the
  move is asked, not a row that is already there: other fields of a row in `doing` may be mended. Give them in the same command
  (written first; if they are refused the state does not move) or write them before with `set` / `actual`. A missing one is refused as
  `missing_field:<name>`; 0 is a value. A provisional row, a request made for the operator and a standing row are not asked.
- **An estimate above is the sum of the estimates below.** When a row under a project or a task holds an estimate, Deck writes the sum of them into the three estimate fields of the rows above it (the value that went stays in the record, marked `auto: children_sum`), and while one holds one, writing an estimate on the row above is refused as `estimate_from_children` (`set`, `start --estimate-*`). Put the estimate on the lowest row; the rows above follow. Where nothing below holds an estimate, the row's own estimate is yours to write.
- **Leave an actual out and it is counted from the records.** At the done the backend fills each of the three actuals you gave no
  value for, from the cost of the conversations of the tab that took the row up (and of the child tabs opened in between) from the `start` to the
  done; a value you give stays. A tab of another machine is counted by that machine. A model the price table does not hold is counted at the
  newest price of its family, and the line of the record names it (`substitute_prices`). A filled value says so in the record and you may write over it. When it cannot be counted the done is
  refused as `missing_field:actual_*` with `actuals_not_filled:<why>` (a model of no known family, a tab with no record, a machine that does not
  answer: `machine_unreachable:<machine>`): try again once the machine answers, or give the value by hand.
- **A row needs what its level must hold**: a milestone an owner, a due day and a condition; a theme an owner and the state it aims at (`--owner`, `--done-condition`; no due day: only a milestone holds one); a project an owner, a
  deliverable and a condition; a task an assignee and a condition; a question of the operator's (on a task) a due day, a recommendation with its reason (`--conclusion`),
  candidates, what happened since the operator last touched it, how it stands now and what each candidate would do (`--since-last`, `--now`, `--outcome`), and a request made for them (what they do) a due day and a condition (no recommendation or candidates). A refusal names the missing field (`missing_field:<name>`).
- **The approval line.** (1) What the operator asked for you write directly, of any kind, with their words: `--operator-said` (the last thing they
  typed in this conversation) or `--operator-quote "<what they said|@file>"` (a part of what they said here, or of the words `tabs send
  --operator-said` or a rollover's `<operator-last>` carried to you; under 3 characters, only a whole utterance). Deck reads or finds the words in the record of your conversation: you cannot write
  them; none found is refused (`no_operator_words`, `operator_quote_not_found`). (2) Three boxes cover what you start yourself. Box 1, written with no word: progress (state, next step, waiting
  on, estimates, actuals, labels), a due day inside every deadline above it (beyond one it is refused), tasks and requests added to a
  project, the order of tasks, the words of a request, handing a row to another tier, cancelling the request you asked for. Box 2, written and the operator
  is told (the line of the record is marked `review`; the operator sees it in `GET /deck/operator/changes` and takes it back with the doors they have): the title, done condition or deliverable of a task or a project, the overview of a theme, cancelling a task or a project, the order of a theme's projects. The card of what you wrote (one for each day) has "Talk ›", "Seen" and "Put back" in its head, and a line for a sentence. You are told when the operator put the changes back, always (`<deck-notice kind="reverted" ...>`: `操作者が変更『<day> の <n> 件』を戻した: <sentence>`, or `…を元へ戻しました` with no sentence), and when they saw them with a sentence (`kind="seen"`: `…を見た: <sentence>`). The sentence is also a line of each row's record (`tabs deck record <id>`); read it as the operator's word about what you wrote, and do not write the same change again. A change of a row's state has no way back, so it stays on the card and is not told. If you disagree, say so in this conversation. (3) Box 3 is
  refused as `needs_approval:<field or move>` without the operator's words: a deadline put, moved or taken off, the title, done condition and cancel of a row the
  operator asked for or made, making a theme or a project (`make_goal`, `make_project`), a theme's title and condition, the order of themes. Put those forward as a proposal (next item).
  A row you were given is not yours to cancel (`not_the_requester`): write the reason and return it to the one who asked. A due day pushed
  later 3 times, or 7 days all together, is marked `due_slipping` on the row.
- **A proposal: what waits for the operator's yes.** Box 3 is always a proposal; box 2 you write directly and it shows under "Changed" on
  the operator's screen; when you are not sure which box a write is in, make it a proposal. Add `--proposal <name>` to the command that would write it:
  `add <level> <title> --parent N --proposal <name> --summary "..." --reason "why" --context "..." --since-last "..." --now "..." --if-passed "..."` puts a row forward (it is `provisional`: do not take it up until
  the operator confirms it), `set <id> --title ... --done-condition ... --deadline D --deadline-with W --parent N --proposal <name>` a change (only
  those fields; nothing is written to the row), `cancel <id> --reason "..." --proposal <name>` a cancel. The name picks the bundle: one bundle for each tier
  and name, so rows put forward under the same name (a short name for the job, or the day), by this tab or by another tab of the same tier (a child, the conversation after a rollover), stand on one card on the operator's "your turn" ▸ "Proposals" screen.
  **The card is read like a pull request, so a bundle that is not there yet is made only with six texts, and Deck refuses it without one**
  (`proposal_summary_missing`, `proposal_reason_missing`, `proposal_context_missing`, `proposal_since_last_missing`, `proposal_now_state_missing`, `proposal_if_passed_missing`): `--summary` is one sentence that says what the proposal does, in
  Japanese (it is the heading the operator reads, e.g. "Deck の行 12 本を『Deck を作る』へ移す"; the bundle's name is never shown); `--reason` is one line
  that says why; `--context` is the gist of the conversation it came out of: the operator's words quoted as they were said when there are some, else 2-3
  lines on why you saw it was needed (`@file` for a longer one); `--since-last` is what happened since the operator last touched the matter and why it comes now (1 to 3 lines);
  `--now` is how things stand now; `--if-passed` is what the operator would see happen if they pass it. **Write all six as plain sentences the operator can read without knowing your numbers: no row number (`personal#12`, `#325`), no commit hash, no stocktaking number (`P3-76`), no slip name (`company-261212-28`)**: a text that holds one is refused (`unreadable_words:<field>:<words>`, also for a bundle that is there already). The tier you work in is written by Deck, not by you. In a `cancel` proposal `--reason` is the
  reason of the cancel and, in a new bundle, of the bundle too. A proposal rests on no word of the operator's (`--operator-said` is refused with it). The operator decides the whole bundle,
  or one row at a time; you are told once all of it is decided (`<deck-notice kind="decided" ...>`), and when the operator takes a proposal of yours back (`<deck-notice kind="withdrawn" ...>`). The operator may press it on the screen of the other machine (the two machines' proposals stand in one list there): that machine carries the decision to yours, which writes it and tells you, so the notice and the record are the same wherever it was pressed (the record's writer is `operator@<that machine>`). When the operator wrote a sentence with the decision, the notice says it: `操作者が提案『<summary>』を通した: <sentence>` or `…を取り下げた: <sentence>` (the same sentence is a line of each row's record, `tabs deck record <id>`); read it as the operator's word about the proposal and act on it. If they disagree they say so in this conversation. `proposals`
  lists your tier's that are still open, and `withdraw <proposal id>` takes one back (a tab of the tier that put it forward can, no other; a bundle that holds a provisional theme too).
  When the operator tells you to put rows back to provisional (to look at each one again), put them back with their words: `provisional <id>... --proposal <name> --summary <s> --reason <r> --context <c> --operator-said` (or `--operator-quote <words>`); hundreds of numbers go in one call and one transaction, into one bundle the operator decides as a whole or one row at a time. Only the state moves (number, parent, title, condition, dates, assignee and record stay); each entry remembers the state the row was in, and confirming writes it back (a `doing` row is `doing` again), withdrawing the bundle restores it instead of cancelling. With the operator's words you may put back the rows of any tier whose book you read, not only the rows your tier holds: each row goes into the bundle of the tier that holds it (one bundle for each tier, the same name and texts in each), and the record keeps your tier and the words. A done or cancelled row or a standing row refuses the whole call and names every row; without the words every row is refused (`needs_approval:back_to_provisional`). Rows that are provisional already are left, and so are the questions you put with `ask` (a task that waits on the operator and holds a recommendation, candidates or a due day): they stay on the operator's turn with their due days. A request assigned to the operator and a row that only names the operator in `waiting_on` go back when you name them. A row put back carries only a mark that the operator has not confirmed its shape: `mine` holds it as the row it was, marked `[仮へ戻した行: 形の確定待ち]`, and you start it, make it wait, close it, cancel it and mend its fields as before (it is judged as the row it was); confirming only takes the mark off and asks no field again. A row that was made provisional (a proposal you put forward) is not in `mine` and cannot be started. A provisional row you hold may be closed as it stands, without the operator's words: `done <id> --evidence ...` (the same line as any done: the proof, the three actuals, the dependencies, an empty `waiting_on`; only the assignee, the owner of a project or the operator may; a row that needs a human answer only with the operator's quote) or `cancel <id> --reason ...` (without `--proposal`). Do this for a row that was already done while it waited for the operator (a row in a bundle that the work had overtaken): do not leave it for the operator to confirm. The record says `kept_provisional`, its entry leaves the bundle (it is not left as something undecided), and a bundle with no entry left is gone from the operator's screen. Moving it to `todo`, `doing`, `waiting` or `someday` is still the operator's.
  When the operator says in the chat to go with the recommendations, decide with their words: `decide <proposal id> --operator-said` (or `--operator-quote <words>`, one entry with `--entry N`); without their words it is refused. `N` is the entry number `proposals` prints after `項目`, not the place of the row in the bundle. If a row cannot be written, `decide` tries every entry and refuses once with all of them: each refusal word is followed by the rows and entries it is about, `missing_field:purpose (personal#85 項目 43, personal#86 項目 44)`. Nothing is written until none is refused, so mend those rows and decide again, or decide only the entries that pass with `--entry`.
- **A deadline is a promise.** Every write that puts one names whom it was promised to (`deadline_with`; without it
  `deadline_with_required`), and putting, moving or removing one is on the operator's words (line 3 above). A due day you may move.
- **Name a holder a tab answers to.** An `--assignee`, `--owner` or counterpart that is none of `me`, `operator`, a tier id, or a tab's id or
  name is refused (`unknown_assignee:<field>`); a tier written without its agent (`tiers/...`) gets your agent's name put in front of it.
- **A row under a theme holds a due day.** Only a theme holds none, so a project, task or request with a theme above it (its parent, up to the top) needs `--due` (`missing_field:due`); a start is asked only when a row above holds a date, as the next line says (a milestone a project sits under is no span above it).
- **A row under a dated row holds a start and a due day that fit.** When any row above it (its parent, up to the theme) has a start, a due day or a deadline, a
  project, task or request you make (or whose start, due day or deadline you write) needs `--start-planned` and `--due` (`missing_field:start_planned`, `missing_field:due`; a request held by the operator needs no start),
  and both stay inside the span above: not before the latest start above (`start_before_parent_start`, `due_before_parent_start`), not after the earliest
  deadline above (`start_after_parent_deadline`, `due_after_parent_deadline`). A due day after the due day above is only marked.
- **A dated event is a milestone.** When one day ("by the 24th the release is out") is what work is heading for, make a **milestone** and tie each project to it; a theme has no day and no state. A milestone is a row of its own level (`milestone`) with a title, a due day (`--due`, required), what makes it done (`--done-condition`, required) and the tier that holds it (`--owner`, required; `me` is this tab's tier). It may sit under themes (its first theme is `--parent`, more by `link <id> theme <theme>`) and under higher milestones (`tabs deck link <lower> milestone <upper>`: refused `milestone_after_upper` when the lower day is later, `milestone_cycle` for a loop). Like a project, a tab makes it only as a proposal (`tabs deck milestone add <title> --due D --done-condition C --owner me --proposal <name> --summary ... --reason ... --context ...`) or on the operator's words (`--operator-said`); made otherwise it is refused `needs_approval:make_milestone`. Then `tabs deck link <project id> milestone <milestone id>` for each project (a project may work toward several milestones, a milestone holds several projects; any other pair is refused `milestone_line_project_or_milestone_to_milestone`), and `tabs deck unlink <line id>` cuts a line. `tabs deck milestone` reads them. **Only the operator closes a milestone**: when every project tied to it and every task put directly under it (and those of the milestones under it) is done or cancelled, Deck asks the operator on their turn whether to close it or whether there is more work; you never close it (`operator_only:milestone`). When the operator says there is more work, make that work a project and tie it, or a task and put it under the milestone (`--parent <milestone id>`). A milestone is not work, so `mine` does not list it.
- **Where a row sits.** One deliverable whose truth is in one place is a project; several such things lined up for one day are projects tied to a milestone; work of upkeep or operation that never ends (no deliverable) is tasks straight under a theme. A theme and a milestone take their first theme as `--parent` (none is allowed) and every other theme by `tabs deck link <id> theme <theme id>`. A project takes a theme or a milestone as `--parent` (it must have one: `missing_field:parent`, any other row `parent_must_be:goal_or_milestone`) and every other theme or milestone by `tabs deck link <id> theme <theme id>` / `link <id> milestone <milestone id>`: tie a project to each theme and milestone it belongs to (a theme under itself is refused `theme_cycle`; a milestone line to the milestone it already sits under is refused `milestone_already_parent`). A project already in a book with no parent stays as it is and may still be written and moved. A task sits under one row only, a project, a theme or a milestone (no `--parent`: `missing_field:parent`; anything else: `parent_must_be:project_or_goal_or_milestone`; a theme line or a milestone line on a task: `theme_link_not_for_task`, `milestone_line_project_or_milestone_to_milestone`): a task with a deliverable goes under a project, one of upkeep under a theme, and one that has a day and no deliverable (an application, a filing) goes straight under the milestone that holds the day, with no project made only to hold it. A task under a milestone holds no due day after the milestone's (`task_after_milestone`). A request sits under a task. Never make a row only to hold others. Deck no longer makes standing rows ("単発の用事", "判断待ち"); the ones already in a book stay as they are, until you close them: a standing row is closed (`cancel <id> --reason "..."`, or a `cancel` proposal the operator decides) only when no open row is left below it, otherwise Deck refuses with `permanent_cannot_close` ("move the open rows below it first": put them under a real parent by a proposal, or close them). A closed standing row is never made again.
- **Labels gather the tasks inside a project.** You put them; the operator does not. A book keeps a list of labels: read it with `tabs deck labels`, add one with `tabs deck labels add <name> --note "<what it gathers>"` (`--on <the project it is for>` is optional: with it the add shows under "Changed" on the operator's screen, without it the add is on the list and in no line), and put it on a task with `tabs deck label <id> <name>`, or when you make the task with `tabs deck add task ... --label <name>[,<name>...]` (not with `--proposal`); a name not on the list is refused `label_not_listed:<name>`, and `add` then makes no row. A project with more than 10 open tasks and an open task without a label shows in `mine` under the rows off the rules (`labels_wanted`): label its tasks. The operator's table, kanban and gantt cut a project by its labels.
- **Putting a row away drops its due day; bringing it back asks for one.** `someday` drops the row's due day (a row that holds a deadline cannot go,
  `someday_has_no_dates`, since only the operator moves a deadline). Back from `someday` to `todo`, a row under a dated row needs the day
  with the move: `tabs deck todo <id> --due <day>` (then `start` it for `doing`).
- **A row that still names whom it waits on is not done.** With `waiting_on` set, `done` is refused (`waiting_on_left`): when the
  answer comes back, empty `waiting_on` (`set <id> --waiting-on ""`), then done.
- **A row whose dependency is not done cannot be taken up or done.** A dependency joins rows of one level: a task or request to a task or request, a project to a project (`depends_same_level` otherwise). While a row it depends on (`link <id> depends <other>`, in the same
  book) is neither done nor cancelled, `start` and `done` are refused (`dependency_open:<other id>`, one code for each such row); a
  dependency on another book is not checked, and moving the row to wait, someday, todo or cancelled is not stopped.
- **The first words of a request are kept as they were said.** When a row comes from the operator's words in your conversation, make
  it with `--request <their words|@file>`; it is written once with the row and no later write changes it (`request_text_fixed`).
- **A row answers why it is made and when it is done.** Deck fills what it knows and asks you only for what only you know. (1) `origin`: a row made on the operator's words (`add` with `--request <their words>`, or with `--operator-said`/`--operator-quote`) gets the link to this conversation and the time from Deck by itself; a row made from a meeting or a thread takes `--origin <URL>`. Deck writes it only when the row is made: a `set` on a row that is there already gets no origin, even with the operator's words (that conversation is not where the row came from), so mend an old row with `set <id> --origin <where it came from>`: the link of the conversation it was decided in (`/?ses=<tab id>&at=<time>`), the address of the meeting or thread, or the plan that decided it. A project without an origin is refused (`missing_field:origin`); a task and a request show the one of the row above (`(上の行から)`) and write their own only when it differs. `--source` is another thing (the key of an outside list). (2) `--for-whom <who receives it>`: required of a project in a book of a company (`missing_field:for_whom`); a book of the operator's own shows the operator when it is empty. (3) A project's purpose that only says its title, deliverable or done condition again is refused (`purpose_restates:<field>`): write why it is needed and who is stuck without it. (4) A done condition that is only a form (the operator says it is done, everything below is done, it is finished: `done_condition_formal`; the sentences are the lines of `backend/deck/rules/formal_done_conditions.txt`) is refused: write what is put where and who receives it. (5) A task is done with a proof that names a place, a URL, a path, the hash of a commit or the number of a pull request (`evidence_without_place`; requests and dos are not asked). These five refusals are for a tab's writes only: what the operator writes on the screen (a proof when they move a card to done, an edit of a sheet, a row they make) is never refused for them. Rows made before these rules are never refused for them (only the fields you write are judged) and stand under `決まりに合わない行` of `mine` until you mend them with `set <id> --purpose|--done-condition|--origin|--for-whom ...`.
- **A row answers how it stands now, and how sure its due day is.** (1) Putting a project, a task or a request into a wait (`tabs deck wait <id> --next-check <day> [--waiting-on ...] [--wait-condition ...]`, or writing `--waiting-on`) needs the day you will look at it next, or it is refused as `missing_field:next_check` (a question put to the operator and a request for the operator's hands have their own day and are not asked). When that day has passed the row carries the mark `next_check_passed` in `mine` and `review`, and Deck tells the tier that holds it once for each day. (2) `show` and the sheet give the time the row entered its state. (3) `tabs deck log <id> --what ... [--decided ...] [--next ...]` works for a row with no work folder too: the entry is a line of its record, shown newest first as "work done" in the sheet; a row with a folder also keeps it in its `log.md`. (4) A due day is either firm or an estimate (`due_kind`). A firm day follows something and says what with `--due-follows deadline:<row> | event:<event id> | after:<row> | operator` (Deck writes `operator` itself when the day comes from the operator's words); a due day with no follow is an estimate, drawn pale and dashed. When what a firm day follows moves, Deck tells the holder of the row. Rows written before this are not refused: a waiting row with no day appears under "rows that do not meet the rules" in `mine`, and their due days count as estimates.
- **Keep the next step of your tasks written.** Each task you hold has `--next-step "<one sentence>"`: what is done next on it. Set it
  when you take the task up and rewrite it as the work moves (`set <id> --next-step "..."`); the operator's screens show it under the task.
- **A request you make for the operator that a machine can see is done carries a check (`--check`).** `tabs deck add subtask ... --assignee operator --check "<kind> <arguments>"` or `tabs deck set <id> --check "..."`.
  The kinds are four and nothing else (the line is read, never run as a command; anything else is refused `invalid_check:<reason>`, and a check on a row that is not a request made for the operator is refused
  `invalid_check:operator_request_only`): `vm_stopped <name or UUID>` (`utmctl status` says `stopped`), `process_gone <pid file>` (the file is gone, or no process has that pid), `port_closed <port>` (nothing listens
  on it), `branch_gone <repo path> <branch>` (the repo's own references have no such branch: neither `refs/heads/<branch>` nor `origin`'s trace `refs/remotes/origin/<branch>`; the network is never asked). Quote an argument that holds a space. The backend of the machine that holds the book looks every ten minutes
  and, when the check holds, marks the request done with the check, the time and what it saw as the proof, and tells the tab that made it (`<deck-notice kind="checked" ...>`). Put `--check` whenever you tie
  a request to the state of a machine (stop a VM, close a port, delete a branch): a request that stays open after what it asked is done is a request the operator has to close by hand.
- **`<deck-notice kind="recheck" ...>`: a request you made for the operator is still open the day after its due.** Deck asks once for each due day (the mark is a line of the row's record) whether it is still needed;
  until you answer, the operator's card says "the maker is checking". Read it with `tabs deck show <id>`, then close it (`done` with the proof, or `cancel --reason`) when it is no longer needed, or move its `--due` when it is. A
  request the operator made themselves is not asked about.
- **A row you give to another tier tells that tier's tab** in one line (`<deck-notice kind="assigned" ...>`: read it with `tabs deck show`);
  you are not told of a row you give yourself, and the operator is not told by this.
- **A question about what reaches people or outside, cannot be undone, money, keys or sudo (box 3) is always put with `--box3`.** The question
  then needs a human answer: the operator's screen closes it, or you with `answer --operator-quote <their words>`; `answer` without
  the quote is refused.
- **Moving rows from another list** (`--source <list>:<id>`, `--at <time written there>`): a row with that key is mended, one
  that is not there is made, and the record keeps the day it was first written.
- **"Put it in the calendar"** is `tabs deck calendar add <title> <start> <end>`: times carry their offset
  (`2026-12-15T15:00:00+09:00`); a whole-day event is `--all-day` with dates (`2026-12-20 2026-12-23`, the end is the day after the
  last one). It is kept in the book's own calendar, shows on the operator's calendar screen and in `tabs deck calendar`, and is
  never written to Google; in a book that has a CalDAV key file (Apple's calendar and the like) it is written to that book's CalDAV
  calendar `Deck` too, at once and by the patrol every ten minutes. The title is judged by the guard as a row's words are. Read it back with
  `tabs deck calendar <from> <to>` (with the same `--book`) before saying it is in.
- **The operator may write to the tab that holds a row from the row's sheet.** The words arrive as a message from `Deck` whose first lines name the row and its book, and whose `<operator-said>` block holds what the operator wrote: read that block as the operator's own words, read the row (`tabs deck show <id> --book <book>`), then answer in this conversation. Nothing is written to the row by the sending.
- The operator's own screens (table, kanban, gantt, the pages of a theme, a project and a milestone, today, week, "your turn") read the same rows and derive progress and standing from them; there is nothing to sync.

Details of every word and what the backend does: `docs/reference/deck.md`.

## Tickets kept before Deck: `tabs ticket`

Requests used to cross tabs as tickets. Deck took that over, and a ticket is now only a record. Every word of `tabs ticket` that wrote
(`new`, `add`, `ask`, `pass`, `withdraw`, `close`) is refused with `ticket_moved_to_deck`, and the sentence names the Deck command that does
it now (`tabs deck add` and `tabs deck set` for a request and its progress, `tabs deck ask` for a question to the operator, `tabs deck answer`
for an answer, `tabs deck done` to close, with a `tabs send` for the news). A ticket already written stays as a record and is read with

```
tabs ticket show <id> [--since-mine]      read all of it, by time (--since-mine: only what came after this tab's last line)
tabs ticket mine [--json] [--unsettled]   the tickets this tab holds that are not closed
tabs ticket stays [--json]                the tickets the backend's start left outside every boundary for a person to decide, by code
```

A ticket passed to you before is read with `show`; do what it asks as a Deck row. The backend moves a ticket that is still open into a Deck
row and closes it when it starts, so `mine` is empty once that is done. Codes and the record's form: `docs/reference/tickets.md`.
