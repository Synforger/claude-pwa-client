/** The query `pick`: a list the person chooses from in the editor; the choice goes back to the tab. */
import * as vscode from 'vscode';
import type { Feature, HandArgs, QueryContext } from './feature';

/** A label draws `$(name)` as an icon; the words of a tab are plain text, so the icon form is escaped. */
function plain(text: string): string {
  return text.replace(/\$\(/g, '\\$(');
}

function pick(args: HandArgs, { signal }: QueryContext): Promise<{ picked: string[] | null }> {
  const options = Array.isArray(args.options) ? args.options.filter((option) => typeof option === 'string') : [];
  const list = vscode.window.createQuickPick();
  list.title = typeof args.title === 'string' ? args.title : undefined;
  list.items = options.map((option) => ({ label: plain(option) }));
  list.canSelectMany = args.multi === true;
  // The person may look at the code or the chat before they choose: the list stays until they close it or the tab stops
  // waiting.
  list.ignoreFocusOut = true;
  return new Promise((resolve) => {
    let chosen: string[] | null = null;
    list.onDidAccept(() => {
      chosen = list.selectedItems.map((item) => options[list.items.indexOf(item)]!);
      list.hide();
    });
    list.onDidHide(() => {
      list.dispose();
      resolve({ picked: chosen });
    });
    signal.addEventListener('abort', () => list.hide(), { once: true });
    list.show();
  });
}

export function pickOptions(): Feature {
  return { queries: { pick } };
}
