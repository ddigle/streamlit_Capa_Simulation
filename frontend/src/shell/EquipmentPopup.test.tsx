// Purpose: 시험 — 사이드바 설비 시나리오 팝업이 Space 층 사용 초안을 든 채 가정 시나리오를 고르면 「변경을 버리고 불러오기」 를 묻고(지금 floor_draft), 불러온 뒤 초안을 말없이 버린다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appStore } from '../state/app.ts'
import { readScreenValue, screenValues, writeScreenValue } from '../state/screenValues.ts'
import { EquipmentPopup } from './EquipmentPopup.tsx'

const OFFICIAL = 'ops'
const SETUP = 'setup'
const NOTE = '저장하지 않은 Space 층 사용 편집이 있습니다 — 층 사용은 공식 설비 시나리오에서만 고쳐, 가정 설비 시나리오를 불러오면 버려집니다.'
const HELP = '「변경을 버리고 불러오기」를 체크해야 불러옵니다.'

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

function popup(picked: string, unsaved = false) {
  return {
    title: '설비 시나리오',
    icon: 'account_tree',
    empty: null,
    head: { text: '올라와 있음 · 운영 일정 · r2', badge: null },
    modes: ['불러오기'],
    open_mode: '불러오기',
    unsaved,
    load: {
      scenarios: [
        { id: OFFICIAL, label: '운영 일정' },
        { id: SETUP, label: '셋업 가속안' },
      ],
      picked,
      revisions: [{ id: `${picked}-r1`, label: 'r1', caption: '26.12.04 09:00' }],
      seed: `${picked}-r1`,
      count_line: null,
      no_revisions: null,
      discard: unsaved ? '변경을 버리고 불러오기' : null,
      discard_label: '변경을 버리고 불러오기',
      official_scenario: OFFICIAL,
      floor_draft_note: NOTE,
      discard_help: HELP,
      no_revisions_help: null,
      texts: { scenario: '설비 시나리오', revision: '리비전', load: '불러오기' },
    },
  }
}

let calls: string[] = []

function serve() {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      calls.push(url)
      if (url.includes('/equipment-scenarios/popup')) {
        const scenario = new URL(url, 'http://x').searchParams.get('scenario') ?? OFFICIAL
        return envelope(popup(scenario))
      }
      if (url.includes('/equipment-scenarios/activation')) {
        return envelope({ scenario_id: SETUP, schedule_revision_id: `${SETUP}-r1`, label: '셋업 가속안 · r1', notices: [] })
      }
      if (url.includes('/equipment-scenarios/edits/discard')) return envelope({ discarded: false })
      return envelope({})
    }),
  )
}

function show() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <EquipmentPopup activeScreen="space_status" onClose={() => undefined} />
    </QueryClientProvider>,
  )
}

function pending(on: boolean) {
  writeScreenValue('space_status', 'floorState.pending', on)
  writeScreenValue('space_status', 'floorState.editing', on)
  writeScreenValue('space_status', 'floorState.draft', on ? { 'C2 3F': 'UNUSED' } : null)
}

function loadButton(): HTMLButtonElement {
  return document.querySelector('button[data-key=sidebar_equipment_load_revision]') as HTMLButtonElement
}

/** 잠긴 단추 — 까닭 풍선이 있으면 aria-disabled(초점은 받음), 없으면 disabled. */
function locked(button: HTMLButtonElement): boolean {
  return button.disabled || button.getAttribute('aria-disabled') === 'true'
}

async function pick(label: string) {
  const select = document.querySelector('[data-key=sidebar_equipment_scenario_id] select') as HTMLSelectElement | null
  if (select) {
    const option = [...select.options].find((item) => item.textContent === label)
    fireEvent.change(select, { target: { value: option?.value } })
  }
}

beforeEach(() => {
  calls = []
  serve()
})

afterEach(() => {
  cleanup()
  pending(false)
  vi.unstubAllGlobals()
})

describe('설비 시나리오 팝업 — Space 층 사용 초안', () => {
  it('층 사용 초안이 있고 가정 시나리오를 고르면 버리기 체크 · 한 줄을 세우고, 체크해야 불러온다', async () => {
    pending(true)
    show()
    await screen.findByText('운영 일정 · r2', { exact: false })
    // 공식의 리비전은 묻지 않는다.
    expect(document.querySelector('[data-key=sidebar_equipment_discard_unsaved]')).toBeNull()
    expect(screen.queryByText(NOTE)).toBeNull()
    await pick('셋업 가속안')
    await waitFor(() => expect(document.querySelector('[data-key=sidebar_equipment_discard_unsaved]')).not.toBeNull())
    expect(screen.getByText(NOTE)).toBeTruthy()
    expect(locked(loadButton())).toBe(true)
    fireEvent.click(document.querySelector('[data-key=sidebar_equipment_discard_unsaved] input') as HTMLInputElement)
    await waitFor(() => expect(locked(loadButton())).toBe(false))
    // 초안은 쌍을 바꾸기 전에 걷는다 — 옮긴 쌍으로 다시 받은 Space 가 잠그며 버린 층 수를 또 알리지 않게.
    const pairAtDrop: unknown[] = []
    const stop = screenValues.subscribe((state) => {
      if (state.values['space_status::floorState.draft'] === null && pairAtDrop.length === 0) pairAtDrop.push(appStore.getState().equipment)
    })
    const before = appStore.getState().equipment
    fireEvent.click(loadButton())
    await waitFor(() => expect(calls.some((url) => url.includes('/equipment-scenarios/activation'))).toBe(true))
    // 물은 뒤 불러오면 초안을 말없이 버린다(지금 팝업 회차의 discard_floor_state_draft).
    await waitFor(() => expect(readScreenValue('space_status', 'floorState.draft', 'x')).toBeNull())
    expect(readScreenValue('space_status', 'floorState.editing', true)).toBe(false)
    expect(readScreenValue('space_status', 'floorState.pending', true)).toBe(false)
    stop()
    expect(pairAtDrop).toEqual([before])
    await waitFor(() => expect(appStore.getState().equipment).toEqual({ scenario: SETUP, revision: `${SETUP}-r1` }))
    // 버리기 요청은 옮길 시나리오를 싣는다 — 서버가 그 시나리오의 것이 아닌 입력 비가동 초안을 함께 버린다.
    const discards = calls.filter((url) => url.includes('/equipment-scenarios/edits/discard'))
    expect(discards.map((url) => new URL(url, 'http://x').searchParams.get('scenario'))).toEqual([SETUP])
  })

  it('초안이 없으면 가정 시나리오도 묻지 않는다', async () => {
    pending(false)
    show()
    await screen.findByText('운영 일정 · r2', { exact: false })
    await pick('셋업 가속안')
    await waitFor(() => expect(calls.filter((url) => url.includes('scenario=setup')).length).toBeGreaterThan(0))
    await waitFor(() => expect(locked(loadButton())).toBe(false))
    expect(document.querySelector('[data-key=sidebar_equipment_discard_unsaved]')).toBeNull()
    expect(screen.queryByText(NOTE)).toBeNull()
  })
})
