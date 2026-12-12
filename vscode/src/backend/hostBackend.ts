/**
 * What a feature may ask of the backend for this window, besides the hands it is sent: who the window talks to now, and
 * a message of the person to that tab. Made by `BackendClient`, passed to the features by `extension.ts`.
 */

/** The tab a window talks to: the tab the person last spoke to from it, which still reaches it. */
export interface TalkingTab {
  sid: string;
  name: string;
}

/** How a message to a tab ended. `held` is a message the backend keeps because the tab waits for the person's answer to
 * a window of the client. */
export type SendOutcome = { status: 'sent' } | { status: 'held' } | { status: 'failed'; message: string };

export interface SendOptions {
  /** Tell the backend which window the message comes from, so that it adds the place line and the tab keeps talking to
   * this window. A reply that must not move the window leaves it out. */
  ideWindow: boolean;
}

export interface HostBackend {
  /** Asks the backend each time and keeps nothing: the tab this window talks to now, null when there is none. Rejects
   * when the backend cannot be reached. */
  talker: () => Promise<TalkingTab | null>;
  /**
   * Sends words the person typed in this window to the tab `sid`, as one message under one `Idempotency-Key` and never
   * sent again by itself. Never rejects: a refusal and a backend that cannot be reached are a `failed` outcome.
   */
  send: (sid: string, text: string, options: SendOptions) => Promise<SendOutcome>;
}
