// Purpose: 시험 — HOME 공정 필터 팝업이 공용 공정 고르기 판에 넘기는 것: 「전체」 는 곧바로 모든 공정으로 되돌리고 공용 공정을 비운 뒤 닫으며 이미 모두면 잠김 · 「적용값 복원」 은 판정 대상으로 되돌림 · 자동 갱신이 뺀 공정의 표식과 값 줄(사람이 다시 켠 공정은 세지 않음).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { homeStore, HOME_TOGGLE_DEFAULTS } from '../../state/home.ts'
import { sharedProcessStore } from '../../state/sharedProcess.ts'
import { ProcessFilterDialog } from './HomeDialogs.tsx'
import type { ProcessFilter } from './types.ts'

const OPTIONS = ['DEMO_A', 'DEMO_B', 'DEMO_C', 'DEMO_D']
const [A, B, C, D] = OPTIONS as [string, string, string, string]
// 판정 대상에 켜진 채 이번 선택지(조회기간)에는 없는 공정.
const HIDDEN = 'DEMO_HIDDEN'
const MARK = '자동 off(확보율 72%, 26.11)'

/** 서버 `process_filter` 와 같은 꼴 — included 는 판정 대상(applied) 가운데 이번 선택지에 있는 것이다. */
function filter(applied: string[], marks: Record<string, string> = {}): ProcessFilter {
  return {
    title: '공정 필터',
    help: 'B/N·확보율 판정에 넣을 공정',
    apply_help: '눌러야 대시보드에 반영됩니다. 닫으면 고른 초안은 버립니다.',
    options: OPTIONS,
    applied,
    included: applied.filter((process) => OPTIONS.includes(process)),
    sections: [{ group: 'sufficient', title: '확보 기준 충족' }],
    no_shortfall: '확보 기준 미달 공정이 없습니다',
    items: OPTIONS.map((process) => ({
      process,
      label: process,
      group: 'sufficient' as const,
      rate: '110%',
      mark: marks[process] ?? null,
      tip_on: `${process} · ON`,
      tip_off: `${process} · OFF`,
    })),
    group_buttons: [],
    labels: {},
  }
}

const key = (name: string) => document.querySelector(`[data-key=home_process_filter_${name}]`) as HTMLButtonElement
const tile = (value: string) => document.querySelector(`[role=option][data-value="${value}"]`) as HTMLButtonElement
const on = () => [...document.querySelectorAll<HTMLElement>('[role=option][aria-selected=true]')].map((node) => node.dataset.value)
const lines = () => [...document.querySelectorAll('.kit-proc-line')].map((node) => node.textContent)

async function open(data: ProcessFilter) {
  vi.stubGlobal(
    'fetch',
    vi.fn(() =>
      Promise.resolve(
        new Response(JSON.stringify({ data: { blocks: { 'home/process_filter': data }, meta: {} } }), {
          status: 200,
          headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
        }),
      ),
    ),
  )
  homeStore.getState().applyProcesses(data.applied)
  sharedProcessStore.getState().publishFromHome(data.applied, OPTIONS)
  homeStore.getState().open('process_filter')
  const view = { toggles: { ...HOME_TOGGLE_DEFAULTS }, basis: null, preset: null, include: data.applied, seen: null, comparison: null, theme: 'light' as const }
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <ProcessFilterDialog open source={{ revision: 'r1', period: [202601, 202612] }} view={view} />
    </QueryClientProvider>,
  )
  await screen.findByRole('listbox')
}

beforeEach(() => {
  homeStore.setState({ include: null, lineClassBase: null, openDialog: null })
  sharedProcessStore.getState().clear()
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('HOME 공정 필터 팝업', () => {
  it('「전체」 는 곧바로 모든 공정을 판정 대상으로 되돌리고(선택지 밖 공정은 그대로) 공용 공정을 비운 뒤 닫는다', async () => {
    await open(filter([B, HIDDEN]))
    expect(sharedProcessStore.getState().values).toEqual([B])
    expect(key('all').disabled).toBe(false)
    act(() => void fireEvent.click(key('all')))
    expect(homeStore.getState().include).toEqual([...OPTIONS, HIDDEN])
    expect(sharedProcessStore.getState().values).toEqual([])
    await waitFor(() => expect(homeStore.getState().openDialog).toBeNull())
  })

  it('이미 모두 판정 대상이면 「전체」 가 잠긴다 — 초안만 꺼도 잠긴 채고 「적용」 은 늘 열려 있다', async () => {
    await open(filter([...OPTIONS, HIDDEN]))
    expect([key('all').disabled, key('apply').disabled]).toEqual([true, false])
    fireEvent.click(tile(A))
    expect([on(), key('all').disabled]).toEqual([[B, C, D], true])
  })

  it('「적용값 복원」 은 초안을 지금 판정 대상으로 되돌리고, 적용은 하지 않는다', async () => {
    await open(filter([B, C, HIDDEN]))
    fireEvent.click(key('all_on'))
    expect(on()).toEqual(OPTIONS)
    fireEvent.click(key('restore'))
    expect(on()).toEqual([B, C])
    expect([homeStore.getState().include, homeStore.getState().openDialog]).toEqual([[B, C, HIDDEN], 'process_filter'])
    act(() => void fireEvent.click(key('apply')))
    expect(homeStore.getState().include).toEqual([B, C, HIDDEN])
    expect(sharedProcessStore.getState().values).toEqual([B, C])
  })

  it('자동 갱신이 뺀 공정은 사람이 끈 공정과 표식이 다르고, 값 줄은 지금 꺼져 있는 것만 센다', async () => {
    await open(filter([C], { [A]: MARK, [B]: MARK }))
    const mark = (value: string) => tile(value).querySelector('.kit-proc-mark')?.textContent
    expect([A, B, C, D].map(mark)).toEqual(['auto_mode', 'auto_mode', 'check', 'remove'])
    const empty = '확보 기준 미달 공정이 없습니다'
    expect(lines()).toEqual([`공식버전 자동 갱신이 뺀 공정 2개 · ${A} ${MARK} · ${B} ${MARK}`, empty])
    fireEvent.click(tile(A))
    expect([mark(A), lines()]).toEqual(['check', [`공식버전 자동 갱신이 뺀 공정 1개 · ${B} ${MARK}`, empty]])
    fireEvent.click(tile(B))
    expect(lines()).toEqual([empty])
  })
})
