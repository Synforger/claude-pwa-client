// The platform root a test backend runs in, and the environment that keeps it off the operator's real one.
// Used by run-backend.mjs (the backend Playwright starts) and, through it, by the backends of helpers/peer-backends.js.
//
// A test backend that kept the `AGENT_PLATFORM_ROOT` of whoever started the run would read and write that root's
// `config/` and `state/` (the load watch writes `state/platform/`, and a place derived from the root is read the same
// way). So the backend is given a root of its own, empty at each start, and every variable of the starter that names a
// real place is replaced or left out. A root is still set, so the scenarios walk the path a machine with a root takes.
import { mkdirSync } from 'node:fs'
import { resolve } from 'node:path'

// The folders a root is made of, all empty: whatever else a root holds, the backend makes when it writes it.
const ROLE_FOLDERS = ['config', 'state', 'secrets', 'cache']

// Where the guard keeps what each conversation has read, under a root (`backend/cli/hidden_tabs.py`).
const GUARD_MARKS = ['state', 'guard', 'marks']

// Variables an operator's tab or shell carries that point a process at the operator's own tabs, folders or backend.
// None is read by the test backend for itself; the ones it passes on to the shells of its tabs would aim a `tabs` or
// `cpc` typed there at the production backend (`PWA_PORT`, `CPC_URL`) or at the operator's agent and tab.
const OPERATOR_VARIABLES = [
  'PWA_PORT', 'CPC_URL', 'CPC_DEVICE',
  'PWA_SID', 'PWA_PARENT_SID', 'PWA_NOTE', 'PWA_FAVORITES',
  'AGENT_ROOT', 'AGENT_TIER', 'AGENT_CHILD', 'GUARD_WORK_FOLDER',
]

// Makes the root's folders (a root that exists keeps what it holds) and returns its path.
export function makePlatformRoot(folder) {
  const root = resolve(folder)
  for (const role of ROLE_FOLDERS) mkdirSync(resolve(root, role), { recursive: true })
  return root
}

// `environment` as the test backend gets it: the root and the guard's marks pointed into `root`, and the operator's
// variables left out. What `environment` does not name is kept as it is.
export function withPlatformRoot(environment, root) {
  const kept = Object.fromEntries(Object.entries(environment).filter(([name]) => !OPERATOR_VARIABLES.includes(name)))
  return { ...kept, AGENT_PLATFORM_ROOT: root, AREA_GUARD_STATE: resolve(root, ...GUARD_MARKS) }
}
