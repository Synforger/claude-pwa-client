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

## When it refuses

| Code | What happened and what to do |
|---|---|
| `ide_not_from_vscode` | The operator's last message did not come from VS Code: they wrote from a phone or a browser, or from the same window to another tab, or this conversation is new, or the backend restarted. Answer in the chat alone, with paths and line numbers. The next message from the side panel brings the window back. |
| `ide_window_gone` | The window is closed, or the extension lost its connection. Answer in the chat alone. |
| `ide_no_answer` | The window did not answer in 10 seconds: a language server is still starting, or the window is busy. Ask again once; if it fails again, read the code yourself. |
| `ide_kind_unsupported` | The extension in the window is older than this query. Say so, and read the code yourself. |
| `ide_query_failed` | The window could not carry the query out; its message follows the code. Common ones: the file is outside the folders the window has open, the file does not exist, the line is past the end, the window has no folder open. Fix the argument, or read the code yourself. |

Do not ask the operator to open VS Code for this: the chat is the answer when there is no window.

How it works: `docs/reference/ide.md`.
