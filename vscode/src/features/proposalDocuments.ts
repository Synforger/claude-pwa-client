/**
 * The texts of the proposals of tabs, which the editor reads as documents of their own scheme: the right side of a diff
 * is one of them. Used by `diffProposal.ts`.
 */
import * as vscode from 'vscode';

export const PROPOSAL_SCHEME = 'tab-proposal';

/** How many proposals are kept; the oldest goes first, so that a long day of proposals does not fill the memory. */
const KEPT_PROPOSALS = 30;

export class ProposalDocuments implements vscode.TextDocumentContentProvider {
  private readonly texts = new Map<string, string>();
  private count = 0;

  /**
   * Keeps `text` under an address no other proposal has, and gives the address. `name` ends it, so that the editor
   * reads the language of the proposal from the name of the file it is for.
   */
  add(name: string, text: string): vscode.Uri {
    this.count += 1;
    const uri = vscode.Uri.from({ scheme: PROPOSAL_SCHEME, path: `/${this.count}/${name}` });
    this.texts.set(uri.toString(), text);
    if (this.texts.size > KEPT_PROPOSALS) {
      this.texts.delete(this.texts.keys().next().value as string);
    }
    return uri;
  }

  provideTextDocumentContent(uri: vscode.Uri): string {
    const text = this.texts.get(uri.toString());
    if (text === undefined) {
      // An empty right side would read as a proposal to delete everything.
      throw new Error('this proposal is no longer kept: ask the tab to show it again');
    }
    return text;
  }
}
