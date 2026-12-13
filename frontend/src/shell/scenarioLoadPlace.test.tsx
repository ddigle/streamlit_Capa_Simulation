// Purpose: 시험 — 시나리오 · 리비전 팝업의 「불러오기」 는 시나리오 · 리비전을 고른 뒤 본문 끝 아래 줄 맨 앞에 서고(보드 답 D2-POPUP P3 · G-08), 적용 전 편집이 있을 때 뜨는 「변경을 버리고 불러오기」 확인과 거절 글도 그 줄 곁 아래로 함께 온다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appStore } from '../state/app.ts'
import { ConditionPopups } from './ConditionPopups.tsx'

const PERIOD: [number, number] = [202701, 202712]

function answer(path: string): unknown {
  if (path === '/scenario-edits/state') {
    return {
      unsaved: true,
      pending: ['기준 정보 · UPEH 2칸'],
      can_save: false,
      texts: { modes: ['불러오기', '새 리비전 저장'], discard: '변경을 버리고 불러오기', discard_lock: '체크하세요', pending_notice: '', reset: '편집 되돌리기' },
    }
  }
  if (path === '/shell/scenario-picker') {
    return {
      title: '시나리오·리비전',
      mode: '',
      head: { text: '올라와 있음 · DEMO', badge: null },
      head_empty: '',
      empty: null,
      scenarios: [{ id: 's1', label: 'DEMO-SIM-01' }],
      picked: 's1',
      revisions: [
        { id: 'r3', label: 'r3', caption: '' },
        { id: 'r2', label: 'r2', caption: '' },
      ],
      seed: 'r3',
      no_revisions: null,
      texts: { load: '불러오기', scenario: '시나리오', revision: '리비전', rename: '시나리오 관리에서 이름 바꾸기' },
    }
  }
  return {}
}

let client: QueryClient

beforeEach(() => {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  vi.stubGlobal('fetch', async (input: string) => {
    const path = new URL(input, 'http://capa.test').pathname.replace('/api/v1', '')
    const headers = { 'X-Capa-Api': '1', 'X-Capa-Draft': '-', 'Content-Type': 'application/json' }
    return new Response(JSON.stringify({ data: answer(path), alerts: [], versions: {} }), { status: 200, headers })
  })
  appStore.setState({ revision: 'r3', period: PERIOD, resolved: true, editsGen: 0, loads: 0 })
})

afterEach(() => {
  cleanup()
  client.clear()
  vi.unstubAllGlobals()
})

/** 팝업 몸 안 차례에서 a 가 b 보다 뒤인가. */
function after(a: Element, b: Element): boolean {
  return Boolean(b.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING)
}

describe('시나리오 · 리비전 팝업 「불러오기」 자리', () => {
  it('고르기(시나리오 · 리비전 · 이름 바꾸기 길) 뒤 본문 끝 아래 줄 맨 앞 — 확인 칸도 함께 아래로', async () => {
    render(
      <QueryClientProvider client={client}>
        <ConditionPopups open="scenario" activeScreen="home" onClose={() => {}} onGo={() => {}} />
      </QueryClientProvider>,
    )
    const q = (key: string) => document.querySelector(`[data-key=${key}]`)
    await waitFor(() => expect(q('sidebar_discard_unsaved_changes')).not.toBeNull())
    const load = q('sidebar_load_revision')!
    const discard = q('sidebar_discard_unsaved_changes')!
    const select = q('sidebar_scenario_select')!
    const radio = q('sidebar_revision_select')!
    // 「불러오기」 · 확인 칸은 고르기 칸들 뒤.
    for (const pick of [select, radio]) {
      expect(after(load, pick)).toBe(true)
      expect(after(discard, pick)).toBe(true)
    }
    // 줄 맨 앞은 주 단추 「불러오기」, 그 뒤 「편집 되돌리기」.
    const row = load.closest('.cnd-actions')!
    expect([...row.querySelectorAll('[data-key]')].map((node) => node.getAttribute('data-key'))).toEqual([
      'sidebar_load_revision',
      'sidebar_reset_active_scenario',
    ])
    // 그 줄은 몸의 맨 끝이다(뒤에 고르기 칸이 없다).
    const body = row.closest('.stl-dialog-body')!
    expect(body.lastElementChild).toBe(row)
  })
})
