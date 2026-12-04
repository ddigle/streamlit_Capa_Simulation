// Purpose: 누적 진척 설정 팝업 단추 다섯의 풍선(지금 st.button(help=) — Streamlit 풍선)이 브라우저 title 이 아니라 공용 풍선 부품이고, 잠긴 단추는 감싼 칸이 Tab 차례 · 까닭 풍선을 맡는다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Cumulative } from './api.ts'
import { CumulativeDialog } from './dialogs.tsx'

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
      expect(button, key).not.toBeNull()
      if (!button) continue
      expect(button.getAttribute('title'), key).toBeNull()
      const wrap = button.parentElement as HTMLElement
      expect(wrap.classList.contains('shk-button-tip'), key).toBe(true)
      // 잠긴 단추(기록 없음 · 목표 없음 · 이번 주 값 잠김)는 감싼 칸이 Tab 차례에 든다.
      expect(wrap.getAttribute('tabindex'), key).toBe(button.disabled ? '0' : null)
      fireEvent.pointerEnter(wrap, { pointerType: 'mouse' })
      act(() => {
        vi.advanceTimersByTime(1100)
      })
      const tip = wrap.querySelector('.capa-tip')
      expect(tip?.hasAttribute('hidden'), key).toBe(false)
      expect(tip?.textContent, key).toBe(text)
      fireEvent.pointerLeave(wrap, { pointerType: 'mouse' })
      act(() => {
        vi.advanceTimersByTime(400)
      })
    }
  })
})
