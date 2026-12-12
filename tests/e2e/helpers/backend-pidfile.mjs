// The pid file of a test backend and the door that stops it (`run-backend.mjs --stop`).
// Used by run-backend.mjs only: it writes the file once uvicorn is up, removes it when it ends, and calls
// `stopBackend` when started with `--stop`.
//
// The file `<runtime>/backend.pid.json` names the launcher, uvicorn, the port and the tmux socket of one backend. A
// process is never found by a word in its command line (= `pgrep -f` also matches the first message of any other
// tab's claude); only the pids written here are signalled, and only while they are still the process that was written.
import { spawnSync } from 'node:child_process'
import { existsSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'

const PID_FILE_NAME = 'backend.pid.json'
// The launcher stops uvicorn within 5 s (its own SIGKILL fallback) and Playwright waits 10 s for it, so a launcher
// that is still there after this long is stuck and uvicorn is signalled directly.
const STOP_WAIT_MS = 10_000
const POLL_INTERVAL_MS = 100

const pidFilePath = (runtime) => resolve(runtime, PID_FILE_NAME)

// What identifies a process across a pid reuse: its start time and its command line, as `ps` prints them.
// Empty when no such process exists.
const processIdentity = (pid) => {
  const out = spawnSync('ps', ['-o', 'lstart=,command=', '-p', String(pid)], { encoding: 'utf8' })
  return out.status === 0 ? out.stdout.trim() : ''
}

const isSameProcess = (pid, identity) => Boolean(identity) && processIdentity(pid) === identity

const sleep = (ms) => new Promise((done) => setTimeout(done, ms))

const readPidFile = (runtime) => {
  const path = pidFilePath(runtime)
  if (!existsSync(path)) return null
  try {
    return JSON.parse(readFileSync(path, 'utf8'))
  } catch (_) {
    return null
  }
}

// Writes the file for this launcher (`process.pid`) and the uvicorn it started.
export function writePidFile(runtime, { uvicornPid, port, tmuxSocket }) {
  const record = {
    launcher: { pid: process.pid, identity: processIdentity(process.pid) },
    uvicorn: { pid: uvicornPid, identity: processIdentity(uvicornPid) },
    port,
    tmux_socket: tmuxSocket,
  }
  const path = pidFilePath(runtime)
  const partial = `${path}.partial`
  writeFileSync(partial, JSON.stringify(record, null, 2))
  renameSync(partial, path)
}

// Removes the file, unless it already belongs to another launcher (= a second backend that took over the same runtime).
export function removePidFile(runtime) {
  const record = readPidFile(runtime)
  if (record && record.launcher.pid !== process.pid) return
  rmSync(pidFilePath(runtime), { force: true })
}

// Waits until the process is gone (or no longer the one written). Returns whether it is gone.
const waitUntilGone = async (target) => {
  const deadline = Date.now() + STOP_WAIT_MS
  while (Date.now() < deadline) {
    if (!isSameProcess(target.pid, target.identity)) return true
    await sleep(POLL_INTERVAL_MS)
  }
  return !isSameProcess(target.pid, target.identity)
}

// Sends SIGTERM to the process if it is still the one written. Returns whether a signal was sent.
const terminate = (label, target) => {
  if (!isSameProcess(target.pid, target.identity)) {
    console.log(`${label} (pid ${target.pid}) is already gone, nothing sent`)
    return false
  }
  process.kill(target.pid, 'SIGTERM')
  console.log(`${label} (pid ${target.pid}): SIGTERM sent`)
  return true
}

// Stops the backend whose runtime folder is `runtime` and removes its pid file. Returns the exit code.
// No file means nothing to stop (0). The launcher gets SIGTERM first, which runs its own teardown (uvicorn and the
// tmux server); uvicorn is signalled directly only if the launcher is still there after the wait, or is gone with
// uvicorn left behind.
export async function stopBackend(runtime) {
  const record = readPidFile(runtime)
  if (!record) {
    console.log(`no pid file in ${runtime}, nothing sent`)
    return 0
  }
  const { launcher, uvicorn } = record

  let sent = false
  let launcherStopped = true
  if (terminate('launcher', launcher)) {
    sent = true
    launcherStopped = await waitUntilGone(launcher)
    if (!launcherStopped) console.log(`launcher (pid ${launcher.pid}) is still there after ${STOP_WAIT_MS} ms`)
  }

  if (!launcherStopped || isSameProcess(uvicorn.pid, uvicorn.identity)) {
    sent = terminate('uvicorn', uvicorn) || sent
    if (!(await waitUntilGone(uvicorn))) {
      console.log(`uvicorn (pid ${uvicorn.pid}) is still there after ${STOP_WAIT_MS} ms; the pid file stays`)
      return 1
    }
    // The launcher did not run its teardown, so the tmux server of this backend is left: it is the socket written
    // here, never the default one.
    spawnSync('tmux', ['-L', record.tmux_socket, 'kill-server'], { stdio: 'ignore', timeout: 5_000 })
  }

  rmSync(pidFilePath(runtime), { force: true })
  console.log(sent
    ? `stopped the backend of port ${record.port}, pid file removed`
    : `the backend of port ${record.port} is already stopped (the pids in the file are gone or other processes now), pid file removed`)
  return 0
}
