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

## When it refuses

| Code | What happened and what to do |
|---|---|
| `ide_not_from_vscode` | The operator's last message did not come from VS Code: they wrote from a phone or a browser, or from the same window to another tab, or this conversation is new, or the backend restarted. Answer in the chat alone, with paths and line numbers. The next message from the side panel brings the window back. |
| `ide_window_gone` | The window is closed, or the extension lost its connection. Answer in the chat alone. |

Do not ask the operator to open VS Code for this: the chat is the answer when there is no window.

How it works: `docs/reference/ide.md`.
