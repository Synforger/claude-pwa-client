/**
 * What a feature of the extension is, and what it is given. A feature carries out the hands of tabs that reach this
 * window: it lives in one file of this folder and takes one row in `featureTable.ts`. Called by `featureSet.ts`.
 */
import type * as vscode from 'vscode';
import type { HostBackend } from '../backend/hostBackend';

/** The `args` of one hand as they arrived: JSON of an unknown shape, which a hand checks for itself. */
export type HandArgs = Readonly<Record<string, unknown>>;

/** What the editor shows to the person and a backend answer carries. */
export type QueryAnswer = { result: unknown } | { error: 'unsupported' | 'failed'; message: string };

export interface FeatureHost {
  log: (line: string) => void;
  /** Keep a thing alive for as long as the window is, and dispose of it when the window closes. */
  subscribe: (...parts: vscode.Disposable[]) => void;
  /** What a feature may ask of the backend for this window (who it talks to, a message of the person to a tab). */
  backend: HostBackend;
  /** Calls `listener` each time the window's stream of hands opens, the first time and after every break. */
  onConnect: (listener: () => void) => vscode.Disposable;
}

export interface QueryContext {
  /** Aborted when the tab stops waiting: whatever the query opened for the person (a list to pick from) is closed. */
  readonly signal: AbortSignal;
}

export interface Feature {
  /**
   * The hands that ask nothing back (`ide-action`), by `kind`. They run one after the other in the order they came, so
   * that a hand and the one that takes it back never change places. A hand checks its own args and does nothing for
   * args that are not its shape; a throw is written to the log and kept as the window's last error.
   */
  readonly actions?: Readonly<Record<string, (args: HandArgs) => void | Promise<void>>>;
  /**
   * The hands that are answered (`ide-query`), by `kind`: what the editor knows, as a JSON value. They run side by
   * side. A throw is answered as `failed` with the message of the error.
   */
  readonly queries?: Readonly<Record<string, (args: HandArgs, context: QueryContext) => unknown | Promise<unknown>>>;
}

/** Makes a feature once for a window, and registers what it keeps with the host. */
export type FeatureFactory = (host: FeatureHost) => Feature;
