// Purpose: 시험 — HOME 눕힌 B/N Top 5(개편 views-33): 줄마다 얹은 단추로 Tab · Enter 하면 그 공정 · 그 달의 공정 Capa 상세로 가고(탭 상한이면 옮기지 않음), 단추 줄이 없는 응답은 그림만 그린다.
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
const KEYS: Top5Key[] = [
  { label: '26.01 · DEMO-공정 A · 확보율 82%', left: 0, top: 321, width: 100, height: 56, link: ['DEMO-공정 A', 202601, 0.82, 0.82, 3, 4, 0] },
  { label: '26.01 · DEMO-공정 B · 확보율 97%', left: 0, top: 377, width: 100, height: 56, link: ['DEMO-공정 B', 202601, 0.97, 0.97, 5, 5, 0] },
]

function board(keys?: Top5Key[]) {
  return render(
    <HomeBoard
      layout={LAYOUT}
      sections={SECTIONS}
      monthLabels={['26.01']}
      leadingPast={0}
      figures={{}}
      toggles={{ home_show_advance: false }}
      sheet={null}
      top5Keys={keys}
    />,
  )
}

afterEach(() => {
  cleanup()
  window.history.replaceState(null, '', '/')
})

describe('눕힌 B/N Top 5 줄 단추', () => {
  it('줄마다 이름 붙은 단추가 그 줄 자리에 서고 Enter(누름)로 공정 Capa 상세 주소 · 누른 칸 값을 싣는다', () => {
    const view = board(KEYS)
    const buttons = [...view.container.querySelectorAll<HTMLButtonElement>('.capa-home-top5-key')]
    expect(buttons.map((button) => button.getAttribute('aria-label'))).toEqual(KEYS.map((key) => key.label))
    expect(buttons[1]?.style.top).toBe('377px')
    expect(buttons[1]?.style.height).toBe('56px')
    buttons[1]?.focus()
    expect(document.activeElement).toBe(buttons[1])
    fireEvent.click(buttons[1] as HTMLButtonElement)
    const query = new URLSearchParams(window.location.search)
    expect(query.get('process')).toBe('DEMO-공정 B')
    expect(query.get('month')).toBe('202601')
    const state = window.history.state as { homeCell: { process: string; month: number }; homeSection: string; from: string }
    expect(state.homeCell.process).toBe('DEMO-공정 B')
    expect(state.homeCell.month).toBe(202601)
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
  })
})
