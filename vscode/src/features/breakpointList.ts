/** The query `breakpoints`: the breakpoints the window has set. */
import * as vscode from 'vscode';
import type { Feature } from './feature';

/** Most breakpoints one answer carries; the rest are counted in `dropped`. */
const BREAKPOINT_LIMIT = 500;

function list() {
  const rows = vscode.debug.breakpoints.flatMap((breakpoint) =>
    breakpoint instanceof vscode.SourceBreakpoint && breakpoint.location.uri.scheme === 'file'
      ? [
          {
            file: breakpoint.location.uri.fsPath,
            line: breakpoint.location.range.start.line + 1,
            condition: breakpoint.condition ?? null,
            enabled: breakpoint.enabled,
          },
        ]
      : [],
  );
  return { breakpoints: rows.slice(0, BREAKPOINT_LIMIT), dropped: Math.max(0, rows.length - BREAKPOINT_LIMIT) };
}

export function breakpointList(): Feature {
  return { queries: { breakpoints: list } };
}
