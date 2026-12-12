/** The hand `open-url`: open a link in the person's browser, but only when they press the button of a modal that shows
 * the whole link. Pressing nothing opens nothing; only an http or https address is ever opened. */
import * as vscode from 'vscode';
import type { Feature, HandArgs } from './feature';
import { confirmed } from './modalConfirm';
import { isWebAddress } from './webAddress';

const OPEN_BUTTON = 'Open link';

async function open(args: HandArgs): Promise<void> {
  const url = typeof args.url === 'string' ? args.url : '';
  if (!isWebAddress(url)) {
    throw new Error('args.url is not an http or https address');
  }
  if (await confirmed('A tab asks to open a link in your browser.', `Link: ${url}`, OPEN_BUTTON)) {
    await vscode.env.openExternal(vscode.Uri.parse(url, true));
  }
}

export function openUrl(): Feature {
  return { actions: { 'open-url': open } };
}
