# VS Code side panel (optional)

An extension that shows the client's screen beside your code. A message you send from that panel tells the tab where
you are looking, and the tab can open files and highlight lines in the same window. Messages sent from a phone or a
browser are not affected.

## What you need

- VS Code 1.106 or later
- The claude-pwa-client backend running on the same computer ([path-a-chat.md](path-a-chat.md)). Remote windows
  (SSH, containers, WSL) are not supported.
- Node.js 22 or later and pnpm, to build the extension

## Install

The extension is not on the Marketplace. Build the package from this repository and install the file:

```sh
task vscode:package
code --install-extension vscode/claude-pwa-client.vsix
```

Without the `code` command, run **Extensions: Install from VSIX...** from the Command Palette and choose the file.
To update, build and install it again, then reload the window.

## Point it at your backend

The extension looks for the backend at `http://127.0.0.1:8765`. If yours listens on another port, set it in your user
settings:

```json
{
  "claudePwaClient.url": "http://127.0.0.1:8766"
}
```

A workspace cannot override this setting, so opening someone's project never sends your file paths elsewhere.

## Show the panel

The panel is in the Secondary Side Bar, on the right by default. Run **View: Toggle Secondary Side Bar** from the
Command Palette and select **Claude PWA Client**. You can drag its icon to the other side bar if you prefer.

## What the tab sees

While you have a file open, a message sent from the panel ends with one line naming it:

```text
[VS Code <folder name>: <path of the file>:12-18 選択中]
```

With nothing selected, the line gives the lines on screen instead. It holds a path and line numbers, never the file's
contents. Nothing is added when what is in front is not a file on disk, such as an untitled buffer or a diff view.

Until your next message from somewhere else, that tab can use `tabs ide` to read where you are, open a file at a
line, and highlight lines in one of three colours (info, warn, ok) or clear them. It acts only on the window you last
spoke from.

## When something does not work

- **The panel is blank or shows a connection error.** Check that the backend is running and that the port in
  `claudePwaClient.url` matches. The **Claude PWA Client** channel of the Output panel says whether the extension is
  connected.
- **A tab says the window is gone.** The window was closed or lost its connection. Send another message from the
  panel.
- **Copy and paste do nothing in the panel on macOS.** VS Code versions before 1.149 do not pass these shortcuts to
  a page framed inside a panel ([microsoft/vscode#129178](https://github.com/microsoft/vscode/issues/129178)). Update
  VS Code.
