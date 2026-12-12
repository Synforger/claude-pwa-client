---
name: tabs-ide
description: Read what the operator has open in VS Code, and open and colour lines there, with the `tabs ide` commands.
when_to_use: When a message of the operator ends with a `[VS Code …]` line / when explaining or reviewing code to an operator who talks from VS Code / when `tabs ide` refuses.
---

## The VS Code window the operator talks from

The operator can talk to a tab from the client's side panel in VS Code. Such a message ends with one line that says
where they are. The client added it; they did not type it:

```
[VS Code <window>: <path>:<start>-<end> 選択中]        lines they selected
[VS Code <window>: <path> 見ている行 <start>-<end>]     nothing selected: the lines on their screen
```

Read the file at that path yourself when you need what it says: the line carries no content. From then on, until the
operator talks to the tab from somewhere else, `tabs ide` reaches that window.

## Commands

```
tabs ide where                                   what they have open now: file, selected lines, lines on screen
tabs ide open <file>:<line>                      show them that line
tabs ide mark <file> <start>-<end> [--color info|warn|ok]
                                                 colour those lines (info unless told)
tabs ide clear <file>                            take every colour off the file
```

`<file>` may be relative to the folder the command runs in. Lines count from 1.

- Run `where` again before you act on a place from an earlier message: they may have moved since.
- When you explain code, put the explanation in the chat and the colour on the lines it is about, so the two can be
  read side by side. Use `warn` for lines with a problem and `ok` for lines that are fine.
- Opening a file moves their screen. Open what your answer is about, not every file you read.
- Clear colours you no longer talk about.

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
| `ide_query_failed` | The window took the question and could not answer it. The message says why: no folder open, a file outside the folders it has open. Answer from the files you can read yourself. |

Do not ask the operator to open VS Code for this: the chat is the answer when there is no window.

How it works: `docs/reference/ide.md`.
