// What a screen and the service worker tell the backend while a new build is taken up (`POST /log/sw`, written to the
// backend's log by `sw-log:`). A spec reads it to know a step has happened that the page does not show: a screen that
// noticed a new build and waits for nobody to look at it (`update:pending`), the moment it moves (`update:reload`, with
// `when`), and what the worker did with the screens it controls (`update:sw-navigate`).
import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const BACKEND_LOG = resolve(dirname(fileURLToPath(import.meta.url)), '..', 'fixtures', '_runtime', 'logs', 'backend.error.log')

// The lines of the backend's log of one stage, oldest first.
export function swRecords(stage) {
  return readFileSync(BACKEND_LOG, 'utf-8').split('\n').filter(line => line.includes(`"stage": "${stage}"`))
}
