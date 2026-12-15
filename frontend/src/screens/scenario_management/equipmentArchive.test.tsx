// Purpose: 시험 — 「설비 시나리오」 탭의 「보관…」 · 「보관함」 이 확인 뒤에만 열리고(체크 · 이름 그대로), 본 지울 양을 돌려보내며, 보관한 탭의 쌍을 옮기고, 잠긴 까닭과 등급 밖을 지키는지 본다.
// 글 · 잠금 판정 · 지울 양은 서버 몫이라 가짜 서버가 그 꼴만 흉내 낸다(서버 쪽은 tests/test_web_equipment_archive.py).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ArchiveView } from '../../api/equipmentArchive.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { screenValues } from '../../state/screenValues.ts'
import { EquipmentTab } from './EquipmentTab.tsx'

const VIEW = 'scenario_management@설비 시나리오'
const OFFICIAL = { scenario: 'demo-ops', revision: 'demo-ops-r2' }
const SETUP = { scenario: 'demo-setup', revision: 'demo-setup-r1' }
const TABLE = { columns: [], rows: [], height: 'content' }
const SEEN = { revisions: 3, releases: 1 }

type Sent = { path: string; body: Record<string, unknown> }

let sent: Sent[]
let asked: URLSearchParams[]
let view: ArchiveView
let picked: string

function envelope(data: unknown): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

function archived(id: string, name: string) {
  return { id, name, scope: `DEMO ${name} 지울 양`, seen: SEEN, confirm: `확인: 「${name}」을 그대로 적으세요` }
}

beforeEach(() => {
  sent = []
  asked = []
  picked = SETUP.scenario
  view = {
    can_change: true,
    scenario: SETUP.scenario,
    archive: { kind: 'ready', confirm: 'DEMO 보관합니다', button: '보관 실행', help: '', help_locked: '체크하면 풀립니다' },
    box: { items: [], picked: null },
    texts: { box_empty: 'DEMO 보관본 없음', purge_locked: 'DEMO 이름을 적으면 풀립니다' },
  }
  screenValues.setState({ values: {} })
  alertsStore.setState({ rows: [], toasts: [], seen: {}, live: {} })
  appStore.setState({ equipment: { ...SETUP }, editsGen: 0 })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = new URL(String(input), 'http://capa.test')
      const path = url.pathname.replace('/api/v1', '')
      if (path === '/views/scenario-management/equipment') {
        return envelope({
          blocks: { [`${VIEW}/scenarios`]: TABLE, [`${VIEW}/revisions`]: TABLE },
          scenarios: [
            { id: OFFICIAL.scenario, name: 'DEMO 운영 일정' },
            { id: SETUP.scenario, name: 'DEMO 셋업' },
          ],
          picked,
          revisions: [{ id: SETUP.revision, label: 'r1', no: 1 }],
          revision_default: SETUP.revision,
          texts: {},
        })
      }
      if (path === '/equipment-scenarios/edits') return envelope({ unsaved: false, discard: '', discard_help: '' })
      if (path === '/equipment-scenarios/archived') {
        asked.push(url.searchParams)
        const wanted = url.searchParams.get('archived')
        const items = view.box?.items ?? []
        const found = items.find((item) => item.id === wanted) ?? items[0]
        return envelope({ ...view, box: view.box && { items, picked: found ? archived(found.id, found.name) : null } })
      }
      if (init?.method === 'POST') {
        sent.push({ path, body: JSON.parse(String(init.body ?? '{}')) as Record<string, unknown> })
        const moved = path.endsWith('/archive') ? { scenario_id: OFFICIAL.scenario, schedule_revision_id: OFFICIAL.revision } : null
        const restored = path.endsWith('/unarchive') ? { pick_scenario: 'demo-old' } : {}
        return envelope({ notices: [{ kind: 'success', text: 'DEMO 했습니다' }], follow: moved, pick_revision: null, ...restored })
      }
      return envelope({})
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function show() {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <EquipmentTab active />
    </QueryClientProvider>,
  )
}

const at = <T extends HTMLElement>(selector: string) => document.querySelector<T>(selector)

async function open(name: string): Promise<HTMLElement> {
  const toggle = await waitFor(() => {
    const found = at<HTMLButtonElement>(`[data-key=${name}] > button`)
    expect(found).not.toBeNull()
    return found!
  })
  await act(async () => fireEvent.click(toggle))
  return at(`[data-key=${name}] .stl-popover-panel`)!
}

const button = (name: string) => at<HTMLButtonElement>(`button[data-key=${name}]`)!
// 까닭 풍선이 달린 잠긴 단추는 초점을 받게 aria-disabled 로 잠근다(공용 단추).
const locked = (item: HTMLButtonElement) => item.disabled || item.getAttribute('aria-disabled') === 'true'

describe('설비 시나리오 「보관…」', () => {
  it('확인 체크 뒤에만 열리고, 보던 시나리오를 보관한 탭은 서버가 준 공식 쌍으로 옮긴다', async () => {
    show()
    const panel = await open('equipment_scenario_manage_archive_popover')
    expect(locked(button('equipment_scenario_manage_archive'))).toBe(true)
    await act(async () => fireEvent.click(panel.querySelector('input[type=checkbox]')!))
    expect(locked(button('equipment_scenario_manage_archive'))).toBe(false)
    await act(async () => fireEvent.click(button('equipment_scenario_manage_archive')))
    await waitFor(() => expect(appStore.getState().equipment).toEqual(OFFICIAL))
    expect(sent).toEqual([{ path: '/equipment-scenarios/archive', body: { scenario_id: SETUP.scenario, confirmed: true } }])
    await waitFor(() => expect(at('[data-key=equipment_scenario_manage_archive_popover] .stl-popover-panel')).toBeNull())
  })

  it('보관할 수 없는 시나리오면 까닭과 함께 잠근다', async () => {
    view.archive = { kind: 'locked', mark: { icon: 'block', text: 'DEMO 공식이라 막힘' }, button: '보관 실행', help: 'DEMO 까닭' }
    show()
    const panel = await open('equipment_scenario_manage_archive_popover')
    expect(panel.textContent).toContain('DEMO 공식이라 막힘')
    expect([...panel.querySelectorAll('button')].map(locked)).toEqual([true])
    expect(panel.querySelector('input')).toBeNull()
  })

  it('등급이 모자라면 두 단추가 서지 않는다', async () => {
    view = { can_change: false, scenario: null, archive: null, box: null, texts: {} }
    show()
    await waitFor(() => expect(asked.length).toBeGreaterThan(0))
    expect(at('[data-key=equipment_scenario_manage_archive_popover]')).toBeNull()
    expect(at('[data-key=equipment_scenario_manage_box_popover]')).toBeNull()
  })
})

describe('설비 시나리오 「보관함」', () => {
  beforeEach(() => {
    view.box = {
      items: [
        { id: 'demo-old', name: 'DEMO 옛 가정' },
        { id: 'demo-older', name: 'DEMO 더 옛 가정' },
      ],
      picked: null,
    }
  })

  it('비었으면 빈 글 한 줄이다', async () => {
    view.box = { items: [], picked: null }
    show()
    expect((await open('equipment_scenario_manage_box_popover')).textContent).toBe('DEMO 보관본 없음')
  })

  it('지울 양을 먼저 보이고, 이름을 그대로 적어야 열리며, 본 양을 돌려보낸다', async () => {
    show()
    const panel = await open('equipment_scenario_manage_box_popover')
    expect(panel.textContent).toContain('DEMO DEMO 옛 가정 지울 양')
    const name = panel.querySelector<HTMLInputElement>('[data-key=equipment_scenario_manage_purge_name] input')!
    await act(async () => fireEvent.change(name, { target: { value: 'DEMO 옛' } }))
    expect(locked(button('equipment_scenario_manage_purge'))).toBe(true)
    await act(async () => fireEvent.change(name, { target: { value: 'DEMO 옛 가정' } }))
    expect(locked(button('equipment_scenario_manage_purge'))).toBe(false)
    await act(async () => fireEvent.click(button('equipment_scenario_manage_purge')))
    await waitFor(() =>
      expect(sent).toEqual([{ path: '/equipment-scenarios/purge', body: { scenario_id: 'demo-old', typed: 'DEMO 옛 가정', seen: SEEN } }]),
    )
  })

  it('다른 보관본을 고르면 적던 이름이 비고 그 보관본의 지울 양을 다시 묻는다', async () => {
    show()
    const panel = await open('equipment_scenario_manage_box_popover')
    await act(async () =>
      fireEvent.change(panel.querySelector('[data-key=equipment_scenario_manage_purge_name] input')!, { target: { value: 'DEMO 옛 가정' } }),
    )
    await act(async () => fireEvent.change(panel.querySelector('select')!, { target: { value: 'demo-older' } }))
    await waitFor(() => expect(asked.at(-1)?.get('archived')).toBe('demo-older'))
    await waitFor(() => expect(panel.textContent).toContain('DEMO DEMO 더 옛 가정 지울 양'))
    expect(panel.querySelector<HTMLInputElement>('[data-key=equipment_scenario_manage_purge_name] input')!.value).toBe('')
    expect(locked(button('equipment_scenario_manage_purge'))).toBe(true)
  })

  it('되살리면 그 시나리오를 탭의 고르기에 둔다', async () => {
    show()
    await open('equipment_scenario_manage_box_popover')
    await act(async () => fireEvent.click(button('equipment_scenario_manage_unarchive')))
    await waitFor(() => expect(screenValues.getState().values).toMatchObject({ 'scenario_management::eq_scenario': 'demo-old' }))
    expect(sent).toEqual([{ path: '/equipment-scenarios/unarchive', body: { scenario_id: 'demo-old' } }])
  })
})
