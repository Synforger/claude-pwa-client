/**
 * The query `debug-state`: where the debugger is stopped, as its frames, and the variables of the top frame when it is
 * stopped in the file the tab named. What a variable holds is part of that file's run, so it is told only for the file
 * the tab named (and the window has open); the frames name paths, which the command puts through the guard.
 */
import { realpath } from 'node:fs/promises';
import * as vscode from 'vscode';
import type { Feature, HandArgs } from './feature';
import { fileOf } from './handFields';
import { windowRealPath } from './windowFile';

const FRAME_LIMIT = 50;
const VARIABLE_LIMIT = 50;
const VALUE_CHARS = 200;

type Record_ = Record<string, unknown>;

interface Frame {
  id: unknown;
  name: string;
  file: string | null;
  line: number;
}

interface Variable {
  name: string;
  value: string;
  type: string | null;
}

function record(value: unknown): Record_ {
  return typeof value === 'object' && value !== null ? (value as Record_) : {};
}

function list(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}

function notStopped() {
  return { stopped: false, frames: [], variables: [], dropped: 0 };
}

/** The frames of the thread as the adapter gave them, and how many there are in all; null when the thread runs. */
async function stackOf(session: vscode.DebugSession, threadId: number): Promise<{ frames: Frame[]; total: number } | null> {
  let body: Record_;
  try {
    body = record(await session.customRequest('stackTrace', { threadId, startFrame: 0, levels: FRAME_LIMIT }));
  } catch {
    return null;
  }
  const frames = list(body.stackFrames).map((raw): Frame => {
    const frame = record(raw);
    const path = record(frame.source).path;
    return {
      id: frame.id,
      name: String(frame.name ?? ''),
      file: typeof path === 'string' && path !== '' ? path : null,
      line: typeof frame.line === 'number' ? frame.line : 0,
    };
  });
  return { frames, total: typeof body.totalFrames === 'number' ? body.totalFrames : frames.length };
}

/** The variables of the scopes of a frame that are cheap to read, up to the limit, and how many were left out. */
async function variablesOf(session: vscode.DebugSession, frameId: unknown): Promise<{ variables: Variable[]; cut: number }> {
  const variables: Variable[] = [];
  let cut = 0;
  const scopes = list(record(await session.customRequest('scopes', { frameId })).scopes).map(record);
  for (const scope of scopes.filter((candidate) => candidate.expensive !== true)) {
    const read = list(record(await session.customRequest('variables', { variablesReference: scope.variablesReference })).variables);
    for (const raw of read.map(record)) {
      if (variables.length >= VARIABLE_LIMIT) {
        cut += 1;
        continue;
      }
      variables.push({
        name: String(raw.name ?? ''),
        value: String(raw.value ?? '').slice(0, VALUE_CHARS),
        type: typeof raw.type === 'string' ? raw.type : null,
      });
    }
  }
  return { variables, cut };
}

async function read(args: HandArgs) {
  const named = fileOf(args);
  if (!named) {
    throw new Error('args.file is required');
  }
  const file = await windowRealPath(named);
  const session = vscode.debug.activeDebugSession;
  const item = vscode.debug.activeStackItem;
  if (!session || !item || item.session.id !== session.id) {
    return notStopped();
  }
  const stack = await stackOf(session, item.threadId);
  if (!stack) {
    return notStopped();
  }
  const top = stack.frames[0];
  const topIsInFile = top?.file != null && (await realpath(top.file).catch(() => null)) === file;
  const { variables, cut } = topIsInFile ? await variablesOf(session, top.id) : { variables: [], cut: 0 };
  // A frame with no path cannot be judged by the guard, so it is left out like one it refuses.
  const frames = stack.frames.flatMap((frame) => (frame.file === null ? [] : [{ name: frame.name, file: frame.file, line: frame.line }]));
  const dropped = Math.max(0, stack.total - stack.frames.length) + (stack.frames.length - frames.length) + cut;
  return { stopped: true, frames, variables, dropped };
}

export function debugState(): Feature {
  return { queries: { 'debug-state': read } };
}
