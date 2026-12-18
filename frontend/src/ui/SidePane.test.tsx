// Purpose: 시험 — 공용 옆 판 그릇(개편 grid-26 · UI-LAY-09): 왼쪽 본문 · 오른쪽 칸, 접으면 자리 0 · 떠 있는 이름 단추 하나, 폭 · 접힘을 이 브라우저에 기억, ← → 로 폭(360px · 40% ~ 760px · 60%), 640px 아래 쌓임(접기 단추 없음), 설비 마스터는 같은 그릇을 지금 이름(eqm-*)으로.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MasterFrame, STACK_MEDIA } from '../screens/available_equipment_status/MasterSide.tsx'
import { clampSide, readSideHeld, SidePane, sideMaxShare } from './SidePane.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/ui/'))}/ui/sidePane.css`, 'utf8')
/** 넓은 창 규칙(좁은 창 @media 묶음 앞). */
const WIDE = CSS.slice(0, CSS.indexOf('@media'))

const STORE = 'capa-side-test-v1'
const KEYS = { frame: 't_frame', left: 't_left', right: 't_right', splitter: 't_splitter', body: 't_body' }

afterEach(() => {
  cleanup()
  window.localStorage.clear()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function Pane(props: { folded?: boolean; media?: string }) {
  const [folded, setFolded] = useState(props.folded ?? false)
  return (
    <SidePane left={<p>캔버스</p>} head={<span>산출 근거 · 26.03</span>} railLabel="산출 근거" folded={folded} onFold={setFolded} store={STORE} stackMedia={props.media ?? '(max-width: 640px)'} keys={KEYS}>
      <p>① 소요 · ② 가용 · ③ 판정</p>
    </SidePane>
  )
}

function rule(selector: string, css = WIDE): Record<string, string> {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, '')
  const out: Record<string, string> = {}
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

describe('공용 옆 판 그릇', () => {
  it('왼쪽 본문과 오른쪽 칸(머리 · 본문)이 나란히 — 공용 이름(capa-side-*) · 부르는 화면 data-key', () => {
    const { container } = render(<Pane />)
    const frame = container.querySelector('[data-key=t_frame]') as HTMLElement
    expect(frame.className).toBe('capa-side-frame')
    expect(frame.querySelector('[data-key=t_left]')?.textContent).toBe('캔버스')
    expect(frame.querySelector('.capa-side-top')?.textContent).toContain('산출 근거 · 26.03')
    expect(frame.querySelector('[data-key=t_body]')?.textContent).toBe('① 소요 · ② 가용 · ③ 판정')
  })

  it('접으면 자리 0 · 떠 있는 이름 단추 하나 — 접힘은 이 브라우저에 남는다', () => {
    const { container } = render(<Pane />)
    fireEvent.click(screen.getByRole('button', { name: '오른쪽 칸 접기' }))
    const frame = container.querySelector('[data-key=t_frame]') as HTMLElement
    expect(frame.hasAttribute('data-folded')).toBe(true)
    expect(container.querySelector('[data-key=t_body]')).toBeNull()
    const rail = screen.getByRole('button', { name: '오른쪽 칸 펼치기 — 산출 근거' })
    expect(rail.textContent).toBe('산출 근거')
    expect(readSideHeld(STORE).folded).toBe(true)
    // 접힌 칸은 자리 0(폭 0 · 경계선 걷음).
    const folded = rule('.capa-side-frame[data-folded] .capa-side-right')
    expect([folded.flex, folded.width, folded['border-left']]).toEqual(['0 0 0', '0', '0'])
    // 떠 있는 펴기 단추(높이 27px)는 왼쪽 본문을 덮지 않게 그 위 자리(35px)에 선다.
    expect(rule('.capa-side-frame[data-folded]')['padding-top']).toBe('35px')
    expect(rule('.capa-side-frame[data-folded] .capa-side-rail').top).toBe('0')
    // 바깥 자리가 틀 안(왼쪽 본문 첫 줄 칸)이면 떠 있지 않고 그 줄에 선다.
    expect(rule('.capa-side-frame[data-folded][data-rail-out] .capa-side-rail').position).toBe('static')
  })

  it('기억이 없을 때의 접힘은 부르는 화면이 고른다(처음 접힘 — 공정 Capa 상세 산출 근거) · 한 번 펴거나 접으면 그 값', () => {
    expect(readSideHeld(STORE).folded).toBe(false)
    expect(readSideHeld(STORE, true).folded).toBe(true)
    window.localStorage.setItem(STORE, JSON.stringify({ width: 400, folded: false }))
    expect(readSideHeld(STORE, true)).toEqual({ width: 400, folded: false })
    window.localStorage.setItem(STORE, 'not json')
    expect(readSideHeld(STORE, true).folded).toBe(true)
  })

  it('펴기 단추 자리를 받으면 접힌 동안 그 자리에 서고 틀 위 자리(35px)를 비우지 않는다(혼자 한 줄 단추 없음 — UI-LAY-13)', () => {
    function Slotted() {
      const [slot, setSlot] = useState<HTMLElement | null>(null)
      const [folded, setFolded] = useState(true)
      return (
        <>
          <div data-testid="band-end" ref={setSlot} />
          <SidePane left={<p>캔버스</p>} head={<span>산출 근거</span>} railLabel="산출 근거" folded={folded} onFold={setFolded} store={STORE} stackMedia="(max-width: 640px)" keys={KEYS} railSlot={slot}>
            <p>근거</p>
          </SidePane>
        </>
      )
    }
    const { container } = render(<Slotted />)
    const frame = container.querySelector('[data-key=t_frame]') as HTMLElement
    expect(frame.hasAttribute('data-rail-out')).toBe(true)
    const rail = screen.getByRole('button', { name: '오른쪽 칸 펼치기 — 산출 근거' })
    expect(screen.getByTestId('band-end').contains(rail)).toBe(true)
    expect(rule('.capa-side-frame[data-folded][data-rail-out]')['padding-top']).toBe('0')
    rail.focus()
    fireEvent.click(rail)
    expect(frame.hasAttribute('data-folded')).toBe(false)
    expect(screen.getByTestId('band-end').childElementCount).toBe(0)
    expect(container.querySelector('[data-key=t_body]')).not.toBeNull()
    // 단추가 바깥 자리 → 칸 머리로 옮겨 서도 초점은 그 단추를 따라간다(키보드로 편 사람이 본문 맨 앞으로 떨어지지 않게).
    expect(document.activeElement).toBe(screen.getByRole('button', { name: '오른쪽 칸 접기' }))
  })

  it('← → 로 폭을 바꾸고(24px 씩, 360px · 40% ~ 760px · 상한 몫) 그 폭이 이 브라우저에 남는다', () => {
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockReturnValue({ width: 1200, height: 600, top: 0, left: 0, right: 1200, bottom: 600, x: 0, y: 0, toJSON: () => ({}) })
    const { container } = render(<Pane />)
    const grip = screen.getByRole('button', { name: /칸막이/ })
    fireEvent.keyDown(grip, { key: 'ArrowLeft' })
    const held = readSideHeld(STORE)
    expect(held.width).toBe(clampSide(1200 * 0.3 - 28 + 24, 1200))
    expect((container.querySelector('[data-key=t_frame]') as HTMLElement).style.getPropertyValue('--capa-side-w')).toBe(`${held.width}px`)
    expect(clampSide(100, 1500)).toBe(360)
    expect(clampSide(2000, 1500)).toBe(760)
    expect(clampSide(100, 600)).toBe(240)
    // 상한 몫은 틀 CSS 와 같은 이름(--capa-side-max-share — 지금 0.6, iX 테마 층 0.5 · 보드 MA-NUM ③ 가)을 그 틀에서 읽는다.
    expect(clampSide(2000, 1200, 0.5)).toBe(600)
    expect(clampSide(2000, 1600, 0.5)).toBe(760)
    expect(rule('.capa-side-right').flex).toBe('0 0 clamp(min(360px, 40%), var(--capa-side-w, calc(30% - 28px)), min(760px, calc(var(--capa-side-max-share) * 100%)))')
    expect(rule('.capa-side-right').padding).toBe('var(--capa-side-pad)')
  })

  it('끌기 · ← → 는 틀에 선 상한 몫(iX 테마 층 0.5)에서 멈춘다 — 1200 틀에서 600', () => {
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockReturnValue({ width: 1200, height: 600, top: 0, left: 0, right: 1200, bottom: 600, x: 0, y: 0, toJSON: () => ({}) })
    const capture = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'setPointerCapture')
    Object.defineProperty(HTMLElement.prototype, 'setPointerCapture', { configurable: true, value: () => undefined })
    try {
      const { container } = render(<Pane />)
      const frame = container.querySelector('[data-key=t_frame]') as HTMLElement
      frame.style.setProperty('--capa-side-max-share', '0.5')
      const grip = screen.getByRole('button', { name: /칸막이/ })
      fireEvent.pointerDown(grip, { pointerId: 1, clientX: 900 })
      fireEvent.pointerMove(window, { clientX: 0 })
      fireEvent.pointerUp(window, { clientX: 0 })
      expect(frame.style.getPropertyValue('--capa-side-w')).toBe('600px')
      for (let step = 0; step < 12; step += 1) fireEvent.keyDown(grip, { key: 'ArrowLeft' })
      expect(readSideHeld(STORE).width).toBe(600)
      expect(frame.style.getPropertyValue('--capa-side-w')).toBe('600px')
    } finally {
      if (capture) Object.defineProperty(HTMLElement.prototype, 'setPointerCapture', capture)
      else delete (HTMLElement.prototype as { setPointerCapture?: unknown }).setPointerCapture
    }
  })

  it('상한 몫은 틀에 선 이름에서 읽고, 없거나 틀리면 지금 값 0.6 이다', () => {
    const node = document.createElement('div')
    document.body.append(node)
    expect(sideMaxShare(node)).toBe(0.6)
    node.style.setProperty('--capa-side-max-share', '0.5')
    expect(sideMaxShare(node)).toBe(0.5)
    node.style.setProperty('--capa-side-max-share', '3')
    expect(sideMaxShare(node)).toBe(0.6)
    expect(sideMaxShare(null)).toBe(0.6)
    node.remove()
  })

  it('머리가 비어 접기 단추가 첫 아이여도 늘지 않고 줄 오른쪽 끝에 제 크기로 선다', () => {
    expect(rule('.capa-side-top > .capa-side-fold')).toEqual({ flex: '0 0 auto', 'margin-left': 'auto' })
    expect(WIDE.indexOf('.capa-side-top > .capa-side-fold')).toBeGreaterThan(WIDE.indexOf('.capa-side-top > :first-child'))
    expect(rule('.capa-side-fold').width).toBe('var(--capa-control-h-sm)')
  })

  it('오른쪽 칸 본문은 창 높이 상한 안에서만 굴린다', () => {
    const body = rule('.capa-side-body')
    expect(body.overflow).toBe('auto')
    expect(body['max-height']).toBe('max(360px, calc(100vh - 220px))')
  })

  it('640px 아래에서는 위아래로 쌓이고(접기 단추 없음) 접어 둔 값이 있어도 펼친 꼴', () => {
    const narrow = /@media \(max-width: 640px\) \{([\s\S]*)\}\s*$/.exec(CSS)?.[1] ?? ''
    expect(rule('.capa-side-frame', narrow)['flex-direction']).toBe('column')
    expect(rule('.capa-side-fold', narrow).display).toBe('none')
    const media = (query: string) => ({ matches: query === '(max-width: 640px)', media: query, addEventListener: () => undefined, removeEventListener: () => undefined })
    vi.stubGlobal('matchMedia', media)
    const { container } = render(<Pane folded />)
    expect(container.querySelector('[data-key=t_frame]')?.hasAttribute('data-folded')).toBe(false)
    expect(container.querySelector('[data-key=t_body]')).not.toBeNull()
  })

  it('설비 마스터 두 칸 틀은 같은 그릇을 지금 이름 · 저장 칸 그대로(eqm-* · 640 쌓임)로 부른다', () => {
    const { container } = render(
      <MasterFrame left={<p>표</p>} sides={['호기 상세', '새 호기']} side="새 호기" onSide={() => {}} folded={false} onFold={() => {}}>
        <p>본문</p>
      </MasterFrame>,
    )
    const frame = container.querySelector('[data-key=equipment_master_frame]') as HTMLElement
    expect(frame.className).toBe('eqm-frame')
    expect([...frame.children].map((child) => child.className)).toEqual(['eqm-left', 'eqm-right'])
    const right = frame.querySelector('.eqm-right') as HTMLElement
    expect([...right.children].map((child) => child.className)).toEqual(['eqm-splitter', 'eqm-side-top', 'eqm-side-body'])
    expect(right.querySelector('.eqm-side-body')?.getAttribute('lang')).toBe('ko')
    expect(STACK_MEDIA).toBe('(max-width: 640px)')
  })
})
