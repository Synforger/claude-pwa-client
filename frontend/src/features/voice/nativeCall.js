// iPhone の app (= repo の shell/) の中の会話: マイクと声を app が持ち、 backend の電話の口と WebRTC でつなぐ。
//
// 画面 (= WKWebView) は裏に回るとマイクも音も JavaScript も止まる。 app の native の部品 (= BackgroundVoice) は
// 裏でも動き続けるので、 会話をオンにしている間は、 声の区間・言い終えの判定・聞き取り・タブへの送信・返事の声を、
// 全部 backend の中の会話 (= backend/voice_call/) に任せる。 ブラウザで開いた画面には BackgroundVoice が無く、
// ここは使わない (= 画面の中で判定する会話のまま)。

import { API_BASE } from '../../_common/constants.js'
import { serverNameOf } from '../session-drawer/appServers.js'

// app の中なら BackgroundVoice の口、 ブラウザなら null。
export function nativeVoice() {
  const cap = typeof window !== 'undefined' ? window.Capacitor : null
  return cap?.isNativePlatform?.() ? cap.Plugins?.BackgroundVoice || null : null
}

// そのタブの電話の口の URL (= app の native の部品は、 画面の origin を知らないので絶対 URL で渡す)。 volume は
// その端末の声の大きさの倍率 (= backend の会話が声に掛ける)。 speech が false なら、 返事を声にしない会話で始める。
export function callUrl(sid, volume = 1, speech = true) {
  const url = new URL(`${API_BASE}/sessions/${encodeURIComponent(sid)}/voice/call`, window.location.href)
  url.searchParams.set('volume', String(volume))
  if (!speech) url.searchParams.set('speech', '0')
  return url.href
}

// 電話の口の URL から、 そのタブの id を取り出す (= callUrl の逆。 形が違えば null)
function callSid(url) {
  const found = /\/sessions\/([^/]+)\/voice\/call(?:\?|$)/.exec(typeof url === 'string' ? url : '')
  return found ? decodeURIComponent(found[1]) : null
}

// The app keeps a call while it moves to another backend (plugin Servers), so the call it holds can belong to a
// backend other than the one this screen was loaded from. Such a call is never taken as this screen's own.
function isOfThisScreen(url, sid) {
  return new URL(url).host === new URL(callUrl(sid)).host
}

// app の会話を 1 本だけ持つ (= app の部品も backend の会話も、 1 本ずつ)。
//   onState(sid, state, message, { fatal })   connecting / connected / disconnected / error (= fatal: 通話が続けられ
//                                             ない error か。 app が言わなければ undefined)
//   onMic(sid, on)                            小窓 (= PiP) の再生 / 停止で、 app がマイクを入れた / 切った
export function createNativeCall({ plugin, onState, onMic = () => {} }) {
  let current = null
  // whether the app has been asked for the call of `current` (until then nothing done here may reach the app: it
  // would act on the call of another backend)
  let placed = false
  let starts = 0
  let listening = false
  const listen = () => {
    if (listening) return
    listening = true
    plugin.addListener('state', ({ state, message, fatal } = {}) => {
      if (current && placed) onState(current, state, message, { fatal })
    })
    plugin.addListener('mic', ({ on } = {}) => {
      if (current && placed && typeof on === 'boolean') onMic(current, on)
    })
  }
  // the call the app holds, read from status() ({} when there is none or the app cannot say)
  const held = async () => {
    if (typeof plugin.status !== 'function') return {}
    return (await plugin.status().catch(() => null)) || {}
  }
  // the call of another backend the app holds: { name (of its server), mic }, else null
  const elsewhere = async () => {
    const { url, mic } = await held()
    const sid = callSid(url)
    if (!sid || isOfThisScreen(url, sid)) return null
    return { name: await serverNameOf(url), mic: mic !== false }
  }
  return {
    elsewhere,
    has: (sid) => current === sid,
    // 古い版の app は、 声の入 / 切と小窓で表示の口を持たない (= 呼ぶと「関数ではない」 で落ちる)
    get canSetSpeech() { return typeof plugin.setSpeech === 'function' },
    get canShowPicture() { return typeof plugin.showPicture === 'function' },
    // app が持っている通話 (= 画面が読み込み直されても、 app は通話を持ち続ける)。 そのタブを今の通話として引き取り、
    // { sid, mic, speech } を返す (= 通話していない / 古い版の app なら null)
    async adopt() {
      const { url, mic, speech } = await held()
      const sid = callSid(url)
      if (!sid || !isOfThisScreen(url, sid)) return null
      listen()
      current = sid
      placed = true
      return { sid, mic: mic !== false, speech: speech !== false }
    },
    // options() gives { mic, volume, speech } at the moment the app is asked. The app cuts the call it holds before it
    // starts one, so a call of another backend is looked for first; then nothing starts and it is returned
    // ({ name, mic }). Otherwise null.
    async start(sid, options) {
      listen()
      current = sid
      placed = false
      starts += 1
      const mine = starts
      const other = await elsewhere()
      // closed or replaced while looking
      if (mine !== starts || current !== sid) return null
      if (other) {
        current = null
        return other
      }
      placed = true
      const { mic, volume = 1, speech = true } = options()
      await plugin.start({ url: callUrl(sid, volume, speech), mic })
      return null
    },
    async setSpeech(sid, on) {
      if (current === sid && placed) await plugin.setSpeech({ on })
    },
    async showPicture(sid) {
      if (current === sid && placed) await plugin.showPicture()
    },
    async setMic(sid, on) {
      if (current === sid && placed) await plugin.setMic({ on })
    },
    // 声の大きさを app にも覚えさせる (= 端末の操作のために通話を外した後、 同じ大きさで掛け直す。 古い版の app は
    // この口を持たないので呼ばない)
    async setVolume(sid, volume) {
      if (current === sid && placed && typeof plugin.setVolume === 'function') await plugin.setVolume({ volume })
    },
    async stop(sid) {
      if (current !== sid) return
      current = null
      if (placed) await plugin.stop()
    },
  }
}
