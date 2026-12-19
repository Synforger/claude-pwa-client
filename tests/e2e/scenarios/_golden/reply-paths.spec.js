// Golden path: a path in an agent's reply is a link, whether it is written from the home folder (`~/`), in full, or
// without its start (from the folder the tab works in). A path written without its start is a link only when a file is
// there; words like `and/or` stay as they were written.

import { mkdirSync, writeFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { test, expect } from '@playwright/test'
import { seedSession, appendEvent } from '../../helpers/fixture.js'
import { openClient } from '../../helpers/pwa.js'

const SID = 'ses_e2echatgld'
// The folder the test agent (and so this tab) works in.
const AGENT_DIR = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..', 'fixtures', '_runtime', 'agent')
const HOME_FILE_DIR = join(homedir(), '.cache', 'cpc-e2e')

test('golden: reply paths', async ({ page, request }, testInfo) => {
  mkdirSync(join(AGENT_DIR, 'tiers', 'AP', 'plans'), { recursive: true })
  mkdirSync(HOME_FILE_DIR, { recursive: true })
  writeFileSync(join(AGENT_DIR, 'tiers', 'AP', 'plans', 'x.md'), '# x\n')
  writeFileSync(join(HOME_FILE_DIR, 'reply-home.md'), '# home\n')
  const absolute = join(AGENT_DIR, 'tiers', 'AP', 'plans', 'x.md')
  const text = [
    'Relative: tiers/AP/plans/x.md and ./tiers/AP/plans/x.md, in the folder tiers/AP/plans',
    `Absolute: ${absolute}`,
    'Home: ~/.cache/cpc-e2e/reply-home.md',
    'Not paths: and/or, or nowhere/at/all.md, or the branch fix/d-units',
  ].join('\n\n')
  const seeded = await seedSession(request, 'e2e-chat-golden')
  appendEvent(seeded.jsonl_path, {
    type: 'assistant', uuid: 'a-reply-paths',
    message: { id: 'msg_reply_paths', role: 'assistant', content: [{ type: 'text', text }], stop_reason: 'end_turn', model: 'claude-opus-4-7' },
    timestamp: new Date().toISOString(),
  })
  await openClient(page, { sid: SID })

  const links = page.locator('.message .file-link')
  await expect(links).toHaveCount(5)
  expect(await links.allTextContents()).toEqual([
    'tiers/AP/plans/x.md', './tiers/AP/plans/x.md', 'tiers/AP/plans', absolute, '~/.cache/cpc-e2e/reply-home.md',
  ])
  await expect(page.locator('.message').filter({ hasText: 'Not paths' })).toContainText('and/or, or nowhere/at/all.md, or the branch fix/d-units')
  await page.screenshot({ path: testInfo.outputPath('reply-paths.png') })
})
