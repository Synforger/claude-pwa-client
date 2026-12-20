// The languages a code block of a reply is coloured in: the names a fence can say, and how the grammar of each is
// loaded. Used by CodeBlock.jsx.
//
// The set is the one the file preview colours (features/file-preview/FilePreviewModal.jsx), so a name added here that
// the preview lacks adds its grammar to the bundle.

const GRAMMARS = {
  bash: () => import('react-syntax-highlighter/dist/esm/languages/prism/bash'),
  batch: () => import('react-syntax-highlighter/dist/esm/languages/prism/batch'),
  c: () => import('react-syntax-highlighter/dist/esm/languages/prism/c'),
  clojure: () => import('react-syntax-highlighter/dist/esm/languages/prism/clojure'),
  cmake: () => import('react-syntax-highlighter/dist/esm/languages/prism/cmake'),
  cpp: () => import('react-syntax-highlighter/dist/esm/languages/prism/cpp'),
  csharp: () => import('react-syntax-highlighter/dist/esm/languages/prism/csharp'),
  css: () => import('react-syntax-highlighter/dist/esm/languages/prism/css'),
  dart: () => import('react-syntax-highlighter/dist/esm/languages/prism/dart'),
  diff: () => import('react-syntax-highlighter/dist/esm/languages/prism/diff'),
  docker: () => import('react-syntax-highlighter/dist/esm/languages/prism/docker'),
  elixir: () => import('react-syntax-highlighter/dist/esm/languages/prism/elixir'),
  elm: () => import('react-syntax-highlighter/dist/esm/languages/prism/elm'),
  erlang: () => import('react-syntax-highlighter/dist/esm/languages/prism/erlang'),
  fsharp: () => import('react-syntax-highlighter/dist/esm/languages/prism/fsharp'),
  git: () => import('react-syntax-highlighter/dist/esm/languages/prism/git'),
  go: () => import('react-syntax-highlighter/dist/esm/languages/prism/go'),
  graphql: () => import('react-syntax-highlighter/dist/esm/languages/prism/graphql'),
  haskell: () => import('react-syntax-highlighter/dist/esm/languages/prism/haskell'),
  hcl: () => import('react-syntax-highlighter/dist/esm/languages/prism/hcl'),
  ini: () => import('react-syntax-highlighter/dist/esm/languages/prism/ini'),
  java: () => import('react-syntax-highlighter/dist/esm/languages/prism/java'),
  javascript: () => import('react-syntax-highlighter/dist/esm/languages/prism/javascript'),
  json: () => import('react-syntax-highlighter/dist/esm/languages/prism/json'),
  jsx: () => import('react-syntax-highlighter/dist/esm/languages/prism/jsx'),
  julia: () => import('react-syntax-highlighter/dist/esm/languages/prism/julia'),
  kotlin: () => import('react-syntax-highlighter/dist/esm/languages/prism/kotlin'),
  latex: () => import('react-syntax-highlighter/dist/esm/languages/prism/latex'),
  less: () => import('react-syntax-highlighter/dist/esm/languages/prism/less'),
  lua: () => import('react-syntax-highlighter/dist/esm/languages/prism/lua'),
  makefile: () => import('react-syntax-highlighter/dist/esm/languages/prism/makefile'),
  markdown: () => import('react-syntax-highlighter/dist/esm/languages/prism/markdown'),
  markup: () => import('react-syntax-highlighter/dist/esm/languages/prism/markup'),
  nginx: () => import('react-syntax-highlighter/dist/esm/languages/prism/nginx'),
  objectivec: () => import('react-syntax-highlighter/dist/esm/languages/prism/objectivec'),
  ocaml: () => import('react-syntax-highlighter/dist/esm/languages/prism/ocaml'),
  perl: () => import('react-syntax-highlighter/dist/esm/languages/prism/perl'),
  php: () => import('react-syntax-highlighter/dist/esm/languages/prism/php'),
  powershell: () => import('react-syntax-highlighter/dist/esm/languages/prism/powershell'),
  protobuf: () => import('react-syntax-highlighter/dist/esm/languages/prism/protobuf'),
  python: () => import('react-syntax-highlighter/dist/esm/languages/prism/python'),
  r: () => import('react-syntax-highlighter/dist/esm/languages/prism/r'),
  ruby: () => import('react-syntax-highlighter/dist/esm/languages/prism/ruby'),
  rust: () => import('react-syntax-highlighter/dist/esm/languages/prism/rust'),
  sass: () => import('react-syntax-highlighter/dist/esm/languages/prism/sass'),
  scala: () => import('react-syntax-highlighter/dist/esm/languages/prism/scala'),
  scss: () => import('react-syntax-highlighter/dist/esm/languages/prism/scss'),
  sql: () => import('react-syntax-highlighter/dist/esm/languages/prism/sql'),
  swift: () => import('react-syntax-highlighter/dist/esm/languages/prism/swift'),
  toml: () => import('react-syntax-highlighter/dist/esm/languages/prism/toml'),
  tsx: () => import('react-syntax-highlighter/dist/esm/languages/prism/tsx'),
  typescript: () => import('react-syntax-highlighter/dist/esm/languages/prism/typescript'),
  vim: () => import('react-syntax-highlighter/dist/esm/languages/prism/vim'),
  yaml: () => import('react-syntax-highlighter/dist/esm/languages/prism/yaml'),
}

// other names a fence says → the grammar's name
const ALIASES = {
  'c++': 'cpp', cc: 'cpp', cjs: 'javascript', clj: 'clojure', cmd: 'batch', bat: 'batch', cfg: 'ini', conf: 'ini',
  cs: 'csharp', dockerfile: 'docker', erl: 'erlang', ex: 'elixir', fs: 'fsharp', golang: 'go', gql: 'graphql',
  h: 'c', hpp: 'cpp', hs: 'haskell', htm: 'markup', html: 'markup', js: 'javascript', json5: 'json', jsonc: 'json',
  kt: 'kotlin', make: 'makefile', md: 'markdown', mjs: 'javascript', ml: 'ocaml', mk: 'makefile', objc: 'objectivec',
  patch: 'diff', proto: 'protobuf', ps1: 'powershell', py: 'python', rb: 'ruby', rs: 'rust', sh: 'bash',
  shell: 'bash', svg: 'markup', terraform: 'hcl', tex: 'latex', tf: 'hcl', ts: 'typescript', vue: 'markup',
  xml: 'markup', yml: 'yaml', zsh: 'bash',
}

/** The name of the grammar for the language a fence says, or null when the block is left uncoloured. */
export function grammarName(language) {
  const said = language.toLowerCase()
  const name = Object.hasOwn(ALIASES, said) ? ALIASES[said] : said
  return Object.hasOwn(GRAMMARS, name) ? name : null
}

/** Loads what colours one language: resolves to the component that draws a source in it. */
export async function loadColouring(name) {
  const [{ default: ColouredSource, addGrammar }, { default: grammar }] = await Promise.all([
    import('./ColouredSource.jsx'),
    GRAMMARS[name](),
  ])
  addGrammar(name, grammar)
  return ColouredSource
}
