# Talking to a tab from VS Code

The client can be opened in a side panel of VS Code by its editor extension. When you talk to a tab from there, the
tab learns where you are in that window, and it can work in it: show lines, mark problems, ask the language servers,
read the debugger, and ask you to choose. A phone or a browser works as before.

## What the tab learns

A message sent from the side panel gets one line at its end:

```
fix this [VS Code my-app: ~/demo/my-app/src/server.py:12-20 選択中]
how does this work [VS Code my-app: ~/demo/my-app/src/server.py 見ている行 1-45]
read this [VS Code my-app: ~/demo/my-app/README.md プレビュー]
what is this [VS Code my-app]
```

The first form (`選択中`) names the lines you selected; the second (`見ている行`), the lines on your screen when
nothing is selected. The third (`プレビュー`) names the file whose Markdown preview is in front, with no lines. The
fourth is the window's name alone, for a window that shows no file (no editor open, an untitled one, a diff, the
terminal), or a preview whose file cannot be told (it is not open, or two open files have its name). The line holds the
path and line numbers only, never the file's content. The tab reads the file with its own tools, under the same
permissions as always.

The side panel shows the same place above the message box (`VS Code <window> · <file>:<start>-<end>`, or
`VS Code <window> · <file> プレビュー`), so you can see what will be sent before you send it. It shows only the
window's name while no file is in front.

No line is added when:

- the extension is not connected;
- the message begins with `/`, `!` or `#`;
- the message answers a question, a plan or a permission window;
- the message is the one that starts the tab's conversation (the launcher chooses the conversation's tier from the
  words of that message, so a path in it would choose for you). The tab still gets the window.

## What the tab can do there

The agent in the tab uses `tabs ide`. Each command is one hand of the window; an action is shown and nothing comes
back, a query comes back with the window's answer (the flows are in "Adding a hand"). The words to use are in
`skills/tabs-ide/SKILL.md`.

| Group | Commands | Flow |
|---|---|---|
| Where you are | `where` | the place the window last reported |
| Show lines | `open <file>:<line>`, `mark <file> <start>-<end> [--color info\|warn\|ok]`, `clear <file>`, `diff <file> <proposal file> [--title]` | action |
| Say it on the line | `note <file>:<line> <text>` and `note --clear` (you can reply), `review <file> <JSON file>` and `review --clear` (problems), `lens`, `hint`, `hover` | action |
| Ask the language servers | `def`, `refs`, `impl`, `type`, `calls [--out]` at `<file>:<line>[:<column>]`, `symbols <file>`, `problems <file>` | query |
| Show the explorer and the editor | `decorate <file> <badge>...`, `tour <json file>`, `notify <text>`, `open-url <URL>`, `scm <JSON file>`, `timeline <file> <JSON file>` | action |
| Ask you | `pick <title> <option>...` (you choose), `tasks --run <name>` (you confirm the run) | query, action |
| Read the window | `breakpoints`, `debug <file>`, `tasks`, `find <glob> [--max N]`, `notebook <file>` | query |

You can also ask a tab from the editor: "Ask this tab" in the editor's menu sends your question with the place (flow C).
The chat participant `@tab` is not built, because the editor's documents treat that API as retired; the `tests` hand
was left out of stage 2.

## Which window a tab reaches

The last message you sent decides. A tab reaches a window only while your last message to that tab came from it, and
your last message from that window went to that tab.

| What you did | What `tabs ide` of the tab reaches |
|---|---|
| Wrote from window A | window A |
| Wrote from window A, then from window B | window B |
| Wrote from window A, then from your phone | nothing (`ide_not_from_vscode`) |
| Wrote to tab X from window A, then to tab Y from it | Y reaches A; X reaches nothing |
| Closed the window | nothing (`ide_window_gone`) |
| Restarted the tab, or its conversation rolled over | nothing, until your next message from the side panel |

Messages from other tabs and the client's own messages change none of this. A child tab does not get its parent's
window.

The backend keeps this in memory. After the backend restarts, the extension connects again by itself, and a tab gets
its window back with your next message from the side panel.

## Connection

The extension reaches the backend at the same address as the screen. `tabs ide` works only from the tabs on the
backend's own machine, so the VS Code window and the files it shows should be on that machine too: a tab reads the
path the window reports.

## Adding a hand (for contributors)

A hand is one thing a tab can do in a window: the commands in "What the tab can do there" are the hands today. A hand is added by writing one file in
each of three places and putting one row in each of three tables. The doors (`backend/routes/ide.py`), the stream and
the router of the extension do not change, so two hands added at the same time touch no file in common except the
tables and the lists below.

| Flow | What the tab gets | The window's part | Door of the command | Wire |
|---|---|---|---|---|
| A | nothing back | `actions` of a feature | `actions` | `{type: ide-action, kind, args}` |
| B | the window's answer | `queries` of a feature | `queries` | `{type: ide-query, id, kind, args}` → answer at `POST /ide/windows/{window}/answers/{id}` |
| C | (the operator speaks to a tab) | a feature of the extension | none | the extension sends like the screen does, `POST /pty/{sid}/send` with `ide_window` |

### Files to touch for one new hand

| Where | New file | One row or line in | Test |
|---|---|---|---|
| Extension | `vscode/src/features/<feature>.ts`: a function `(host) => { actions?, queries? }` | the table `FEATURES` in `vscode/src/features/featureTable.ts`; `contributes` in `vscode/package.json` when the feature adds a command or a view | `vscode/tests/features/<feature>.test.ts` and a line in `vscode/tests/contracts.txt` |
| Backend | `backend/ide/hands/<hand>.py`: the model of the args (from `HandArgs`) and `HAND = Hand(kind, flow, args, ...)` | the tuple `_ROWS` in `backend/ide/hands/hand_table.py` | `backend/tests/ide/test_hands.py` (and a line in `backend/tests/contracts.txt` for a new test file) |
| Command | `backend/cli/ide_commands/<command>.py`: `parse` and `show` and `COMMAND = Command(...)` | the tuple of `COMMANDS` in `backend/cli/ide.py` | `backend/tests/cli/test_tabs_ide.py` |
| Contract | none | the `kind` and `args` of `POST /sessions/{sid}/ide/actions` or `/queries` in `contracts/schema/http-endpoints.yaml`, then the generated files (`task contracts:check` regenerates and compares) | — |
| Plugin skill | none | one line in the commands and one section in `skills/tabs-ide/SKILL.md` | — |
| Docs | none | the commands in the table "What the tab can do there" above | — |
| i18n | none | nothing: the refusals of `tabs ide` carry their own message (`raise_error`) and are read by the command, not by the screen | — |

What each file holds:

- **Args model** (`backend/ide/hands/<hand>.py`): the fields of `args`, from `HandArgs` (unknown fields refused, no
  conversion of types) and the types of `backend/ide/hands/shared_args.py` (`AbsoluteFile`, `Line`). A mistake in the args becomes
  `400 ide_bad_args` naming the field, so the hand never checks args itself. A hand that reads a range of lines checks
  `end >= start` in a model validator.
- **Wait** (flow B): `wait_sec` of the row, 10 seconds unless the hand says otherwise (a hand that waits for the
  operator says more, and the command says the same in `Command.wait_sec`). Past it the tab gets
  `504 ide_no_answer` and the window gets `{type: ide-query-cancel, id}`; the `signal` of the query handler is aborted.
  A window holds 4 queries at a time (`429 ide_busy`), a request is at most 1 MB and an answer at most 256 KB.
- **Extension handler**: `actions` run one after the other in the order they came; `queries` run side by side. A
  handler checks its own args (they are JSON of an unknown shape) and does nothing for a shape that is not its own. A
  throw is logged and kept as the window's last error, which `tabs ide where` prints; a query that throws is answered
  `failed`. A kind no feature takes is dropped (action) or answered `unsupported` (query). To place a range of whole
  lines use `wholeLines` of `vscode/src/features/lineRange.ts`.
- **Command**: `parse` turns the words after the command's word into `{kind, args}` (None for a form it does not
  have, which prints the usage); a file is made absolute from where the command runs (`backend/cli/ide_commands/forms.py`). A
  command that returns paths of files it did not name passes them through `readable` of `backend/cli/ide_commands/guard.py`, which asks
  the guard what the tab may read and counts the left-out paths in `dropped`.
- **Old extensions**: an extension reports its `protocol` with its place. A hand is sent only to an extension of
  protocol 2; the three first hands also carry a `flat` function so that an extension of the first version still gets
  them. A new hand needs no `flat`; its tab gets `409 ide_extension_old` from an old extension.
- **Flow C**: there is no hand. The extension sends the operator's own words, only when the operator has just typed
  them in VS Code, to `POST /pty/{sid}/send` with `ide_window`; the tab to send to is `GET /ide/windows/{window}/talker`,
  asked just before sending. Keep the first word of the text a fixed mark such as `[VS Code <what it answers>]`.
