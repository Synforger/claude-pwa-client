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
tabs ide note <file>:<line> <text>               leave a note beside that line, where they can reply to it
tabs ide note --clear [<file>]                   take your notes off the file, or off every file
```

`<file>` may be relative to the folder the command runs in. Lines count from 1.

- Run `where` again before you act on a place from an earlier message: they may have moved since.
- When you explain code, put the explanation in the chat and the colour on the lines it is about, so the two can be
  read side by side. Use `warn` for lines with a problem and `ok` for lines that are fine.
- Opening a file moves their screen. Open what your answer is about, not every file you read.
- Clear colours you no longer talk about.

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

## When it refuses

| Code | What happened and what to do |
|---|---|
| `ide_not_from_vscode` | The operator's last message did not come from VS Code: they wrote from a phone or a browser, or from the same window to another tab, or this conversation is new, or the backend restarted. Answer in the chat alone, with paths and line numbers. The next message from the side panel brings the window back. |
| `ide_window_gone` | The window is closed, or the extension lost its connection. Answer in the chat alone. |
| `ide_extension_old` | The window's extension is of the first version and cannot show notes. Tell the operator to install the extension again, and say the same in the chat. |

Do not ask the operator to open VS Code for this: the chat is the answer when there is no window.

How it works: `docs/reference/ide.md`.
