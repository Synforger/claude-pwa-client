// 人の文の頭に付く 2 つの印: `[voice]` = 声で入れた文、 `[aloud]` = そのタブの返事が読み上げられる。
//
// エージェントには、 画面の 🔊 や 🎙 が入っているかは見えない。 印が付いた文なら、 誤変換がある前提で読み、 返事を
// 声に向いた形 (= 短く・表や path を文に混ぜない) へ切り替えられる。 印は backend が送信の口で付け (= `[voice]` は
// 送る側が声で入れたと言った文、 `[aloud]` は返事の声が点いている間。 backend/speech/speech.py の mark_voice_input)、
// 記録にもそのまま残る。 吹き出しの表示からは外す (= 言い方の印と同じ扱い)。

export const VOICE_INPUT_MARK = '[voice]'
export const ALOUD_MARK = '[aloud]'

const MARKED = /^(?:(?:\[voice\]|\[aloud\])[ \t]*)+/

// 表示する文から、 頭の印をどの順でも全部外す (= 記録の文は変えない)。
export function hideVoiceInputMark(text) {
  if (typeof text !== 'string') return text
  return text.replace(MARKED, '')
}
