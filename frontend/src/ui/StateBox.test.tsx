// Purpose: 상태 그릇 — 빈 · 읽는 중 · 못 그림 세 상태가 같은 높이, 못 그림 글은 마크 둘뿐(까닭 글 없음), 빈 상태는 부르는 쪽 꼴 그대로(Slot DOM 그대로)이고 쓰는 자리(편집 표 자리 · 점선 자리)가 그릇을 거치는지(그물) 본다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { Slot } from './controls.tsx'
import { StateBox } from './StateBox.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))
const read = (name: string) => fs.readFileSync(`${src}/${name}`, 'utf8')

afterEach(() => cleanup())

describe('상태 그릇', () => {
  it('세 상태가 부르는 쪽이 준 같은 높이를 지킨다', () => {
    const heights = (['empty', 'loading', 'error'] as const).map((state) => {
      const view = render(
        <StateBox state={state} height={500} className="cg-empty" mark={{ code: 'ST-20', text: '데이터 Error', next: 'Alarm 확인 필요' }}>
          빈 표
        </StateBox>,
      )
      const box = view.container.firstElementChild as HTMLElement
      const out = box.style.minHeight
      cleanup()
      return out
    })
    expect(heights).toEqual(['500px', '500px', '500px'])
  })

  it('못 그림 상태 글은 마크 둘뿐이고(까닭 글 없음) 읽는 중은 빈 자리(스피너 없음)', () => {
    const view = render(<StateBox state="error" height={500} mark={{ code: 'ST-20', text: '데이터 Error', next: 'Alarm 확인 필요', dataKey: null }} />)
    const box = view.container.firstElementChild as HTMLElement
    expect(box.dataset['state']).toBe('error')
    expect(box.querySelectorAll('.capa-data-error-mark')).toHaveLength(1)
    expect(box.textContent).toBe('!데이터 ErrorAlarm 확인 필요')
    cleanup()
    const loading = render(<StateBox state="loading" height={500} />).container.firstElementChild as HTMLElement
    expect(loading.dataset['state']).toBe('loading')
    expect(loading.textContent).toBe('')
    expect(loading.children).toHaveLength(0)
  })

  it('빈 상태는 부르는 쪽 꼴 그대로 — 점선 자리(Slot)는 지금 태그 · 클래스 · 이름 · 높이 · 인쇄 높이 · 글 짜임', () => {
    const view = render(<Slot title="연결 대기" text="" minHeight="84px" printMinHeight="120px" dataKey="em-dashboard-slot" />)
    const slot = view.container.firstElementChild as HTMLElement
    expect(slot.outerHTML).toBe(
      '<section class="st-slot" aria-label="연결 대기" data-key="em-dashboard-slot" style="min-height: 84px; --st-slot-print-min-height: 120px;"><strong>연결 대기</strong><span></span></section>',
    )
    cleanup()
    const empty = render(<StateBox state="empty" className="cg-empty">빈 표</StateBox>).container.firstElementChild as HTMLElement
    expect(empty.outerHTML).toBe('<div class="cg-empty">빈 표</div>')
  })

  it('그물 — 편집 표 자리 · 점선 자리는 그릇을 거치고, 생산 계획 수율 멈춤 마크 그릇 높이 = 그 표 상자 높이', () => {
    const tab = read('screens/load_conversion/GridTab.tsx')
    expect(tab).not.toMatch(/<DataErrorMark\b/)
    expect(tab).toMatch(/<StateBox state="error" height=\{GRID_HEIGHT\}/)
    expect(tab).toMatch(/<StateBox state="loading" height=\{GRID_HEIGHT\}/)
    expect(tab).toMatch(/height=\{GRID_HEIGHT\}\n\s*fitHeight/)
    const reference = read('screens/reference_data/index.tsx')
    expect(reference).not.toMatch(/<DataErrorMark\b/)
    expect(reference).toMatch(/<StateBox state="loading" height=\{GRID_BOX_HEIGHT\}/)
    expect(reference).toMatch(/height=\{GRID_BOX_HEIGHT\}\n\s*fitHeight/)
    expect(read('grid/view/EditGrid.tsx')).toMatch(/<StateBox state="empty" className="cg-empty">/)
    expect(read('ui/controls.tsx')).toMatch(/<StateBox state="empty" as="section" className="st-slot"/)
  })
})
