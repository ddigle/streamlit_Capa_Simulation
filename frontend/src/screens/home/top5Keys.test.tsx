// Purpose: 시험 — HOME B/N Top 5 세운 막대(지금 앱 그림 그대로): 월 그림 하나에 막대마다 얹은 단추가 서버가 준 자리 그대로 달 → 순위 차례로 서고, Tab · Enter 하면 그 공정 · 그 달의 공정 Capa 상세로 가며(탭 상한이면 옮기지 않음), 단추 줄이 없는 응답은 그림만 그린다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { setTabGate } from '../../shell/navigate.ts'
import { HomeBoard } from './HomeBoard.tsx'
import type { BoardLayout, Top5Key } from './types.ts'

const LAYOUT: BoardLayout = {
  label_width: 260,
  month_width: 100,
  title_band: 58,
  title_line: 24,
  scrollbar: 10,
  panel_gap: 16,
  section_gap: 24,
  title_sheet_gap: 10,
  scroll_threshold: 12,
}
const SECTIONS = { lob: 'Capa LOB 현황', plan_detail: '계획 세부수량', key_process: '주요공정', bottleneck: '상세 B/N 공정', bottleneck_mark: null }
const MONTHS = ['26.01', '26.02']
const NAMES = ['DEMO-공정 A', 'DEMO-공정 B', 'DEMO-공정 C', 'DEMO-공정 D', 'DEMO-공정 E']
// 서버 top5_bar_targets 꼴 견본 — 자리 셈(막대 가운데 · 달 칸 안)은 서버 시험이 지키고, 여기는 부품이 그 자리를 그대로 옮기는지만 본다.
const SLOTS = [-0.36, -0.18, 0, 0.18, 0.36]
const KEYS: Top5Key[] = MONTHS.flatMap((month, column) =>
  NAMES.map((name, rank) => ({
    label: `${month} · ${name} · 확보율 ${90 + rank}%`,
    left: (column + 0.5 + (SLOTS[rank] ?? 0) - 0.075) * 100,
    top: 321,
    width: 15,
    height: 280,
    link: [name, 202601 + column, 0.9, 0.9, 3, 4, 0],
  })),
)

function board(keys?: Top5Key[]) {
  return render(
    <HomeBoard
      layout={LAYOUT}
      sections={SECTIONS}
      monthLabels={MONTHS}
      leadingPast={0}
      figures={{}}
      toggles={{ home_show_advance: false }}
      sheet={null}
      top5Keys={keys}
    />,
  )
}

function px(value: string | undefined): number {
  return Number.parseFloat(value ?? '')
}

afterEach(() => {
  cleanup()
  window.history.replaceState(null, '', '/')
})

describe('B/N Top 5 세운 막대 단추', () => {
  it('단추는 월 그림 하나에 얹혀 같이 가로로 움직이고, 서버가 준 자리(왼쪽 · 위 · 폭 · 높이) 그대로 달 → 순위 차례로 선다', () => {
    const view = board(KEYS)
    const scroll = view.container.querySelector('[data-key=production_lob_month_scroll]') as HTMLElement
    const wrap = scroll.querySelector('.capa-home-top5-wrap') as HTMLElement
    expect(wrap.querySelectorAll('figure[aria-label="Capa LOB 현황 월"]')).toHaveLength(1)
    expect(scroll.querySelectorAll('figure[aria-label="Capa LOB 현황 월"]')).toHaveLength(1)
    const buttons = [...wrap.querySelectorAll<HTMLButtonElement>('.capa-home-top5-key')]
    // 단추 차례(= Tab 차례)는 받은 차례(달 → 순위) 그대로.
    expect(buttons.map((button) => button.getAttribute('aria-label'))).toEqual(KEYS.map((key) => key.label))
    buttons.forEach((button, index) => {
      const key = KEYS[index] as Top5Key
      expect(px(button.style.left)).toBeCloseTo(key.left, 6)
      expect(px(button.style.top)).toBeCloseTo(key.top, 6)
      expect(px(button.style.width)).toBeCloseTo(key.width, 6)
      expect(px(button.style.height)).toBeCloseTo(key.height, 6)
    })
  })

  it('Enter(누름)로 공정 Capa 상세 주소 · 누른 칸 값을 싣는다', () => {
    const view = board(KEYS)
    const buttons = [...view.container.querySelectorAll<HTMLButtonElement>('.capa-home-top5-key')]
    const target = buttons[6] as HTMLButtonElement
    target.focus()
    expect(document.activeElement).toBe(target)
    fireEvent.click(target)
    const query = new URLSearchParams(window.location.search)
    expect(query.get('process')).toBe('DEMO-공정 B')
    expect(query.get('month')).toBe('202602')
    const state = window.history.state as { homeCell: { process: string; month: number }; homeSection: string; from: string }
    expect(state.homeCell.process).toBe('DEMO-공정 B')
    expect(state.homeCell.month).toBe(202602)
    expect(state.homeSection).toBe('lob')
    expect(state.from).toBe('home')
  })

  it('탭 상한이면(mayOpen 거짓) 주소를 쌓지 않는다', () => {
    const release = setTabGate(() => false)
    try {
      const view = board(KEYS)
      fireEvent.click(view.container.querySelector('.capa-home-top5-key') as HTMLButtonElement)
      expect(window.location.search).toBe('')
    } finally {
      release()
    }
  })

  it('단추 줄이 없는 응답이면 감싼 칸 없이 그림만 선다', () => {
    const view = board(undefined)
    expect(view.container.querySelector('.capa-home-top5-wrap')).toBeNull()
    expect(view.container.querySelector('.capa-home-top5-key')).toBeNull()
    expect(view.container.querySelectorAll('figure[aria-label="Capa LOB 현황 월"]')).toHaveLength(1)
  })
})
