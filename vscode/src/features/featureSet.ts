/**
 * The features of one window, and the routing of what the backend streams to them: an `ide-action` goes to the feature
 * that takes its `kind`, an `ide-query` is answered by the feature that takes its `kind`, and an `ide-query-cancel`
 * stops the query it names. Made by `extension.ts`.
 */
import type { Feature, FeatureFactory, FeatureHost, HandArgs, QueryAnswer } from './feature';

/** Longest message of an error a query is answered with, or a last error is reported with. */
const FAILURE_MESSAGE_CHARS = 200;

export interface FeatureSetOptions {
  host: FeatureHost;
  /** Gives the backend the answer of the query `id`. */
  answer: (id: string, answer: QueryAnswer) => Promise<void>;
  /** A hand failed, so that `lastError` changed. */
  onFailure: () => void;
}

/** The last hand this window could not carry out, as it is reported to the backend. */
export interface LastError {
  kind: string;
  message: string;
}

export class FeatureSet {
  private readonly actions = new Map<string, NonNullable<Feature['actions']>[string]>();
  private readonly queries = new Map<string, NonNullable<Feature['queries']>[string]>();
  private readonly running = new Map<string, AbortController>();
  private chain: Promise<void> = Promise.resolve();
  private failure: LastError | undefined;

  constructor(
    table: Readonly<Record<string, FeatureFactory>>,
    private readonly options: FeatureSetOptions,
  ) {
    for (const [name, make] of Object.entries(table)) {
      const feature = make(options.host);
      this.take(name, 'action', this.actions, feature.actions);
      this.take(name, 'query', this.queries, feature.queries);
    }
  }

  /** The last hand that failed, none until one does. */
  get lastError(): LastError | undefined {
    return this.failure;
  }

  /**
   * Carries out what one event of the stream asks. Never rejects: a hand that fails is written to the log. A kind no
   * feature takes is dropped for an action (a newer backend than this extension) and told for a query.
   */
  handle(data: string): Promise<void> {
    const frame = parse(data);
    const kind = frame?.kind;
    const id = frame?.id;
    const args = isRecord(frame?.args) ? frame.args : {};
    if (frame?.type === 'ide-action' && typeof kind === 'string') {
      this.chain = this.chain.then(() => this.runAction(kind, args));
      return this.chain;
    }
    if (frame?.type === 'ide-query' && typeof kind === 'string' && typeof id === 'string') {
      return this.runQuery(id, kind, args);
    }
    if (frame?.type === 'ide-query-cancel' && typeof id === 'string') {
      this.running.get(id)?.abort();
    }
    return Promise.resolve();
  }

  private async runAction(kind: string, args: HandArgs): Promise<void> {
    try {
      await this.actions.get(kind)?.(args);
    } catch (error) {
      const file = typeof args.file === 'string' ? ` ${args.file}` : '';
      this.options.host.log(`could not ${kind}${file}: ${String(error)}`);
      this.fail(kind, error);
    }
  }

  private async runQuery(id: string, kind: string, args: HandArgs): Promise<void> {
    const stop = new AbortController();
    this.running.set(id, stop);
    try {
      const answer = await this.answerOf(kind, args, stop.signal);
      if (stop.signal.aborted) {
        return;
      }
      await this.options.answer(id, answer);
    } catch (error) {
      // The backend answers 404 to what comes after the wait was over: one line in the log is all it is.
      this.options.host.log(`could not answer ${kind}: ${String(error)}`);
    } finally {
      this.running.delete(id);
    }
  }

  private async answerOf(kind: string, args: HandArgs, signal: AbortSignal): Promise<QueryAnswer> {
    const query = this.queries.get(kind);
    if (!query) {
      return { error: 'unsupported', message: `this extension does not take ${kind}` };
    }
    try {
      return { result: await query(args, { signal }) };
    } catch (error) {
      this.fail(kind, error);
      return { error: 'failed', message: messageOf(error) };
    }
  }

  private fail(kind: string, error: unknown): void {
    this.failure = { kind, message: messageOf(error) };
    this.options.onFailure();
  }

  private take<Handler>(
    name: string,
    flow: string,
    taken: Map<string, Handler>,
    hands: Readonly<Record<string, Handler>> | undefined,
  ): void {
    for (const [kind, handler] of Object.entries(hands ?? {})) {
      if (taken.has(kind)) {
        throw new Error(`${name}: the ${flow} ${kind} is taken by another feature`);
      }
      taken.set(kind, handler);
    }
  }
}

function messageOf(error: unknown): string {
  return (error instanceof Error ? error.message : String(error)).slice(0, FAILURE_MESSAGE_CHARS);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function parse(data: string): Record<string, unknown> | null {
  try {
    const value: unknown = JSON.parse(data);
    return isRecord(value) ? value : null;
  } catch {
    return null;
  }
}
