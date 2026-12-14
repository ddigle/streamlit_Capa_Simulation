// Purpose: 시험 — 게임 창 입력 다리: 창 문서의 F8 · Esc · 누름만 바깥 문서에 다시 내고(다른 키는 넘기지 않음), 창 문서가 다시 읽히면 새 문서를 들으며, 걷으면 멈춘다 · 초점 돌리기.
import { describe, expect, it, vi } from 'vitest'
import { focusFrame, forwardFrameInput } from './frameInput.ts'

/** 창 요소 가짜 — 바깥 문서는 이 시험 문서, 창 문서는 따로 지은 문서(load 로 갈아 끼운다). */
function fakeFrame() {
  const target = new EventTarget()
  const frame = Object.assign(target, {
    ownerDocument: document,
    contentDocument: document.implementation.createHTMLDocument('village'),
  })
  return frame as unknown as HTMLIFrameElement & { contentDocument: Document }
}

/** 바깥 문서가 받는 키 · 누름(바깥 틀의 F8 은 창에서, 판 닫기는 문서에서 듣는다 — 문서에 낸 사건은 창까지 오른다). */
function listen() {
  const keys: string[] = []
  let downs = 0
  const onKey = (event: KeyboardEvent) => {
    if (event.target === document) keys.push(event.key)
  }
  const onDown = (event: Event) => {
    if (event.target === document) downs += 1
  }
  document.addEventListener('keydown', onKey, true)
  document.addEventListener('pointerdown', onDown, true)
  return {
    keys,
    downs: () => downs,
    stop: () => {
      document.removeEventListener('keydown', onKey, true)
      document.removeEventListener('pointerdown', onDown, true)
    },
  }
}

function press(doc: Document, key: string) {
  doc.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }))
}

describe('게임 창 입력 다리', () => {
  it('F8 · Esc · 누름만 바깥 문서에 다시 낸다', () => {
    const frame = fakeFrame()
    const heard = listen()
    const stop = forwardFrameInput(frame)
    try {
      for (const key of ['F8', 'Escape', 'ArrowRight', 'Enter']) press(frame.contentDocument, key)
      frame.contentDocument.body.dispatchEvent(new MouseEvent('pointerdown', { bubbles: true }))
    } finally {
      stop()
      heard.stop()
    }
    expect(heard.keys).toEqual(['F8', 'Escape'])
    expect(heard.downs()).toBe(1)
  })

  it('창 문서가 다시 읽히면(load) 새 문서를 듣고 옛 문서는 놓으며, 걷으면 멈춘다', () => {
    const frame = fakeFrame()
    const heard = listen()
    const stop = forwardFrameInput(frame)
    const old = frame.contentDocument
    try {
      frame.contentDocument = document.implementation.createHTMLDocument('village again')
      frame.dispatchEvent(new Event('load'))
      press(old, 'F8')
      press(frame.contentDocument, 'Escape')
      stop()
      press(frame.contentDocument, 'F8')
    } finally {
      heard.stop()
    }
    expect(heard.keys).toEqual(['Escape'])
  })

  it('초점 돌리기 — 창과 캔버스(있으면), 창이 없어도 던지지 않는다', () => {
    const focus = vi.fn<() => void>()
    const doc = document.implementation.createHTMLDocument('village')
    const canvas = doc.createElement('canvas')
    canvas.id = 'cv'
    doc.body.append(canvas)
    const canvasFocus = vi.spyOn(canvas, 'focus')
    focusFrame({ contentWindow: { focus }, contentDocument: doc } as unknown as HTMLIFrameElement)
    expect(focus).toHaveBeenCalledTimes(1)
    expect(canvasFocus).toHaveBeenCalledTimes(1)
    expect(() => focusFrame({ contentWindow: null, contentDocument: null } as unknown as HTMLIFrameElement)).not.toThrow()
    expect(() => focusFrame(null)).not.toThrow()
  })
})
