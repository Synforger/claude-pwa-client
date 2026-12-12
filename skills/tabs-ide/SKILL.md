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
tabs ide diff <file> <proposal file> [--title <title>]
                                                 show them the file beside a proposal for it
```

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

## When it refuses

| Code | What happened and what to do |
|---|---|
| `ide_not_from_vscode` | The operator's last message did not come from VS Code: they wrote from a phone or a browser, or from the same window to another tab, or this conversation is new, or the backend restarted. Answer in the chat alone, with paths and line numbers. The next message from the side panel brings the window back. |
| `ide_window_gone` | The window is closed, or the extension lost its connection. Answer in the chat alone. |

Do not ask the operator to open VS Code for this: the chat is the answer when there is no window.

How it works: `docs/reference/ide.md`.
