/** Splits a server-sent event stream into the data of each event. */

/**
 * Yields the `data:` lines of each event of `body`, joined. Comments and other fields are skipped.
 * `onChunk` is called for every piece that arrives, whether or not it completes an event.
 */
export async function* readEventData(
  body: ReadableStream<Uint8Array>,
  onChunk: () => void,
): AsyncGenerator<string> {
  const decoder = new TextDecoder();
  let pending = '';
  for await (const chunk of body) {
    onChunk();
    pending += decoder.decode(chunk, { stream: true });
    const events = pending.split(/\r?\n\r?\n/);
    pending = events.pop() ?? '';
    for (const event of events) {
      const data = event
        .split(/\r?\n/)
        .filter((line) => line.startsWith('data:'))
        .map((line) => line.slice('data:'.length).replace(/^ /, ''));
      if (data.length > 0) {
        yield data.join('\n');
      }
    }
  }
}
