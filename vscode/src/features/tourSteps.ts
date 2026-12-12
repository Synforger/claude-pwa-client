/** The hand `tour`: a path through files as a tree, one step for each place; a step opens its file at its line. */
import * as vscode from 'vscode';
import type { Feature, FeatureHost, HandArgs } from './feature';

const VIEW_ID = 'claudePwaClient.tour';
const HAS_TOUR = 'claudePwaClient.hasTour';
const OPEN_STEP = 'claudePwaClient.tour.openStep';

interface Step {
  file: string;
  line: number;
  text: string;
}

class TourTree implements vscode.TreeDataProvider<Step> {
  private readonly changed = new vscode.EventEmitter<void>();
  steps: Step[] = [];
  readonly onDidChangeTreeData = this.changed.event;

  getTreeItem(step: Step): vscode.TreeItem {
    const number = this.steps.indexOf(step) + 1;
    const item = new vscode.TreeItem(`${number}. ${step.text}`, vscode.TreeItemCollapsibleState.None);
    item.description = `${basename(step.file)}:${step.line}`;
    item.tooltip = `${step.file}:${step.line}`;
    item.command = { command: OPEN_STEP, title: 'Open', arguments: [step.file, step.line] };
    return item;
  }

  getChildren(): Step[] {
    return this.steps;
  }

  replace(steps: Step[]): void {
    this.steps = steps;
    this.changed.fire();
  }

  dispose(): void {
    this.changed.dispose();
  }
}

export function tourSteps(host: FeatureHost): Feature {
  const tree = new TourTree();
  const view = vscode.window.createTreeView(VIEW_ID, { treeDataProvider: tree });
  host.subscribe(
    tree,
    view,
    vscode.commands.registerCommand(OPEN_STEP, async (file: unknown, line: unknown) => {
      if (typeof file === 'string' && Number.isInteger(line) && (line as number) >= 1) {
        const row = (line as number) - 1;
        await vscode.window.showTextDocument(vscode.Uri.file(file), { selection: new vscode.Range(row, 0, row, 0) });
      }
    }),
  );
  return {
    actions: {
      tour: async (args: HandArgs) => {
        if (typeof args.title !== 'string' || !Array.isArray(args.steps)) {
          return;
        }
        const steps = (args.steps as unknown[]).flatMap((entry) => stepOf(entry) ?? []);
        tree.replace(steps);
        view.title = args.title;
        await vscode.commands.executeCommand('setContext', HAS_TOUR, steps.length > 0);
      },
    },
  };
}

function stepOf(entry: unknown): Step | null {
  const { file, line, text } = (entry ?? {}) as Record<string, unknown>;
  const isLine = typeof line === 'number' && Number.isInteger(line) && line >= 1;
  return typeof file === 'string' && file !== '' && isLine && typeof text === 'string' ? { file, line, text } : null;
}

function basename(path: string): string {
  return path.slice(path.lastIndexOf('/') + 1);
}
