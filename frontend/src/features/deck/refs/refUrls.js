// The address of a pull request or a commit on GitHub, from the `owner/repo` of its repository. No screen, no request.
// Used by `refReader.js`.

const GITHUB = 'https://github.com'

export const pullUrl = (slug, number) => `${GITHUB}/${slug}/pull/${number}`
export const commitUrl = (slug, hash) => `${GITHUB}/${slug}/commit/${hash}`
