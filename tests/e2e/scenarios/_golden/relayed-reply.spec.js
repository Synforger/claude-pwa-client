// Golden path: the reply that ends a turn another tab's message started is what the tab writes to the operator, so it
// stands in the conversation in full; the message and the replies before it (the ones that called a tool) are one line.
//
// The e2e backend has no Claude process: the rows a Claude would write are appended to the receiver's JSONL, and the
// message goes in through POST /agent-messages as it does between two tabs.

import { test, expect } from '@playwright/test'
import { seedSession, appendEvent } from '../../helpers/fixture.js'
import { openClient } from '../../helpers/pwa.js'

const SID = 'ses_e2erelayedreply'
const WORKING_REPLY = 'Looking at the page builder first.'
const FINAL_REPLY = 'The wrapped title is fixed and merged. Next is the deploy, which I start now.'

// A moment after now, so the rows land after the message the backend wrote at this moment.
const later = (seconds) => new Date(Date.now() + seconds * 1000).toISOString()

const assistantRow = (uuid, content, stopReason, timestamp) => ({
  type: 'assistant',
  uuid,
  message: {
    id: `msg_${uuid}`, role: 'assistant', model: 'claude-opus-4-7', stop_reason: stopReason,
    content, usage: { input_tokens: 3, output_tokens: 4 },
  },
  timestamp,
})

let jsonlPath

test.describe('golden: reply to a message from another tab', () => {
  test.beforeAll(async ({ request }) => {
    const res = await request.post('/debug/e2e/seed', {
      data: {
        sid: SID, agent_id: 'agent_e2e', account_id: 'e2e', title: 'relay receiver', notify_mode: 'both',
        jsonl_events: [
          { type: 'user', uuid: `${SID}-u`, message: { role: 'user', content: 'How far is the page builder?' }, timestamp: '2026-06-28T10:00:00Z' },
          assistantRow(`${SID}-a`, [{ type: 'text', text: 'About half of it.' }], 'end_turn', '2026-06-28T10:00:01Z'),
        ],
      },
    })
    expect(res.ok()).toBeTruthy()
    jsonlPath = (await res.json()).jsonl_path
  })

  test.afterAll(async ({ request }) => {
    await request.delete(`/sessions/${SID}`)
  })

  test('the reply that ends the turn shows in full, and the message and the replies before it are one line', async ({ page, request }, testInfo) => {
    const sender = await seedSession(request, 'e2e-tab-a')
    await openClient(page, { sid: SID })
    await expect(page.locator('[data-testid=message-bubble-agent]').filter({ hasText: 'About half of it.' })).toBeVisible({ timeout: 15_000 })

    const sent = await request.post('/agent-messages', {
      form: { to: SID, from: sender.sid, text: 'The page builder drops the last row when a title wraps.' },
    })
    expect(sent.ok()).toBeTruthy()
    // The turn the message started: a reply that calls a tool, then the reply that ends the turn.
    appendEvent(jsonlPath, assistantRow('a-relay-1', [
      { type: 'text', text: WORKING_REPLY },
      { type: 'tool_use', id: 'tool_relay_1', name: 'Bash', input: { command: 'ls' } },
    ], 'tool_use', later(1)))
    appendEvent(jsonlPath, {
      type: 'user', uuid: 'u-relay-result',
      message: { role: 'user', content: [{ type: 'tool_result', tool_use_id: 'tool_relay_1', content: 'ok' }] },
      timestamp: later(2),
    })
    appendEvent(jsonlPath, assistantRow('a-relay-2', [{ type: 'text', text: FINAL_REPLY }], 'end_turn', later(3)))

    const fold = page.locator('[data-testid=tab-message-fold]')
    await expect(fold).toHaveCount(1, { timeout: 20_000 })
    await expect(fold).toContainText('tab A')
    // The pictures come before the checks, so a run that fails them still leaves the screen it saw.
    await page.evaluate(() => document.fonts.ready)
    await page.screenshot({ path: testInfo.outputPath('relayed-reply-wide.png') })
    await page.setViewportSize({ width: 390, height: 844 })
    await page.screenshot({ path: testInfo.outputPath('relayed-reply-narrow.png') })

    const reply = page.locator('[data-testid=message-bubble-agent]').filter({ hasText: FINAL_REPLY })
    await expect(reply).toBeVisible()
    await expect(reply).toContainText('which I start now')
    // What came before it stays under the one line until it is pressed.
    await expect(page.getByText(WORKING_REPLY)).toHaveCount(0)
    await expect(page.locator('[data-testid=relayed-from]')).toHaveCount(0)
    await expect(fold).toHaveAttribute('aria-expanded', 'false')
    await fold.click()
    await expect(page.getByText(WORKING_REPLY)).toBeVisible()
    await expect(page.locator('[data-testid=relayed-from]')).toHaveCount(1)
  })
})
