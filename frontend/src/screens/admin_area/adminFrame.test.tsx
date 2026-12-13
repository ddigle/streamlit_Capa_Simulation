// Purpose: 시험 — Admin 왼쪽 목록 + 작업 면(보드 답 D4-A): 무리 다섯 차례 · 서지 않는 줄과 빈 무리 숨김 · 판정 줄 둘째 줄(낱말 + 점) ·
// 고른 줄 하나만 면 · 다녀와도 고른 줄과 편 면이 남음 · 고를 때 다시 읽기 · 「그 화면으로」 대상이 줄을 고름 · 알림 탭 길(단추 글 끝) · 목록 접기 ·
// 설정 판 이력(D4-B) · 전달 묶음(D4-C — 열린 상태 알림 줄만 글 없이 보냄 · 묶음 복사는 다시 지어 복사 · 칸 목록이 글 칸을 그 칸으로).
import { Activity } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { gotoStore, settleStep } from '../../state/goto.ts'
import { readScreenValue, screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { FOLD_STORE } from './AdminList.tsx'
import { DEPLOY_CHECK_BLOCK } from './DeployCheck.tsx'
import { SETTING_HISTORY_BLOCK, type SettingHistory } from './SettingHistory.tsx'
import { HANDOFF_BLOCK, type Handoff } from './Handoff.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { START_CHECK_BLOCK, type StartCheck } from './StartCheck.tsx'
import AdminArea, { GROUPS } from './index.tsx'

const HIDDEN = { visible: false }
const TABS = ['Proc Rename', '표시순서 관리', '원천 품질', '부대공정', '라인 그룹', '부하 예외', '공지'].map((label) => ({ label, icon: 'label' }))
const START_SECTION: StartCheck = {
  visible: true,
  icon: 'rocket_launch',
  title: '서버 시작 점검 · 건너뜀 있음',
  verdict: '건너뜀 있음',
  tone: 'wait',
  copy: '서버 시작 점검 · 건너뜀 있음\n\n복사 글',
  caption: [{ kind: 'text', text: '시작 기록 · 12-13' }],
  facts: [[{ kind: 'text', text: '메모리 지금 · RSS 1 MiB' }]],
}
const SYNC_SECTION = {
  visible: true,
  title: 'DB 동기화 · 올릴 것 없음',
  verdict: '올릴 것 없음 · CI/CD 눌러도 됨',
  tone: 'ok',
  lines: ['**세대** · 7'],
  copy: 'DB 동기화 · 올릴 것 없음 · CI/CD 눌러도 됨\n\n세대 · 7',
  upload: false,
}

const HISTORY: SettingHistory = {
  title: '설정 판 이력',
  table: {
    columns: ['설정', '판', '저장 시각', '출처', '바뀐 줄'].map((name) => ({ name, label: name })),
    rows: [
      ['부하 예외', '판 2', '2026-12-13 10:00', 'Admin Area', '1줄'],
      ['Proc Rename', 'v4', '2026-12-12 17:58', '웹 직접 편집', null],
      ['부하 예외', '판 1', '2026-12-01 09:00', 'Admin Area', '3줄'],
    ],
  },
  targets: ['부하 예외', 'Proc Rename', '부하 예외'],
  settings: ['Proc Rename', '부하 예외'],
  count: 3,
  last: '2026-12-13 10:00',
}

const BUNDLE_TEXT = ['전달묶음 1; 판 없음; 입구 새화면; 서버 개발; 지음 12-13 19:00 KST; 세대 없음; 칸 2/3(없음 운영탐침); 가림 0', '[압축 줄]', '배포확인 판 없음', '[운영 탐침]', '없음 이 입구에 없음', '[알림]', '열린 0 = 확인 0 + 조치 0 + 오류 0'].join('\n')
const BUNDLE: Handoff = {
  text: `${BUNDLE_TEXT}\n끝 전달묶음; 칸 2/3; 줄 7; 글자 ${BUNDLE_TEXT.length}`,
  sections: [
    { name: '압축 줄', present: true, lines: 1, left: 0 },
    { name: '운영 탐침', present: false, lines: 0, left: 0 },
    { name: '알림', present: true, lines: 1, left: 3 },
  ],
  present: 2,
  total: 3,
  lines: 7,
  chars: BUNDLE_TEXT.length,
  hidden: 0,
  built: '19:00',
  file: '전달묶음_20261213_1900.txt',
}

type Served = {
  start?: StartCheck
  deploy?: { visible: boolean; icon?: string; title?: string; line?: string }
  sync?: Record<string, unknown>
  tabs?: typeof TABS
}

const posted: unknown[] = []

function serve(served: Served = {}): string[] {
  const reads: string[] = []
  posted.length = 0
  const headers = () => new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
  const reply = (data: unknown) => new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status: 200, headers: headers() })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      reads.push(url.replace('/api/v1', ''))
      if (url.endsWith('/admin/handoff')) {
        posted.push(JSON.parse(String(init?.body ?? '{}')))
        return reply({ blocks: { [HANDOFF_BLOCK]: BUNDLE }, meta: {} })
      }
      if (url.endsWith('/me')) return reply({ signed_in: true, loginid: 'demo.dev', grade: 'developer', preview: null })
      if (url.endsWith('/views/admin-area')) return reply({ blocks: { 'admin_area/tabs': { items: served.tabs ?? TABS } }, meta: { today: null } })
      if (url.endsWith('/admin/diag')) return reply({ blocks: { 'admin_area/diag': { audit: HIDDEN, bdq: HIDDEN, sync: served.sync ?? HIDDEN, modules: HIDDEN } } })
      if (url.endsWith('/admin/start-check')) return reply({ blocks: { [START_CHECK_BLOCK]: served.start ?? HIDDEN } })
      if (url.endsWith('/admin/deploy-check')) return reply({ blocks: { [DEPLOY_CHECK_BLOCK]: served.deploy ?? HIDDEN } })
      if (url.endsWith('/admin/sso-status')) return reply({ blocks: { 'admin_area/sso_status': HIDDEN } })
      if (url.endsWith('/admin/access-list')) return reply({ blocks: { 'admin_area/access_list': HIDDEN } })
      if (url.endsWith('/admin/setting-history')) return reply({ blocks: { [SETTING_HISTORY_BLOCK]: HISTORY } })
      return reply({ blocks: {} })
    }),
  )
  return reads
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <AdminArea />
    </QueryClientProvider>,
  )
}

function rows(view: ReturnType<typeof mount>): string[] {
  return [...view.container.querySelectorAll('.adm-list-item .adm-list-name')].map((node) => node.textContent ?? '')
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  screenValues.setState({ values: {} })
  gotoStore.getState().clear()
  window.localStorage.removeItem(FOLD_STORE)
})

describe('Admin 왼쪽 목록 + 작업 면', () => {
  it('무리 다섯의 차례와 줄 이름은 지금 화면 이름 — 개발 PC 꼴은 운영 줄이 빠진다(줄이 없는 무리는 머리도 숨음 — 시험 끝 꼴)', async () => {
    expect(GROUPS.map((group) => group.label)).toEqual(['공용 설정', '이력', '시스템 점검', '배포 · 업데이트', '사용자 · 공지'])
    serve()
    const view = mount()
    await waitFor(() => expect(rows(view)).toHaveLength(9))
    expect(rows(view)).toEqual(['Proc Rename', '표시순서 관리', '라인 그룹', '부하 예외', '부대공정', '설정 판 이력', '원천 품질', '전달 묶음', '공지'])
    expect([...view.container.querySelectorAll('.adm-list-head')].map((node) => node.textContent)).toEqual(['공용 설정', '이력', '시스템 점검', '배포 · 업데이트', '사용자 · 공지'])
    // 처음은 Proc Rename — 고른 줄 하나만 면이 선다.
    const selected = view.container.querySelector('.adm-list-item[aria-selected="true"]')
    expect(selected?.textContent).toBe('Proc Rename')
    expect([...view.container.querySelectorAll('[role="tabpanel"]:not([hidden])')].map((node) => node.getAttribute('data-item'))).toEqual(['Proc Rename'])
  })

  it('운영 꼴 — 판정 줄은 둘째 줄에 지금 판정 낱말 + 점(색 갈래), 이름은 단추 글 끝(알림 탭 길이 이름으로 찾음)', async () => {
    serve({ start: START_SECTION, deploy: { visible: true, icon: 'checklist', title: '배포 확인', line: '배포확인 판 1' }, sync: SYNC_SECTION })
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('DB 동기화'))
    expect(rows(view)).toEqual(['Proc Rename', '표시순서 관리', '라인 그룹', '부하 예외', '부대공정', '설정 판 이력', '서버 시작 점검', '원천 품질', 'DB 동기화', '배포 확인', '전달 묶음', '공지'])
    const start = view.container.querySelector('[data-key="admin_list_서버 시작 점검"]') as HTMLElement
    expect(start.querySelector('.adm-list-verdict')?.textContent).toBe('건너뜀 있음')
    expect(start.querySelector('.adm-dot')?.getAttribute('data-tone')).toBe('wait')
    expect(start.textContent?.endsWith('서버 시작 점검')).toBe(true)
    expect(start.getAttribute('aria-label')).toBe('서버 시작 점검 · 건너뜀 있음')
    const sync = view.container.querySelector('[data-key="admin_list_DB 동기화"]') as HTMLElement
    expect(sync.querySelector('.adm-list-verdict')?.textContent).toBe('올릴 것 없음 · CI/CD 눌러도 됨')
    expect(sync.querySelector('.adm-dot')?.getAttribute('data-tone')).toBe('ok')
    // 판정이 없는 줄(배포 확인)은 한 줄.
    expect(view.container.querySelector('[data-key="admin_list_배포 확인"] .adm-list-verdict')).toBeNull()
    expect([...view.container.querySelectorAll('.adm-list-head')].map((node) => node.textContent)).toEqual(['공용 설정', '이력', '시스템 점검', '배포 · 업데이트', '사용자 · 공지'])
  })

  it('줄을 고르면 그 면 하나가 서고 「복사」 는 면 제목 줄 오른쪽, 다녀온 면은 숨겨 남는다 — 고른 줄은 화면 값 칸', async () => {
    serve({ sync: SYNC_SECTION })
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('DB 동기화'))
    fireEvent.click(view.container.querySelector('[data-key="admin_list_DB 동기화"]') as HTMLElement)
    const pane = view.container.querySelector('[data-item="DB 동기화"]') as HTMLElement
    expect(pane.hidden).toBe(false)
    expect(pane.querySelector('.adm-pane-head h2')?.textContent).toBe('DB 동기화')
    expect(pane.querySelector('.adm-pane-head [data-key="capa_diagnostic_copy_object_sync"]')).not.toBeNull()
    expect(pane.querySelectorAll('[data-key^="capa_diagnostic_copy_"]')).toHaveLength(1)
    expect((view.container.querySelector('[data-item="Proc Rename"]') as HTMLElement).hidden).toBe(true)
    expect(readScreenValue('admin_area', 'tab', '')).toBe('DB 동기화')
  })

  it('서버 시작 점검 · 배포 확인은 고를 때마다 다시 읽는다(마운트 읽기와 겹치지 않음)', async () => {
    const reads = serve({ start: START_SECTION, deploy: { visible: true, icon: 'checklist', title: '배포 확인', line: '배포확인 판 1' } })
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('배포 확인'))
    const count = (path: string) => reads.filter((url) => url === path).length
    expect([count('/admin/start-check'), count('/admin/deploy-check')]).toEqual([1, 1])
    fireEvent.click(view.container.querySelector('[data-key="admin_list_서버 시작 점검"]') as HTMLElement)
    await waitFor(() => expect(count('/admin/start-check')).toBe(2))
    fireEvent.click(view.container.querySelector('[data-key="admin_list_배포 확인"]') as HTMLElement)
    await waitFor(() => expect(count('/admin/deploy-check')).toBe(2))
    expect((view.getByLabelText('알려 줄 한 줄') as HTMLTextAreaElement).value).toBe('배포확인 판 1')
  })

  it('DB 동기화가 서는 서버는 5초마다 진단을 다시 읽어 목록 둘째 줄 판정을 고친다 — 다른 회차가 저장한 뒤 낡은 초록이 남지 않게', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    try {
      const served: Served = { sync: SYNC_SECTION }
      serve(served)
      const view = mount()
      const row = () => view.container.querySelector('[data-key="admin_list_DB 동기화"]') as HTMLElement | null
      await waitFor(() => expect(row()?.querySelector('.adm-list-verdict')?.textContent).toBe('올릴 것 없음 · CI/CD 눌러도 됨'))
      // 다른 회차가 저장해 올릴 것이 생겼다 — 지금 앱은 5초 프래그먼트가 제목 배지를 고친다(REFRESH_SECONDS).
      served.sync = { ...SYNC_SECTION, title: 'DB 동기화 · 올릴 것 있음', verdict: '올릴 것 있음 · 기다리세요', tone: 'wait' }
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5_000)
      })
      await waitFor(() => expect(row()?.querySelector('.adm-list-verdict')?.textContent).toBe('올릴 것 있음 · 기다리세요'))
      expect(row()?.querySelector('.adm-dot')?.getAttribute('data-tone')).toBe('wait')
    } finally {
      vi.useRealTimers()
    }
  })

  it('다른 화면 탭으로 떠나 숨은 동안(<Activity hidden>)은 5초 읽기가 멈추고, 돌아오면 다시 돈다', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    try {
      const reads = serve({ sync: SYNC_SECTION })
      const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
      const tree = (mode: 'visible' | 'hidden') => (
        <QueryClientProvider client={client}>
          <Activity mode={mode}>
            <AdminArea />
          </Activity>
        </QueryClientProvider>
      )
      const view = render(tree('visible'))
      await waitFor(() => expect(rows(view)).toContain('DB 동기화'))
      const count = () => reads.filter((url) => url === '/admin/diag').length
      view.rerender(tree('hidden'))
      const hidden = count()
      await act(async () => {
        await vi.advanceTimersByTimeAsync(15_000)
      })
      expect(count()).toBe(hidden)
      view.rerender(tree('visible'))
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5_000)
      })
      await waitFor(() => expect(count()).toBeGreaterThan(hidden))
    } finally {
      vi.useRealTimers()
    }
  })

  it('DB 동기화가 없는 서버는 진단을 주기로 다시 읽지 않고, 동기화 · 자동 로그인 · 모듈 상태 줄은 고를 때 다시 읽는다', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    try {
      const reads = serve()
      const view = mount()
      await waitFor(() => expect(rows(view)).toHaveLength(9))
      const count = () => reads.filter((url) => url === '/admin/diag').length
      const first = count()
      await act(async () => {
        await vi.advanceTimersByTimeAsync(15_000)
      })
      expect(count()).toBe(first)
    } finally {
      vi.useRealTimers()
    }
    cleanup()
    const reads = serve({ sync: { ...SYNC_SECTION } })
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('DB 동기화'))
    const count = () => reads.filter((url) => url === '/admin/diag').length
    const before = count()
    fireEvent.click(view.container.querySelector('[data-key="admin_list_DB 동기화"]') as HTMLElement)
    await waitFor(() => expect(count()).toBe(before + 1))
  })

  it('알림 「그 화면으로」 대상(start_check · object_sync)이 오면 그 줄을 고르고 대상 칸을 비운다', async () => {
    serve({ start: START_SECTION, sync: SYNC_SECTION })
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('DB 동기화'))
    act(() => writeScreenValue('admin_area', 'goto_target', { kind: 'start_check', scenario: '-', revision: '-', at: 1 }))
    await waitFor(() => expect(view.container.querySelector('.adm-list-item[aria-selected="true"] .adm-list-name')?.textContent).toBe('서버 시작 점검'))
    expect(readScreenValue('admin_area', 'goto_target', 'x')).toBeNull()
    expect(view.container.querySelector('[data-item="서버 시작 점검"]')?.textContent).toContain('시작 기록 · 12-13')
    act(() => writeScreenValue('admin_area', 'goto_target', { kind: 'object_sync', scenario: '-', revision: '-', at: 2 }))
    await waitFor(() => expect(view.container.querySelector('.adm-list-item[aria-selected="true"] .adm-list-name')?.textContent).toBe('DB 동기화'))
  })

  it('알림 줄의 안쪽 탭 길(「부대공정」)은 목록 줄 단추를 눌러 그 면을 연다', async () => {
    serve()
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('부대공정'))
    gotoStore.getState().start('admin_area', '부대공정', null)
    expect(settleStep(view.container)).toBe('done')
    await waitFor(() => expect(view.container.querySelector('.adm-list-item[aria-selected="true"]')?.textContent).toBe('부대공정'))
  })

  it('목록 접기 — 접으면 펴기 단추 하나만 보이고 이 브라우저에 기억하며, 접힌 동안에도 알림 탭 길이 줄을 고른다', async () => {
    serve()
    const view = mount()
    await waitFor(() => expect(rows(view)).toHaveLength(9))
    fireEvent.click(view.getByRole('button', { name: '목록 접기' }))
    expect((view.container.querySelector('.adm-list-scroll') as HTMLElement).hidden).toBe(true)
    expect(view.queryByRole('tab', { name: 'Proc Rename' })).toBeNull()
    expect(view.container.querySelector('.adm-split')?.getAttribute('data-folded')).toBe('true')
    expect(window.localStorage.getItem(FOLD_STORE)).toBe('1')
    // 접힌 동안에도 알림의 안쪽 탭 길(「부대공정」)은 숨은 줄 단추를 눌러 그 면을 고른다 — 목록은 접힌 채.
    gotoStore.getState().start('admin_area', '부대공정', null)
    expect(settleStep(view.container)).toBe('done')
    await waitFor(() => expect(view.container.querySelector('.adm-list-item[aria-selected="true"]')?.textContent).toBe('부대공정'))
    expect((view.container.querySelector('[data-item="부대공정"]') as HTMLElement).hidden).toBe(false)
    expect(view.container.querySelector('.adm-split')?.getAttribute('data-folded')).toBe('true')
    fireEvent.click(view.getByRole('button', { name: '목록 펴기' }))
    expect(rows(view)).toHaveLength(9)
    expect(window.localStorage.getItem(FOLD_STORE)).toBe('0')
  })

  it('설정 판 이력(D4-B) — 고르면 읽고, 설정을 고르면 그 줄만(CSV 는 모두일 때만), 줄을 누르면 그 설정의 편집 면으로', async () => {
    const reads = serve()
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('설정 판 이력'))
    expect(reads.filter((url) => url === '/admin/setting-history')).toHaveLength(0)
    fireEvent.click(view.container.querySelector('[data-key="admin_list_설정 판 이력"]') as HTMLElement)
    const pane = await waitFor(() => {
      const found = view.container.querySelector('[data-key="admin_area_setting_history"]')
      expect(found).not.toBeNull()
      return found as HTMLElement
    })
    expect(reads.filter((url) => url === '/admin/setting-history').length).toBeGreaterThan(0)
    expect(pane.querySelector('.adm-pane-head')?.textContent).toBe('설정 판 이력설정 2 · 판 3 · 마지막 2026-12-13 10:00')
    expect(pane.querySelectorAll('tbody tr')).toHaveLength(3)
    fireEvent.click(view.getByLabelText('Proc Rename'))
    expect(pane.querySelectorAll('tbody tr')).toHaveLength(1)
    expect(readScreenValue('admin_area', 'setting_history.pick', '')).toBe('Proc Rename')
    fireEvent.click(view.getByLabelText('모두'))
    const rowsNow = pane.querySelectorAll<HTMLElement>('tbody tr')
    expect(rowsNow[0]?.getAttribute('aria-label')).toBe('부하 예외 편집으로')
    fireEvent.click(rowsNow[1]!)
    expect(view.container.querySelector('.adm-list-item[aria-selected="true"]')?.textContent).toBe('Proc Rename')
  })

  it('줄이 없는 무리는 머리도 숨는다(서버 탭이 공지 하나뿐인 꼴)', async () => {
    serve({ tabs: [{ label: '공지', icon: 'campaign' }] })
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('공지'))
    expect([...view.container.querySelectorAll('.adm-list-head')].map((node) => node.textContent)).toEqual(['이력', '배포 · 업데이트', '사용자 · 공지'])
  })

  it('전달 묶음(D4-C) — 고르면 열린 상태 알림 줄만 글 없이 보내 짓고, 묶음 복사는 다시 지어 그 글을 복사, 칸 목록은 글 칸을 그 칸으로', async () => {
    const at = Date.now()
    alertsStore.getState().ingest(
      [
        { code: 'AD-06', kind: 'state', level: 'check', short: 'DEMO 짧은 글', full: 'DEMO 전문', scope: 's', fp: 'f1', active: true },
        { code: 'FL-01', kind: 'event', level: 'info', short: 'DEMO 사건', full: 'DEMO 사건' },
      ],
      { title: 'Admin Area', href: 'admin_area' },
    )
    const written: string[] = []
    Object.defineProperty(window.navigator, 'clipboard', { value: { writeText: (text: string) => (written.push(text), Promise.resolve()) }, configurable: true })
    Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true })
    serve()
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('전달 묶음'))
    expect(posted).toHaveLength(0)
    fireEvent.click(view.container.querySelector('[data-key="admin_list_전달 묶음"]') as HTMLElement)
    const pane = await waitFor(() => {
      const found = view.container.querySelector('[data-key="admin_area_handoff"] textarea')
      expect(found).not.toBeNull()
      return view.container.querySelector('[data-key="admin_area_handoff"]') as HTMLElement
    })
    expect(posted.length).toBeGreaterThan(0)
    const body = posted[0] as { alarms: Record<string, unknown>[] }
    expect(body.alarms).toHaveLength(1)
    expect(body.alarms[0]).toMatchObject({ code: 'AD-06', kind: 'state', level: 'check', page: 'Admin Area', resolved: false })
    expect(JSON.stringify(body)).not.toContain('DEMO')
    expect(Number(body.alarms[0]!.first)).toBeGreaterThanOrEqual(at - 1000)
    // 제목 줄의 줄 · 글자는 끝 줄(「끝 전달묶음; 칸 2/3; 줄 7; 글자 n」)과 같은 수다.
    expect(pane.querySelector('.adm-pane-head')?.textContent).toContain(`칸 2/3 · 7줄 · ${BUNDLE_TEXT.length}자 · 가림 0 · 19:00`)
    expect(BUNDLE.text.endsWith(`줄 7; 글자 ${BUNDLE_TEXT.length}`)).toBe(true)
    const cells = [...pane.querySelectorAll('.adm-handoff-cell')].map((node) => node.textContent)
    expect(cells).toEqual(['압축 줄1', '운영 탐침없음', '알림1남김 3'])
    const text = pane.querySelector('textarea') as HTMLTextAreaElement
    expect(text.value).toBe(BUNDLE.text)
    fireEvent.click(pane.querySelectorAll('.adm-handoff-cell')[2] as HTMLElement)
    expect(text.value.slice(text.selectionStart, text.selectionEnd)).toBe('[알림]')
    const before = posted.length
    fireEvent.click(view.getByRole('button', { name: '묶음 복사' }))
    await waitFor(() => expect(written).toEqual([BUNDLE.text]))
    expect(posted.length).toBe(before + 1)
    await waitFor(() => expect(pane.querySelector('output')?.textContent).toBe('복사했습니다'))
    Object.defineProperty(window.navigator, 'clipboard', { value: undefined, configurable: true })
    alertsStore.setState({ rows: [] })
  })

  it('전달 묶음 — 묶음 복사의 다시 짓기가 실패하면 앞 묶음을 복사하지 않고 「복사했습니다」 도 띄우지 않는다', async () => {
    const written: string[] = []
    Object.defineProperty(window.navigator, 'clipboard', { value: { writeText: (text: string) => (written.push(text), Promise.resolve()) }, configurable: true })
    Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true })
    serve()
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('전달 묶음'))
    fireEvent.click(view.container.querySelector('[data-key="admin_list_전달 묶음"]') as HTMLElement)
    const pane = await waitFor(() => {
      const found = view.container.querySelector('[data-key="admin_area_handoff"] textarea')
      expect(found).not.toBeNull()
      return view.container.querySelector('[data-key="admin_area_handoff"]') as HTMLElement
    })
    // pod 가 바뀌는 사이처럼 둘째 짓기가 500 — 앞 묶음(보이는 글)이 조용히 건너가면 안 된다.
    const served = globalThis.fetch
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        if (String(input).endsWith('/admin/handoff')) {
          const headers = new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
          return new Response(JSON.stringify({ error: 'server_error', message: '서버 오류' }), { status: 500, headers })
        }
        return served(input, init)
      }),
    )
    fireEvent.click(view.getByRole('button', { name: '묶음 복사' }))
    await waitFor(() => expect(pane.textContent).toContain('서버 오류'))
    expect(written).toEqual([])
    expect(pane.querySelector('output')).toBeNull()
    Object.defineProperty(window.navigator, 'clipboard', { value: undefined, configurable: true })
  })
})
