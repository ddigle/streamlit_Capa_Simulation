// Purpose: 시험 — 화면 조작 상자 보이기(지금 page_box_reveal — tests/test_page_box_reveal.py 의 판정 · 재기 동작을 새 사이드바에서, B2).
// 칸 자리는 스크롤을 뺀 값을 시험이 준다(happy-dom 은 배치를 하지 않는다). 프레임 · 타이머는 가짜 시계로 넘긴다.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { pageBoxRows, REVEAL_GAP_PX, revealScroll, SETTLE_LOOKS, SETTLE_MS, watchPageBox } from './pageBoxReveal.ts'

// 지금 앱 시험의 1283×911 창 자리(합성 표본 샘플 관측 — test_page_box_reveal 의 BOX_TOP · BOX_BOTTOM · CARD_TOP).
const BOX_TOP = 771.7
const BOX_BOTTOM = 953.5
const CARD_TOP = 864.9
const VIEW_BOTTOM = 911
const ROW = 40

describe('굴림 양(지금 revealScroll 그대로)', () => {
  it('카드에 걸린 상자는 아래가 카드 위 틈만큼 오를 때까지만 굴린다', () => {
    expect(revealScroll(BOX_TOP, BOX_BOTTOM, 0, CARD_TOP, REVEAL_GAP_PX)).toBeCloseTo(BOX_BOTTOM + REVEAL_GAP_PX - CARD_TOP)
  })
  it('이미 보이는 상자는 움직이지 않는다', () => {
    expect(revealScroll(470, 652, 0, CARD_TOP, REVEAL_GAP_PX)).toBe(0)
    expect(revealScroll(700, CARD_TOP, 0, CARD_TOP, REVEAL_GAP_PX)).toBe(0)
  })
  it('창보다 큰 상자는 위가 사이드바 윗선 아래 틈에 선다', () => {
    const moved = revealScroll(BOX_TOP, BOX_BOTTOM, 52.5, 200, REVEAL_GAP_PX)
    expect(BOX_TOP - moved).toBeCloseTo(52.5 + REVEAL_GAP_PX)
  })
  it('이미 윗선을 지난 상자는 위로 되굴리지 않는다', () => {
    expect(revealScroll(10, 900, 52.5, CARD_TOP, REVEAL_GAP_PX)).toBe(0)
  })
})

type World = { shell: HTMLElement; side: HTMLElement; slot: HTMLElement; scroll: () => number; setScroll: (value: number) => void }

function rect(top: number, bottom: number, width = 300): DOMRect {
  return { top, bottom, left: 0, right: width, width, height: bottom - top, x: 0, y: top, toJSON: () => ({}) } as DOMRect
}

function place(element: Element, box: () => DOMRect, visible: () => boolean = () => true): void {
  Object.assign(element, {
    getBoundingClientRect: box,
    getClientRects: () => (visible() ? [box()] : []) as unknown as DOMRectList,
  })
}

let stop: (() => void) | null = null
let folded = false

function world(): World {
  document.body.innerHTML = ''
  const shell = document.createElement('div')
  shell.className = 'capa-shell'
  const side = document.createElement('nav')
  side.className = 'capa-sidebar'
  const slot = document.createElement('div')
  slot.className = 'capa-sidebar-page-box'
  const card = document.createElement('footer')
  card.className = 'capa-credits'
  side.append(slot, card)
  shell.append(side)
  document.body.append(shell)
  let top = 0
  Object.defineProperty(side, 'scrollTop', {
    get: () => top,
    set: (value: number) => {
      top = Math.max(0, value)
    },
  })
  place(side, () => rect(0, VIEW_BOTTOM, folded ? 0 : 300), () => !folded)
  place(card, () => rect(CARD_TOP, VIEW_BOTTOM))
  return { shell, side, slot, scroll: () => top, setScroll: (value) => (top = value) }
}

/** 상자를 꽂는다 — 줄이 늘면 아래가 그만큼 내려간다. 자리는 스크롤을 뺀 값. */
function putBox(w: World, rows: number): HTMLElement {
  const box = document.createElement('section')
  box.className = 'capa-page-box'
  const title = document.createElement('div')
  title.append(document.createElement('span'), document.createElement('span'))
  const body = document.createElement('div')
  for (let index = 0; index < rows; index += 1) body.append(document.createElement('div'))
  box.append(title, body)
  place(box, () => rect(BOX_TOP - w.scroll(), BOX_BOTTOM + (rows - 3) * ROW - w.scroll()))
  w.slot.replaceChildren(box)
  return box
}

function addRow(w: World, box: HTMLElement, rows: number): void {
  box.lastElementChild?.append(document.createElement('div'))
  place(box, () => rect(BOX_TOP - w.scroll(), BOX_BOTTOM + (rows - 3) * ROW - w.scroll()))
}

/** 바뀜 관찰(마이크로태스크) 뒤 다음 프레임까지 넘긴다(가짜 시계의 프레임은 16ms). */
async function frame(): Promise<void> {
  await Promise.resolve()
  await vi.advanceTimersByTimeAsync(20)
}

beforeEach(() => {
  folded = false
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'requestAnimationFrame', 'cancelAnimationFrame'] })
})

afterEach(() => {
  stop?.()
  stop = null
  vi.useRealTimers()
})

const REVEALED = BOX_BOTTOM + REVEAL_GAP_PX - CARD_TOP

describe('상자 보이기 — 줄 수가 바뀐 때만(지금 page_box_reveal, B2)', () => {
  it('줄은 상자 칸과 그 바로 안 줄을 센다', () => {
    const w = world()
    expect(pageBoxRows(null)).toBe(0)
    expect(pageBoxRows(putBox(w, 3))).toBe(2 + 2 + 3)
  })

  it('화면을 열어 상자가 카드에 걸린 채 서면 아래가 카드 위 틈에 오를 만큼 굴린다', async () => {
    const w = world()
    stop = watchPageBox(w.side)
    putBox(w, 3)
    await frame()
    expect(w.scroll()).toBeCloseTo(REVEALED)
  })

  it('줄 수가 그대로인 바뀜은 사람이 굴려 둔 자리를 지킨다', async () => {
    const w = world()
    stop = watchPageBox(w.side)
    const box = putBox(w, 3)
    await frame()
    w.setScroll(0)
    box.setAttribute('style', 'outline: 0')
    box.lastElementChild?.setAttribute('hidden', '')
    box.lastElementChild?.removeAttribute('hidden')
    await frame()
    expect(w.scroll()).toBe(0)
  })

  it('줄이 늘면(가정 설비 시나리오) 다시 보인다', async () => {
    const w = world()
    stop = watchPageBox(w.side)
    const box = putBox(w, 3)
    await frame()
    addRow(w, box, 4)
    await frame()
    expect(w.scroll()).toBeCloseTo(REVEALED + ROW)
  })

  it('화면을 떠났다(상자 걷힘) 돌아오면 다시 보인다', async () => {
    const w = world()
    stop = watchPageBox(w.side)
    putBox(w, 3)
    await frame()
    w.slot.replaceChildren()
    await frame()
    w.setScroll(0)
    putBox(w, 3)
    await frame()
    expect(w.scroll()).toBeCloseTo(REVEALED)
  })

  it('처음 잰 뒤 깎인 스크롤은 다음 재기들이 다시 쓰고, 정한 횟수 뒤에는 멈춘다', async () => {
    const w = world()
    stop = watchPageBox(w.side)
    putBox(w, 3)
    await frame()
    for (let look = 0; look < SETTLE_LOOKS; look += 1) {
      w.setScroll(0)
      await vi.advanceTimersByTimeAsync(SETTLE_MS)
      expect(w.scroll()).toBeCloseTo(REVEALED)
    }
    w.setScroll(0)
    await vi.advanceTimersByTimeAsync(SETTLE_MS * 2)
    expect(w.scroll()).toBe(0)
  })

  it('두 재기 사이 사람이 사이드바에 손을 대면(휠) 남은 재기를 멈추고, 사이드바 밖 입력은 멈추지 않는다', async () => {
    const w = world()
    stop = watchPageBox(w.side)
    putBox(w, 3)
    await frame()
    document.body.dispatchEvent(new Event('wheel', { bubbles: true }))
    w.setScroll(0)
    await vi.advanceTimersByTimeAsync(SETTLE_MS)
    expect(w.scroll()).toBeCloseTo(REVEALED)
    w.slot.dispatchEvent(new Event('wheel', { bubbles: true }))
    w.setScroll(10)
    await vi.advanceTimersByTimeAsync(SETTLE_MS * SETTLE_LOOKS)
    expect(w.scroll()).toBe(10)
  })

  it('접힌 사이드바는 건드리지 않고, 펼치면 다 돌아온 뒤 잰다 · 접었다 펴도 보던 자리는 그대로다', async () => {
    const w = world()
    folded = true
    stop = watchPageBox(w.side)
    putBox(w, 3)
    await frame()
    expect(w.scroll()).toBe(0)
    folded = false
    w.shell.setAttribute('data-sidebar', 'open')
    await Promise.resolve()
    await vi.advanceTimersByTimeAsync(SETTLE_MS)
    await frame()
    expect(w.scroll()).toBeCloseTo(REVEALED)
    await vi.advanceTimersByTimeAsync(SETTLE_MS * SETTLE_LOOKS)
    w.setScroll(30)
    w.shell.setAttribute('data-sidebar', 'closed')
    w.shell.removeAttribute('data-sidebar')
    await Promise.resolve()
    await vi.advanceTimersByTimeAsync(SETTLE_MS)
    await frame()
    expect(w.scroll()).toBe(30)
  })

  it('숨은 화면의 상자(display: none)는 세지 않는다', async () => {
    const w = world()
    stop = watchPageBox(w.side)
    const box = putBox(w, 3)
    place(box, () => rect(BOX_TOP, BOX_BOTTOM), () => false)
    box.setAttribute('style', 'display: none !important')
    await frame()
    expect(w.scroll()).toBe(0)
  })
})
