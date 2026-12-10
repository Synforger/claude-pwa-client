// Unit tests of the extension. They run in plain Node: `vscode` is replaced by a stand-in, so no editor window opens.
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  resolve: {
    alias: { vscode: fileURLToPath(new URL('./tests/fakes/vscode.ts', import.meta.url)) },
  },
  test: { include: ['tests/**/*.test.ts'] },
});
