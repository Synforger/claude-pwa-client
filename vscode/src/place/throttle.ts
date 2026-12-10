/** Folds a burst of changes into one call. Used by the extension to report a window's place. */
export class Throttle {
  private timer: ReturnType<typeof setTimeout> | undefined;

  constructor(
    private readonly callback: () => void,
    private readonly waitMs: number,
  ) {}

  /**
   * Ask for a call. It comes `waitMs` after the first request of a burst, and the requests made while it waits are
   * part of it, so a callback that reads the current state sends the latest one.
   */
  request(): void {
    this.timer ??= setTimeout(() => {
      this.timer = undefined;
      this.callback();
    }, this.waitMs);
  }

  dispose(): void {
    clearTimeout(this.timer);
    this.timer = undefined;
  }
}
