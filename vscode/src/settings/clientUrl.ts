/** The one setting of the extension: where the backend is. */
import * as vscode from 'vscode';

export const SECTION = 'claudePwaClient';
const DEFAULT_URL = 'http://127.0.0.1:8765';

export function readClientUrl(): string {
  const value = vscode.workspace.getConfiguration(SECTION).get<string>('url', DEFAULT_URL).trim();
  if (URL.canParse(value) && /^https?:$/.test(new URL(value).protocol)) {
    return value;
  }
  void vscode.window.showWarningMessage(
    `Claude PWA Client: "${SECTION}.url" is not an http(s) address. Using ${DEFAULT_URL}.`,
  );
  return DEFAULT_URL;
}
