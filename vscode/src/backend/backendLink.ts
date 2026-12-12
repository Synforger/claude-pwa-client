/** This window's tie to one backend, from the moment it starts until the window closes or the address changes. */
import type { ReportedPlace } from '../place/place';
import { ActionStream } from './actionStream';
import { BackendClient } from './backendClient';
import type { HostBackend } from './hostBackend';

export interface BackendLinkOptions {
  baseUrl: string;
  windowId: string;
  readPlace: () => ReportedPlace;
  onData: (data: string) => void;
  /** The backend answered for the first time after not answering: what was loaded from it before is not there. */
  onFirstReached: () => void;
  /** The stream of hands opened, the first time and each time after it ended. */
  onOpen: () => void;
  log: (line: string) => void;
}

export class BackendLink implements HostBackend {
  readonly baseUrl: string;
  private readonly client: BackendClient;
  private readonly stream: ActionStream;
  private sentPlace = '';
  private hasConnected = false;
  private hasFailed = false;
  /** What was last written to the log, so that a backend that stays away is mentioned once. */
  private isReportedDown = false;

  constructor(private readonly options: BackendLinkOptions) {
    this.baseUrl = options.baseUrl;
    this.client = new BackendClient(options.baseUrl, options.windowId);
    this.stream = new ActionStream(this.client.actionsUrl, {
      onAnnounce: () => this.sendPlace(options.readPlace()),
      onData: options.onData,
      onOpen: () => this.noteOpen(),
      onClose: (reason) => this.noteClose(reason),
    });
    this.stream.start();
  }

  /** Report the place if it differs from what was reported last. */
  savePlace(place: ReportedPlace): void {
    if (JSON.stringify(place) !== this.sentPlace) {
      void this.sendPlace(place);
    }
  }

  /** Give the backend the answer of the query `id`. Rejects when the backend cannot be reached. */
  answer(id: string, answer: unknown): Promise<void> {
    return this.client.answer(id, answer);
  }

  /** Who this window talks to now. Rejects when the backend cannot be reached. */
  talker: HostBackend['talker'] = () => this.client.talker();

  /** Send what the person typed to a tab. Never rejects. */
  send: HostBackend['send'] = (sid, text, options) => this.client.send(sid, text, options);

  /** Stop listening and tell the backend the window is gone. */
  async close(): Promise<void> {
    this.stream.stop();
    try {
      await this.client.close();
    } catch {
      // A backend that cannot be reached drops the window by itself once the stream is gone.
    }
  }

  private async sendPlace(place: ReportedPlace): Promise<void> {
    const sent = JSON.stringify(place);
    this.sentPlace = sent;
    try {
      await this.client.savePlace(place);
    } catch (error) {
      if (this.sentPlace === sent) {
        this.sentPlace = '';
      }
      // While the backend is away, the stream's own line in the log already says so.
      if (!this.isReportedDown) {
        this.options.log(`could not report the place: ${String(error)}`);
      }
    }
  }

  private noteOpen(): void {
    this.options.log(`connected to ${this.baseUrl}`);
    this.isReportedDown = false;
    if (!this.hasConnected && this.hasFailed) {
      this.options.onFirstReached();
    }
    this.hasConnected = true;
    this.options.onOpen();
  }

  private noteClose(reason: string): void {
    this.hasFailed = true;
    if (!this.isReportedDown) {
      this.isReportedDown = true;
      this.options.log(`not connected to ${this.baseUrl} (${reason}); trying again`);
    }
  }
}
