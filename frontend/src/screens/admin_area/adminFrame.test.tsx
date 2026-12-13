// Purpose: 시험 — Admin 왼쪽 목록 + 작업 면(보드 답 D4-A): 무리 다섯 차례 · 서지 않는 줄과 빈 무리 숨김 · 판정 줄 둘째 줄(낱말 + 점) ·
// 고른 줄 하나만 면 · 다녀와도 고른 줄과 편 면이 남음 · 고를 때 다시 읽기 · 「그 화면으로」 대상이 줄을 고름 · 알림 탭 길(단추 글 끝) · 목록 접기.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { gotoStore, settleStep } from '../../state/goto.ts'
import { readScreenValue, screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { FOLD_STORE } from './AdminList.tsx'
import { DEPLOY_CHECK_BLOCK } from './DeployCheck.tsx'
import { SETTING_HISTORY_BLOCK, type SettingHistory } from './SettingHistory.tsx'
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

type Served = {
  start?: StartCheck
  deploy?: { visible: boolean; icon?: string; title?: string; line?: string }
  sync?: Record<string, unknown>
  tabs?: typeof TABS
}

function serve(served: Served = {}): string[] {
  const reads: string[] = []
  const headers = () => new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
  const reply = (data: unknown) => new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status: 200, headers: headers() })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      reads.push(url.replace('/api/v1', ''))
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
  it('무리 다섯의 차례와 줄 이름은 지금 화면 이름 — 개발 PC 꼴은 운영 줄이 빠지고 빈 무리(배포 · 업데이트)는 머리도 숨는다', async () => {
    expect(GROUPS.map((group) => group.label)).toEqual(['공용 설정', '이력', '시스템 점검', '배포 · 업데이트', '사용자 · 공지'])
    serve()
    const view = mount()
    await waitFor(() => expect(rows(view)).toHaveLength(8))
    expect(rows(view)).toEqual(['Proc Rename', '표시순서 관리', '라인 그룹', '부하 예외', '부대공정', '설정 판 이력', '원천 품질', '공지'])
    expect([...view.container.querySelectorAll('.adm-list-head')].map((node) => node.textContent)).toEqual(['공용 설정', '이력', '시스템 점검', '사용자 · 공지'])
    // 처음은 Proc Rename — 고른 줄 하나만 면이 선다.
    const selected = view.container.querySelector('.adm-list-item[aria-selected="true"]')
    expect(selected?.textContent).toBe('Proc Rename')
    expect([...view.container.querySelectorAll('[role="tabpanel"]:not([hidden])')].map((node) => node.getAttribute('data-item'))).toEqual(['Proc Rename'])
  })

  it('운영 꼴 — 판정 줄은 둘째 줄에 지금 판정 낱말 + 점(색 갈래), 이름은 단추 글 끝(알림 탭 길이 이름으로 찾음)', async () => {
    serve({ start: START_SECTION, deploy: { visible: true, icon: 'checklist', title: '배포 확인', line: '배포확인 판 1' }, sync: SYNC_SECTION })
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('DB 동기화'))
    expect(rows(view)).toEqual(['Proc Rename', '표시순서 관리', '라인 그룹', '부하 예외', '부대공정', '설정 판 이력', '서버 시작 점검', '원천 품질', 'DB 동기화', '배포 확인', '공지'])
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

  it('목록 접기 — 접으면 펴기 단추 하나만 남고 이 브라우저에 기억한다', async () => {
    serve()
    const view = mount()
    await waitFor(() => expect(rows(view)).toHaveLength(8))
    fireEvent.click(view.getByRole('button', { name: '목록 접기' }))
    expect(view.container.querySelector('.adm-list-item')).toBeNull()
    expect(view.container.querySelector('.adm-split')?.getAttribute('data-folded')).toBe('true')
    expect(window.localStorage.getItem(FOLD_STORE)).toBe('1')
    fireEvent.click(view.getByRole('button', { name: '목록 펴기' }))
    expect(rows(view)).toHaveLength(8)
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
})
