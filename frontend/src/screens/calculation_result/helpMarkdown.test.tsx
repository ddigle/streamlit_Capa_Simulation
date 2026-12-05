// Purpose: 시험 — 맡은 화면 제 풍선 ⓘ(산출 결과 · 공정 Capa 상세 · 표준 목표 · 제약)이 지금 help= 처럼 마크다운으로 글을 그린다(굵게 · 막은 글자 역빗금 걷음).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { HelpTip as CalcHelp } from './controls.tsx'
import { Help as PcdHelp } from '../process_capa_detail/Controls.tsx'
import { HelpTip as StcHelp } from '../standard_target_capa/widgets.tsx'
import { Help as CsHelp } from '../constraint_simulation/widgets.tsx'

beforeEach(() => {
  vi.useFakeTimers()
  vi.setSystemTime(Date.now() + 7_200_000)
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

const TEXT = '**계산 밖** — 소요기준 BOX\\_PCB 공정'

describe('화면 제 풍선 마크다운(지금 help=)', () => {
  it.each([
    ['산출 결과', () => <CalcHelp text={TEXT} />],
    ['공정 Capa 상세', () => <PcdHelp text={TEXT} />],
    ['표준 목표', () => <StcHelp text={TEXT} />],
    ['제약', () => <CsHelp text={TEXT} />],
  ])('%s — 닫힌 동안 풍선 칸 없음, 열면 굵게 · 역빗금 걷은 글', (_name, make) => {
    const view = render(make())
    expect(document.querySelectorAll('[role="tooltip"]')).toHaveLength(0)
    const mark = view.getByRole('button')
    fireEvent.focus(mark)
    act(() => {
      vi.advanceTimersByTime(1000)
    })
    const tip = view.getByRole('tooltip')
    expect(tip.querySelector('strong')?.textContent).toBe('계산 밖')
    expect(tip.textContent).toBe('계산 밖 — 소요기준 BOX_PCB 공정')
  })
})
