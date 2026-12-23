// 入力欄の声のボタン 2 つ。 声を持つ agent のタブに出る (= 入力だけの聞き取りが動いている間は、 どのタブにも 🎙 が出る)。 2 つは別々に入 / 切でき、 どちらかが入っている間は
// 会話がつながる (= 両方切ると、 普段の文字のチャットに戻る)。 声で言った文には `[voice]`、 🔊 の間に送った文には `[aloud]` の印が付く。
//
//   🔊 / 🔇 (= 外側): agent の返事を声で鳴らすか。 これだけで始めるとマイクは取らない
//   🎙 (= 内側):      マイクを開く / 閉じる。 その agent が声を聞き取る時だけ出る。 開いている間は話すだけで送られる。
//                    これだけで始めると、 声の入力だけで返事は声にしない会話になる (= 文字と app の小窓で読む)。
//                    長押しで「会話」 と「入力だけ」 (= 話した文を入力欄に足す。 送るのは人) を選ぶ。 短く押すと最後に
//                    選んだ方。 返事を声にできないタブは、 いつも「入力だけ」 で 🔊 は出ない
//
// 🔊 にできるのは 1 つのタブだけで、 別のタブを見ている間も、 そのタブの会話は続く (= 返事を鳴らし、 話した文は
// そのタブへ送る)。 別のタブで 🔊 にすると、 前のタブの会話は閉じる。
//
// 色と動きで今を見せる: 🔊 は鳴らせる (= 青の枠) / 鳴っている (= 青の枠が脈打つ) / 声の engine を起こしている
// (= 薄い点滅。 起き切るまで。 起こせなければ赤の枠と理由)。 🎙 は聞いている (= 緑の枠) /
// 人が話している (= 枠が脈打つ) / 言い終えを見ている・文字にしている (= 薄い点滅) / 閉じている (= 斜線)。
// 失敗の理由はボタンの上に出る。

import { useEffect, useSyncExternalStore } from 'react'
import { subscribe, getSnapshot } from '../../state/voice.js'
import { subscribe as onInput, getSnapshot as inputOf } from '../../state/voiceInput.js'
import { subscribe as onMicMode, getSnapshot as micModeOf, MIC_MODES } from '../../state/micMode.js'
import { useT } from '../../i18n/t.js'
import { subscribe as onVolume, getSnapshot as volumeOf, VOLUME_MAX } from '../../state/voiceVolume.js'
import { toggleVoice, refreshVoiceAvailable, changeVolume } from './voice.js'
import { pressMic } from './micPress.js'
import { useHoldMenu } from './useHoldMenu.js'
import { watchEngine } from './engineWatch.js'
import './VoiceButtons.css'

// 🔊 の今。 切 > 声の engine を起こしている (= 起き切るまで) > 鳴っている > 入
export function speakerState({ speaking, replying, engine }) {
  if (!speaking) return 'off'
  if (engine === 'asleep' || engine === 'waking') return 'waking'
  return replying ? 'replying' : 'on'
}

export default function VoiceButtons({ sid }) {
  const voice = useSyncExternalStore(subscribe, getSnapshot)
  const input = useSyncExternalStore(onInput, inputOf)
  const { mode } = useSyncExternalStore(onMicMode, micModeOf)
  const { volume } = useSyncExternalStore(onVolume, volumeOf)
  const t = useT()
  const available = !!(sid && voice.available[sid])
  const listens = available && !!voice.listen[sid]
  const speaks = available && !voice.listenOnly[sid]
  const {
    open: sliderOpen, close: closeSlider, boxRef: sliderRef, buttonRef: speakerRef, handlers: speakerHandlers,
  } = useHoldMenu({ onPress: () => toggleVoice(sid) })
  const {
    open: modesOpen, close: closeModes, boxRef: modesRef, buttonRef: micRef, handlers: micHandlers,
  } = useHoldMenu({ onPress: () => pressMic(sid), holds: listens && speaks })

  useEffect(() => { if (sid) refreshVoiceAvailable(sid) }, [sid])

  const speaking = !!(speaks && voice.on[sid] && !voice.quiet[sid])
  // 🔊 が入っている間だけ、 使う時だけ起こす engine の今を読み直す (= 切った時・タブが替わった時・外れた時に止める)
  useEffect(() => (speaking ? watchEngine(sid) : undefined), [sid, speaking])

  const inputOn = input.phase !== null
  if (!available && !inputOn && !input.reason) return null
  const engine = (sid && voice.engine[sid]) || null
  const voiceState = speakerState({ speaking, replying: !!(sid && voice.speaking[sid]), engine })
  // マイクが開いているかは、 会話の今 (= phase) か、 入力だけの聞き取りの段が在るかで決まる
  const micState = (sid && voice.phase[sid]) || input.phase || 'muted'
  // このタブの声の失敗 (= 鳴らせなかった理由。 無ければ engine を起こせなかった事)。 🔊 の赤い枠はこれだけで付ける
  const failure = available ? voice.error[sid] || (speaking && engine === 'failed' ? t('chat.voice_engine_failed') : '') : ''
  // ボタンの上の 1 行は、 入力だけの知らせ (= 画面全体の物) が先
  const line = input.reason || failure
  const typesOnly = listens && (!speaks || mode === 'input')
  return (
    <span className="voice-buttons">
      {(listens || inputOn) && (
        <button
          type="button"
          className={`voice-mic ${micState}`}
          ref={micRef}
          {...micHandlers}
          aria-pressed={micState !== 'muted'}
          aria-label={t('chat.mic_label')}
          title={t(micState === 'muted' && typesOnly ? 'chat.mic_muted_input' : `chat.mic_${micState}`)}
          data-testid="chat-mic-button"
          data-state={micState}
        >
          🎙
        </button>
      )}
      {speaks && (
        <button
          type="button"
          className={`voice-toggle ${voiceState}${failure ? ' failed' : ''}`}
          ref={speakerRef}
          {...speakerHandlers}
          aria-pressed={speaking}
          aria-label={t('chat.voice_label')}
          title={t(`chat.voice_${voiceState}`)}
          data-testid="chat-voice-button"
          data-state={voiceState}
        >
          {speaking ? '🔊' : '🔇'}
        </button>
      )}
      {modesOpen && (
        <span
          className="voice-volume voice-mic-modes"
          role="menu"
          aria-label={t('chat.mic_modes')}
          data-testid="voice-mic-modes"
          ref={modesRef}
        >
          {MIC_MODES.map((way) => (
            <button
              key={way}
              type="button"
              role="menuitemradio"
              aria-checked={mode === way}
              data-testid={`voice-mic-mode-${way}`}
              onClick={() => { closeModes(); pressMic(sid, way) }}
            >
              <span className="voice-mic-check" aria-hidden="true">{mode === way ? '✓' : ''}</span>
              {t(`chat.mic_mode_${way}`)}
            </button>
          ))}
        </span>
      )}
      {sliderOpen && (
        <span className="voice-volume" data-testid="voice-volume" ref={sliderRef}>
          <input
            type="range"
            min={0}
            max={VOLUME_MAX * 100}
            step={5}
            value={Math.round(volume * 100)}
            onChange={(e) => changeVolume(sid, Number(e.target.value) / 100)}
            aria-label={t('chat.voice_volume')}
          />
          <span className="voice-volume-value">{Math.round(volume * 100)}%</span>
          <button type="button" onClick={closeSlider} aria-label={t('chat.voice_volume_close')}>✕</button>
        </span>
      )}
      {line && <span className="voice-error" role="alert" data-testid="voice-error">{line}</span>}
    </span>
  )
}
