// Purpose: 시험 — 시나리오 · 리비전 팝업의 「불러오기」 는 시나리오 · 리비전을 고른 뒤 아래 작업 줄(붙박이 — 리비전이 많아 몸이 굴러도 창 아래 끝) 맨 앞에 서고(보드 답 D2-POPUP P3 · G-08 · 규격 K1), 적용 전 편집이 있을 때 뜨는 「변경을 버리고 불러오기」 확인과 거절 글도 그 줄 앞에 함께 온다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appStore } from '../state/app.ts'
import { ConditionPopups } from './ConditionPopups.tsx'

const PERIOD: [number, number] = [202701, 202712]

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/shell/'))

/** 답에 더 실을 리비전 수(리비전이 많은 목록 — 합성). */
let extraRevisions = 0
/** 「편집 되돌리기」 보냄을 거절할까(거절 글 자리 시험). */
let refuseDiscard = false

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
        ...Array.from({ length: extraRevisions }, (_, index) => ({ id: `rx${index}`, label: `DEMO-r${100 + index}`, caption: '' })),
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
  extraRevisions = 0
  refuseDiscard = false
  vi.stubGlobal('fetch', async (input: string) => {
    const path = new URL(input, 'http://capa.test').pathname.replace('/api/v1', '')
    const headers = { 'X-Capa-Api': '1', 'X-Capa-Draft': '-', 'Content-Type': 'application/json' }
    if (refuseDiscard && path === '/scenario-edits/discard') {
      return new Response(JSON.stringify({ error: 'demo_refused', message: 'DEMO 거절' }), { status: 409, headers })
    }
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

function popup() {
  render(
    <QueryClientProvider client={client}>
      <ConditionPopups open="scenario" activeScreen="home" onClose={() => {}} onGo={() => {}} />
    </QueryClientProvider>,
  )
}

const q = (key: string) => document.querySelector(`[data-key=${key}]`)

describe('시나리오 · 리비전 팝업 「불러오기」 자리', () => {
  it.each([
    ['리비전 둘', 0],
    ['리비전 열다섯(합성 — 몸이 굴러가는 목록)', 13],
  ])('%s — 고르기 뒤 아래 작업 줄 맨 앞, 확인 칸도 그 줄 앞에 함께 · 몸 밖 붙박이 줄', async (_name, extra) => {
    extraRevisions = extra
    popup()
    await waitFor(() => expect(q('sidebar_discard_unsaved_changes')).not.toBeNull())
    const load = q('sidebar_load_revision')!
    const discard = q('sidebar_discard_unsaved_changes')!
    const select = q('sidebar_scenario_select')!
    const radio = q('sidebar_revision_select')!
    expect(radio.querySelectorAll('input[type=radio]').length).toBe(2 + extra)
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
    // 그 줄과 확인 칸은 굴러가는 몸 밖 — 팝업 끝 아래 작업 줄(붙박이)에 확인 칸 → 단추 줄 차례로 선다.
    const dialog = row.closest('dialog')!
    const foot = row.closest('.stl-dialog-foot')!
    expect(foot.parentElement).toBe(dialog)
    expect(dialog.lastElementChild).toBe(foot)
    expect(foot.previousElementSibling?.className).toBe('stl-dialog-body')
    expect([...foot.children].map((node) => node.getAttribute('data-key') ?? node.className)).toEqual(['sidebar_discard_unsaved_changes', 'cnd-actions'])
    expect(dialog.querySelector('.stl-dialog-body')!.contains(load)).toBe(false)
  })

  it('거절 글은 고르기 뒤 · 확인 칸 앞(아래 작업 줄 맨 앞)에 선다', async () => {
    refuseDiscard = true
    popup()
    await waitFor(() => expect(q('sidebar_reset_active_scenario')).not.toBeNull())
    fireEvent.click(q('sidebar_reset_active_scenario')!)
    await waitFor(() => expect(document.querySelector('.stl-notice[data-kind=error]')).not.toBeNull())
    const notice = document.querySelector('.stl-notice[data-kind=error]')!
    expect(notice.textContent).toContain('DEMO 거절')
    const foot = notice.closest('.stl-dialog-foot')!
    expect(foot).not.toBeNull()
    expect(after(notice, q('sidebar_revision_select')!)).toBe(true)
    expect([...foot.children].map((node) => node.getAttribute('data-key') ?? node.className)).toEqual([
      'stl-notice',
      'sidebar_discard_unsaved_changes',
      'cnd-actions',
    ])
  })

  it('아래 작업 줄은 st.dialog 굴림 칸 아래 끝에 붙는다(sticky · 바탕색) — 짧을 때는 본문 끝 칸과 같은 틈', () => {
    const css = fs.readFileSync(`${src}/ui/stlike/stlike.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
    const block = (selector: string) => {
      const at = css.indexOf(`${selector} {`)
      return at < 0 ? '' : css.slice(at, css.indexOf('}', at))
    }
    const foot = block('.stl-dialog-foot')
    for (const line of ['position: sticky;', 'bottom: 0;', 'background: var(--st-background-color);', 'gap: 14px;', 'padding: 14px 1.5rem 1.5rem;']) {
      expect([line, foot.includes(line)]).toEqual([line, true])
    }
    expect(block('.stl-dialog-body:has(+ .stl-dialog-foot)')).toContain('padding-bottom: 0;')
  })
})
