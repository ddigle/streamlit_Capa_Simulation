// Purpose: 모듈 창 운영 꼴(장부 I1) — 창 안 사람 입력을 바깥 연장 판정에 알리고, 창 연결 끊김 · 다시 붙음 · 오류 창을 바깥 띠에 넘기는지 본다.
import { afterEach, describe, expect, it } from 'vitest'
import {
  FrameDriver,
  INPUT_FORWARD_GAP_MS,
  MODULE_CONNECTION_EVENT,
  MODULE_INPUT_EVENT,
  type ModuleConnectionDetail,
} from './ModuleWindows.tsx'

const listeners: Array<[string, EventListener]> = []

function heard<T>(name: string): T[] {
  const got: T[] = []
  const listener = ((event: CustomEvent<T>) => got.push(event.detail)) as unknown as EventListener
  window.addEventListener(name, listener)
  listeners.push([name, listener])
  return got
}

afterEach(() => {
  for (const [name, listener] of listeners.splice(0)) window.removeEventListener(name, listener)
})

/** 창 하나(가짜 — 창 문서는 따로 지은 문서)와 그 창을 모는 것. 시각 · 사람 입력 판정은 바꿔 끼운다. */
function driven(module = 'demo_ok') {
  const doc = document.implementation.createHTMLDocument('guest')
  const guest = { postMessage: () => {} }
  const frame = { contentWindow: guest, contentDocument: doc } as unknown as HTMLIFrameElement
  const driver = new FrameDriver('mod-demo_ok-main')
  driver.frame = frame
  driver.module = module
  driver.visible = true
  let clock = 10_000
  driver.now = () => clock
  driver.trusted = (event) => !(event as Event & { fake?: boolean }).fake
  const tick = (ms: number) => {
    clock += ms
  }
  const say = (data: unknown) =>
    driver.receive({ data, source: guest, origin: window.location.origin } as unknown as MessageEvent)
  return { doc, driver, tick, say }
}

describe('창 안 입력도 로그인 연장에 센다', () => {
  it('창 문서의 사람 입력(누름 · 키 · 굴림 · 닿음)을 이 문서에 모듈 id 와 함께 알린다 — 잦은 입력은 1초에 한 번', () => {
    const got = heard<{ module: string }>(MODULE_INPUT_EVENT)
    const { doc, driver, tick } = driven()
    driver.watch()

    doc.body.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    doc.body.dispatchEvent(new Event('wheel', { bubbles: true }))
    tick(INPUT_FORWARD_GAP_MS)
    doc.body.dispatchEvent(new Event('keydown', { bubbles: true }))
    tick(INPUT_FORWARD_GAP_MS)
    doc.body.dispatchEvent(new Event('touchstart', { bubbles: true }))

    expect(got).toEqual([{ module: 'demo_ok' }, { module: 'demo_ok' }, { module: 'demo_ok' }])
  })

  it('사람 입력이 아닌 것(스크립트가 낸 사건) · 다른 사건(mousemove)은 세지 않는다', () => {
    const got = heard<{ module: string }>(MODULE_INPUT_EVENT)
    const { doc, driver } = driven()
    driver.watch()

    const fake = Object.assign(new Event('keydown', { bubbles: true }), { fake: true })
    doc.body.dispatchEvent(fake)
    doc.body.dispatchEvent(new Event('mousemove', { bubbles: true }))

    expect(got).toEqual([])
  })

  it('창을 놓으면(stop) 그 문서의 입력은 더 듣지 않는다 — 창이 다시 읽히면 새 문서만 듣는다', () => {
    const got = heard<{ module: string }>(MODULE_INPUT_EVENT)
    const { doc, driver, tick } = driven()
    driver.watch()
    driver.stop()
    doc.body.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    expect(got).toEqual([])

    const next = document.implementation.createHTMLDocument('guest-again')
    driver.frame = { contentWindow: { postMessage: () => {} }, contentDocument: next } as unknown as HTMLIFrameElement
    driver.watch()
    tick(INPUT_FORWARD_GAP_MS)
    doc.body.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    next.body.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    expect(got).toEqual([{ module: 'demo_ok' }])
  })
})

describe('띠는 바깥 틀 하나 — 창 연결 · 오류 창은 바깥 띠에 넘긴다', () => {
  it('처음 붙음은 알리지 않고, 끊김(다시 붙는 중) → 다시 붙음을 차례로 알린다', () => {
    const got = heard<ModuleConnectionDetail>(MODULE_CONNECTION_EVENT)
    const { say } = driven('demo_keys')

    say({ type: 'WEBSOCKET_CONNECTED' })
    say({ type: 'WEBSOCKET_DISCONNECTED', attemptingToReconnect: true })
    say({ type: 'WEBSOCKET_CONNECTED' })
    say({ type: 'WEBSOCKET_CONNECTED' })

    expect(got).toEqual([
      { module: 'demo_keys', state: 'lost', retrying: true },
      { module: 'demo_keys', state: 'back' },
    ])
  })

  it('다시 붙기를 그만둔 끊김과 창 안 Streamlit 이 띄우려던 오류 창(제목 · 글)을 넘긴다', () => {
    const got = heard<ModuleConnectionDetail>(MODULE_CONNECTION_EVENT)
    const { say } = driven()

    say({ type: 'WEBSOCKET_DISCONNECTED', attemptingToReconnect: false })
    say({ type: 'CLIENT_ERROR_DIALOG', error: 'Connection error', message: 'Is Streamlit still running?' })

    expect(got).toEqual([
      { module: 'demo_ok', state: 'lost', retrying: false },
      { module: 'demo_ok', state: 'error', error: 'Connection error', message: 'Is Streamlit still running?' },
    ])
  })

  it('다른 창 · 다른 출처의 메시지는 넘기지 않는다', () => {
    const got = heard<ModuleConnectionDetail>(MODULE_CONNECTION_EVENT)
    const { driver } = driven()

    driver.receive({ data: { type: 'WEBSOCKET_DISCONNECTED' }, source: {}, origin: window.location.origin } as unknown as MessageEvent)
    driver.receive({
      data: { type: 'CLIENT_ERROR_DIALOG', error: 'x', message: 'y' },
      source: driver.frame?.contentWindow,
      origin: 'https://elsewhere.example.invalid',
    } as unknown as MessageEvent)

    expect(got).toEqual([])
  })
})
