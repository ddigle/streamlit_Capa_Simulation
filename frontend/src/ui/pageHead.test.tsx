// Purpose: 페이지째 구르는 시트 머리 줄 붙임 공용 몫(ui/pageHead) — 굴림 거리 셈 · 그릇에 적는 변수 · 스크롤 연동 규칙(지원 브라우저만 · 손잡이 붙박음)을 본다.
import { cleanup, render } from '@testing-library/react'
import { useRef } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { PAGEHEAD_TRAVEL, pageHeadTravel, usePageHead } from './pageHead.ts'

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
    expect((view.getByTestId('box') as HTMLElement).style.getPropertyValue(PAGEHEAD_TRAVEL)).toBe('0px')
  })

  it('머리 줄 내림은 스크롤 연동을 아는 브라우저에서만 — 모르는 브라우저는 지금처럼 함께 굴러간다', () => {
    const supported = css.slice(css.indexOf('@supports (animation-timeline: view())'))
    expect(supported).toContain('view-timeline: --capa-pagehead block;')
    expect(supported).toContain('animation-timeline: --capa-pagehead;')
    expect(supported).toContain('exit-crossing')
    const before = css.slice(0, css.indexOf('@supports'))
    expect(before).not.toContain('animation:')
  })

  it('손잡이 줄은 화면 칸 위 안쪽 여백만큼 올라가 탭 줄 바로 밑에 붙는다', () => {
    const bar = css.slice(css.indexOf('.capa-pagehead-bar {'), css.indexOf('}', css.indexOf('.capa-pagehead-bar {')))
    expect(bar).toContain('position: sticky;')
    expect(bar).toContain('top: -1rem;')
  })
})
