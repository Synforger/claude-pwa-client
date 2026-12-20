/** The hand `decorate`: a badge of one or two characters, with a tooltip, on the names of files in the explorer. */
import * as vscode from 'vscode';
import type { Feature, FeatureHost, HandArgs } from './feature';

/** The editor draws no more than two characters of a badge. */
const BADGE_CODE_POINTS = 2;

interface Decorated {
  badge: string;
  tooltip: string | undefined;
}

/** The files a tab decorated, by path; each hand replaces the whole set. */
class Decorations implements vscode.FileDecorationProvider {
  private readonly changed = new vscode.EventEmitter<vscode.Uri[]>();
  private decorated = new Map<string, Decorated>();
  readonly onDidChangeFileDecorations = this.changed.event;

  provideFileDecoration(uri: vscode.Uri): vscode.FileDecoration | undefined {
    const found = this.decorated.get(uri.fsPath);
    return found && new vscode.FileDecoration(found.badge, found.tooltip);
  }

  replace(next: Map<string, Decorated>): void {
    const touched = [...this.decorated.keys(), ...next.keys()];
    this.decorated = next;
    this.changed.fire(touched.map((path) => vscode.Uri.file(path)));
  }

  dispose(): void {
    this.changed.dispose();
  }
}

export function decorateFiles(host: FeatureHost): Feature {
  const decorations = new Decorations();
  host.subscribe(decorations, vscode.window.registerFileDecorationProvider(decorations));
  return {
    actions: {
      decorate: (args: HandArgs) => {
        if (!Array.isArray(args.files)) {
          return;
        }
        const next = new Map<string, Decorated>();
        for (const entry of args.files as unknown[]) {
          const decorated = decorationOf(entry);
          if (decorated) {
            next.set(vscode.Uri.file(decorated.file).fsPath, decorated);
          }
        }
        decorations.replace(next);
      },
    },
  };
}

function decorationOf(entry: unknown): (Decorated & { file: string }) | null {
  const { file, badge, tooltip } = (entry ?? {}) as Record<string, unknown>;
  if (typeof file !== 'string' || file === '' || typeof badge !== 'string' || badge === '') {
    return null;
  }
  return {
    file,
    badge: [...badge].slice(0, BADGE_CODE_POINTS).join(''),
    tooltip: typeof tooltip === 'string' ? tooltip : undefined,
  };
}
