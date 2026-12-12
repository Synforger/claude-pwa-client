/**
 * The command "このタブに訊く" in the editor's context menu: the person types a question and it goes, with the place
 * they are looking at, to the tab this window talks to. It sends only what the person typed now, so it takes no
 * argument and is hidden from the command palette.
 */
import * as vscode from 'vscode';
import type { SendOutcome } from '../backend/hostBackend';
import type { Feature, FeatureHost } from './feature';

const COMMAND = 'claudePwaClient.askTab';
const MARK = '[VS Code 選んだ所について]';
const NO_TAB = '横の欄で先にタブに話しかけてください';
const HELD = 'タブが窓の返事待ちです。答えてからもう一度送ってください';
const AGAIN = 'もう一度';
const PROMPT = 'このタブに訊く';

/** The question as the tab reads it: a fixed mark, then the person's words. */
export function questionOf(text: string): string {
  return `${MARK} ${text}`;
}

async function ask(host: FeatureHost, typed?: string): Promise<void> {
  const text = typed ?? (await vscode.window.showInputBox({ prompt: PROMPT, ignoreFocusOut: true }));
  if (text === undefined || text.trim() === '') {
    return;
  }
  const failure = await send(host, text);
  if (failure && (await vscode.window.showErrorMessage(failure, AGAIN)) === AGAIN) {
    const again = await vscode.window.showInputBox({ prompt: PROMPT, value: text, ignoreFocusOut: true });
    await ask(host, again);
  }
}

/** Sends the question to the tab asked of the backend just now. → the words of a failure, none when it went. */
async function send(host: FeatureHost, text: string): Promise<string | null> {
  const tab = await host.backend.talker().catch(() => null);
  if (!tab) {
    return NO_TAB;
  }
  const outcome: SendOutcome = await host.backend.send(tab.sid, questionOf(text), { ideWindow: true });
  if (outcome.status === 'sent') {
    void vscode.window.showInformationMessage(`${tab.name || 'タブ'}に送りました`);
    return null;
  }
  return outcome.status === 'held' ? HELD : `送れませんでした: ${outcome.message}`;
}

export function askTab(host: FeatureHost): Feature {
  host.subscribe(vscode.commands.registerCommand(COMMAND, () => ask(host)));
  return {};
}
