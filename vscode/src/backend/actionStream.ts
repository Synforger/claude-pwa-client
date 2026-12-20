/**
 * Holds the stream on which the backend tells this window what to do, and opens it again whenever it ends. The
 * backend counts the window as open only while this stream is connected.
 */
import { readEventData } from './eventData';

const RETRY_FIRST_MS = 1_000;
const RETRY_LONGEST_MS = 10_000;
/** The backend sends a ping every 15 s. Three missed in a row means the connection is dead without having closed. */
const SILENCE_LIMIT_MS = 3 * 15_000;

export interface ActionStreamHandlers {
  /**
   * Tell the backend about the window. Called before each attempt and again once the stream is open, because a
   * backend that restarted knows nothing of the window. Must not reject.
   */
  onAnnounce: () => Promise<void>;
  onData: (data: string) => void;
  onOpen: () => void;
  /** The stream ended or could not be opened; the next attempt follows by itself. */
  onClose: (reason: string) => void;
}

export class ActionStream {
  private isStopped = false;
  private attempt: AbortController | undefined;
  private endWait: (() => void) | undefined;

  constructor(
    private readonly url: string,
    private readonly handlers: ActionStreamHandlers,
  ) {}

  start(): void {
    void this.run();
  }

  stop(): void {
    this.isStopped = true;
    this.attempt?.abort();
    this.endWait?.();
  }

  private async run(): Promise<void> {
    let retryMs = RETRY_FIRST_MS;
    while (!this.isStopped) {
      const attempt = new AbortController();
      this.attempt = attempt;
      let silence: ReturnType<typeof setTimeout> | undefined;
      const expectMore = (): void => {
        clearTimeout(silence);
        silence = setTimeout(() => attempt.abort(new Error('nothing arrived in time')), SILENCE_LIMIT_MS);
      };
      let reason = 'the stream ended';
      try {
        await this.handlers.onAnnounce();
        if (this.isStopped) {
          return;
        }
        expectMore();
        const response = await fetch(this.url, {
          headers: { Accept: 'text/event-stream' },
          signal: attempt.signal,
        });
        if (!response.ok || !response.body) {
          throw new Error(`the backend answered ${response.status}`);
        }
        retryMs = RETRY_FIRST_MS;
        this.handlers.onOpen();
        await this.handlers.onAnnounce();
        for await (const data of readEventData(response.body, expectMore)) {
          this.handlers.onData(data);
        }
      } catch (error) {
        reason = describe(error);
      } finally {
        clearTimeout(silence);
        attempt.abort();
      }
      if (this.isStopped) {
        return;
      }
      this.handlers.onClose(reason);
      await this.wait(retryMs);
      retryMs = Math.min(retryMs * 2, RETRY_LONGEST_MS);
    }
  }

  private wait(ms: number): Promise<void> {
    return new Promise((resolve) => {
      const timer = setTimeout(resolve, ms);
      this.endWait = () => {
        clearTimeout(timer);
        resolve();
      };
    });
  }
}

/** `fetch` reports a refused connection as "fetch failed" and keeps the useful part in `cause`. */
function describe(error: unknown): string {
  if (!(error instanceof Error)) {
    return String(error);
  }
  return error.cause instanceof Error ? `${error.message}: ${error.cause.message}` : error.message;
}
