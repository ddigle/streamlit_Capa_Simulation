// Purpose: Alarm 공정 거르기(개편 views-14) — 줄마다 딸린 표의 공정(서버 processes · 없으면 표의 「공정」 칸), visibleRows 공정 거르기(공정 없는 줄 숨김 · 「모든 공정」 복귀), 고를 거리 건수 · 줄마다 그 공정 줄 수.
import { beforeEach, describe, expect, it } from 'vitest'
import type { AlertNote, AlertTable } from '../api/types.ts'
import {
  NO_FILTER,
  alarmProcesses,
  alertsStore,
  processRows,
  rowProcesses,
  tableProcesses,
  visibleRows,
  type ProcessNote,
} from './alerts.ts'

function table(processes: (string | null)[], shown: Record<string, string> = {}): AlertTable {
  return {
    title: '딸린 표',
    columns: ['호기', '공정'],
    rows: processes.map((process, k) => [`DEMO-EQ-${k + 1}`, process]),
    total: processes.length,
    file: 'demo.csv',
    shown: Object.keys(shown).length ? { 공정: shown } : {},
    help: {},
  }
}

const note = (code: string, extra: Partial<ProcessNote> = {}): ProcessNote => ({
  code,
  kind: 'event',
  level: 'check',
  short: `${code} 글`,
  full: `${code} 글`,
  page: 'HOME',
  href: '',
  ...extra,
})

beforeEach(() => {
  alertsStore.setState({ rows: [], toasts: [], live: {}, result: null, placed: null, seen: {} })
})

describe('Alarm 공정 거르기', () => {
  it('딸린 표의 공정 — 서버와 같은 셈(처음 나온 차례 · 빈 값 뺌 · 표시명)', () => {
    expect(tableProcesses([table(['DEMO-공정 B', 'DEMO-공정 A', 'DEMO-공정 B', null, ' '])])).toEqual([
      { name: 'DEMO-공정 B', label: 'DEMO-공정 B', rows: 2 },
      { name: 'DEMO-공정 A', label: 'DEMO-공정 A', rows: 1 },
    ])
    expect(tableProcesses([table(['P-B'], { 'P-B': 'DEMO-공정 B' })])).toEqual([{ name: 'P-B', label: 'DEMO-공정 B', rows: 1 }])
    expect(tableProcesses([{ ...table(['P-B']), columns: ['호기', '공정소분류'] }])).toEqual([])
  })

  it('서버가 실은 processes 를 줄에 싣고, 없으면 딸린 표에서 뽑는다', () => {
    const at = 1_000_000
    alertsStore.getState().ingest(
      [note('DEMO-01', { processes: [{ name: 'DEMO-공정 B', label: 'DEMO-공정 B', rows: 3 }] })],
      { title: '', href: '' },
      at,
    )
    alertsStore.getState().ingest([note('DEMO-02', { tables: [table(['DEMO-공정 A'])] })], { title: '', href: '' }, at + 1)
    alertsStore.getState().ingest([note('DEMO-03')], { title: '', href: '' }, at + 2)
    const rows = alertsStore.getState().rows
    expect(rows.map((row) => rowProcesses(row).map((hit) => `${hit.name}:${hit.rows}`))).toEqual([['DEMO-공정 B:3'], ['DEMO-공정 A:1'], []])
    expect(rows[2]).not.toHaveProperty('processes')
  })

  it('공정을 고르면 그 공정이 걸린 줄만 · 공정 없는 줄은 숨고, 「모든 공정」 이면 모두 돌아온다', () => {
    const at = 2_000_000
    alertsStore.getState().ingest([note('DEMO-01', { tables: [table(['DEMO-공정 B', 'DEMO-공정 B', 'DEMO-공정 A'])] })], { title: '', href: '' }, at)
    alertsStore.getState().ingest([note('DEMO-02', { tables: [table(['DEMO-공정 B'])] })], { title: '', href: '' }, at + 1)
    alertsStore.getState().ingest([note('PAGE-ERR', { level: 'error' } as Partial<AlertNote>)], { title: '', href: '' }, at + 2)
    const rows = alertsStore.getState().rows
    const codes = (process: string | undefined) => visibleRows(rows, { ...NO_FILTER, ...(process === undefined ? {} : { process }) }).map((row) => row.code)
    expect(codes(undefined)).toEqual(['PAGE-ERR', 'DEMO-02', 'DEMO-01'])
    expect(codes('DEMO-공정 B')).toEqual(['DEMO-02', 'DEMO-01'])
    expect(codes('DEMO-공정 A')).toEqual(['DEMO-01'])
    expect(codes('')).toEqual(['PAGE-ERR', 'DEMO-02', 'DEMO-01'])
    // 고를 거리 — 공정마다 걸린 줄 수(가장 새 줄의 것부터).
    expect(alarmProcesses(rows)).toEqual([
      { name: 'DEMO-공정 B', label: 'DEMO-공정 B', count: 2 },
      { name: 'DEMO-공정 A', label: 'DEMO-공정 A', count: 1 },
    ])
    // 줄마다 그 공정 줄 수 — 거르지 않으면 null.
    const first = rows.find((row) => row.code === 'DEMO-01')
    expect(first && [processRows(first, 'DEMO-공정 B'), processRows(first, 'DEMO-공정 A'), processRows(first, '')]).toEqual([2, 1, null])
  })

  it('같은 사건이 다시 나면 공정은 딸린 표를 따른다(새 표가 없으면 앞 공정 그대로)', () => {
    const at = 3_000_000
    alertsStore.getState().ingest([note('DEMO-01', { tables: [table(['DEMO-공정 B'])], processes: [{ name: 'DEMO-공정 B', label: 'DEMO-공정 B', rows: 1 }] })], { title: '', href: '' }, at)
    alertsStore.getState().ingest([note('DEMO-01')], { title: '', href: '' }, at + 1)
    const kept = alertsStore.getState().rows[0]
    expect(kept && rowProcesses(kept).map((hit) => hit.name)).toEqual(['DEMO-공정 B'])
    alertsStore.getState().ingest([note('DEMO-01', { tables: [table(['DEMO-공정 C'])] })], { title: '', href: '' }, at + 2)
    const row = alertsStore.getState().rows[0]
    expect(row && rowProcesses(row).map((hit) => hit.name)).toEqual(['DEMO-공정 C'])
  })
})
