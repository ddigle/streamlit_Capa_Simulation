// Purpose: 공용 읽기 표(DataTable) 머리 줄 페이지 붙임 — pageHead 를 켠 내용 높이 표만 머리 줄이 탭 줄 밑에 붙고 굴림 거리 · 머리 높이를 재며(Static Capa 두 표 — 보드 답 D3-FIT 줄 3 · 원천 품질 · 가용설비 Summary 표 — MA-FIT 줄 9), 손잡이를 켠 표(pageBar — Summary 표 둘)가 가로로 넘칠 때만 표 위 붙박이 손잡이를 세우고(켜지 않은 Static Capa 두 표는 넘쳐도 머리 줄만 — MA-FIT 줄 2), 머리 줄은 상자 테두리 몫만큼 늦게 내려 붙는 선에 딱 닿으며, 높이 상한 표 · 켜지 않은 표는 재지 않고 지금처럼 제 그릇 안에서 붙는지 본다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { DataTable } from './DataTable.tsx'
import { PAGEHEAD_HEAD, PAGEHEAD_TRAVEL } from './pageHead.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

function block(height: TableBlock['height']): TableBlock {
  return {
    columns: [
      { name: 'month', label: '년월' },
      { name: 'process', label: '공정' },
    ],
    rows: [[{ value: '26.12', text: '26.12' }, { value: 'DEMO 공정 A', text: 'DEMO 공정 A' }]],
    height,
  } as unknown as TableBlock
}

function box(height: TableBlock['height'], pageHead?: boolean, pageBar?: boolean): HTMLElement {
  const view = render(
    <DataTable screen="static_capa" name="demo" table={block(height)} label="데모" {...(pageHead ? { pageHead } : {})} {...(pageBar ? { pageBar } : {})} />,
  )
  return view.container.querySelector('.capa-table-scroll') as HTMLElement
}

/** 표 칸(.capa-table-scroll)만 가로로 넘치게(1200 > 900) 잰다. */
function overflowing(): void {
  vi.spyOn(HTMLElement.prototype, 'scrollWidth', 'get').mockImplementation(function (this: HTMLElement) {
    return this.classList.contains('capa-table-scroll') ? 1200 : 0
  })
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
    return this.classList.contains('capa-table-scroll') ? 900 : 0
  })
}

describe('읽기 표 머리 줄 페이지 붙임', () => {
  it('pageHead 를 켠 내용 높이 표는 그릇 · 머리 줄 표지를 단다', () => {
    const element = box('content', true)
    expect(element.classList.contains('capa-pagehead-box')).toBe(true)
    expect(element.querySelector('thead')?.classList.contains('capa-pagehead-row')).toBe(true)
    expect(element.style.getPropertyValue(PAGEHEAD_TRAVEL)).not.toBe('')
    expect(element.style.getPropertyValue(PAGEHEAD_HEAD)).not.toBe('')
  })

  it('높이 상한 표 · 켜지 않은 표는 표지가 없다(제 그릇 안 붙박음 그대로)', () => {
    const capped = box(300, true)
    expect(capped.classList.contains('capa-pagehead-box')).toBe(false)
    expect(capped.style.getPropertyValue(PAGEHEAD_TRAVEL)).toBe('')
    cleanup()
    const plain = box('content')
    expect(plain.classList.contains('capa-pagehead-box')).toBe(false)
    // 켜지 않은 표는 굴림 거리 · 머리 높이를 재지도 적지도 않는다(b973ac98b).
    expect(plain.style.getPropertyValue(PAGEHEAD_TRAVEL)).toBe('')
    expect(plain.style.getPropertyValue(PAGEHEAD_HEAD)).toBe('')
  })

  it('손잡이를 켠 표(pageBar)가 가로로 넘칠 때만 표 위에 붙박이 손잡이(세로 휠은 페이지로)를 세우고 머리 줄은 그 밑에 붙는다 — 넘치지 않으면 손잡이 없이 머리 줄만', () => {
    const narrow = box('content', true, true)
    expect(narrow.parentElement?.querySelector('.capa-hscroll')).toBeNull()
    expect(narrow.style.getPropertyValue('--capa-pagehead-inset')).toBe('')
    cleanup()
    overflowing()
    const wide = box('content', true, true)
    const bar = wide.previousElementSibling as HTMLElement
    expect(bar.classList.contains('capa-hscroll')).toBe(true)
    expect(bar.classList.contains('capa-pagehead-bar')).toBe(true)
    expect(bar.getAttribute('data-key')).toBe('demo_page_scrollbar')
    expect(wide.classList.contains('capa-hscroll-target')).toBe(true)
    expect(wide.style.getPropertyValue('--capa-pagehead-inset')).toBe('10px')
    // 붙은 손잡이 위 세로 휠은 막지 않아 페이지가 계속 내려가고(휠 갇힘 — UI-PRF-03), 가로 휠은 손잡이가 받아 표를 옮긴다.
    const track = bar.querySelector('[role=scrollbar]') as HTMLElement
    const vertical = new WheelEvent('wheel', { bubbles: true, cancelable: true, deltaY: 120 })
    track.dispatchEvent(vertical)
    expect(vertical.defaultPrevented).toBe(false)
    const sideways = new WheelEvent('wheel', { bubbles: true, cancelable: true, deltaX: 120 })
    track.dispatchEvent(sideways)
    expect(sideways.defaultPrevented).toBe(true)
    expect(wide.scrollLeft).toBe(120)
    cleanup()
    // 높이 상한 표는 넘쳐도 손잡이를 세우지 않는다(제 그릇 바닥 막대 그대로).
    expect(box(300, true, true).parentElement?.querySelector('.capa-hscroll')).toBeNull()
  })

  it('머리 줄은 표 상자 위 테두리 안에 서므로 그 몫만큼 늦게 내려 붙는 선(탭 줄 · 손잡이 아래끝)에 딱 닿는다', () => {
    const screens = fs.readFileSync(`${src}/styles/screens.css`, 'utf8')
    const at = screens.indexOf('.capa-table-scroll.capa-pagehead-box {')
    expect(at).toBeGreaterThanOrEqual(0)
    expect(screens.slice(at, screens.indexOf('}', at))).toContain('--capa-pagehead-start: var(--capa-bar-outline-width);')
    expect(screens.slice(screens.indexOf('.capa-table-scroll {'), at)).toContain('border: var(--capa-bar-outline-width) solid')
  })

  it('손잡이를 켜지 않은 표(Static Capa 두 표 · 원천 품질)는 가로로 넘쳐도 손잡이 없이 머리 줄만 — 받은 꼴(MA-FIT 줄 2) 그대로', () => {
    overflowing()
    const element = box('content', true)
    expect(element.classList.contains('capa-pagehead-box')).toBe(true)
    expect(element.parentElement?.querySelector('.capa-hscroll')).toBeNull()
    expect(element.classList.contains('capa-hscroll-target')).toBe(false)
    expect(element.style.getPropertyValue('--capa-pagehead-inset')).toBe('')
  })

  it('Static Capa 두 표 · Admin 원천 품질(내용 높이) · 가용설비 Summary 표 둘(내용 높이)이 켠다 — 손잡이는 Summary 표 둘만', () => {
    const staticCapa = fs.readFileSync(`${src}/screens/static_capa/index.tsx`, 'utf8')
    // pageHead 뒤 줄이는 칸(fitColumn — NB-FIT-STATIC 다)만 더 — 손잡이는 없다.
    expect(staticCapa).toMatch(/<DataTable[\s\S]*?\n\s+pageHead\n[^<>]*?\n\s+fitColumn=\{PROCESS_FIT\}\n\s+\/>/)
    expect(staticCapa).not.toContain('pageBar')
    const admin = fs.readFileSync(`${src}/screens/admin_area/tabs.tsx`, 'utf8')
    expect(admin).not.toContain('pageBar')
    expect(admin).toContain("const shaped = toTable(table, 'content')")
    expect(admin).toContain('<DataTable screen={SCREEN} name="source_quality" table={shaped} label="원천 품질" pageHead />')
    const summary = fs.readFileSync(`${src}/screens/available_equipment_status/Summary.tsx`, 'utf8')
    expect(summary).toContain("return { ...table, height: 'content' }")
    // 덩이가 바뀔 때만 새로 지은 표(useMemo)를 넘긴다 — 그릴 때마다 새 객체면 칸 폭 재기가 다시 돈다.
    expect(summary).toContain('const trendTable = useMemo(() => (trend ? pageTable(trend) : null), [trend])')
    expect(summary).toContain('const processPageTable = useMemo(() => (processTable ? pageTable(processTable) : null), [processTable])')
    expect(summary).toMatch(/name="weekly_trend" table=\{trendTable\}[^>]*pageHead pageBar \/>/)
    expect(summary).toMatch(/name="process_counts" table=\{processPageTable\}[^>]*pageHead pageBar \/>/)
  })
})
