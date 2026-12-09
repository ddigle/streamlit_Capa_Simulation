// Purpose: 쓰는 동안 로그인 늘리기(장부 D1)가 지금 툴바 스크립트(sso_refresh)와 같은 판정 · 같은 요청 · 같은 차례로 도는지 본다.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SESSION } from '../text/gen/session.ts'
import { MODULE_INPUT_EVENT } from './moduleEvents.ts'
import { countsAsUse, nextRefreshAt, refreshDue, refreshWanted, startSsoRefresh } from './ssoRefresh.ts'

const G = SESSION.times.refreshGapMs
const R = SESSION.times.retryGapMs
const S = SESSION.times.staleSendMs

afterEach(() => {
  document.body.innerHTML = ''
})

describe('판정(<sso-refresh-rule> — tests/test_sso_refresh.py 와 같은 갈래)', () => {
  it('사람이 낸 입력만 · 로그아웃 링크 위는 빼고 센다', () => {
    expect([
      countsAsUse(true, false),
      countsAsUse(false, false),
      countsAsUse(true, true),
      countsAsUse(undefined, false),
      countsAsUse('true', false),
    ]).toEqual([true, false, false, false, false])
  })

  it('보낼 때', () => {
    const T = 1_000_000
    expect([
      refreshDue(null, null, T, G, S),
      refreshDue(null, T - 10_000, T, G, S),
      refreshDue(null, T - S - 1000, T, G, S),
      refreshDue(T + 1000, null, T, G, S),
      refreshDue(T, null, T, G, S),
      refreshDue(T - 1, null, T, G, S),
      refreshDue(T + G + 1, null, T, G, S),
      refreshDue(T + G, null, T, G, S),
      refreshDue(null, T + 5000, T, G, S),
    ]).toEqual([true, false, true, false, true, true, true, false, true])
  })

  it('다음 차례 — 2xx · 4xx 는 5분, 닿지 못함 · 5xx 는 30초', () => {
    expect([204, 200, 400, 401, 403, 405, 0, 500, 503].map((status) => nextRefreshAt(status, 0, G, R))).toEqual([G, G, G, G, G, G, R, R, R])
  })

  it('통합인증 켜짐에서만 건다', () => {
    expect(refreshWanted({ sso: 'on' })).toBe(true)
    expect(refreshWanted({ sso: 'off' })).toBe(false)
    expect(refreshWanted(undefined)).toBe(false)
  })
})

/** 사람이 낸 입력 — 시험 문서에서는 isTrusted 를 참으로 덮는다. */
function use(target: EventTarget, name = 'pointerdown', trusted = true): void {
  const event = new Event(name, { bubbles: true })
  Object.defineProperty(event, 'isTrusted', { value: trusted })
  target.dispatchEvent(event)
}

describe('요청', () => {
  it('첫 입력이 같은 출처 POST 를 지금 꼴로 보내고, 답 뒤 5분 안의 입력은 보내지 않는다', async () => {
    let clock = 1_000_000
    const fetcher = vi.fn<typeof fetch>(async () => new Response(null, { status: 204 }))
    const stop = startSsoRefresh({ fetcher, now: () => clock })
    use(document.body)
    expect(fetcher).toHaveBeenCalledTimes(1)
    const [url, init] = fetcher.mock.calls[0] ?? []
    expect(url).toBe(SESSION.paths.refresh)
    expect(init).toMatchObject({
      method: 'POST',
      credentials: 'same-origin',
      cache: 'no-store',
      redirect: 'error',
      headers: { [SESSION.headers.refresh]: SESSION.headers.refreshValue },
    })
    await Promise.resolve()
    await Promise.resolve()
    clock += G - 1
    use(document.body, 'keydown')
    expect(fetcher).toHaveBeenCalledTimes(1)
    clock += 1
    use(document.body, 'wheel')
    expect(fetcher).toHaveBeenCalledTimes(2)
    stop()
  })

  it('사람이 아닌 입력 · 로그아웃 링크 위 입력 · 뗀 뒤의 입력은 세지 않는다', () => {
    const fetcher = vi.fn<typeof fetch>(async () => new Response(null, { status: 204 }))
    const stop = startSsoRefresh({ fetcher })
    use(document.body, 'pointerdown', false)
    const link = document.createElement('a')
    link.href = `${SESSION.paths.logout}?next=%2Fvoc`
    document.body.append(link)
    use(link)
    expect(fetcher).not.toHaveBeenCalled()
    stop()
    use(document.body)
    expect(fetcher).not.toHaveBeenCalled()
  })

  it('닿지 못하면 30초 뒤 다시 보낸다', async () => {
    let clock = 0
    const fetcher = vi.fn<typeof fetch>(async () => {
      throw new TypeError('Failed to fetch')
    })
    const stop = startSsoRefresh({ fetcher, now: () => clock })
    use(document.body)
    await Promise.resolve()
    await Promise.resolve()
    clock += R - 1
    use(document.body)
    expect(fetcher).toHaveBeenCalledTimes(1)
    clock += 1
    use(document.body)
    expect(fetcher).toHaveBeenCalledTimes(2)
    stop()
  })
})

describe('모듈 창 입력(장부 I1)', () => {
  it('창 조각이 알린 입력도 사람 입력으로 세어 늘리기를 보낸다', async () => {
    const sent: string[] = []
    const fetcher = ((input: RequestInfo | URL) => {
      sent.push(String(input))
      return Promise.resolve(new Response(null, { status: 204 }))
    }) as typeof fetch
    const stop = startSsoRefresh({ fetcher, now: () => 1_000_000 })
    try {
      window.dispatchEvent(new CustomEvent(MODULE_INPUT_EVENT, { detail: { module: 'demo' } }))
      expect(sent).toHaveLength(1)
      // 보낸 뒤 답을 기다리는 동안은 다시 보내지 않는다(같은 차례 판정).
      window.dispatchEvent(new CustomEvent(MODULE_INPUT_EVENT, { detail: { module: 'demo' } }))
      expect(sent).toHaveLength(1)
    } finally {
      stop()
    }
    window.dispatchEvent(new CustomEvent(MODULE_INPUT_EVENT, { detail: { module: 'demo' } }))
    expect(sent).toHaveLength(1)
  })
})
