// Purpose: 시험 — 사이드바 설비 시나리오 팝업 「저장」 의 답이 끊긴 뒤 같은 내용으로 다시 누르면 같은 겹침 막는 열쇠로 보내 첫 저장의 답(새 리비전)을 받고 탭이 그 리비전으로 옮긴다. 내용을 바꾸거나 서버가 답한 거절 뒤에는 새 열쇠다.
// 가짜 서버는 설비 저장 창구의 같은 요청 거름(api/write_gate.BOOK — 쓴 답만 열쇠에 남기고 거절은 남기지 않음)과 그 탭 설비 편집본 하나를
// 흉내 낸다. 「끊김」 은 서버가 쓴 뒤 답만 브라우저에 오지 않은 것이다(fetch 감싸개가 내는 LostAnswerError — api/lostAnswer).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { LostAnswerError } from '../api/lostAnswer.ts'
import { alertsStore } from '../state/alerts.ts'
import { appStore } from '../state/app.ts'
import { screenValues } from '../state/screenValues.ts'
import { EquipmentPopup } from './EquipmentPopup.tsx'

const PAIR = { scenario: 'demo-ops', revision: 'demo-ops-r2' }
const NEXT = 'demo-ops-r3'
const NO_DRAFT = '저장할 설비 편집본이 없습니다.'

function envelope(data: unknown): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

const POPUP = {
  title: '설비 시나리오',
  icon: 'account_tree',
  empty: null,
  head: { text: '올라와 있음 · DEMO 운영 일정 · r2', badge: null },
  modes: ['불러오기', '저장'],
  open_mode: '저장',
  unsaved: true,
  save: {
    empty: null,
    stale: null,
    refusal: null,
    load_latest: null,
    button: '설비 데이터 저장',
    has_changes: true,
    help: '',
    note_placeholder: '변경 메모',
    saved_by_placeholder: '저장자(선택)',
  },
}

/** 그 탭 설비 편집본 하나 · 열쇠 → 쓴 답 장부. `cut` 이면 서버는 처리하고 답만 끊긴다. */
class FakeServer {
  draft = true
  revisions = 0
  cut = false
  keys: string[] = []
  bodies: unknown[] = []
  written = new Map<string, unknown>()

  save(key: string, body: unknown): unknown {
    this.keys.push(key)
    this.bodies.push(body)
    const held = this.written.get(key)
    if (held) return held
    if (!this.draft) return { refused: { code: 'no_draft', message: NO_DRAFT, status: 409 } }
    this.draft = false
    this.revisions += 1
    const done = {
      saved: true,
      notices: [{ kind: 'success', text: `설비 데이터를 저장했습니다 — r${2 + this.revisions}` }],
      follow: { scenario_id: PAIR.scenario, schedule_revision_id: NEXT },
      pick_revision: null,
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
      if (path === '/equipment-scenarios/popup') return envelope(POPUP)
      if (path === '/equipment-scenarios/save') {
        const key = new Headers(init?.headers).get('Idempotency-Key') ?? ''
        const data = server.save(key, JSON.parse(String(init?.body ?? '{}')))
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

function show() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <EquipmentPopup activeScreen="available_equipment_status" onClose={() => undefined} />
    </QueryClientProvider>,
  )
}

async function pressSave(times: number) {
  const button = await waitFor(() => {
    const found = document.querySelector<HTMLButtonElement>('button[data-key=sidebar_equipment_save]')
    expect(found).not.toBeNull()
    expect(found!.disabled).toBe(false)
    return found!
  })
  await act(async () => fireEvent.click(button))
  await waitFor(() => expect(server.keys).toHaveLength(times))
  await waitFor(() => expect(document.querySelector('button[data-key=sidebar_equipment_save]')?.getAttribute('aria-busy') ?? 'false').not.toBe('true'))
}

const shortTexts = () => alertsStore.getState().rows.map((row) => row.full ?? row.short)

describe('설비 시나리오 팝업 저장 — 답이 끊긴 뒤 다시 누름', () => {
  it('같은 내용이면 같은 열쇠로 보내 첫 저장의 답을 받고 탭이 새 리비전으로 옮긴다(한 번만 저장)', async () => {
    show()
    server.cut = true
    await pressSave(1)
    expect(server.revisions).toBe(1)
    expect(appStore.getState().equipment).toEqual(PAIR)
    await pressSave(2)
    expect(server.keys[1]).toBe(server.keys[0])
    expect(server.revisions).toBe(1)
    await waitFor(() => expect(appStore.getState().equipment).toEqual({ scenario: PAIR.scenario, revision: NEXT }))
    expect(shortTexts()).not.toContain(NO_DRAFT)
  })

  it('내용(변경 메모)을 바꾸면 새 열쇠 — 첫 저장이 편집본을 썼으면 거절이고 탭은 그대로', async () => {
    show()
    server.cut = true
    await pressSave(1)
    const note = document.querySelector('[data-key=sidebar_equipment_save_note] input') as HTMLInputElement
    fireEvent.change(note, { target: { value: 'DEMO 메모' } })
    await pressSave(2)
    expect(server.keys[1]).not.toBe(server.keys[0])
    expect(server.bodies[1]).toMatchObject({ note: 'DEMO 메모' })
    expect(server.revisions).toBe(1)
    expect(appStore.getState().equipment).toEqual(PAIR)
    await waitFor(() => expect(shortTexts()).toContain(NO_DRAFT))
  })

  it('서버가 답한 거절 뒤에는 같은 내용이어도 새 열쇠다(거절은 장부에 남지 않아 고쳐 다시 보낸 누름은 새로 본다)', async () => {
    server.draft = false
    show()
    await pressSave(1)
    await pressSave(2)
    expect(server.keys[1]).not.toBe(server.keys[0])
    expect(appStore.getState().equipment).toEqual(PAIR)
  })
})
