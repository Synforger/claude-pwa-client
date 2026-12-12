/**
 * The confirmation a hand asks of the person before it does what a tab asked for outside the editor (a task, a link):
 * a modal that holds the whole text, so that the person reads all of it, and a button that is not the default. Called by
 * the hands that run a task and open a link.
 */
import * as vscode from 'vscode';

/** Whether the person pressed the button `accept`. Closing the modal, or its Cancel, is no. */
export async function confirmed(message: string, detail: string, accept: string): Promise<boolean> {
  const pressed = await vscode.window.showWarningMessage(message, { modal: true, detail }, accept);
  return pressed === accept;
}
