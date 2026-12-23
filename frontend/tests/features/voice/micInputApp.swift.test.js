// The parts of the app's microphone that touch neither the sound of the iPhone nor the screen (the table of cases, the
// cutting into pieces, the turning of the microphone's sound into them), built with swiftc and run on this machine.
// Skipped where there is no swiftc (the CI on Linux).
import { execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { afterAll, describe, expect, it } from 'vitest'

const here = path.dirname(fileURLToPath(import.meta.url))
const app = path.resolve(here, '../../../../shell/ios/App/App')
const SOURCES = ['MicInputState', 'CallError', 'PieceCutter', 'MicTap'].map((name) => path.join(app, `${name}.swift`))
// building takes several seconds, more on a busy machine
const BUILD_TIMEOUT_MS = 120_000

function hasSwiftc() {
  try {
    execFileSync('xcrun', ['-f', 'swiftc'], { stdio: 'ignore' })
    return true
  } catch {
    return false
  }
}

const folder = mkdtempSync(path.join(tmpdir(), 'mic-input-'))
afterAll(() => rmSync(folder, { recursive: true, force: true }))

describe.skipIf(!hasSwiftc())('the microphone of the app', () => {
  it('does what the table of cases says, and hands the sound over in pieces', () => {
    const program = path.join(folder, 'mic-input')
    execFileSync('xcrun', ['swiftc', '-o', program, ...SOURCES, path.join(here, 'swift/main.swift')], { stdio: 'pipe' })
    const lines = execFileSync(program, { encoding: 'utf8' }).trim().split('\n')
    expect(lines.filter((line) => !line.startsWith('ok '))).toEqual([])
    expect(lines).toHaveLength(22)
  }, BUILD_TIMEOUT_MS)
})
