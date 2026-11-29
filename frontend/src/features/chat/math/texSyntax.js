// Reads `$…$` and `$$…$$` in a line of Markdown as math: a remark plugin over its own micromark construct. Used by
// features/chat/MessageRenderer.jsx for an agent's reply. A dollar sign is far more often a shell variable or an amount
// of money, so a pair is math only where every one of these holds, and stays the text it is otherwise:
//   - the opening sign does not follow a letter, a digit or a dollar sign, and no space follows it
//   - the next dollar sign closes it: no space before, and no letter, digit, `_`, `{`, `(` or `$` after
//   - one dollar sign each side keeps to one line, and does not hold a bare name in capitals (`$NAME$`)
//   - the text holds no backtick, and no Japanese unless it uses `\text`
// `$$ … $$` alone on its line or lines may have spaces inside.

const DOLLAR = 36
const BACKSLASH = 92
const BACKTICK = 96
const WORD_BEFORE = /[A-Za-z0-9]/
const REFUSED_AFTER = /[A-Za-z0-9_{($]/
const CAPITALS_NAME = /^[A-Z_][A-Z0-9_]+$/
const JAPANESE = /[\u3000-\u30ff\u3400-\u9fff\uff00-\uffef]/

// micromark gives a line ending as -5, -4 or -3, a tab as -2 and -1, and the end of the text as null.
const isLineEnding = (code) => code !== null && code < -2
const isSpace = (code) => code !== null && (code < 0 || code === 32)
const isEndOfLine = (code) => code === null || isLineEnding(code)
const matches = (pattern, code) => code !== null && code > 0 && pattern.test(String.fromCharCode(code))

/** Whether `tex` reads as math rather than as text between two dollar signs. */
export function isMathText(tex) {
  return !JAPANESE.test(tex) || tex.includes('\\text')
}

function tokenizeTex(effects, ok, nok) {
  const startsLine = isEndOfLine(this.previous)
  let signs = 0
  let closingSigns = 0
  let tex = ''
  let spaced = false // a space just inside one of the signs, allowed for `$$` alone on its lines
  let escaped = false

  const spacesAllowed = () => signs === 2 && startsLine

  function open(code) {
    if (code === DOLLAR) {
      effects.consume(code)
      signs += 1
      return signs > 2 ? nok : open
    }
    effects.exit('texMathSign')
    if (isEndOfLine(code) || isSpace(code)) {
      if (!spacesAllowed() || code === null) return nok(code)
      spaced = true
    }
    return between(code)
  }

  function between(code) {
    if (code === null || code === BACKTICK) return nok(code)
    if (isLineEnding(code)) {
      if (signs === 1) return nok(code)
      effects.enter('lineEnding')
      effects.consume(code)
      effects.exit('lineEnding')
      tex += '\n'
      escaped = false
      return between
    }
    if (code === DOLLAR && !escaped) {
      if (/\s$/.test(tex)) {
        if (!spacesAllowed()) return nok(code)
        spaced = true
      }
      effects.enter('texMathSign')
      return close(code)
    }
    effects.enter('texMathData')
    return data(code)
  }

  function data(code) {
    if (code === null || code === BACKTICK || isLineEnding(code) || (code === DOLLAR && !escaped)) {
      effects.exit('texMathData')
      return between(code)
    }
    effects.consume(code)
    tex += code < 0 ? ' ' : String.fromCharCode(code)
    escaped = !escaped && code === BACKSLASH
    return data
  }

  function close(code) {
    if (code === DOLLAR) {
      effects.consume(code)
      closingSigns += 1
      return close
    }
    const body = tex.trim()
    if (closingSigns !== signs || body === '' || matches(REFUSED_AFTER, code)) return nok(code)
    if (spaced && !isEndOfLine(code)) return nok(code)
    if (!isMathText(body) || (signs === 1 && CAPITALS_NAME.test(body))) return nok(code)
    effects.exit('texMathSign')
    effects.exit('texMath')
    return ok(code)
  }

  return (code) => {
    effects.enter('texMath')
    effects.enter('texMathSign')
    return open(code)
  }
}

// An escaped dollar sign (`\$`) is a character of the text, so a sign after it may open math.
function mayFollow(code) {
  if (code === DOLLAR) return this.events[this.events.length - 1][1].type === 'characterEscape'
  return !matches(WORD_BEFORE, code)
}

const syntax = { text: { [DOLLAR]: { name: 'texMath', tokenize: tokenizeTex, previous: mayFollow } } }

// The node becomes a `math-tex` element holding the source as written, which shows until the math can be drawn.
const fromMarkdown = {
  enter: {
    texMath(token) {
      this.enter({ type: 'texMath', children: [] }, token)
    },
  },
  exit: {
    texMath(token) {
      const source = this.sliceSerialize(token)
      const signs = source.startsWith('$$') ? 2 : 1
      this.stack[this.stack.length - 1].data = {
        hName: 'math-tex',
        hProperties: { tex: source.slice(signs, -signs).trim(), display: signs === 2 },
        hChildren: [{ type: 'text', value: source }],
      }
      this.exit(token)
    },
  },
}

export default function remarkTexSyntax() {
  const data = this.data()
  data.micromarkExtensions = [...(data.micromarkExtensions ?? []), syntax]
  data.fromMarkdownExtensions = [...(data.fromMarkdownExtensions ?? []), fromMarkdown]
}
