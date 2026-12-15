// Purpose: 시험 — 시나리오 관리 「설비 시나리오」 탭 쓰기(「이 리비전으로 되돌리기」)의 답이 끊긴 뒤 같은 내용으로 다시 누르면 같은 겹침 막는 열쇠로 보내 첫 쓰기의 답(새 리비전 · 옮길 쌍)을 받는다 — 끊긴 뒤 팝오버 · 확인 체크 · 칸은 그대로 선다. 내용을 바꾸거나 서버가 답한 뒤에는 새 열쇠다. 옮길 쌍이 없는 답이면 가용설비 현황 값을 낡혀 옛 리비전에 남은 탭의 잠금이 서는지도 본다.
// 가짜 서버는 설비 시나리오 쓰기 창구의 같은 요청 거름(api/write_gate.BOOK — 쓴 답만 열쇠에 남기고 거절은 남기지 않음)과 확인 글 값(token —
// 되돌린 뒤 최신이 바뀌어 같은 확인 글로는 거절)을 흉내 낸다. 「끊김」 은 서버가 쓴 뒤 답만 브라우저에 오지 않은 것이다(LostAnswerError).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { LostAnswerError } from '../../api/lostAnswer.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { screenValues } from '../../state/screenValues.ts'
import { EquipmentTab } from './EquipmentTab.tsx'

const PAIR = { scenario: 'demo-ops', revision: 'demo-ops-r2' }
const NEXT = 'demo-ops-r3'
const MOVED = 'DEMO 확인한 뒤 최신이 바뀌어 되돌리지 않았습니다.'
const VIEW = 'scenario_management@설비 시나리오'

function envelope(data: unknown): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

const EMPTY_TABLE = { columns: [], rows: [], height: 'content' }

const VIEW_DATA = {
  blocks: { [`${VIEW}/scenarios`]: EMPTY_TABLE, [`${VIEW}/revisions`]: EMPTY_TABLE },
  scenarios: [{ id: PAIR.scenario, name: 'DEMO 운영 일정' }],
  picked: PAIR.scenario,
  revisions: [
    { id: 'demo-ops-r1', label: 'r1', no: 1 },
    { id: PAIR.revision, label: 'r2', no: 2 },
  ],
  revision_default: 'demo-ops-r1',
  texts: {},
}

function tools(token: string) {
  return {
    can_change: true,
    can_publish: false,
    legacy: null,
    scenario: { id: PAIR.scenario, name: 'DEMO 운영 일정', latest: PAIR.revision, latest_no: 2, clear: null, clearable: false },
    revision: {
      id: 'demo-ops-r1',
      no: 1,
      name: '',
      name_help: '',
      name_max: 40,
      restore: {
        kind: 'ready',
        value_line: 'r1 의 일정으로 되돌려 새 리비전을 저장합니다.',
        confirm: '되돌리기를 확인했습니다',
        help: '',
        help_locked: '확인 체크를 켜야 되돌립니다',
        token,
        fields: { name: '새 리비전명', name_placeholder: '', name_max: 40, note: '변경 메모', saved_by: '저장자' },
        button: '이 리비전으로 되돌리기',
      },
      branch: null,
      publish: null,
    },
    texts: {},
  }
}

/** 설비 시나리오 최신 하나 · 열쇠 → 쓴 답 장부. `cut` 이면 서버는 처리하고 답만 끊긴다. `refuseNext` 면 다음 쓰기를 거절한다.
 *  `stay` 면 저장 안 한 편집이 있는 탭의 답 — 옮길 쌍이 없다. */
class FakeServer {
  token = 'tok-r2'
  revisions = 0
  cut = false
  refuseNext = false
  stay = false
  keys: string[] = []
  bodies: Record<string, unknown>[] = []
  written = new Map<string, unknown>()

  restore(key: string, body: Record<string, unknown>): unknown {
    this.keys.push(key)
    this.bodies.push(body)
    const held = this.written.get(key)
    if (held) return held
    if (this.refuseNext) {
      this.refuseNext = false
      return { refused: { code: 'busy', message: 'DEMO 잠시 뒤 다시 누르세요.', status: 409 } }
    }
    if (body.token !== this.token) return { refused: { code: 'moved', message: MOVED, status: 409 } }
    this.revisions += 1
    this.token = `tok-r${2 + this.revisions}`
    const done = {
      notices: [{ kind: 'success', text: `「DEMO 운영 일정」 r1의 일정으로 되돌려 r${2 + this.revisions}을 저장했습니다.` }],
      follow: this.stay ? null : { scenario_id: PAIR.scenario, schedule_revision_id: NEXT },
      pick_revision: NEXT,
    }
    this.written.set(key, done)
    return done
  }
}

let server: FakeServer

beforeEach(() => {
  server = new FakeServer()
  screenValues.setState({ values: {} })
  alertsStore.setState({ rows: [], toasts: [], seen: {}, live: {} })
  appStore.setState({ equipment: { ...PAIR }, editsGen: 0 })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = new URL(String(input), 'http://capa.test').pathname.replace('/api/v1', '')
      if (path === '/views/scenario-management/equipment') return envelope(VIEW_DATA)
      if (path === '/equipment-scenarios/edits') return envelope({ unsaved: false, discard: '', discard_help: '' })
      if (path === '/equipment-scenarios/tools') return envelope(tools(server.token))
      if (path === '/equipment-scenarios/restore') {
        const key = new Headers(init?.headers).get('Idempotency-Key') ?? ''
        const data = server.restore(key, JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>)
        if (server.cut) {
          server.cut = false
          throw new LostAnswerError(0, 'DEMO 답 끊김')
        }
        return envelope(data)
      }
      return envelope({})
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function show(client = new QueryClient({ defaultOptions: { queries: { retry: false } } })) {
  return render(
    <QueryClientProvider client={client}>
      <EquipmentTab active />
    </QueryClientProvider>,
  )
}

const popover = () => document.querySelector<HTMLElement>('[data-key=equipment_scenario_manage_restore_popover]')
const panel = () => popover()?.querySelector<HTMLElement>('.stl-popover-panel') ?? null
const confirm = () => panel()?.querySelector<HTMLInputElement>('[data-key=equipment_scenario_manage_restore_confirm] input') ?? null
const note = () => panel()?.querySelector<HTMLInputElement>('[data-key=equipment_scenario_manage_restore_note] input') ?? null

/** 팝오버가 닫혔으면 열고, 확인 체크가 꺼졌으면 켠 뒤 「이 리비전으로 되돌리기」 를 누른다(사람이 다시 누르는 차례 그대로). */
async function pressRestore(times: number) {
  const toggle = await waitFor(() => {
    const found = popover()?.querySelector<HTMLButtonElement>(':scope > button')
    expect(found?.disabled).toBe(false)
    return found!
  })
  if (!panel()) await act(async () => fireEvent.click(toggle))
  const box = await waitFor(() => {
    expect(confirm()).not.toBeNull()
    return confirm()!
  })
  if (!box.checked) await act(async () => fireEvent.click(box))
  const button = panel()!.querySelector<HTMLButtonElement>('button[data-key=equipment_scenario_manage_restore]')!
  await waitFor(() => expect(button.disabled).toBe(false))
  await act(async () => fireEvent.click(button))
  await waitFor(() => expect(server.keys).toHaveLength(times))
  await waitFor(() => expect(document.querySelector('button[data-key=equipment_scenario_manage_restore]')?.getAttribute('aria-busy') ?? 'false').not.toBe('true'))
}

describe('설비 시나리오 탭 쓰기 — 답이 끊긴 뒤 다시 누름', () => {
  it('끊긴 뒤 팝오버 · 확인 체크가 그대로 서고, 같은 내용이면 같은 열쇠로 첫 쓰기의 답을 받아 탭이 새 리비전으로 옮긴다', async () => {
    show()
    server.cut = true
    await pressRestore(1)
    expect(server.revisions).toBe(1)
    expect(appStore.getState().equipment).toEqual(PAIR)
    expect(panel()).not.toBeNull()
    expect(confirm()?.checked).toBe(true)
    await pressRestore(2)
    expect(server.keys[1]).toBe(server.keys[0])
    expect(server.revisions).toBe(1)
    await waitFor(() => expect(appStore.getState().equipment).toEqual({ scenario: PAIR.scenario, revision: NEXT }))
    await waitFor(() => expect(panel()).toBeNull())
    expect(alertsStore.getState().rows.map((row) => row.full ?? row.short)).not.toContain(MOVED)
  })

  it('변경 메모를 바꾸면 새 열쇠 — 첫 쓰기가 최신을 바꿨으면 거절이고 탭은 그대로', async () => {
    show()
    server.cut = true
    await pressRestore(1)
    fireEvent.change(note()!, { target: { value: 'DEMO 메모' } })
    await pressRestore(2)
    expect(server.keys[1]).not.toBe(server.keys[0])
    expect(server.bodies[1]).toMatchObject({ note: 'DEMO 메모' })
    expect(server.revisions).toBe(1)
    expect(appStore.getState().equipment).toEqual(PAIR)
    await waitFor(() => expect(document.body.textContent).toContain(MOVED))
  })

  it('옮길 쌍이 없는 답이면 탭은 그대로이고 가용설비 현황 값을 낡힌다 — 옛 리비전에 남은 표가 바로 잠긴다', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    client.setQueryData(['available_equipment_status', 'view'], { held: true })
    show(client)
    server.stay = true
    await pressRestore(1)
    await waitFor(() => expect(panel()).toBeNull())
    expect(appStore.getState().equipment).toEqual(PAIR)
    expect(client.getQueryState(['available_equipment_status', 'view'])?.isInvalidated).toBe(true)
  })

  it('서버가 답한 거절 뒤에는 같은 내용이어도 새 열쇠다', async () => {
    show()
    server.refuseNext = true
    await pressRestore(1)
    await pressRestore(2)
    expect(server.keys[1]).not.toBe(server.keys[0])
    expect(server.revisions).toBe(1)
    await waitFor(() => expect(appStore.getState().equipment).toEqual({ scenario: PAIR.scenario, revision: NEXT }))
  })
})
