// Purpose: 시험 — Admin 「접속 명단」 초안이 업무 키 단위로 붙고(명단이 다시 와도 제 줄) · 저장 본문 · 쓴 줄 걷기 · 그 사이 바뀐 줄 걷기가 맞고,
// 펼침이 지금 차례(작업 줄 → 곁 거절 상자 → 명단 표 → 새 사람 표 → 최근 등록 · 빼기)로 서며 저장 판 문제는 곁 상자에 남는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { writeScreenValue } from '../../state/screenValues.ts'
import type { AccessSection } from './api.ts'
import { AccessListPanel, draftFrom, dropStale, EMPTY_DRAFT, forgetDone, listedRows, saveBody, type AccessDraft } from './AccessList.tsx'

type Listed = Extract<AccessSection, { read: true }>

const SECTION: Listed = {
  visible: true,
  read: true,
  title: '접속 명단',
  save: '저장',
  save_help: '저장 풍선',
  discard: '편집 취소',
  discard_help: '버림 풍선',
  reread: '다시 읽기',
  new_title: '새로 넣을 사람',
  recent: '최근 등록 · 빼기(30일)',
  caption: '버전 1 · 명단 3 · 개발자 1(환경변수 1)',
  revision: 1,
  columns: ['계정', '이름', '부서', '등록일', '등록 길', '등급', '빼기'],
  listed_locked: ['계정', '이름', '부서', '등록일', '등록 길'],
  grade_options: ['열람', '실무자', '관리자', '개발자'],
  remove_mark: '빼기',
  new_columns: ['계정', '이름', '부서', '등급'],
  keys: ['demo.dev', 'demo.editor', 'demo.viewer'],
  origins: [
    ['developer', '2026-11-20T00:10:00Z'],
    ['editor', '2026-11-20T00:10:00Z'],
    ['viewer', '2026-11-20T00:10:00Z'],
  ],
  locked: { 'demo.dev': '나 자신의 줄은 고치거나 지울 수 없습니다' },
  rows: [
    ['demo.dev', null, null, '2026-11-20', '개발자가 넣음', '개발자', null],
    ['demo.editor', 'DEMO 이대리', 'DEMO 팀', '2026-11-20', '개발자가 넣음', '실무자', null],
    ['demo.viewer', null, null, '2026-11-20', '스스로 등록', '열람', null],
  ],
  recent_table: null,
  recent_empty: '없음',
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  writeScreenValue('admin_area', 'access_list.draft', EMPTY_DRAFT)
  writeScreenValue('admin_area', 'expander.access_list', false)
})

describe('접속 명단 초안', () => {
  it('표가 바꾼 줄 → 업무 키 초안(등급 바꿈 · 빼기 · 처음 값)이고, 명단이 다시 와 줄이 밀려도 제 줄에 붙는다', () => {
    const rows = listedRows(SECTION, EMPTY_DRAFT)
    expect(rows[2]).toEqual(['demo.viewer', null, null, '2026-11-20', '스스로 등록', '열람', null])
    const next = rows.map((row) => [...row])
    ;(next[2] as (string | null)[])[5] = '관리자'
    ;(next[1] as (string | null)[])[6] = '빼기'
    const draft = draftFrom(SECTION, EMPTY_DRAFT, next)
    expect(draft.grades).toEqual({ 'demo.viewer': '관리자' })
    expect(draft.removed).toEqual(['demo.editor'])
    expect(draft.origins).toEqual({ 'demo.viewer': ['viewer', '2026-11-20T00:10:00Z'], 'demo.editor': ['editor', '2026-11-20T00:10:00Z'] })
    // 다른 개발자가 앞에 한 사람을 넣어 줄이 밀린 새 명단 — 고친 칸은 그 사람 줄에 그대로 선다.
    const moved: Listed = {
      ...SECTION,
      keys: ['demo.aaa', ...SECTION.keys],
      origins: [['viewer', '2026-12-01T00:00:00Z'], ...SECTION.origins],
      rows: [['demo.aaa', null, null, '2026-12-01', '개발자가 넣음', '열람', null], ...SECTION.rows],
    }
    const again = listedRows(moved, draft)
    expect(again[3]?.[5]).toBe('관리자')
    expect(again[2]?.[6]).toBe('빼기')
    expect(again[0]?.[5]).toBe('열람')
  })

  it('등급 칸을 비우면 빈 글로 보낸다(저장 판의 「등급이 빈 줄」) · 처음 값으로 되돌리면 초안에서 빠진다', () => {
    const rows = listedRows(SECTION, EMPTY_DRAFT).map((row) => [...row])
    ;(rows[1] as (string | null)[])[5] = null
    const cleared = draftFrom(SECTION, EMPTY_DRAFT, rows)
    expect(cleared.grades).toEqual({ 'demo.editor': '' })
    expect(listedRows(SECTION, cleared)[1]?.[5]).toBeNull()
    const back = draftFrom(SECTION, cleared, listedRows(SECTION, EMPTY_DRAFT))
    expect(back.grades).toEqual({})
    expect(back.origins).toEqual({})
  })

  it('저장 본문은 빈 새 줄을 빼고, 쓴 줄(done)만 걷고, 그 사이 바뀐 줄(stale)의 고침을 걷는다', () => {
    const draft: AccessDraft = {
      grades: { 'demo.viewer': '관리자', 'demo.editor': '열람' },
      removed: [],
      added: [
        ['demo.new', 'DEMO 새사람', null, null],
        [null, null, null, null],
        ['demo.two', null, null, '관리자'],
      ],
      origins: { 'demo.viewer': ['viewer', 't'], 'demo.editor': ['editor', 't'] },
    }
    expect(saveBody(draft).added).toEqual([
      { account: 'demo.new', name: 'DEMO 새사람', dept: '', grade: '' },
      { account: 'demo.two', name: '', dept: '', grade: '관리자' },
    ])
    const left = forgetDone(draft, ['demo.viewer', '+1'])
    expect(left.grades).toEqual({ 'demo.editor': '열람' })
    expect(left.added.map((row) => row[0])).toEqual([null, 'demo.two'])
    expect(Object.keys(left.origins)).toEqual(['demo.editor'])
    const fresh = dropStale(draft, ['demo.editor'])
    expect(fresh.grades).toEqual({ 'demo.viewer': '관리자' })
    expect(fresh.added).toHaveLength(3)
  })
})

describe('접속 명단 펼침', () => {
  function mount(section: Extract<AccessSection, { visible: true }> = SECTION) {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    return render(
      <QueryClientProvider client={client}>
        <AccessListPanel section={section} />
      </QueryClientProvider>,
    )
  }

  it('지금 차례 — 작업 줄(저장 · 다시 읽기 · 끝 캡션) → 명단 표 → 새 사람 표 → 최근 등록 · 빼기', () => {
    writeScreenValue('admin_area', 'expander.access_list', true)
    const view = mount()
    const body = view.container.querySelector('[data-key="access_list"] .adm-expander-body') as HTMLElement
    const row = body.querySelector('[data-key="admin_area_access_action_row"]') as HTMLElement
    expect([...row.querySelectorAll('button')].map((node) => node.textContent)).toEqual(['save저장', 'refresh다시 읽기'])
    expect(row.textContent).toContain('버전 1 · 명단 3 · 개발자 1(환경변수 1)')
    const keys = [...body.querySelectorAll(':scope > [data-key]')].map((node) => node.getAttribute('data-key'))
    expect(keys).toEqual(['admin_area_access_action_row', 'access_list_table', 'access_list_new', 'access_list_recent'])
  })

  it('못 읽은 명단은 표 없이 「접속 명단 읽지 못함」', () => {
    writeScreenValue('admin_area', 'expander.access_list', true)
    const view = mount({ ...SECTION, read: false, unread: '접속 명단 읽지 못함' } as Extract<AccessSection, { visible: true }>)
    expect(view.container.textContent).toContain('접속 명단 읽지 못함')
    expect(view.container.querySelector('[data-key="access_list_new"]')).toBeNull()
  })

  it('고친 것 없는 저장은 보내지 않고, 저장 판 문제(200 + refused)는 곁 상자에 남고 초안은 그대로', async () => {
    writeScreenValue('admin_area', 'expander.access_list', true)
    const calls: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_url: string, init: RequestInit) => {
        calls.push(JSON.parse(String(init.body)))
        const headers = new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
        const message = '저장하지 않았습니다 — 바꾸거나 지울 수 없는 줄 1개'
        return new Response(JSON.stringify({ data: { saved: false, message, refused: { code: 'invalid', message, status: 422 } }, alerts: [], versions: {} }), { status: 200, headers })
      }),
    )
    const view = mount()
    const save = () => view.container.querySelector('[data-key="admin_area_access_list_save"]') as HTMLButtonElement
    await act(async () => {
      fireEvent.click(save())
    })
    expect(calls).toEqual([])
    const draft: AccessDraft = { ...EMPTY_DRAFT, grades: { 'demo.dev': '열람' }, origins: { 'demo.dev': ['developer', '2026-11-20T00:10:00Z'] } }
    act(() => writeScreenValue('admin_area', 'access_list.draft', draft))
    await act(async () => {
      fireEvent.click(save())
    })
    expect(calls).toEqual([{ grades: { 'demo.dev': '열람' }, removed: [], added: [], origins: { 'demo.dev': ['developer', '2026-11-20T00:10:00Z'] } }])
    expect(view.container.querySelector('.adm-notice[data-kind="error"]')?.textContent).toContain('바꾸거나 지울 수 없는 줄 1개')
    expect(view.container.querySelector('[data-key="admin_area_access_list_discard"]')).not.toBeNull()
  })
})
