// Purpose: 알림창 규칙 — 칸마다 제 단계 시간 뒤 걷히고(새 칸이 앞 칸 시계를 다시 세우지 않음), 상한 3칸을 넘지 않으며 닫기 단추가 없다(B9).
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AlertNote } from '../api/types.ts'
import { alertsStore } from '../state/alerts.ts'
import { AlertToasts } from './AlertCenter.tsx'

const RULES = { ms: { info: 8000, check: 15000, action: 15000, error: 15000 }, limit: 3 }

function note(code: string, level: AlertNote['level']): AlertNote {
  return { code, kind: 'event', level, short: code, full: code }
}

beforeEach(() => {
  vi.useFakeTimers()
  act(() => {
    for (const id of alertsStore.getState().toasts) alertsStore.getState().dismiss(id)
  })
})

afterEach(() => {
  cleanup()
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

  it('칸은 단계 글자와 짧은 글뿐이고 닫기 단추가 없다 — 제 시간 뒤 걷힌다(지금 alert_center .pop · 누름을 받지 않음)', () => {
    const view = render(<AlertToasts levels={{ check: '확인 필요' }} popups={RULES} />)
    act(() => alertsStore.getState().ingest([note('RS-02', 'check')], { title: '', href: '' }))
    const toast = view.container.querySelector('.capa-toast')
    expect(toast?.textContent).toBe('확인 필요RS-02')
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
        .filter((row) => row.querySelector('.capa-alarm-short')?.textContent === short)
        .map((row) => row.querySelector('.capa-alarm-meta')?.textContent ?? '')
    expect(meta('ZZ-01', 'ZZ-01 a')[0]).toMatch(/범위 바뀜 \d\d:\d\d/)
    expect(meta('ZZ-02', 'ZZ-02 a')[0]).toMatch(/내용 바뀜 \d\d:\d\d/)
    expect(meta('ZZ-02', 'ZZ-02 b')[0]).toContain('열림')
    expect(meta('ZZ-03', 'ZZ-03 a')[0]).toMatch(/해소 \d\d:\d\d/)
  })
})
