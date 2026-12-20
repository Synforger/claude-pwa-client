/** The hand `scm-review`: the files that wait for the person's review, in a group of the Source Control view, each with
 * the tab's note as its tooltip. A set replaces the one before; the view is made at the first set and an empty set
 * empties it. The notes are plain text. */
import * as vscode from 'vscode';
import type { Feature, FeatureHost, HandArgs } from './feature';

interface ReviewFile {
  file: string;
  note: string;
}

/** The files of the args when every one has a path and a note; null when the args are not that shape. */
function filesOf(args: HandArgs): ReviewFile[] | null {
  if (!Array.isArray(args.files)) {
    return null;
  }
  const files: ReviewFile[] = [];
  for (const row of args.files as Record<string, unknown>[]) {
    if (typeof row?.file !== 'string' || row.file === '' || typeof row.note !== 'string') {
      return null;
    }
    files.push({ file: row.file, note: row.note });
  }
  return files;
}

export function reviewScm(host: FeatureHost): Feature {
  let group: vscode.SourceControlResourceGroup | undefined;
  const groupOf = (): vscode.SourceControlResourceGroup => {
    if (!group) {
      const control = vscode.scm.createSourceControl('claudePwaClient.review', 'Tab review');
      control.inputBox.visible = false;
      group = control.createResourceGroup('waiting', 'Waiting for review');
      group.hideWhenEmpty = true;
      host.subscribe(control);
    }
    return group;
  };
  return {
    actions: {
      'scm-review': (args: HandArgs) => {
        const files = filesOf(args);
        if (!files || (files.length === 0 && !group)) {
          return;
        }
        groupOf().resourceStates = files.map(({ file, note }) => {
          const uri = vscode.Uri.file(file);
          return {
            resourceUri: uri,
            decorations: { tooltip: note },
            command: { title: 'Open', command: 'vscode.open', arguments: [uri] },
          };
        });
      },
    },
  };
}
