/** The hand `diff`: show a file on the left and a proposal for it on the right. Nothing is written to the file. */
import * as path from 'node:path';
import * as vscode from 'vscode';
import type { Feature, FeatureHost, HandArgs } from './feature';
import { fileOf } from './handFields';
import { PROPOSAL_SCHEME, ProposalDocuments } from './proposalDocuments';

export function diffProposal(host: FeatureHost): Feature {
  const documents = new ProposalDocuments();
  host.subscribe(vscode.workspace.registerTextDocumentContentProvider(PROPOSAL_SCHEME, documents));
  return {
    actions: {
      diff: async (args: HandArgs) => {
        const file = fileOf(args);
        if (!file || typeof args.proposal !== 'string') {
          return;
        }
        const name = path.basename(file);
        const title = typeof args.title === 'string' && args.title !== '' ? args.title : `${name} (proposal)`;
        // The focus stays where it is: the person may be typing in the side panel.
        await vscode.commands.executeCommand(
          'vscode.diff',
          vscode.Uri.file(file),
          documents.add(name, args.proposal),
          title,
          { preserveFocus: true },
        );
      },
    },
  };
}
