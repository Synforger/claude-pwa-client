import { expect, test } from 'vitest';
import { isWebAddress } from '../../src/features/webAddress';

test('an http or https address with a host is a link the window may open', () => {
  expect(isWebAddress('https://example.com/a?b=1#c')).toBe(true);
  expect(isWebAddress('http://localhost:8080')).toBe(true);
});

test.each([
  'file:///etc/passwd',
  'javascript:alert(1)',
  'vscode://file/etc/passwd',
  'command:workbench.action.reloadWindow',
  'ftp://example.com/a',
  'https:///no-host',
  'example.com',
  '',
  'https://example.com/a b',
  'https://example.com/\nHost: other',
  `https://example.com/${'a'.repeat(2048)}`,
])('%j is not one', (text) => {
  expect(isWebAddress(text)).toBe(false);
});
