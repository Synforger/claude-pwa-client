/**
 * What a feature of the extension is, and what it is given. A feature carries out the hands of tabs that reach this
 * window: it lives in one file of this folder and takes one row in `featureTable.ts`. Called by `featureSet.ts`.
 */
import type * as vscode from 'vscode';

/** One event of the backend's stream as it arrived: a flat JSON object, so every field is of an unknown kind. */
export type HandData = Readonly<Record<string, unknown>>;

/** What the editor shows to the person and a backend answer carries. */
export type QueryAnswer = { result: unknown } | { error: 'unsupported' | 'failed'; message: string };

export interface FeatureHost {
  log: (line: string) => void;
  /** Keep a thing alive for as long as the window is, and dispose of it when the window closes. */
  subscribe: (...parts: vscode.Disposable[]) => void;
}

export interface Feature {
  /**
   * The hands that ask nothing back (`ide-action`), by `kind`. A hand parses its own fields and does nothing for
   * fields that are not its own shape.
   */
  readonly actions?: Readonly<Record<string, (hand: HandData) => void | Promise<void>>>;
  /**
   * The hands that are answered (`ide-query`), by `kind`: what the editor knows, as a JSON value. A throw is
   * answered as `failed` with the message of the error.
   */
  readonly queries?: Readonly<Record<string, (hand: HandData) => unknown | Promise<unknown>>>;
}

/** Makes a feature once for a window, and registers what it keeps with the host. */
export type FeatureFactory = (host: FeatureHost) => Feature;
