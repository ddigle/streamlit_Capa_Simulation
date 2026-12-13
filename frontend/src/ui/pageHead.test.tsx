// Purpose: 페이지째 구르는 시트 머리 줄 붙임 공용 몫(ui/pageHead) — 굴림 거리 셈 · 그릇에 적는 변수(굴림 거리 · 머리 높이) · 스크롤 연동 규칙(지원 브라우저만 · 붙는 시점 범위 · 손잡이 붙박음) · 붙은 머리 밑 초점 비움을 본다.
import { cleanup, render } from '@testing-library/react'
import { useRef } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { PAGEHEAD_HEAD, PAGEHEAD_TRAVEL, pageHeadCover, pageHeadTravel, usePageHead } from './pageHead.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/pageHead.css`, 'utf8')

afterEach(() => cleanup())

describe('머리 줄 붙임 공용 몫', () => {
  it('굴림 거리 = 그릇 높이 − 머리 높이(아래로 0)', () => {
    expect(pageHeadTravel(600, 28)).toBe(572)
    expect(pageHeadTravel(20, 28)).toBe(0)
  })

  it('그릇에 굴림 거리 변수를 적는다', () => {
    function Sheet() {
      const box = useRef<HTMLDivElement>(null)
      usePageHead(box, ':scope > table > thead')
      return (
        <div ref={box} data-testid="box">
          <table>
            <thead>
              <tr>
                <th>달</th>
              </tr>
            </thead>
          </table>
        </div>
      )
    }
    const view = render(<Sheet />)
    const box = view.getByTestId('box') as HTMLElement
    expect(box.style.getPropertyValue(PAGEHEAD_TRAVEL)).toBe('0px')
    expect(box.style.getPropertyValue(PAGEHEAD_HEAD)).toBe('0px')
  })

  it('붙은 머리가 덮는 높이 = 적은 머리 높이 + 손잡이 몫(--capa-pagehead-inset)', () => {
    const box = document.createElement('div')
    document.body.append(box)
    expect(pageHeadCover(box)).toBe(0)
    box.style.setProperty(PAGEHEAD_HEAD, '32px')
    box.style.setProperty('--capa-pagehead-inset', '10px')
    expect(pageHeadCover(box)).toBe(42)
    box.remove()
  })

  it('머리 줄 내림은 스크롤 연동을 아는 브라우저에서만 — 모르는 브라우저는 지금처럼 함께 굴러간다', () => {
    const supported = css.slice(css.indexOf('@supports (animation-timeline: view())'))
    expect(supported).toContain('view-timeline: --capa-pagehead block;')
    expect(supported).toContain('animation-timeline: --capa-pagehead;')
    // 붙는 시점 — 그릇이 화면 칸 위끝(손잡이 몫 안쪽)을 지나기 시작한 때(+ 시작 여백)부터 굴림 거리만큼 내린다.
    expect(supported).toContain(
      'animation-range: exit-crossing var(--capa-pagehead-start, 0px) exit-crossing calc(var(--capa-pagehead-start, 0px) + var(--capa-pagehead-travel, 0px));',
    )
    expect(supported).toContain('view-timeline-inset: var(--capa-pagehead-inset, 0px) auto;')
    const before = css.slice(0, css.indexOf('@supports'))
    expect(before).not.toContain('animation:')
  })

  it('붙은 머리 밑에 초점 줄 · 칸 안 단추가 숨지 않게 초점 이동 굴림이 머리 높이 + 손잡이 몫을 비운다(UI-PRF-03)', () => {
    const supported = css.slice(css.indexOf('@supports (animation-timeline: view())'))
    const at = supported.indexOf('.capa-pagehead-box tbody tr,')
    expect(at).toBeGreaterThanOrEqual(0)
    const rule = supported.slice(at, supported.indexOf('}', at))
    expect(rule).toContain('.capa-pagehead-box tbody :is(a, button, input, select, textarea, [tabindex])')
    expect(rule).toContain('scroll-margin-top: calc(var(--capa-pagehead-head, 0px) + var(--capa-pagehead-inset, 0px));')
  })

  it('손잡이 줄은 화면 칸 위 안쪽 여백만큼 올라가 탭 줄 바로 밑에 붙는다', () => {
    const bar = css.slice(css.indexOf('.capa-pagehead-bar {'), css.indexOf('}', css.indexOf('.capa-pagehead-bar {')))
    expect(bar).toContain('position: sticky;')
    expect(bar).toContain('top: -1rem;')
  })
})
