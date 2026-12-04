// Purpose: 누적 진척 설정 팝업 단추 다섯 · 기준선 저장(제출 · 막힘) 풍선(지금 st.button · st.form_submit_button(help=) — Streamlit 풍선)이 브라우저 title 이 아니라 공용 풍선 부품이고, 잠긴 단추는 감싼 칸이 Tab 차례 · 까닭 풍선을 맡는다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Baselines, Cumulative } from './api.ts'
import { BaselineSave, CumulativeDialog } from './dialogs.tsx'

const DATA: Cumulative = {
  title: '누적 진척 설정',
  help: '',
  canLog: true,
  canGoal: true,
  daysMax: 9999,
  error: null,
  records: [],
  thisWeek: '26-W49',
  weeks: [{ week: '26-W49', days: null }],
  goal: null,
  goalWeeks: ['26-W52'],
  goalVersion: 0,
  fill: { locked: true, help: '이번 주 화면 합계가 없어 넣을 수 없습니다.', days: null, token: null },
}

const KEYS = {
  shortening_cumulative_record_save: '고른 주차의 단축 필요일수를 모두가 보는 누적 진척 기록에 남깁니다(있으면 고칩니다).',
  shortening_cumulative_fill_this_week: '이번 주 화면 합계가 없어 넣을 수 없습니다.',
  shortening_cumulative_record_delete: '이 주에는 기록이 없습니다.',
  shortening_cumulative_goal_save: '모두가 보는 최종 목표(일수 · 주차)로 저장합니다 — 머리 띠 · 주차별 그림의 목표선이 바뀝니다.',
  shortening_cumulative_goal_clear: '지울 목표가 없습니다.',
} as const

function hoverText(wrap: HTMLElement): string | null {
  fireEvent.pointerEnter(wrap, { pointerType: 'mouse' })
  act(() => {
    vi.advanceTimersByTime(1100)
  })
  const tip = wrap.querySelector('.capa-tip')
  const text = tip && !tip.hasAttribute('hidden') ? tip.textContent : null
  fireEvent.pointerLeave(wrap, { pointerType: 'mouse' })
  act(() => {
    vi.advanceTimersByTime(400)
  })
  return text
}

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('누적 진척 설정 단추 풍선', () => {
  it('puts each help on the shared bubble, not a browser title, and lets a locked button speak through its wrap', () => {
    vi.useFakeTimers()
    const { container } = render(
      <CumulativeDialog open data={DATA} onClose={() => {}} notify={() => {}} refresh={() => Promise.resolve(DATA)} fillQuery={() => new URLSearchParams()} />,
    )
    for (const [key, text] of Object.entries(KEYS)) {
      const button = container.querySelector<HTMLButtonElement>(`[data-key=${key}]`)
      if (!button) throw new Error(`단추 없음 ${key}`)
      const wrap = button.parentElement as HTMLElement
      // 잠긴 단추(기록 없음 · 목표 없음 · 이번 주 값 잠김)는 감싼 칸이 Tab 차례에 든다.
      const seen = {
        key,
        title: button.getAttribute('title'),
        wrapped: wrap.classList.contains('shk-button-tip'),
        tabindex: wrap.getAttribute('tabindex'),
        tip: hoverText(wrap),
      }
      expect(seen).toEqual({ key, title: null, wrapped: true, tabindex: button.disabled ? '0' : null, tip: text })
    }
  })
})

const BASELINES: Baselines = {
  read: true,
  gone: null,
  options: [],
  compare: '진척 비교',
  compareHelp: '',
  selected: null,
  canSave: true,
  defaultName: '2026-12-05 기준선',
  nameMax: 40,
  savedByMax: 40,
  saveHelp: '지금 계획의 다섯 목표 결과를 그대로 얼립니다.',
  nameHelp: '목록에서 이 이름으로 고릅니다.',
}


describe('기준선 저장 단추 풍선', () => {
  it('puts the submit help and the blocked reason on the shared bubble around a full-width button', () => {
    vi.useFakeTimers()
    for (const refusal of [null, '저장하지 않은 시나리오 편집이 있어 기준선을 저장하지 않습니다.']) {
      const { container, unmount } = render(
        <BaselineSave baselines={BASELINES} refusal={refusal} token="t" query={() => new URLSearchParams()} notify={() => {}} onSaved={() => {}} />,
      )
      fireEvent.click(container.querySelector('.shk-popover > button') as HTMLElement)
      const wrap = container.querySelector<HTMLElement>('.shk-button-tip')
      if (!wrap) throw new Error(`풍선 칸 없음 ${String(refusal)}`)
      expect(wrap.getAttribute('data-stretch')).toBe('true')
      const button = wrap.querySelector('button') as HTMLButtonElement
      expect(button.getAttribute('title')).toBeNull()
      expect(button.disabled).toBe(refusal !== null)
      expect(wrap.getAttribute('tabindex')).toBe(refusal !== null ? '0' : null)
      expect(hoverText(wrap)).toBe(refusal ?? BASELINES.saveHelp)
      unmount()
    }
  })
})
