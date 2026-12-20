// Where a home folder is written in full on the machines the backend runs on: under `Users` on macOS, under `home` on
// Linux and WSL2, and `root` for root on Linux. The screen has no way to ask the backend where its home folder is, so a
// path is told to be one from the home folder by how it starts. Used by the reply's path links and by the file tree.

// The start of a path from a home folder, up to the slash that opens what is inside it (as a piece of a regular expression).
export const HOME_PATH_START = String.raw`(?:\/(?:Users|home)\/|\/root\/)`

// The whole of a home folder (the folder of a user under `Users` or `home`, or `root`) at the start of a path.
const HOME_FOLDER_SOURCE = String.raw`\/(?:(?:Users|home)\/[^/]+|root)`
const HOME_FOLDER_AT_START = new RegExp(`^${HOME_FOLDER_SOURCE}(?=/|$)`)
const HOME_FOLDER_ITSELF = new RegExp(`^${HOME_FOLDER_SOURCE}/?$`)

// A path from the home folder, written short with `~`; any other path is as it was.
export function shortenHomePath(path) {
  return path.replace(HOME_FOLDER_AT_START, '~')
}

// Whether `path` is a home folder itself: the backend refuses what is above it.
export function isHomeFolder(path) {
  return HOME_FOLDER_ITSELF.test(path)
}
