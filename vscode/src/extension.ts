/**
 * Entry of the extension, called by the editor when the side panel is first shown. It ties together the panel, the
 * watch on the person's place, the link to the backend and the features that carry out what tabs ask.
 */
import * as vscode from 'vscode';
import { BackendLink } from './backend/backendLink';
import type { HostBackend } from './backend/hostBackend';
import { PROTOCOL } from './backend/protocol';
import { FeatureSet } from './features/featureSet';
import { FEATURES } from './features/featureTable';
import { readPlace, watchPlace } from './place/editorWatch';
import type { ReportedPlace } from './place/place';
import { Throttle } from './place/throttle';
import { placeMessage, screenUrl } from './panel/panelPage';
import { PanelView } from './panel/panelView';
import { readClientUrl, SECTION } from './settings/clientUrl';
import { newWindowIdentity } from './window/identity';

const VIEW_ID = 'claudePwaClient.chat';
const PLACE_WAIT_MS = 300;

let link: BackendLink | undefined;

export function activate(context: vscode.ExtensionContext): void {
  const identity = newWindowIdentity();
  const output = vscode.window.createOutputChannel('Claude PWA Client');
  const log = (line: string): void => output.appendLine(line);
  const connectListeners = new Set<() => void>();
  const backend: HostBackend = {
    talker: () => (link ? link.talker() : Promise.reject(new Error('this window is closing'))),
    send: (sid, text, options) =>
      link ? link.send(sid, text, options) : Promise.resolve({ status: 'failed', message: 'this window is closing' }),
  };
  const features = new FeatureSet(FEATURES, {
    host: {
      log,
      subscribe: (...parts) => context.subscriptions.push(...parts),
      backend,
      onConnect: (listener) => {
        connectListeners.add(listener);
        return new vscode.Disposable(() => connectListeners.delete(listener));
      },
    },
    answer: (id, answer) => link?.answer(id, answer) ?? Promise.resolve(),
    onFailure: () => report.request(),
  });
  const currentPlace = () => readPlace(identity);
  // What the backend is told of this window: where the person is, the protocol, and the hand that last failed.
  const reportedPlace = (): ReportedPlace => ({
    ...currentPlace(),
    protocol: PROTOCOL,
    ...(features.lastError ? { last_error: features.lastError } : {}),
  });

  const panel: PanelView = new PanelView(
    () => screenUrl(link?.baseUrl ?? readClientUrl(), identity),
    () => panel.showPlace(placeMessage(identity.id, currentPlace())),
  );

  const openLink = (): BackendLink =>
    new BackendLink({
      baseUrl: readClientUrl(),
      windowId: identity.id,
      readPlace: reportedPlace,
      onData: (data) => void features.handle(data),
      onFirstReached: () => panel.reload(),
      onOpen: () => connectListeners.forEach((listener) => listener()),
      log,
    });
  link = openLink();
  // Changes of the address are taken one at a time, each closing the link before it opens the next, so that a window
  // is never closed after it was announced again and no link is left running.
  let switching = Promise.resolve();
  const switchLink = async (): Promise<void> => {
    await link?.close();
    link = openLink();
    panel.reload();
  };

  const report = new Throttle(() => {
    link?.savePlace(reportedPlace());
    panel.showPlace(placeMessage(identity.id, currentPlace()));
  }, PLACE_WAIT_MS);

  context.subscriptions.push(
    output,
    report,
    watchPlace(() => report.request()),
    vscode.window.registerWebviewViewProvider(VIEW_ID, panel, {
      // The client's screen keeps its conversation and scroll position while the side bar is hidden.
      webviewOptions: { retainContextWhenHidden: true },
    }),
    vscode.workspace.onDidChangeConfiguration((change) => {
      if (change.affectsConfiguration(`${SECTION}.url`)) {
        switching = switching.then(switchLink);
      }
    }),
  );
}

export async function deactivate(): Promise<void> {
  const closing = link;
  link = undefined;
  await closing?.close();
}
