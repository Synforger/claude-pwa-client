// features/voice 配線 entry。
//
// 声 (= agent と声で話す)。 入力欄の声のボタン (= VoiceButtons) は ChatInput が置き、 届いた event は
// チャットの受け口が observeVoiceEvent へ渡す。 吹き出しは、 言い方の印を hideMarks で表示から外す。
// 声で入れた文と、 返事が読み上げられる間の文には backend が印を付け、 吹き出しは hideVoiceInputMark で表示から外す。
// overlay も registry への登録も持たない。

export {
  observeVoiceEvent, setVoiceSender, subscribeVoice, voiceOnSids, voiceSpeakerSids, voiceMicSids, adoptAppCall,
} from './voice.js'
export { hideMarks } from './marks.js'
export { hideVoiceInputMark } from './inputMark.js'
export { useVoiceMarks } from './useVoiceMarks.js'
