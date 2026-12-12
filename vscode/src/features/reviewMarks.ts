/**
 * The hands `review`, `lens`, `hint`, `hover` and `review-clear`: what a tab says about the code of a file, shown where
 * the code is: a problem of the file's list, a lens above a line, a hint inside a line, a hover over lines. A mark
 * stays until `review-clear` or a second one of its place takes it; it is not tied to the tab it came from.
 */
import * as vscode from 'vscode';
import type { Feature, FeatureHost, HandArgs } from './feature';
import { fileOf } from './handFields';
import { wholeLines } from './lineRange';
import { clearTargetOf, hintOf, hoverOf, lensOf, reviewItemsOf } from './reviewArgs';
import type { ReviewItem, Severity } from './reviewArgs';
import { ReviewNotes } from './reviewNotes';
import { hintProvider, hoverProvider, lensProvider, LENS_COMMAND } from './reviewProviders';

/** The name of the list the tabs' problems go to, and the source each problem shows. */
const COLLECTION_NAME = 'claude-pwa-client';

const SEVERITIES: Record<Severity, vscode.DiagnosticSeverity> = {
  error: vscode.DiagnosticSeverity.Error,
  warning: vscode.DiagnosticSeverity.Warning,
  info: vscode.DiagnosticSeverity.Information,
  hint: vscode.DiagnosticSeverity.Hint,
};

export function reviewMarks(host: FeatureHost): Feature {
  const collection = vscode.languages.createDiagnosticCollection(COLLECTION_NAME);
  const changed = new vscode.EventEmitter<void>();
  const notes = new ReviewNotes(() => changed.fire());
  const files = { scheme: 'file' };
  host.subscribe(
    collection,
    changed,
    vscode.commands.registerCommand(LENS_COMMAND, () => undefined),
    vscode.languages.registerCodeLensProvider(files, lensProvider(notes, changed.event)),
    vscode.languages.registerInlayHintsProvider(files, hintProvider(notes, changed.event)),
    vscode.languages.registerHoverProvider(files, hoverProvider(notes)),
  );

  return {
    actions: {
      review: async (args: HandArgs) => {
        const file = fileOf(args);
        const items = reviewItemsOf(args);
        if (!file || !items) {
          return;
        }
        const uri = vscode.Uri.file(file);
        if (items.length === 0) {
          collection.delete(uri);
          return;
        }
        // The document is read, not shown: the person's editors stay where they are.
        const document = await vscode.workspace.openTextDocument(uri);
        collection.set(
          uri,
          items.map((item) => diagnosticOf(document, item)),
        );
      },
      lens: (args: HandArgs) => {
        const lens = lensOf(args);
        if (lens) {
          notes.putLens(pathOf(lens.file), { line: lens.line, text: lens.text });
        }
      },
      hint: (args: HandArgs) => {
        const hint = hintOf(args);
        if (hint) {
          notes.putHint(pathOf(hint.file), { line: hint.line, column: hint.column, text: hint.text });
        }
      },
      hover: (args: HandArgs) => {
        const hover = hoverOf(args);
        if (hover) {
          notes.putHover(pathOf(hover.file), { start: hover.start, end: hover.end, text: hover.text });
        }
      },
      'review-clear': (args: HandArgs) => {
        const target = clearTargetOf(args);
        if (target === 'all') {
          collection.clear();
          notes.clear();
        } else if (target) {
          collection.delete(vscode.Uri.file(target.file));
          notes.clear(pathOf(target.file));
        }
      },
    },
  };
}

function diagnosticOf(document: vscode.TextDocument, item: ReviewItem): vscode.Diagnostic {
  const diagnostic = new vscode.Diagnostic(
    wholeLines(document, item.start, item.end),
    item.message,
    SEVERITIES[item.severity],
  );
  diagnostic.source = COLLECTION_NAME;
  return diagnostic;
}

/** The path as the editor names the file, which is how the providers find the notes of a document. */
function pathOf(file: string): string {
  return vscode.Uri.file(file).fsPath;
}
