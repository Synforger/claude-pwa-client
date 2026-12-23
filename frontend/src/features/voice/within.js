// A wait with an upper limit, for a part that may never answer (a sound part standing on a stopped microphone, say).

// What `within` gives when the time runs out.
export const LATE = Symbol('late')

// The value of `promise`, or LATE once `ms` have passed without it. A later answer of the promise is not looked at here.
export function within(promise, ms) {
  let timer = null
  const late = new Promise((resolve) => { timer = setTimeout(() => resolve(LATE), ms) })
  return Promise.race([promise, late]).finally(() => clearTimeout(timer))
}
