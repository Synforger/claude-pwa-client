/** The hand `timeline`: the rows a tab puts in the Timeline of a file, under its own source `Tab`. A set replaces the
 * rows of that file; the source (and what it needs) is made at the first set, so that a window that never gets a set
 * pays nothing. Newest first, as the Timeline wants them; the detail of
 * a row is its tooltip, in plain text. */
import * as vscode from 'vscode';
import type { Feature, FeatureHost, HandArgs } from './feature';
import { fileOf } from './handFields';

interface Row {
  at: number;
  label: string;
  detail: string;
}

/** The rows of the args when each has a date and time, a label and a detail; null when the args are not that shape. */
function rowsOf(args: HandArgs): Row[] | null {
  if (!Array.isArray(args.items)) {
    return null;
  }
  const rows: Row[] = [];
  for (const item of args.items as Record<string, unknown>[]) {
    const at = typeof item?.at === 'string' ? Date.parse(item.at) : NaN;
    if (Number.isNaN(at) || typeof item.label !== 'string' || (item.detail !== undefined && typeof item.detail !== 'string')) {
      return null;
    }
    rows.push({ at, label: item.label, detail: item.detail ?? '' });
  }
  return rows;
}

export function timelineRows(host: FeatureHost): Feature {
  const rows = new Map<string, Row[]>();
  let changed: vscode.EventEmitter<vscode.Uri> | undefined;
  const register = (): vscode.EventEmitter<vscode.Uri> => {
    if (changed) {
      return changed;
    }
    const emitter = new vscode.EventEmitter<vscode.Uri>();
    changed = emitter;
    host.subscribe(
      emitter,
      vscode.workspace.registerTimelineProvider('claudePwaClient.tab', 'Tab', 'file', {
        onDidChangeTimeline: emitter.event,
        provideTimeline: (uri) => ({
          items: [...(rows.get(uri.fsPath) ?? [])]
            .sort((first, second) => second.at - first.at)
            .map((row, index) => {
              const item = new vscode.TimelineItem(row.label, row.at);
              item.id = `${uri.fsPath}:${index}`;
              item.tooltip = row.detail;
              return item;
            }),
        }),
      }),
    );
    return emitter;
  };
  return {
    actions: {
      timeline: (args: HandArgs) => {
        const file = fileOf(args);
        const items = rowsOf(args);
        if (!file || !items) {
          return;
        }
        const emitter = register();
        if (items.length === 0) {
          rows.delete(file);
        } else {
          rows.set(file, items);
        }
        emitter.fire(vscode.Uri.file(file));
      },
    },
  };
}
