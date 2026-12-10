/** The view in the side bar that holds the panel page. */
import { randomBytes } from 'node:crypto';
import type * as vscode from 'vscode';
import { FRAME_LOADED, panelPage, type PlaceMessage } from './panelPage';

export class PanelView implements vscode.WebviewViewProvider {
  private webview: vscode.Webview | undefined;

  constructor(
    private readonly frameUrl: () => string,
    private readonly onFrameLoaded: () => void,
  ) {}

  resolveWebviewView(view: vscode.WebviewView): void {
    this.webview = view.webview;
    view.webview.options = { enableScripts: true };
    view.webview.onDidReceiveMessage((message: { type?: unknown } | undefined) => {
      if (message?.type === FRAME_LOADED) {
        this.onFrameLoaded();
      }
    });
    view.onDidDispose(() => {
      this.webview = undefined;
    });
    this.reload();
  }

  /** Load the client's screen again. Nothing happens while the view has never been shown. */
  reload(): void {
    if (this.webview) {
      this.webview.html = panelPage(this.frameUrl(), randomBytes(16).toString('base64'));
    }
  }

  showPlace(message: PlaceMessage): void {
    void this.webview?.postMessage(message);
  }
}
