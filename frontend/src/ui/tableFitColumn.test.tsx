// Purpose: 시험 — 줄이는 칸을 준 읽기 표(Static Capa 두 표 — 보드 답 NB-FIT-STATIC 다)는 칸보다 넓으면 그 칸만 줄여 표 칸 폭에 맞추고, 바닥까지 줄여도 넘치면 옆으로 밀며, 주지 않은 표는 지금 그대로 민다. 마지막 칸 머리 글이 칸보다 길어도 머리 단추 안에서 잘려 표 칸 가로 넘침을 만들지 않고, 높이 상한 표는 세로 막대 몫으로만 선 가로 막대를 넘침에 세지 않아 늘린 상한에서 막대 없이 멈추며 진짜 넘침은 상한 그대로 굴린다.
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { DataTable } from './DataTable.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const SCREENS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/ui/'))}/styles/screens.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

/** screens.css 선택자의 선언 이름 → 값. */
function rule(selector: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const match of SCREENS.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

// Static Capa 경고 표 꼴 — 년월 · 공정(large 400) · 숫자 칸 여섯(small 75), 기준 폭 합 925px.
const NAMES = ['년월', '공정', '확보율', '가용대수', '소요대수', '경고까지 필요', '확보까지 추가', '총 추가 필요']
const TABLE: TableBlock = {
  columns: NAMES.map((name) => ({ name, label: name, kind: 'text' as const, align: 'left' as const, width: name === '공정' ? ('large' as const) : ('small' as const) })),
  rows: [NAMES.map((name) => ({ value: name, text: name }))],
  height: 'content',
}
// 둘째 표 꼴 — 여섯 칸(기준 폭 합 775px), 마지막 칸 머리가 75px 칸보다 길다(「확보까지 추가」 — 왼 여백 7px 뒤 글 약 70px).
const SECOND_NAMES = ['년월', '공정', '확보율', '가용대수', '소요대수', '확보까지 추가']
const SECOND: TableBlock = {
  columns: SECOND_NAMES.map((name) => ({ name, label: name, kind: 'text' as const, align: 'left' as const, width: name === '공정' ? ('large' as const) : ('small' as const) })),
  rows: [SECOND_NAMES.map((name) => ({ value: name, text: name }))],
  height: 'content',
}
const FIT = { name: '공정', floor: 'medium' } as const

function drawn(inner: number, screen: string, fit: boolean, block: TableBlock = TABLE): { minWidth: string; cols: number[] } {
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
    return this.classList.contains('capa-table-scroll') ? inner : 0
  })
  const view = render(fit ? <DataTable screen={screen} name="t" table={block} csv={null} fitColumn={FIT} /> : <DataTable screen={screen} name="t" table={block} csv={null} />)
  const table = view.container.querySelector<HTMLTableElement>('table')
  const cols = [...(table?.querySelectorAll('col') ?? [])].map((col) => Number.parseFloat(col.style.width))
  return { minWidth: table?.style.minWidth ?? '', cols }
}

/** 칸 % 를 표 폭(px)으로. */
const px = (cols: number[], width: number) => cols.map((share) => Math.round((share * width) / 100))

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('읽기 표 — 줄이는 칸(fitColumn)', () => {
  it('1280 차례 접힘(칸 899)은 공정 칸만 374 로 줄여 여덟 칸이 표 칸에 다 든다 — 숫자 칸 75 그대로', () => {
    const { minWidth, cols } = drawn(899, 'fit_a', true)
    expect(minWidth).toBe('899px')
    expect(px(cols, 899)).toEqual([75, 374, 75, 75, 75, 75, 75, 75])
  })

  it('1280 차례 펼침(칸 760)도 공정 칸 235 로 다 든다', () => {
    const { minWidth, cols } = drawn(760, 'fit_b', true)
    expect(minWidth).toBe('760px')
    expect(px(cols, 760)).toEqual([75, 235, 75, 75, 75, 75, 75, 75])
  })

  it('바닥(medium 200)까지 줄여도 넘치면 바닥 폭으로 옆으로 민다', () => {
    expect(drawn(600, 'fit_c', true).minWidth).toBe('725px')
  })

  it('넉넉하면 지금처럼 남는 폭을 칸마다 같은 몫으로 더한다', () => {
    const { minWidth, cols } = drawn(1074, 'fit_d', true)
    expect(minWidth).toBe('925px')
    expect(px(cols, 1074)).toEqual([94, 419, 94, 94, 94, 94, 94, 94])
  })

  it('주지 않은 표는 지금 그대로 기준 폭 925 로 옆으로 민다', () => {
    expect(drawn(899, 'fit_e', false).minWidth).toBe('925px')
  })

  it('둘째 표(여섯 칸 775)도 1280 차례 펼침(칸 760)에서 공정 칸 385 로 맞추고, 칸보다 긴 마지막 칸 머리 글은 머리 단추 안에서 잘린다', () => {
    const { minWidth, cols } = drawn(760, 'fit_f', true, SECOND)
    expect(minWidth).toBe('760px')
    expect(px(cols, 760)).toEqual([75, 385, 75, 75, 75, 75])
    // 머리 글은 칸 폭 셈에 들지 않는다 — 넘친 머리 글이 표 오른끝 밖으로 나가 표 칸 가로 넘침(scrollWidth)을 밀지 않게 머리 단추가 자른다
    // (jsdom 은 배치를 재지 않으므로 규칙으로 본다 — 막대 보이는 Chrome 실측: 둘째 표 칸 760 · 넘침 762 → 760).
    const last = document.querySelectorAll('thead th')[SECOND_NAMES.length - 1]
    expect(last?.querySelector('.capa-th')?.textContent).toBe('확보까지 추가')
    expect(rule('.capa-th')).toMatchObject({ overflow: 'hidden', 'white-space': 'nowrap', width: '100%' })
  })
})

describe('읽기 표 — 줄이는 칸 · 높이 상한 표(둘째 표 17줄 · 상한 560)', () => {
  // 배치 흉내(막대 15px, 테두리 0 — jsdom 계산 꼴): 내용 높이 561(상한보다 1 김), 칸 바깥 폭 FULL. 세로 막대는 칸 폭을, 가로 막대(표가 칸보다
  // 넓음)는 칸 높이를 15 씩 먹고 서로를 부른다 — 브라우저처럼 고정점까지 되풀이한다.
  const BAR = 15
  const CONTENT = 561
  function lay(element: HTMLElement, full: number) {
    const cap = Number.parseFloat(element.style.maxHeight || '0') || CONTENT
    const table = element.querySelector<HTMLTableElement>('table')
    const minWidth = Number.parseFloat(table?.style.minWidth || '0') || 0
    let across = false
    let down = false
    for (let step = 0; step < 4; step += 1) {
      const outer = Math.min(cap, CONTENT + (across ? BAR : 0))
      down = CONTENT > outer - (across ? BAR : 0)
      across = minWidth > full - (down ? BAR : 0)
    }
    const outer = Math.min(cap, CONTENT + (across ? BAR : 0))
    const clientWidth = full - (down ? BAR : 0)
    const clientHeight = outer - (across ? BAR : 0)
    return { clientWidth, clientHeight, scrollWidth: Math.max(minWidth, clientWidth), scrollHeight: Math.max(CONTENT, clientHeight), offsetWidth: full, offsetHeight: outer }
  }

  function settle(full: number, screen: string): string[] {
    const observers: Array<() => void> = []
    vi.stubGlobal(
      'ResizeObserver',
      class {
        constructor(private readonly callback: () => void) {}
        observe() {
          observers.push(() => this.callback())
        }
        unobserve() {}
        disconnect() {}
      },
    )
    for (const name of ['clientWidth', 'clientHeight', 'scrollWidth', 'scrollHeight', 'offsetWidth', 'offsetHeight'] as const) {
      vi.spyOn(HTMLElement.prototype, name, 'get').mockImplementation(function (this: HTMLElement) {
        return this.classList.contains('capa-table-scroll') ? lay(this, full)[name] : 0
      })
    }
    const rows = Array.from({ length: 17 }, (_, index) => SECOND_NAMES.map((name) => ({ value: `${name}${index}`, text: `${name}${index}` })))
    const view = render(<DataTable screen={screen} name="t" table={{ ...SECOND, rows, height: 560 }} csv={null} fitColumn={FIT} />)
    const box = view.container.querySelector<HTMLElement>('.capa-table-scroll')
    const seen: string[] = []
    for (let round = 0; round < 8; round += 1) {
      act(() => observers.forEach((notify) => notify()))
      if (!box) break
      const now = lay(box, full)
      seen.push(`${box.style.maxHeight} ${view.container.querySelector('table')?.style.minWidth} ${now.clientWidth}/${now.scrollWidth}`)
    }
    return seen
  }

  it('1280 차례 펼침(칸 775 · 세로 막대 서면 760)은 상한을 561 로 늘린 채 막대 없이 멈춘다 — 칸 폭이 바뀌어도 늘림을 놓았다 받는 것을 되풀이하지 않는다', () => {
    const seen = settle(775, 'fit_g')
    expect(seen.at(-1)).toBe('561px 775px 775/775')
    expect(new Set(seen.slice(-4)).size).toBe(1)
  })

  it('1230 차례 펼침(칸 725)도 공정 칸을 줄인 표 725 · 상한 561 에서 막대 없이 멈춘다', () => {
    const seen = settle(725, 'fit_h')
    expect(seen.at(-1)).toBe('561px 725px 725/725')
    expect(new Set(seen.slice(-4)).size).toBe(1)
  })

  it('바닥(575)까지 줄여도 넘치는 칸 560 은 진짜 가로 넘침이라 상한을 늘리지 않고 560 그대로 두 막대로 굴린다', () => {
    const seen = settle(560, 'fit_i')
    expect(seen.at(-1)).toBe('560px 575px 545/575')
    expect(new Set(seen.slice(-4)).size).toBe(1)
  })
})
