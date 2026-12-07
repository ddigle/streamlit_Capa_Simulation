// Purpose: 알림창 규칙 — 칸마다 제 단계 시간 뒤 걷히고(새 칸이 앞 칸 시계를 다시 세우지 않음), 상한 3칸을 넘지 않으며 닫기 단추가 없고, 같은 알림은 한 칸 「×n」(B9 · T7).
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AlertNote } from '../api/types.ts'
import { alertsStore } from '../state/alerts.ts'
import { AlertToasts } from './AlertCenter.tsx'

const ATTENTION = { attention_ms: 450, easing: 'cubic-bezier(0.5, 1, 0.89, 1)', hit_ms: 900, fade_ms: 160, still_ms: 1600 }
const RULES = { ms: { info: 8000, check: 15000, action: 15000, error: 15000 }, limit: 3, repeat_ms: 60000, attention: ATTENTION }

function note(code: string, level: AlertNote['level']): AlertNote {
  return { code, kind: 'event', level, short: code, full: code }
}

beforeEach(() => {
  vi.useFakeTimers()
  // 시험마다 빈 알림 칸에서 — 같은 코드 + 짧은 글의 앞 시험 줄 · 칸 거동이 남으면 「×n」 으로 묶인다.
  act(() => alertsStore.setState({ rows: [], toasts: [], live: {}, result: null, placed: null, seen: {} }))
})

afterEach(() => {
  cleanup()
  for (const frame of document.querySelectorAll('.capa-toast-frame')) frame.remove()
  vi.useRealTimers()
})

describe('알림창', () => {
  it('새 칸이 와도 앞 칸은 제 시간(안내 8초)에 걷힌다', () => {
    const view = render(<AlertToasts levels={{}} popups={RULES} />)
    act(() => alertsStore.getState().ingest([note('FL-01', 'info')], { title: '', href: '' }))
    act(() => vi.advanceTimersByTime(5000))
    act(() => alertsStore.getState().ingest([note('FL-02', 'info')], { title: '', href: '' }))
    act(() => vi.advanceTimersByTime(3500))
    const codes = [...view.container.querySelectorAll('.capa-toast')].map((node) => node.getAttribute('data-code'))
    expect(codes).toEqual(['FL-02'])
  })

  it('경고 · 오류는 15초, 상한 3칸을 넘으면 단계가 가장 낮은 칸부터 걷는다(UI-NTF-01)', () => {
    const view = render(<AlertToasts levels={{}} popups={RULES} />)
    act(() =>
      alertsStore
        .getState()
        .ingest([note('A', 'error'), note('B', 'check'), note('C', 'info'), note('D', 'action')], { title: '', href: '' }),
    )
    const codes = () => [...view.container.querySelectorAll('.capa-toast')].map((node) => node.getAttribute('data-code'))
    expect(codes()).toEqual(['A', 'B', 'D'])
    act(() => vi.advanceTimersByTime(9000))
    expect(codes()).toEqual(['A', 'B', 'D'])
    act(() => vi.advanceTimersByTime(7000))
    expect(codes()).toEqual([])
  })

  it('알림 하나와 확인 필요 셋이 함께 서면 알림을 걷는다 — 같은 단계면 먼저 선 칸부터', () => {
    const view = render(<AlertToasts levels={{}} popups={RULES} />)
    const state = (code: string, level: AlertNote['level']): AlertNote => ({ ...note(code, level), kind: 'state', active: true, fp: code })
    act(() =>
      alertsStore
        .getState()
        .ingest([state('RS-02', 'check'), state('RS-07', 'check'), state('RS-05', 'check'), state('RS-04', 'info')], { title: '', href: '' }),
    )
    const codes = () => [...view.container.querySelectorAll('.capa-toast')].map((node) => node.getAttribute('data-code'))
    expect(codes()).toEqual(['RS-02', 'RS-07', 'RS-05'])
    act(() => alertsStore.getState().ingest([note('X', 'check')], { title: '', href: '' }))
    expect(codes()).toEqual(['RS-07', 'RS-05', 'X'])
  })

  it('방금 누른 동작의 결과 칸은 넘침에서 걷지 않고 넷째 칸으로 선다', () => {
    const view = render(<AlertToasts levels={{}} popups={RULES} />)
    const codes = () => [...view.container.querySelectorAll('.capa-toast')].map((node) => node.getAttribute('data-code'))
    act(() => alertsStore.getState().ingest([note('A', 'check'), note('B', 'check'), note('C', 'check')], { title: '', href: '' }))
    act(() => alertsStore.getState().ingest([note('FL-01', 'info')], { title: '', href: '' }))
    expect(codes()).toEqual(['A', 'B', 'C', 'FL-01'])
    act(() => alertsStore.getState().ingest([note('D', 'check')], { title: '', href: '' }))
    expect(codes()).toEqual(['B', 'C', 'FL-01', 'D'])
    // 결과 칸이 제 시간(안내 8초)에 걷히면 상한은 다시 세 칸이다.
    act(() => vi.advanceTimersByTime(8500))
    expect(codes()).toEqual(['B', 'C', 'D'])
    act(() => alertsStore.getState().ingest([note('E', 'info')], { title: '', href: '' }))
    expect(codes()).toEqual(['B', 'C', 'D'])
  })

  it('같은 알림이 떠 있는 동안 다시 나면 새 칸 없이 앞 칸이 구석으로 옮아 「×2」 · 그 칸 시계만 다시 선다(shell-05)', () => {
    const view = render(<AlertToasts levels={{ action: '조치 필요' }} popups={RULES} />)
    const toasts = () => [...view.container.querySelectorAll('.capa-toast')].map((node) => node.textContent)
    act(() => alertsStore.getState().ingest([note('TAB-01', 'action'), note('B', 'check')], { title: '', href: '' }))
    expect(toasts()).toEqual(['조치 필요TAB-01', 'checkB'])
    act(() => vi.advanceTimersByTime(10_000))
    act(() => alertsStore.getState().ingest([note('TAB-01', 'action')], { title: '', href: '' }))
    expect(toasts()).toEqual(['checkB', '조치 필요TAB-01×2'])
    // 반복 때만 창 가장자리 테두리가 그 칸으로 모인다(움직임을 그릴 수 있는 곳 — 단계 색).
    act(() => vi.advanceTimersByTime(50))
    expect(document.querySelector('.capa-toast-frame')?.getAttribute('data-level')).toBe('action')
    // B 는 제 시간(15초)에 걷히고, 다시 선 TAB-01 은 다시 선 때부터 15초를 센다.
    act(() => vi.advanceTimersByTime(5500))
    expect(toasts()).toEqual(['조치 필요TAB-01×2'])
    act(() => vi.advanceTimersByTime(9000))
    expect(toasts()).toEqual(['조치 필요TAB-01×2'])
    act(() => vi.advanceTimersByTime(1000))
    expect(toasts()).toEqual([])
    // 걷힌 지 반복 창(60초) 안이면 「×3」 으로 다시 선다.
    act(() => vi.advanceTimersByTime(30_000))
    act(() => alertsStore.getState().ingest([note('TAB-01', 'action')], { title: '', href: '' }))
    expect(toasts()).toEqual(['조치 필요TAB-01×3'])
  })

  it('처음 선 칸은 「×n」 · 시선 끌기가 없고, 반복으로 다시 선 칸만 한 번 끈다(움직임 줄이기 — 움직이지 않는 윤곽 1.6초)', () => {
    const calm = vi.spyOn(window, 'matchMedia').mockImplementation(
      (query: string) => ({ matches: query.includes('reduce'), media: query, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList,
    )
    try {
      const view = render(<AlertToasts levels={{}} popups={RULES} />)
      const toast = () => view.container.querySelector('.capa-toast')
      act(() => alertsStore.getState().ingest([note('TAB-01', 'action')], { title: '', href: '' }))
      act(() => vi.advanceTimersByTime(100))
      expect(toast()?.className).toBe('capa-toast')
      expect(toast()?.querySelector('.capa-toast-times')?.textContent).toBe('')
      act(() => alertsStore.getState().ingest([note('TAB-01', 'action')], { title: '', href: '' }))
      act(() => vi.advanceTimersByTime(100))
      expect(toast()?.classList.contains('is-still')).toBe(true)
      act(() => vi.advanceTimersByTime(1600))
      expect(toast()?.classList.contains('is-still')).toBe(false)
      expect(document.querySelector('.capa-toast-frame')).toBeNull()
    } finally {
      calm.mockRestore()
    }
  })

  it('넘침이 곧바로 걷은 칸은 보인 적이 없어 반복 창을 열지 않는다 — 다음 같은 알림은 「×n」 없는 새 칸(지금 hidePopup 의 seen)', () => {
    const view = render(<AlertToasts levels={{}} popups={RULES} />)
    const toasts = () => [...view.container.querySelectorAll('.capa-toast')].map((node) => node.getAttribute('data-code') + (node.querySelector('.capa-toast-times')?.textContent ?? ''))
    act(() => alertsStore.getState().ingest([note('E1', 'error'), note('E2', 'error'), note('E3', 'error')], { title: '', href: '' }))
    act(() => alertsStore.getState().ingest([note('X', 'info')], { title: '', href: '' }))
    expect(toasts()).toEqual(['E1', 'E2', 'E3'])
    // 오류 칸이 제 시간(15초)에 걷힌 뒤, 반복 창(60초) 안에 같은 알림이 다시 나도 새 칸이다.
    act(() => vi.advanceTimersByTime(16_000))
    act(() => alertsStore.getState().ingest([note('X', 'info')], { title: '', href: '' }))
    expect(toasts()).toEqual(['X'])
  })

  it('새 칸은 제 시간을 새로 센다 — 같은 상태 열쇠의 떠 있던 칸을 걷고 선 새 칸도 앞 칸 시계를 잇지 않고 15초를 다 선다(개편 toast-timer (가))', () => {
    const view = render(<AlertToasts levels={{}} popups={RULES} />)
    const state = (fp: string): AlertNote => ({ code: 'ST-09', kind: 'state', level: 'check', short: `상태 ${fp}`, full: fp, scope: 's', fp, active: true })
    const shown = () => [...view.container.querySelectorAll('.capa-toast-text')].map((node) => node.textContent)
    act(() => alertsStore.getState().ingest([state('a')], { title: '', href: '' }))
    act(() => vi.advanceTimersByTime(10_000))
    act(() => alertsStore.getState().ingest([state('b')], { title: '', href: '' }))
    expect(shown()).toEqual(['상태 b'])
    act(() => vi.advanceTimersByTime(14_900))
    expect(shown()).toEqual(['상태 b'])
    act(() => vi.advanceTimersByTime(200))
    expect(shown()).toEqual([])
    // 앞 칸이 걷힌 뒤 새 지문 — 제 시간(15초)을 다 선다.
    act(() => alertsStore.getState().ingest([state('c')], { title: '', href: '' }))
    act(() => vi.advanceTimersByTime(14_900))
    expect(shown()).toEqual(['상태 c'])
    act(() => vi.advanceTimersByTime(200))
    expect(shown()).toEqual([])
  })

  it('칸은 단계 글자와 짧은 글뿐이고 닫기 단추가 없다 — 제 시간 뒤 걷힌다(지금 alert_center .pop · 누름을 받지 않음)', () => {
    const view = render(<AlertToasts levels={{ check: '확인 필요' }} popups={RULES} />)
    act(() => alertsStore.getState().ingest([note('RS-02', 'check')], { title: '', href: '' }))
    const toast = view.container.querySelector('.capa-toast')
    expect(toast?.textContent).toBe('확인 필요RS-02')
    // 글자 언어는 칸이 따로 달지 않고 문서(index.html en — 지금 알림 칸 문서와 같음)를 따른다.
    expect(view.getByTestId('capa-toasts').hasAttribute('lang')).toBe(false)
    expect(view.container.querySelectorAll('.capa-toasts button')).toHaveLength(0)
  })
})

describe('Alarm 패널 닫힌 까닭', () => {
  it('닫힌 상태 줄은 까닭대로 범위 바뀜 · 내용 바뀜 · 해소 글을 단다(지금 alert_center 패널)', async () => {
    const { AlarmPanel } = await import('./AlertCenter.tsx')
    const texts = { open: '열림', resolved: '해소 {time}', scope_moved: '범위 바뀜 {time}', content_moved: '내용 바뀜 {time}' }
    const state = (code: string, scope: string, fp: string, active = true): AlertNote => ({
      code,
      kind: 'state',
      level: 'check',
      short: `${code} ${fp}`,
      full: `${code} ${fp}`,
      scope,
      fp: active ? fp : '',
      active,
    })
    act(() => {
      const ingest = alertsStore.getState().ingest
      ingest([state('ZZ-01', 's1', 'a'), state('ZZ-02', 's1', 'a'), state('ZZ-03', 's1', 'a')], { title: '', href: '' })
      ingest([state('ZZ-01', 's2', '', false), state('ZZ-02', 's1', 'b'), state('ZZ-03', 's1', '', false)], { title: '', href: '' })
    })
    const view = render(<AlarmPanel open onClose={() => undefined} onGo={() => undefined} levels={{}} texts={texts} />)
    const meta = (code: string, short: string) =>
      [...view.container.querySelectorAll(`.capa-alarm-row[data-code="${code}"]`)]
        .filter((row) => row.querySelector('.capa-alarm-tx')?.textContent === short)
        .map((row) => row.querySelector('.capa-alarm-meta')?.textContent ?? '')
    expect(meta('ZZ-01', 'ZZ-01 a')[0]).toMatch(/범위 바뀜 \d\d:\d\d/)
    expect(meta('ZZ-02', 'ZZ-02 a')[0]).toMatch(/내용 바뀜 \d\d:\d\d/)
    expect(meta('ZZ-02', 'ZZ-02 b')[0]).toContain('열림')
    expect(meta('ZZ-03', 'ZZ-03 a')[0]).toMatch(/해소 \d\d:\d\d/)
  })
})
