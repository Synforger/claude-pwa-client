/**
 * Entry of the extension, called by the editor when the side panel is first shown. It ties together the panel, the
 * watch on the person's place and the link to the backend.
 */
import * as vscode from 'vscode';
import { parseIdeAction } from './actions/ideAction';
import { Marks } from './actions/marks';
import { performAction } from './actions/performAction';
import { BackendLink } from './backend/backendLink';
import { readPlace, watchPlace } from './place/editorWatch';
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
  const marks = new Marks();
  const currentPlace = () => readPlace(identity);

  const panel: PanelView = new PanelView(
    () => screenUrl(link?.baseUrl ?? readClientUrl(), identity),
    () => panel.showPlace(placeMessage(identity.id, currentPlace())),
  );

  const openLink = (): BackendLink =>
    new BackendLink({
      baseUrl: readClientUrl(),
      windowId: identity.id,
      readPlace: currentPlace,
      onData: (data) => {
        const action = parseIdeAction(data);
        if (action) {
          performAction(action, marks).catch((error: unknown) => {
            log(`could not ${action.kind} ${action.file}: ${String(error)}`);
          });
        }
      },
      onFirstReached: () => panel.reload(),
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
    const place = currentPlace();
    link?.savePlace(place);
    panel.showPlace(placeMessage(identity.id, place));
  }, PLACE_WAIT_MS);

  context.subscriptions.push(
    output,
    marks,
    report,
    watchPlace(() => report.request()),
    vscode.window.onDidChangeVisibleTextEditors((editors) => marks.paint(editors)),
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
