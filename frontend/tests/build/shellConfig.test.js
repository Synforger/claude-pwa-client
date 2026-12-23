// What the build of the iPhone app is told about its backends (shell/capacitor.config.js).
import { describe, it, expect, afterEach, vi } from 'vitest'
import { createRequire } from 'node:module'

const require = createRequire(import.meta.url)
const FILE = '../../../shell/capacitor.config.js'

function configured(env) {
  vi.stubEnv('CPC_SHELL_SERVERS', env.list ?? '')
  vi.stubEnv('CPC_SHELL_SERVER_URL', env.url ?? '')
  delete require.cache[require.resolve(FILE)]
  return require(FILE)
}

afterEach(() => vi.unstubAllEnvs())

const LIST = JSON.stringify([
  { name: 'Alpha', url: 'https://alpha.example.ts.net/' },
  { name: 'Beta', url: 'https://beta.example.ts.net:8443' },
])

describe('capacitor.config.js of the app', () => {
  it('writes the first server of the list as the primary, every host as reachable inside, and the list', () => {
    const config = configured({ list: LIST, url: 'https://other.example.ts.net' })
    expect(config.server).toEqual({
      url: 'https://alpha.example.ts.net', allowNavigation: ['alpha.example.ts.net', 'beta.example.ts.net'],
    })
    expect(config.plugins.Servers.list).toEqual([
      { name: 'Alpha', url: 'https://alpha.example.ts.net' }, { name: 'Beta', url: 'https://beta.example.ts.net:8443' },
    ])
  })

  it('builds as before with one address alone', () => {
    const config = configured({ url: 'https://alpha.example.ts.net' })
    expect(config.server).toEqual({ url: 'https://alpha.example.ts.net' })
    expect(config.plugins).toBeUndefined()
  })

  it.each(['not json', '[]', '{}', '[{"name":"Alpha"}]', '[{"url":"https://alpha.example.ts.net"}]',
    '[{"name":"Alpha","url":"alpha.example.ts.net"}]'])('stops the build on a wrong list: %s', (list) => {
    expect(() => configured({ list })).toThrow()
  })
})
