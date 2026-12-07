// Purpose: Alarm 판 공정 거르기(개편 views-14) — 거르기 줄에 「공정」 고르기 하나 · 선택지 건수 「DEMO-공정 B (3)」 · 고르면 그 공정 줄만 · 줄마다 「(n)」 · 고른 조건이 거르기 줄에 보임 · 「모든 공정」 복귀.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import type { AlertTable } from '../api/types.ts'
import { alertsStore, type ProcessNote } from '../state/alerts.ts'
import { AlarmPanel } from './AlertCenter.tsx'

const LEVELS = { info: '알림', check: '확인 필요', action: '조치 필요', error: '오류' }
const TEXTS = {
  alarm_title: '알림 모아 보기',
  summary: '안 읽음 {unread} · 전체 {total}',
  read_all: '모두 읽음',
  close: '닫기',
  all: '전체',
  all_pages: '모든 화면',
  level_filter: '단계 거르기',
  page_filter: '화면 거르기',
  hide_resolved: '닫힌 것 숨김',
  empty: '고른 조건의 알림이 없습니다.',
  none: '아직 알림이 없습니다.',
  open: '지금도 있음',
  resolved: '해소 {time}',
  go: '그 화면으로',
}

function table(processes: string[]): AlertTable {
  return { title: '딸린 표', columns: ['호기', '공정'], rows: processes.map((p, k) => [`DEMO-EQ-${k}`, p]), total: processes.length, file: 'demo.csv', shown: {}, help: {} }
}

const note = (code: string, extra: Partial<ProcessNote> = {}): ProcessNote => ({ code, kind: 'event', level: 'check', short: `${code} 글`, full: `${code} 글`, page: 'HOME', href: '', ...extra })

function seed(): void {
  const at = 5_000_000
  alertsStore.getState().ingest([note('DEMO-01', { tables: [table(['DEMO-공정 B', 'DEMO-공정 B', 'DEMO-공정 A'])] })], { title: '', href: '' }, at)
  alertsStore.getState().ingest([note('DEMO-02', { processes: [{ name: 'DEMO-공정 B', label: 'DEMO-공정 B', rows: 4 }] })], { title: '', href: '' }, at + 1)
  alertsStore.getState().ingest([note('DEMO-03', { tables: [table(['DEMO-공정 B'])] })], { title: '', href: '' }, at + 2)
  alertsStore.getState().ingest([note('PAGE-ERR', { level: 'error' })], { title: '', href: '' }, at + 3)
}

const codes = (root: HTMLElement) => [...root.querySelectorAll('.capa-alarm-row')].map((row) => row.getAttribute('data-code'))

beforeEach(() => {
  act(() => alertsStore.setState({ rows: [], toasts: [], live: {}, result: null, placed: null, seen: {} }))
})

afterEach(() => cleanup())

describe('Alarm 판 공정 거르기', () => {
  it('거르기 줄에 공정 고르기 하나 — 「모든 공정」 과 공정마다 걸린 줄 수', () => {
    seed()
    const view = render(<AlarmPanel open onClose={() => {}} onGo={() => {}} levels={LEVELS} texts={TEXTS} />)
    const select = view.getByTestId('capa-alarm-process') as HTMLSelectElement
    expect(select.closest('.capa-alarm-filters')).not.toBeNull()
    expect(select.getAttribute('aria-label')).toBe('공정 거르기')
    expect([...select.options].map((option) => option.textContent)).toEqual(['모든 공정', 'DEMO-공정 B (3)', 'DEMO-공정 A (1)'])
    expect(select.value).toBe('')
    expect(codes(view.container)).toEqual(['PAGE-ERR', 'DEMO-03', 'DEMO-02', 'DEMO-01'])
    expect(view.queryAllByTestId('capa-alarm-proc')).toHaveLength(0)
  })

  it('공정을 고르면 그 공정 줄만 남고 줄마다 딸린 표의 그 공정 줄 수 「(n)」, 고른 조건은 거르기 줄에 보이고 「모든 공정」 으로 돌아온다', () => {
    seed()
    const view = render(<AlarmPanel open onClose={() => {}} onGo={() => {}} levels={LEVELS} texts={TEXTS} />)
    const select = view.getByTestId('capa-alarm-process') as HTMLSelectElement
    fireEvent.change(select, { target: { value: 'DEMO-공정 B' } })
    expect(codes(view.container)).toEqual(['DEMO-03', 'DEMO-02', 'DEMO-01'])
    expect(view.getAllByTestId('capa-alarm-proc').map((node) => node.textContent)).toEqual(['(1)', '(4)', '(2)'])
    expect(select.value).toBe('DEMO-공정 B')
    expect(select.selectedOptions[0]?.textContent).toBe('DEMO-공정 B (3)')
    fireEvent.change(select, { target: { value: 'DEMO-공정 A' } })
    expect(codes(view.container)).toEqual(['DEMO-01'])
    expect(view.getAllByTestId('capa-alarm-proc').map((node) => node.textContent)).toEqual(['(1)'])
    fireEvent.change(select, { target: { value: '' } })
    expect(codes(view.container)).toEqual(['PAGE-ERR', 'DEMO-03', 'DEMO-02', 'DEMO-01'])
    expect(view.queryAllByTestId('capa-alarm-proc')).toHaveLength(0)
  })

  it('공정이 걸린 줄이 없으면 고르기는 「모든 공정」 하나로 잠긴다', () => {
    act(() => alertsStore.getState().ingest([note('PAGE-ERR', { level: 'error' })], { title: '', href: '' }, 1))
    const view = render(<AlarmPanel open onClose={() => {}} onGo={() => {}} levels={LEVELS} texts={TEXTS} />)
    const select = view.getByTestId('capa-alarm-process') as HTMLSelectElement
    expect([...select.options].map((option) => option.textContent)).toEqual(['모든 공정'])
    expect(select.disabled).toBe(true)
  })
})
