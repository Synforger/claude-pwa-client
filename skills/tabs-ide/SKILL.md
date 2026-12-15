---
name: tabs-ide
description: Read what the operator has open in VS Code, open and colour lines there, and ask its language servers (definitions, references, symbols, problems), with the `tabs ide` commands.
when_to_use: When a message of the operator ends with a `[VS Code …]` line / when explaining or reviewing code to an operator who talks from VS Code / when `tabs ide` refuses.
---

## The VS Code window the operator talks from

The operator can talk to a tab from the client's side panel in VS Code. Such a message ends with one line that says
where they are. The client added it; they did not type it:

```
[VS Code <window>: <path>:<start>-<end> 選択中]        lines they selected
[VS Code <window>: <path> 見ている行 <start>-<end>]     nothing selected: the lines on their screen
[VS Code <window>: <path> プレビュー]                   the Markdown preview of that file is in front: no lines
[VS Code <window>]                                      no file is known: nothing open, a terminal, a diff
```

Read the file at that path yourself when you need what it says: the line carries no content. From then on, until the
operator talks to the tab from somewhere else, `tabs ide` reaches that window.

## Commands

```
tabs ide where                                   what they have open now: file (marked preview for a Markdown preview), selected lines, lines on screen
tabs ide open <file>:<line>                      show them that line
tabs ide mark <file> <start>-<end> [--color info|warn|ok]
                                                 colour those lines (info unless told)
tabs ide clear <file>                            take every colour off the file
tabs ide diff <file> <proposal file> [--title <title>]
                                                 show them the file beside a proposal for it
tabs ide note <file>:<line> <text>               leave a note beside that line, where they can reply to it
tabs ide note --clear [<file>]                   take your notes off the file, or off every file
tabs ide review <file> <JSON file>               the problems of a file, from a JSON list (replaces the file's list)
tabs ide review --clear [<file>]                 take problems, lenses, hints and hovers off a file, or off every file
tabs ide lens <file>:<line> <text>               a line of text above that line
tabs ide hint <file>:<line>:<column> <text>      a short text inside that line, at that column
tabs ide hover <file>:<start>-<end> <text>       a text shown when the cursor is over those lines
tabs ide def <file>:<line>[:<column>]            where the name there is defined
tabs ide refs <file>:<line>[:<column>]           where it is used
tabs ide impl <file>:<line>[:<column>]           where an interface or abstract method is implemented
tabs ide type <file>:<line>[:<column>]           where its type is defined
tabs ide calls <file>:<line>[:<column>] [--out]  who calls the function there; with --out, what it calls (one step)
tabs ide symbols <file>                          the classes, functions and variables of the file, with their lines
tabs ide problems <file>                         the errors, warnings and hints the editor shows for the file
tabs ide decorate <file> <badge> [--tip <text>] [<file> <badge> [--tip <text>]]...
                                                 a badge of one or two characters on those files in the explorer
tabs ide tour <json file>                        a path through files as a tree, one step for each place
tabs ide notify [--warn | --error] <text>        a short message in a corner of the editor
tabs ide pick <title> <option>... [--multi]      ask them to choose among at most 50 options; prints what they chose
tabs ide breakpoints                             the breakpoints set in the window (file, line, condition, on or off)
tabs ide debug <file>                            where the debugger is stopped, and the variables of the top frame
tabs ide tasks [--run <name>]                    the tasks the window can run; with --run, ask them to run one
tabs ide open-url <URL>                          ask them to open a link (http or https) in their browser
tabs ide scm <JSON file>                         the files that wait for their review, in the Source Control view
tabs ide timeline <file> <JSON file>             rows in the Timeline of a file
tabs ide find <glob> [--max N]                   the files in the window's folders that match a glob
tabs ide notebook <file>                         the cells of a notebook: kind, language and text
```

The sections below say how each group is used.

`<file>` may be relative to the folder the command runs in. Lines count from 1.

- Run `where` again before you act on a place from an earlier message: they may have moved since.
- When you explain code, put the explanation in the chat and the colour on the lines it is about, so the two can be
  read side by side. Use `warn` for lines with a problem and `ok` for lines that are fine.
- Opening a file moves their screen. Open what your answer is about, not every file you read.
- Clear colours you no longer talk about.

### Showing a proposal: `tabs ide diff`

Write the whole text you propose for the file into a file of your own (a scratch file, not the file itself), then run
`tabs ide diff <file> <that file>`. They get VS Code's diff editor with the file as it is now on the left and your text
on the right, and decide there. Nothing is written to `<file>`: they apply what they want, or tell you to.

- The proposal is the whole new text of the file, not a patch. It is read as UTF-8 and kept in their window only; a
  reload of VS Code drops it, so show it again if they ask after one.
- Each call opens a diff of its own, so two proposals for one file stay apart; use `--title` to tell them apart in the
  tab titles (the file's name and `(proposal)` when you give none).
- The left side is the file as they have it open, unsaved edits included.
- Over 1 MB (as JSON, where a quote weighs two bytes) the command refuses before it asks: propose the part of the
  file that changes in a smaller file, or say it in the chat.
- `<file>` has to exist: a file that is not there yet has no left side to show. When the window cannot open the diff,
  `tabs ide where` prints why as `last error`.
## Review marks: problems, lenses, hints and hovers

Say what you found about the code where the code is, so the operator reads it on the line it is about.

```
tabs ide review <file> <JSON file>          the problems of a file, from a JSON list (replaces the file's list)
tabs ide lens <file>:<line> <text>          a line of text above that line
tabs ide hint <file>:<line>:<column> <text> a short text inside that line, at that column
tabs ide hover <file>:<start>-<end> <text>  a text shown when the cursor is over those lines
tabs ide review --clear [<file>]            take all four off a file (every file when none is named)
```

- `review` reads a JSON file holding a list: `[{"start": 3, "end": 5, "severity": "error", "message": "..."}]`.
  `severity` is `error`, `warning`, `info` or `hint`. Each run replaces the file's whole list, and `[]` takes the file
  out of the problems list.
- A second `lens` for the same line, `hint` at the same position or `hover` over the same lines replaces the first.
  Lines and columns count from 1.
- Every text is shown as plain text: no markup, link, HTML or picture is read from it. Keep a lens and a hint to a
  few words; put the longer reason in a `hover` or in the chat.
- The marks belong to the window, not to the tab that put them. They stay when the operator talks to another tab, and
  go only with `review --clear`, a replacing mark, or a reload of VS Code. Clear what you no longer talk about.
- A file that does not exist is refused by the window and shows in `tabs ide where` as `last error`. A `review`
  JSON file that is not a list makes the command print why and ask nothing.
## Ask the editor what the code means (language queries)

The window's language servers know what a name is, where it is used and what is wrong with a file. Ask them instead of
searching text: they follow imports, overloads and types. Each command prints a count and one row for each answer.

```
tabs ide def <file>:<line>[:<column>]       where the name there is defined
tabs ide refs <file>:<line>[:<column>]      where it is used
tabs ide impl <file>:<line>[:<column>]      where an interface or abstract method is implemented
tabs ide type <file>:<line>[:<column>]      where its type is defined
tabs ide calls <file>:<line>[:<column>] [--out]   who calls the function there; with --out, what it calls (one step)
tabs ide symbols <file>                     the classes, functions and variables of the file, with their lines
tabs ide problems <file>                    the errors, warnings and hints the editor shows for the file
```

- Lines and columns count from 1. Without a column the place is the first character of the line that is not a space:
  give the column when the line holds more than one name.
- A row of places is `<file>:<start>` or `<file>:<start>-<end>` (the end line is included). `calls` rows start with
  the function's name. `symbols` rows are `<start>-<end>  <kind>  <name>  (in <parent>)`; `problems` rows are
  `<start>-<end>  <severity>  [<source>] <message>` with the severity `error`, `warning`, `info` or `hint`.
- At most 500 places (1000 symbols, 500 problems) come back. A last line `dropped: N` counts what is not in the answer:
  more than the cap, a place that is not a file on disk, and places in files this tab may not read (the guard decides,
  as it does for your own reads). A `dropped` that is not 0 means the list is not the whole answer.
- The file you name must lie inside a folder the window has open. `problems` and `symbols` answer for that file alone;
  a language server that has not looked at the file yet may give nothing for it, so an empty answer is not proof that
  the file is clean: open it with `tabs ide open` and ask again.
- Ask the place the operator is at (`tabs ide where`) rather than a place you guessed from an old message.
## Notes the operator can reply to

`tabs ide note src/a.py:12 "why does this retry three times?"` puts your words beside that line as a comment thread.
Use it for a question or a remark that belongs to one line and that the operator may answer there, not for what the
chat already says.

- A note at the same place (the same file and line) replaces the one there, and with it the replies shown under it.
  Another line keeps its note. Write the text as plain words: no Markdown or HTML is drawn.
- Their reply comes to you as a message that begins `[VS Code 注釈 <file name>:<line> への返事]` and then their words.
  It goes to the tab that wrote the note, so write notes from the tab that should hear the answer. Answer in the chat;
  the note stays until you take it off.
- Notes stay when you talk to another window or the operator talks to another tab. Only `note --clear` or a note at the
  same place removes one, and reloading VS Code removes them all: they live only in the editor's memory.
- Take your notes off when the question is answered or you no longer ask it.
## Badges, a tour, notices and a choice

```
tabs ide decorate <file> <badge> [--tip <text>] [<file> <badge> [--tip <text>]]...
                                                 a badge of one or two characters on the names of those files in the explorer
tabs ide tour <json file>                        a path through files as a tree: {"title": ..., "steps": [{"file": ..., "line": ..., "text": ...}]}
tabs ide notify [--warn | --error] <text>        a short message in a corner of the editor
tabs ide pick <title> <option>... [--multi]      ask them to choose among at most 50 options; prints what they chose
```

- `decorate` replaces the whole set: name every file that should keep its badge in each call, and a file left out loses
  it. Use it for "files I touched" or "files with a finding", with a tip that says which.
- `tour` replaces the tour; a file with no steps takes it away. A step is a place and one sentence about it, in the order
  you would walk them through it. The tree is a way to read your explanation, not a replacement for it: say the same in
  the chat.
- `notify` is for the end of something long, not for every step. The window shows one notice in two seconds (a notice that
  comes sooner than that after the one before is dropped, and the command still says `notified`). Plain text: a link
  written in it is not a link.
- `pick` waits for them for up to 100 seconds. It prints `picked: <option>` for each choice. `picked: none (the operator
  closed the list)` means they dismissed it: do not choose for them; ask in the chat or go on without. `picked: nothing`
  (with `--multi`) means they confirmed an empty choice. When the wait runs out the command ends with `ide_no_answer` and
  the list is closed in the window.
- The badges, the tour and the notices live in the editor's memory: reloading the window takes them away. They stay when
  the operator starts talking to another tab.
- A tour file that is not UTF-8 text, not JSON, without a `steps` list or over 1 MB ends the command with one line
  before anything is sent; fix the file.
- The operator can also ask you from the editor: right-clicking and choosing "Ask this tab" sends their question
  to the tab the window talks to, as `[VS Code 選んだ所について] <question>` followed by the usual line with the place.
## The debugger, tasks, links, review marks, timeline, files and notebooks

```
tabs ide breakpoints                             the breakpoints set in the window (file, line, condition, on or off)
tabs ide debug <file>                            where the debugger is stopped (frames), and the variables of the top
                                                 frame when it is stopped in <file>
tabs ide tasks                                   the tasks the window can run
tabs ide tasks --run <name>                      ask the operator to run one
tabs ide open-url <URL>                          ask the operator to open a link (http or https) in their browser
tabs ide scm <JSON file>                         the files that wait for their review, in the Source Control view
tabs ide timeline <file> <JSON file>             rows in the Timeline of a file
tabs ide find <glob> [--max N]                   the files in the window's folders that match a glob (100, at most 200)
tabs ide notebook <file>                         the cells of a notebook: kind, language and text
```

- `breakpoints` and `debug` end with `dropped: N` when rows were left out: over the limit (500 breakpoints, 50 frames,
  50 variables), no path, or a file you may not read. A variable's value is cut at 200 characters.
- `debug` shows variables only for the file you name, and only while its top frame is in that file. The file must be
  inside a folder the window has open.
- `tasks --run` shows the operator a confirmation with the task's name and whole command line. It runs only when they
  press its button, and nothing comes back: ask them in the chat whether they ran it. A window that is not trusted lists
  and runs no task.
- `open-url` is asked the same way: the operator sees the whole link and opens it only by pressing the button.
- `scm` takes a JSON file with a list of `{"file": "<path>", "note": "<text>"}` (500 at most); each set replaces the one
  before, and `[]` empties it. The operator sees the files in a group Waiting for review, with your note as the tooltip.
- `timeline` takes a JSON file with a list of `{"at": "2026-12-12T18:30:00+09:00", "label": "<text>", "detail": "<text>"}`
  (200 at most; `at` carries its zone, `Z` for UTC). The rows show under the source Tab in the Timeline of that file,
  and a set replaces the rows of that file only.
- `find` takes a glob relative to the window's folders (`src/**/*.py`), never an absolute path or `..`. It ends with
  `dropped: N` when it left out files you may not read. It finds what the editor's own excludes let through.
- `notebook` reads a notebook inside a folder the window has open; each cell's text is cut at 2000 characters, and
  200 cells at most.
- What you set with `scm` and `timeline` stays until you set it again or the operator reloads the window.

## When it refuses

| Code | What happened and what to do |
|---|---|
| `ide_not_from_vscode` | The operator's last message did not come from VS Code: they wrote from a phone or a browser, or from the same window to another tab, or this conversation is new, or the backend restarted. Answer in the chat alone, with paths and line numbers. The next message from the side panel brings the window back. |
| `ide_window_gone` | The window is closed, or the extension lost its connection. Answer in the chat alone. |
| `ide_no_answer` | The window did not answer in 10 seconds: a language server is still starting, or the window is busy. Ask again once; if it fails again, read the code yourself. |
| `ide_kind_unsupported` | The extension in the window is older than this query. Say so, and read the code yourself. |
| `ide_query_failed` | The window could not carry the query out; its message follows the code. Common ones: the file is outside the folders the window has open, the file does not exist, the line is past the end, the window has no folder open. Fix the argument, or read the code yourself. |
| `ide_extension_old` | The window's extension is of the first version and cannot show notes. Tell the operator to install the extension again, and say the same in the chat. |
| `ide_query_failed` | The window took the question and could not answer it. The message says why: no folder open, a file outside the folders it has open. Answer from the files you can read yourself. |

Do not ask the operator to open VS Code for this: the chat is the answer when there is no window.

How it works: `docs/reference/ide.md`.
