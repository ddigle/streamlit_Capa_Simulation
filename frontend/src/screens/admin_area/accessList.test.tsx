// Purpose: 시험 — Admin 「접속 명단」 초안이 업무 키 단위로 붙고(명단이 다시 와도 제 줄) · 저장 본문 · 쓴 줄 걷기 · 그 사이 바뀐 줄 걷기가 맞고,
// 면이 지금 차례(작업 줄 → 곁 거절 상자 → 표 하나 → 최근 등록 · 빼기)로 서며, 표가 지금 access_list_grid 꼴(「No.」 · 새 줄 10 · 줄 규칙 잠금과
// 까닭 · 못 읽은 칸 「고칠 칸 n개」 · 저장 막음)이고 저장 판 문제는 곁 상자에 남는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { writeScreenValue } from '../../state/screenValues.ts'
import type { AccessSection } from './api.ts'
import {
  AccessListBody,
  draftErrors,
  draftFrom,
  draftFromTable,
  dropStale,
  EMPTY_DRAFT,
  forgetDone,
  freshCount,
  listedRows,
  saveBody,
  tableRows,
  tableShape,
  type AccessDraft,
} from './AccessList.tsx'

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
  key_column: 'No.',
  fresh_rows: 10,
  fresh_label: '새 {n}',
  listed_why: '명단에 든 사람의 계정 · 이름 · 부서 · 등록일 · 등록 길은 고칠 수 없습니다',
  fresh_locked: ['등록일', '등록 길'],
  fresh_why: '등록일 · 등록 길은 저장할 때 적힙니다',
  formats: { 계정: { pattern: '(?=.*[A-Za-z0-9])[A-Za-z0-9._@-]{1,64}', max_length: 64 }, 이름: { max_length: 100 }, 부서: { max_length: 100 } },
  grid_texts: { errors: { pattern: 'loginid 꼴이 아닙니다 — 영문 · 숫자 · . _ @ - 만 씁니다' }, colErrors: {}, locked: '분류 칸은 고칠 수 없습니다', changesButton: '저장 전' },
  errors_text: '고칠 칸 {n}개',
  problems_lead: '저장하지 않았습니다 — ',
  restore: null,
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  writeScreenValue('admin_area', 'access_list.draft', EMPTY_DRAFT)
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

  it('표 하나 — 명단 줄 뒤 새 줄(채운 가장 뒤 새 줄 + 10), 줄 규칙(나 자신 · 명단 줄 · 새 줄), 새 줄 고침은 새 사람 칸만 초안에', () => {
    expect(freshCount(SECTION, EMPTY_DRAFT)).toBe(10)
    const rows = tableRows(SECTION, EMPTY_DRAFT)
    expect(rows).toHaveLength(13)
    expect(rows[3]).toEqual([null, null, null, null, null, null, null])
    const next = rows.map((row) => [...row])
    ;(next[5] as (string | null)[])[0] = 'demo.third'
    ;(next[5] as (string | null)[])[5] = '실무자'
    const draft = draftFromTable(SECTION, EMPTY_DRAFT, next)
    expect(draft.added).toEqual([
      [null, null, null, null],
      [null, null, null, null],
      ['demo.third', null, null, '실무자'],
    ])
    expect(freshCount(SECTION, draft)).toBe(13)
    expect(tableRows(SECTION, draft)[5]).toEqual(['demo.third', null, null, null, null, '실무자', null])
    const shape = tableShape(SECTION, 13)
    expect(shape.keyColumn.texts.slice(0, 5)).toEqual(['1', '2', '3', '새 1', '새 2'])
    expect(shape.locks[0]).toEqual([true, true, true, true, true, true, true])
    expect(shape.why[0]).toBe(SECTION.locked['demo.dev'])
    expect(shape.locks[1]).toEqual([true, true, true, true, true, false, false])
    expect(shape.why[1]).toBe(SECTION.listed_why)
    expect(shape.locks[3]).toEqual([false, false, false, true, true, false, true])
    expect(shape.why[3]).toBe(SECTION.fresh_why)
    // 고칠 칸 — 계정 꼴 · 글자 수 상한 · 등급 목록 밖(받은 값은 그대로 둔다).
    expect(draftErrors(SECTION, draft)).toBe(0)
    const bad: AccessDraft = { ...draft, added: [['가나다', 'x'.repeat(101), null, '없는 등급']] }
    expect(draftErrors(SECTION, bad)).toBe(3)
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

describe('접속 명단 면', () => {
  function mount(section: Extract<AccessSection, { visible: true }> = SECTION) {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    return render(
      <QueryClientProvider client={client}>
        <AccessListBody section={section} />
      </QueryClientProvider>,
    )
  }

  it('지금 차례 — 작업 줄(저장 · 다시 읽기 · 끝 캡션) → 표 하나 → 최근 등록 · 빼기', () => {
    const view = mount()
    const body = view.container.querySelector('[data-key="access_list"]') as HTMLElement
    const row = body.querySelector('[data-key="admin_area_access_action_row"]') as HTMLElement
    expect([...row.querySelectorAll('button')].map((node) => node.textContent)).toEqual(['save저장', 'refresh다시 읽기'])
    expect(row.textContent).toContain('버전 1 · 명단 3 · 개발자 1(환경변수 1)')
    const keys = [...body.querySelectorAll(':scope > [data-key]')].map((node) => node.getAttribute('data-key'))
    expect(keys).toEqual(['admin_area_access_action_row', 'access_list_table', 'access_list_recent'])
    // 분류 칸 「No.」 — 명단 줄 1…3 뒤 빈 새 줄 「새 1」…「새 10」.
    const table = body.querySelector('[data-key="access_list_table"]') as HTMLElement
    const keyTexts = [...table.querySelectorAll('.cg-row:not(.cg-append) .cg-key')].map((cell) => cell.textContent)
    expect(keyTexts).toEqual(['1', '2', '3', ...Array.from({ length: 10 }, (_none, at) => `새 ${at + 1}`)])
  })

  it('「기억한 명단으로 파일 다시 만들기」 는 서버가 실어 보낸 동안만 다시 읽기 곁에 서고(풍선은 서버 글) · 누르면 본문 없이 보내고 결과는 알림창', async () => {
    expect(mount().container.querySelector('[data-key="admin_area_access_list_restore"]')).toBeNull()
    cleanup()
    const calls: { url: string; method: string | undefined; body: unknown }[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, init: RequestInit) => {
        calls.push({ url, method: init.method, body: JSON.parse(String(init.body)) })
        const headers = new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
        const message = '기억한 명단으로 접속 명단 파일을 다시 만들었습니다 — 명단 3 · 버전 1'
        return new Response(JSON.stringify({ data: { saved: true, level: 'success', message }, alerts: [], versions: {} }), { status: 200, headers })
      }),
    )
    const view = mount({ ...SECTION, restore: { label: '기억한 명단으로 파일 다시 만들기', help: '다시 띄우기 전에 누름 풍선' } })
    const row = view.container.querySelector('[data-key="admin_area_access_action_row"]') as HTMLElement
    expect([...row.querySelectorAll('button')].map((node) => node.textContent)).toEqual(['save저장', 'refresh다시 읽기', 'restore_page기억한 명단으로 파일 다시 만들기'])
    const restore = row.querySelector('[data-key="admin_area_access_list_restore"]') as HTMLButtonElement
    expect(restore.dataset.kind).toBe('secondary')
    await act(async () => {
      fireEvent.click(restore)
    })
    expect(calls).toHaveLength(1)
    expect(calls[0]?.url.endsWith('/admin/access-list/restore')).toBe(true)
    expect(calls[0]?.method).toBe('POST')
    expect(calls[0]?.body).toEqual({})
  })

  it('못 읽은 명단은 표 없이 「접속 명단 읽지 못함」', () => {
    const view = mount({ ...SECTION, read: false, unread: '접속 명단 읽지 못함' } as Extract<AccessSection, { visible: true }>)
    expect(view.container.textContent).toContain('접속 명단 읽지 못함')
    expect(view.container.querySelector('[data-key="access_list_table"]')).toBeNull()
  })

  it('고친 것 없는 저장은 보내지 않고, 저장 판 문제(200 + refused)는 곁 상자에 남고 초안은 그대로', async () => {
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

  function grid(view: ReturnType<typeof mount>) {
    const table = view.container.querySelector('[data-key="access_list_table"]') as HTMLElement
    const input = table.querySelector('textarea') as HTMLTextAreaElement
    const settle = async () => {
      await act(async () => {
        for (let k = 0; k < 6; k += 1) await Promise.resolve()
      })
    }
    const key = (name: string, times = 1) => {
      for (let k = 0; k < times; k += 1) fireEvent.keyDown(input, { key: name })
    }
    const menu = () => document.querySelector('[data-testid="cg-pick-menu"]') as HTMLElement | null
    const pickTyped = async (text: string) => {
      key('Enter')
      fireEvent.input(input, { target: { value: text } })
      fireEvent.pointerDown(menu()?.querySelector('[role="option"]') as HTMLElement)
      await settle()
    }
    const typed = async (text: string) => {
      key('Enter')
      fireEvent.input(input, { target: { value: text } })
      key('Enter')
      await settle()
    }
    const rows = () => [...table.querySelectorAll('.cg-row:not(.cg-append)')].map((row) => [...row.querySelectorAll('[role="gridcell"]')].map((cell) => cell.textContent))
    const note = () => table.querySelector('.cg-status-note')?.textContent ?? ''
    return { table, key, pickTyped, typed, rows, note, settle }
  }

  it('표를 실제로 고친다 — 등급 고르기 · 「빼기」 고르고 지우기(한 항목 고르기 칸도 비워짐) · 새 줄에 새 사람 · 저장 본문', async () => {
    const calls: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_url: string, init: RequestInit) => {
        calls.push(JSON.parse(String(init.body)))
        const headers = new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
        return new Response(JSON.stringify({ data: { saved: true, level: 'success', message: '접속 명단을 저장했습니다 — 뺌 1명', done: [] }, alerts: [], versions: {} }), { status: 200, headers })
      }),
    )
    const view = mount()
    const g = grid(view)
    // demo.viewer(셋째 줄) 「등급」 칸 → 관리자(처음 칸은 분류 칸 「No.」 뒤 첫 값 칸 「계정」).
    g.key('ArrowDown', 2)
    g.key('ArrowRight', 5)
    await g.pickTyped('관')
    // 옆 「빼기」 칸을 골랐다가 Delete 로 비운다(한 항목 고르기 칸 — 되살림).
    g.key('ArrowRight')
    await g.pickTyped('빼')
    g.key('Delete')
    await g.settle()
    // demo.editor(둘째 줄) 「빼기」.
    g.key('ArrowUp')
    await g.pickTyped('빼')
    expect(g.rows()[1]?.slice(6)).toEqual(['실무자', '빼기'])
    expect(g.rows()[2]?.slice(6)).toEqual(['관리자', ''])
    // 「새 1」 줄 계정 칸에 새 사람 — 채우면 새 줄이 그 뒤로 10줄 남게 는다.
    g.key('ArrowDown', 2)
    g.key('ArrowLeft', 6)
    await g.typed('demo.newcomer')
    expect(g.rows()).toHaveLength(3 + 11)
    expect(g.rows()[3]?.slice(0, 2)).toEqual(['새 1', 'demo.newcomer'])
    await act(async () => {
      fireEvent.click(view.container.querySelector('[data-key="admin_area_access_list_save"]') as HTMLButtonElement)
    })
    expect(calls).toEqual([
      {
        grades: { 'demo.viewer': '관리자' },
        removed: ['demo.editor'],
        added: [{ account: 'demo.newcomer', name: '', dept: '', grade: '' }],
        origins: { 'demo.editor': ['editor', '2026-11-20T00:10:00Z'], 'demo.viewer': ['viewer', '2026-11-20T00:10:00Z'] },
      },
    ])
  })

  it('줄 규칙 — 명단 줄 계정 · 나 자신 줄 등급 · 새 줄 등록일은 고치지 못하고 상태 줄에 그 까닭이 선다', async () => {
    const view = mount()
    const g = grid(view)
    // demo.editor(둘째 줄) 계정.
    g.key('ArrowDown')
    await g.typed('demo.other')
    expect(g.rows()[1]?.[1]).toBe('demo.editor')
    expect(g.note()).toBe(SECTION.listed_why)
    // demo.dev(첫 줄 — 나 자신) 등급 · 빼기.
    g.key('ArrowUp')
    g.key('ArrowRight', 5)
    g.key('Enter')
    await g.settle()
    expect(document.querySelector('[data-testid="cg-pick-menu"]')).toBeNull()
    expect(g.rows()[0]?.[6]).toBe('개발자')
    expect(g.note()).toBe(SECTION.locked['demo.dev'])
    // 「새 1」 등록일.
    g.key('ArrowDown', 3)
    g.key('ArrowLeft', 2)
    await g.typed('2026-12-09')
    expect(g.rows()[3]?.[4]).toBe('')
    expect(g.note()).toBe(SECTION.fresh_why)
    expect(view.container.querySelectorAll('[data-key="access_list_table"] .cg-row:not(.cg-append) .is-locked').length).toBe(
      // 나 자신 7 + 명단 줄 둘 × 5 + 새 줄 10 × 3(등록일 · 등록 길 · 빼기).
      7 + 2 * 5 + 10 * 3,
    )
  })

  it('읽지 못한 계정은 칸에 빨갛게 남아 「고칠 칸 n개」 로 세고, 저장은 보내지 않고 곁 상자에 「저장하지 않았습니다 — 고칠 칸 1개」', async () => {
    const calls: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_url: string, init: RequestInit) => {
        calls.push(init.body)
        return new Response('{}', { status: 200 })
      }),
    )
    const view = mount()
    const g = grid(view)
    g.key('ArrowDown', 3)
    await g.typed('가나다')
    expect(g.rows()[3]?.[1]).toBe('가나다')
    expect(g.rows()).toHaveLength(3 + 11)
    expect(g.table.querySelectorAll('.cg-root.is-local.has-status .is-bad')).toHaveLength(1)
    // 커밋하면 아래 줄로 내려간다 — 그 칸으로 돌아가면 상태 줄에 까닭.
    g.key('ArrowUp')
    expect(g.note()).toContain('가나다 — loginid 꼴이 아닙니다')
    const errors = view.container.querySelector('[data-key="admin_area_access_list_errors"]') as HTMLElement
    expect(errors.textContent).toBe('고칠 칸 1개')
    // 작업 줄 차례 — 저장 · 편집 취소 · 다시 읽기 · 고칠 칸 · 캡션.
    const row = view.container.querySelector('[data-key="admin_area_access_action_row"]') as HTMLElement
    expect([...row.children].map((node) => node.getAttribute('data-key') ?? node.querySelector('[data-key]')?.getAttribute('data-key') ?? node.className)).toEqual([
      'admin_area_access_list_save',
      'admin_area_access_list_discard',
      'admin_area_access_list_reread',
      'admin_area_access_list_errors',
      'adm-caption',
    ])
    await act(async () => {
      fireEvent.click(view.container.querySelector('[data-key="admin_area_access_list_save"]') as HTMLButtonElement)
    })
    expect(calls).toEqual([])
    expect(view.container.querySelector('.adm-notice[data-kind="error"]')?.textContent).toContain('저장하지 않았습니다 — 고칠 칸 1개')
    // 면을 걷었다 다시 세워 표를 새로 세워도 못 읽은 칸은 빨간 칸 · 까닭으로 다시 선다(초안 글을 다시 쓴다).
    view.unmount()
    const next = mount()
    await g.settle()
    const again = grid(next)
    expect(again.rows()[3]?.[1]).toBe('가나다')
    expect(again.table.querySelectorAll('.is-bad')).toHaveLength(1)
    again.key('ArrowDown', 3)
    expect(again.note()).toContain('가나다 — loginid 꼴이 아닙니다')
    expect(next.container.querySelector('[data-key="admin_area_access_list_errors"]')?.textContent).toBe('고칠 칸 1개')
  })
})
