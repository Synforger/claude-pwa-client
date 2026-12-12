/** Which text is a link the window may open for a tab: an http or https address with a host, on one line, with no
 * space or control character, of at most 2048 characters. A pure judgement that the backend makes in the same way. */

const URL_CHARS = 2048;
const BLANK_OR_CONTROL = /[\s\x00-\x1f\x7f]/;
/** The scheme, then `//` and a host that starts at once: the editor's URL reading would take `https:///a` for host `a`. */
const WITH_HOST = /^https?:\/\/[^/?#]/i;

export function isWebAddress(text: string): boolean {
  if (text.length > URL_CHARS || BLANK_OR_CONTROL.test(text) || !WITH_HOST.test(text)) {
    return false;
  }
  try {
    const url = new URL(text);
    return (url.protocol === 'http:' || url.protocol === 'https:') && url.host !== '';
  } catch {
    return false;
  }
}
