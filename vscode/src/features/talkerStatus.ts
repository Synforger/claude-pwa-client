/**
 * The status bar item that says which tab this window talks to, and the hand `talker` that makes it ask again. The
 * backend sends `talker` to the window that lost the tab and to the one that got it; the item also asks when the stream
 * of hands opens.
 */
import * as vscode from 'vscode';
import type { Feature, FeatureHost } from './feature';

/** A status bar text draws `$(name)` as an icon; the name of a tab is plain text, so the icon form is escaped. */
function plain(text: string): string {
  return text.replace(/\$\(/g, '\\$(');
}

export function talkerStatus(host: FeatureHost): Feature {
  const item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 0);
  // Answers can come back in another order than they were asked: only the newest is shown.
  let asked = 0;
  const refresh = async (): Promise<void> => {
    const mine = ++asked;
    const tab = await host.backend.talker().catch(() => undefined);
    if (mine !== asked) {
      return;
    }
    if (tab === undefined) {
      item.text = '$(debug-disconnect) Not connected';
      item.tooltip = 'The Claude PWA Client backend cannot be reached';
    } else if (tab === null) {
      item.text = '$(comment) No tab';
      item.tooltip = 'Talk to a tab in the side panel and its name shows here';
    } else {
      item.text = `$(comment-discussion) ${plain(tab.name || tab.sid)}`;
      item.tooltip = `This window talks to "${tab.name || tab.sid}"`;
    }
  };
  item.show();
  host.subscribe(item, host.onConnect(() => void refresh()));
  return { actions: { talker: refresh } };
}
