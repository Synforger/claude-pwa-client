// @vitest-environment jsdom
//
// 統合 transport (= unified.ts) の unit test (= 2026-07-14 電力効率工事)。
//
// 担保する不変条件:
// 1. channel 振分 (= jsonl / status / overview) + 遅参 subscriber への
//    直近 payload 再配布 (= #184 と同規約)
// 2. jsonl frame の pos で offsets が前進し、 永続化は debounce + flush 経路
// 3. 購読 sid 差替 / view / stop が control POST になる + 404 で張り直し
// 4. 接続 URL に conn / jsonl (= sid:offset) / view が乗る
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'

class FakeEventSource {
  static instances = []
  constructor(url) {
    this.url = url
    this.readyState = 0
    FakeEventSource.instances.push(this)
  }
  close() { this.readyState = 2 }
  open() {
    this.readyState = 1
    this.onopen?.()
  }
  emit(obj) { this.onmessage?.({ data: JSON.stringify(obj) }) }
}
FakeEventSource.CONNECTING = 0
FakeEventSource.OPEN = 1
FakeEventSource.CLOSED = 2

function makeStorage() {
  const m = new Map()
  return {
    getItem: k => (m.has(k) ? m.get(k) : null),
    setItem: (k, v) => m.set(k, String(v)),
    removeItem: k => m.delete(k),
    clear: () => m.clear(),
  }
}

let apiCalls
vi.mock('../../src/transport/http.ts', () => ({
  httpClient: {
    apiFetch: (...args) => {
      // 既定応答: op=jsonl は要求 sid を全部 subscribed で返す (= 検証リトライを起こさない)
      const body = args[1]?.jsonBody
      const fallback = {
        status: 200, ok: true,
        json: async () => ({ ok: true, subscribed: (body?.sids || []).map(e => e.sid) }),
      }
      const res = apiCalls.responder?.(...args) ?? fallback
      apiCalls.list.push(args)
      return Promise.resolve(res)
    },
  },
}))

// 各 test で fresh module を読み込む (= singleton の内部状態を隔離)
async function freshTransport() {
  vi.resetModules()
  return await import('../../src/transport/unified.ts')
}

beforeEach(() => {
  apiCalls = { list: [], responder: null }
  FakeEventSource.instances = []
  vi.stubGlobal('EventSource', FakeEventSource)
  vi.stubGlobal('localStorage', makeStorage())
  vi.useFakeTimers()
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('unified transport', () => {
  it('接続 URL に conn + 購読 sid:offset + view が乗る', async () => {
    localStorage.setItem('cpc_v2_jsonl_offsets', JSON.stringify({ ses_a: 123 }))
    const { unifiedTransport, unifiedJsonl } = await freshTransport()
    unifiedTransport.setActiveSid('ses_a')
    unifiedJsonl.setSubscribedSids(['ses_a'])
    const unsub = unifiedJsonl.subscribe(() => {})
    const es = FakeEventSource.instances.at(-1)
    expect(es.url).toContain('conn=')
    expect(decodeURIComponent(es.url)).toContain('jsonl=ses_a:123')
    expect(es.url).toContain('view=ses_a')
    unsub()
  })

  it('channel 振分: jsonl は handler + offsets 前進、 status は write-through', async () => {
    const { unifiedJsonl, unifiedStatusSse } = await freshTransport()
    const jsonlSeen = []
    const statusSeen = []
    const u1 = unifiedJsonl.subscribe(e => jsonlSeen.push(e))
    const u2 = unifiedStatusSse.subscribe(d => statusSeen.push(d))
    const es = FakeEventSource.instances.at(-1)
    es.open()
    es.emit({ ch: 'jsonl', pos: 777, ev: { type: 'assistant', sid: 'ses_a', uuid: 'x' } })
    es.emit({ ch: 'status', data: { ses_a: { model: 'Fable 5' } } })
    expect(jsonlSeen).toHaveLength(1)
    expect(jsonlSeen[0].uuid).toBe('x')
    expect(statusSeen.at(-1).ses_a.model).toBe('Fable 5')
    // offsets: 受信では in-memory 前進のみ (= 永続化しない、 中抜け根治)。 localStorage への
    // 永続化は flushOffsets() (= useChatStorage のメッセージ保存に結合) 明示呼びの時だけ。
    expect(localStorage.getItem('cpc_v2_jsonl_offsets')).toBeNull()
    unifiedJsonl.flushOffsets()
    expect(JSON.parse(localStorage.getItem('cpc_v2_jsonl_offsets')).ses_a).toBe(777)
    // status は従来通り受信で write-through。
    expect(JSON.parse(localStorage.getItem('cpc_last_all_status')).ses_a.model).toBe('Fable 5')
    u1(); u2()
  })

  it('遅参 subscriber に直近 payload を即再配布 (= #184 規約)', async () => {
    const { unifiedStatusSse, unifiedOverviewSse } = await freshTransport()
    const u1 = unifiedStatusSse.subscribe(() => {})
    const es = FakeEventSource.instances.at(-1)
    es.open()
    es.emit({ ch: 'status', data: { ses_a: { model: 'M' } } })
    es.emit({ ch: 'overview', data: { ses_a: { busy: true } } })
    const late = []
    const u2 = unifiedStatusSse.subscribe(d => late.push(d))
    const late2 = []
    const u3 = unifiedOverviewSse.subscribe(d => late2.push(d))
    expect(late).toHaveLength(1)
    expect(late[0].ses_a.model).toBe('M')
    expect(late2[0].ses_a.busy).toBe(true)
    u1(); u2(); u3()
  })

  it('声の申告 = 🔊 の sid と 🎙 の sid を分けて POST し、 接続のたびに言い直し、 両方消えた時も伝える', async () => {
    const { unifiedJsonl } = await freshTransport()
    const unsub = unifiedJsonl.subscribe(() => {})
    const es = FakeEventSource.instances.at(-1)
    es.open()
    const voice = () => apiCalls.list.map(args => args[1].jsonBody).filter(body => body?.op === 'voice')
    unifiedJsonl.setVoiceSids(['ses_b', 'ses_a'], [])
    unifiedJsonl.setVoiceSids(['ses_a', 'ses_b'], [])   // the same again: nothing is sent
    unifiedJsonl.setVoiceSids([], ['ses_a'])
    es.emit({ ch: 'sys', type: 'hello' })
    unifiedJsonl.setVoiceSids([], [])
    await vi.advanceTimersByTimeAsync(10)
    expect(voice()).toEqual([
      { op: 'voice', speakers: ['ses_a', 'ses_b'], mics: [] },
      { op: 'voice', speakers: [], mics: ['ses_a'] },
      { op: 'voice', speakers: [], mics: ['ses_a'] },
      { op: 'voice', speakers: [], mics: [] },
    ])
    unsub()
  })

  it('購読差替 = control POST (= offsets 同梱)、 view / stop も POST', async () => {
    localStorage.setItem('cpc_v2_jsonl_offsets', JSON.stringify({ ses_b: 55 }))
    const { unifiedTransport, unifiedJsonl, unifiedViews } = await freshTransport()
    const unsub = unifiedJsonl.subscribe(() => {})
    const es = FakeEventSource.instances.at(-1)
    es.open()
    unifiedJsonl.setSubscribedSids(['ses_b'])
    unifiedViews.setActiveSid('ses_b')
    unifiedViews.sendStopIntent('ses_b')
    await vi.advanceTimersByTimeAsync(10)
    const bodies = apiCalls.list.map(([path, opts]) => ({ path, body: opts.jsonBody }))
    expect(bodies.some(b => b.body.op === 'jsonl' && b.body.sids[0].sid === 'ses_b' && b.body.sids[0].from === 55)).toBe(true)
    expect(bodies.some(b => b.body.op === 'view' && b.body.sid === 'ses_b')).toBe(true)
    expect(bodies.some(b => b.body.op === 'stop' && b.body.sid === 'ses_b')).toBe(true)
    expect(bodies.every(b => b.path.includes('/stream/unified/'))).toBe(true)
    void unifiedTransport
    unsub()
  })

  it('the stream starts after what the history GET brought, and that position is never saved', async () => {
    localStorage.setItem('cpc_v2_jsonl_offsets', JSON.stringify({ ses_b: 55 }))
    const { unifiedTransport, unifiedJsonl } = await freshTransport()
    const unsub = unifiedJsonl.subscribe(() => {})
    FakeEventSource.instances.at(-1).open()
    unifiedJsonl.confirmHistory('ses_b', 900)
    unifiedJsonl.setSubscribedSids(['ses_b'])
    await vi.advanceTimersByTimeAsync(10)
    expect(apiCalls.list.find(([, opts]) => opts.jsonBody.op === 'jsonl')[1].jsonBody.sids).toEqual([{ sid: 'ses_b', from: 900 }])
    unifiedTransport.bumpReconnect()
    expect(decodeURIComponent(FakeEventSource.instances.at(-1).url)).toContain('jsonl=ses_b:900')
    unifiedJsonl.flushOffsets()
    expect(JSON.parse(localStorage.getItem('cpc_v2_jsonl_offsets'))).toEqual({ ses_b: 55 })
    expect(unifiedJsonl.getOffset('ses_b')).toBe(55)
    unsub()
  })

  it('the stream starts after the live frames once they are further than the history', async () => {
    const { unifiedTransport, unifiedJsonl } = await freshTransport()
    const unsub = unifiedJsonl.subscribe(() => {})
    const es = FakeEventSource.instances.at(-1)
    es.open()
    unifiedJsonl.confirmHistory('ses_b', 900)
    unifiedJsonl.setSubscribedSids(['ses_b'])
    es.emit({ ch: 'jsonl', pos: 1200, ev: { sid: 'ses_b', type: 'assistant' } })
    unifiedTransport.bumpReconnect()
    expect(decodeURIComponent(FakeEventSource.instances.at(-1).url)).toContain('jsonl=ses_b:1200')
    expect(unifiedJsonl.getConfirmed('ses_b')).toBe(900)   // a frame confirms nothing
    unsub()
  })

  it('resetOffset forgets what was confirmed too', async () => {
    const { unifiedJsonl } = await freshTransport()
    unifiedJsonl.confirmHistory('ses_b', 900)
    unifiedJsonl.resetOffset('ses_b')
    expect(unifiedJsonl.getConfirmed('ses_b')).toBeNull()
  })

  it('control 404 (= backend 再起動で conn 消失) で張り直す', async () => {
    const { unifiedJsonl, unifiedViews } = await freshTransport()
    const unsub = unifiedJsonl.subscribe(() => {})
    const es1 = FakeEventSource.instances.at(-1)
    es1.open()
    apiCalls.responder = () => ({ status: 404 })
    unifiedViews.setActiveSid('ses_a')
    await vi.advanceTimersByTimeAsync(10)
    // 旧 ES が閉じられ、 新しい ES が張られている
    expect(es1.readyState).toBe(2)
    expect(FakeEventSource.instances.length).toBeGreaterThan(1)
    unsub()
  })

  it('hello frame で desired state (= jsonl / view) を全部再主張する', async () => {
    const { unifiedTransport, unifiedJsonl } = await freshTransport()
    unifiedTransport.setActiveSid('ses_a')
    const u1 = unifiedJsonl.subscribe(() => {})
    const es = FakeEventSource.instances.at(-1)
    es.open()
    es.emit({ ch: 'sys', type: 'hello', conn: 'c' })
    await vi.advanceTimersByTimeAsync(10)
    const ops = apiCalls.list.map(([, opts]) => opts.jsonBody.op)
    expect(ops).toContain('view')
    u1()
  })

  it('接続確立前の setSubscribedSids は hello 再主張で購読が成立する (= 2026-07-15 レース根治)', async () => {
    const { unifiedJsonl } = await freshTransport()
    // 接続を起こす (= 購読ゼロで URL 構築)
    const u1 = unifiedJsonl.subscribe(() => {})
    const es = FakeEventSource.instances.at(-1)
    expect(es.url).not.toContain('jsonl=')
    // open 前 (= connecting 中) に購読宣言 → control は打てない
    unifiedJsonl.setSubscribedSids(['ses_a'])
    expect(apiCalls.list).toHaveLength(0)
    // open + hello → jsonl 購読が control で再主張される
    es.open()
    es.emit({ ch: 'sys', type: 'hello', conn: 'c' })
    await vi.advanceTimersByTimeAsync(10)
    const jsonlOps = apiCalls.list.filter(([, o]) => o.jsonBody.op === 'jsonl')
    expect(jsonlOps).toHaveLength(1)
    expect(jsonlOps[0][1].jsonBody.sids[0].sid).toBe('ses_a')
    u1()
  })

  it('offset は単調にのみ前進する (= 古い pos の後着 frame で巻き戻さない)', async () => {
    const { unifiedJsonl } = await freshTransport()
    const u1 = unifiedJsonl.subscribe(() => {})
    const es = FakeEventSource.instances.at(-1)
    es.open()
    es.emit({ ch: 'jsonl', pos: 500, ev: { type: 'assistant', sid: 'ses_a', uuid: 'a' } })
    es.emit({ ch: 'jsonl', pos: 300, ev: { type: 'assistant', sid: 'ses_a', uuid: 'b' } })
    // in-memory の単調前進 (= 古い pos で巻き戻さない) を flush 後の永続値で確認。
    unifiedJsonl.flushOffsets()
    expect(JSON.parse(localStorage.getItem('cpc_v2_jsonl_offsets')).ses_a).toBe(500)
    u1()
  })

  it('getOffset は offset が無い sid に null を返し、 有れば整数で返す (= 履歴 GET の since は無ければ付けない)', async () => {
    localStorage.setItem('cpc_v2_jsonl_offsets', JSON.stringify({ ses_a: 123 }))
    const { unifiedJsonl } = await freshTransport()
    expect(unifiedJsonl.getOffset('ses_none')).toBeNull()
    expect(unifiedJsonl.getOffset('ses_a')).toBe(123)
    unifiedJsonl.advanceOffset('ses_none', 0)
    expect(unifiedJsonl.getOffset('ses_none')).toBe(0)
  })

  it('jsonl の frame の pos は event に載って handler に届く (= 画面がメッセージの位置を持つ)', async () => {
    const { unifiedJsonl } = await freshTransport()
    const seen = []
    const u1 = unifiedJsonl.subscribe(e => seen.push(e))
    const es = FakeEventSource.instances.at(-1)
    es.open()
    es.emit({ ch: 'jsonl', pos: 640, ev: { type: 'assistant', sid: 'ses_a', uuid: 'a' } })
    expect(seen).toEqual([{ type: 'assistant', sid: 'ses_a', uuid: 'a', pos: 640 }])
    u1()
  })

  it('history_refetch の印は handler に届き、 pos が無いので offset を動かさない', async () => {
    const { unifiedJsonl } = await freshTransport()
    const seen = []
    const u1 = unifiedJsonl.subscribe(e => seen.push(e))
    const es = FakeEventSource.instances.at(-1)
    es.open()
    es.emit({ ch: 'jsonl', pos: null, ev: { type: 'history_refetch', sid: 'ses_a', corr_id: 'c' } })
    expect(seen).toEqual([{ type: 'history_refetch', sid: 'ses_a', corr_id: 'c' }])
    expect(unifiedJsonl.getOffset('ses_a')).toBeNull()
    u1()
  })

  it('suspendView は view null を keepalive で送り、 desired は保持 → hello 再主張で復元', async () => {
    const { unifiedTransport, unifiedJsonl } = await freshTransport()
    unifiedTransport.setActiveSid('ses_a')
    const u1 = unifiedJsonl.subscribe(() => {})
    const es = FakeEventSource.instances.at(-1)
    es.open()
    apiCalls.list.length = 0
    unifiedTransport.suspendView()
    await vi.advanceTimersByTimeAsync(10)
    const viewCalls = apiCalls.list.filter(([, o]) => o.jsonBody.op === 'view')
    expect(viewCalls).toHaveLength(1)
    expect(viewCalls[0][1].jsonBody.sid).toBe(null)
    expect(viewCalls[0][1].keepalive).toBe(true)
    // fg 復帰相当: hello 再主張で desired の view が復元される
    apiCalls.list.length = 0
    es.emit({ ch: 'sys', type: 'hello', conn: 'c' })
    await vi.advanceTimersByTimeAsync(10)
    const restored = apiCalls.list.filter(([, o]) => o.jsonBody.op === 'view')
    expect(restored).toHaveLength(1)
    expect(restored[0][1].jsonBody.sid).toBe('ses_a')
    u1()
  })

  it('stop は失敗時に再送する (= 旧 WS の TCP 保証の代替)', async () => {
    const { unifiedViews, unifiedJsonl } = await freshTransport()
    const keep = unifiedJsonl.subscribe(() => {})
    FakeEventSource.instances.at(-1).open()
    let failures = 2
    apiCalls.responder = () => {
      if (failures > 0) { failures -= 1; return { status: 500, ok: false } }
      return { status: 200, ok: true }
    }
    unifiedViews.sendStopIntent('ses_a')
    await vi.advanceTimersByTimeAsync(2000)
    const stops = apiCalls.list.filter(([, o]) => o.jsonBody.op === 'stop')
    expect(stops.length).toBe(3)  // 初回 + 再送 2 回 (= 3 回目で成功)
    keep()
  })

  it('購読が応答で不成立なら再送する (= 新規タブ登録レースの吸収)', async () => {
    const { unifiedJsonl } = await freshTransport()
    const u1 = unifiedJsonl.subscribe(() => {})
    const es = FakeEventSource.instances.at(-1)
    es.open()
    let first = true
    apiCalls.responder = (_path, opts) => {
      if (opts.jsonBody.op !== 'jsonl') return undefined
      const subscribed = first ? [] : opts.jsonBody.sids.map(e => e.sid)
      first = false
      return { status: 200, ok: true, json: async () => ({ ok: true, subscribed }) }
    }
    unifiedJsonl.setSubscribedSids(['ses_new'])
    await vi.advanceTimersByTimeAsync(3000)
    const jsonlOps = apiCalls.list.filter(([, o]) => o.jsonBody.op === 'jsonl')
    expect(jsonlOps.length).toBe(2)  // 初回 (= 不成立) + 再送 (= 成立)
    u1()
  })
})
