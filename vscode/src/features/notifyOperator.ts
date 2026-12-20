/** The hand `notify`: a short message to the person, as the editor's own notification. */
import * as vscode from 'vscode';
import type { Feature, HandArgs } from './feature';

const SHOW = {
  info: (text: string) => vscode.window.showInformationMessage(text),
  warn: (text: string) => vscode.window.showWarningMessage(text),
  error: (text: string) => vscode.window.showErrorMessage(text),
} as const;

/** A notification draws `[label](address)` as a link; the words of a tab are plain text, so the two are kept apart. */
function plain(text: string): string {
  return text.replace(/\]\(/g, ']​(');
}

export function notifyOperator(): Feature {
  return {
    actions: {
      notify: (args: HandArgs) => {
        const level = SHOW[args.level as keyof typeof SHOW] ?? SHOW.info;
        if (typeof args.text === 'string' && args.text !== '') {
          // Not awaited: the notification stays until the person closes it, and the hands that follow must not wait.
          void level(plain(args.text));
        }
      },
    },
  };
}
