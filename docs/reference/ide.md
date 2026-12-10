# Talking to a tab from VS Code

The client can be opened in a side panel of VS Code by its editor extension. When you talk to a tab from there, the
tab learns where you are in that window, and it can show you lines there: open a file, colour a range. A phone or a
browser works as before.

## What the tab learns

A message sent from the side panel gets one line at its end:

```
fix this [VS Code my-app: ~/demo/my-app/src/server.py:12-20 選択中]
how does this work [VS Code my-app: ~/demo/my-app/src/server.py 見ている行 1-45]
```

The first form (`選択中`) names the lines you selected; the second (`見ている行`), the lines on your screen when
nothing is selected. The line holds the path and line numbers only, never the file's content. The tab reads the file
with its own tools, under the same permissions as always.

The side panel shows the same place above the message box (`VS Code <window> · <file>:<start>-<end>`), so you can see
what will be sent before you send it. It shows only the window's name while no file is in front.

No line is added when:

- the window shows no file (no editor open, an untitled one, a diff);
- the extension is not connected;
- the message begins with `/`, `!` or `#`;
- the message answers a question, a plan or a permission window;
- the message is the one that starts the tab's conversation (the launcher chooses the conversation's tier from the
  words of that message, so a path in it would choose for you). The tab still gets the window.

## What the tab can do there

The agent in the tab uses `tabs ide`:

```
tabs ide where                                              the file, selected lines and lines on screen
tabs ide open <file>:<line>                                 open the file at the line
tabs ide mark <file> <start>-<end> [--color info|warn|ok]   colour the lines
tabs ide clear <file>                                       take the colours off the file
```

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
