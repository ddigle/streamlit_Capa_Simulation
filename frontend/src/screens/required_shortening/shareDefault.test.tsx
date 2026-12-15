// Purpose: 시험 — 필요 단축 일정 조건 카드의 모두의 기본(shared-default (가)): 고른 기간 · 공정은 이 화면 값에만 걸고 창구를 부르지 않으며, 「모두의 기본으로 저장」(관리자부터만)이 보인 기간 · 공정을 함께 PUT 한다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { createElement } from 'react'
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { CardSlotContext } from '../../shell/slots.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { readScreenValue, screenValues } from '../../state/screenValues.ts'
import { DEFAULT_UPEH } from '../process_capa_detail/state.ts'
import { FIRST_ASK, type Ask, type CardValues, type UpehField } from './api.ts'
import RequiredShortening, { ConditionsBody } from './index.tsx'

const UPEH: UpehField = {
  group: { text: '**이 세션만** · UPEH 가정', help: '' },
  label: 'UPEH 가정',
  help: '',
  percent: 100,
  options: [[202701, '27.01']],
  monthsLabel: 'UPEH 적용 기간',
  lockedHelp: '100% 입니다.',
  start: null,
  end: null,
  none: null,
  swapped: null,
  notApplied: null,
  reset: null,
}

function card(canShare: boolean): CardValues {
  return {
    basis: 'Static',
    bases: ['Static', '설비 마스터'],
    basisHelp: '기준 풍선',
    sharedHelp: '고른 기간 · 공정은 내 화면에만 걸립니다.',
    canShare,
    shareLabel: '모두의 기본으로 저장',
    monthsLabel: '기간',
    monthOptions: [
      { value: 202611, label: '26.11' },
      { value: 202612, label: '26.12' },
      { value: 202701, label: '27.01' },
    ],
    start: 202611,
    end: 202701,
    swapped: false,
    processName: '공정',
    processEmpty: '목표 미달 공정 전체',
    processClear: '모두 해제',
    processes: [
      { value: 'DEMO_A', label: 'DEMO-A' },
      { value: 'DEMO_B', label: 'DEMO-B' },
    ],
    selected: ['DEMO_B'],
    absent: null,
    upeh: UPEH,
  }
}

function body(props: { canShare: boolean; patch?: (next: Partial<Ask>) => void; onShare?: () => Promise<unknown>; locked?: boolean }) {
  return render(
    <ConditionsBody
      card={card(props.canShare)}
      baselines={undefined}
      today="2026-12-15"
      patch={props.patch ?? (() => undefined)}
      upeh={DEFAULT_UPEH}
      setUpeh={() => undefined}
      onShare={props.onShare}
      shareLocked={props.locked}
    />,
  )
}

const monthCell = (root: ParentNode) => root.querySelector<HTMLButtonElement>('[data-key="equipment_shortening_months"] .capa-date-field')

/** 기간 값 칸 → 달 판에서 두 달 → 「적용」. */
function pickMonths(root: ParentNode, start: string, end: string, before: () => void = () => undefined) {
  fireEvent.click(monthCell(root) as HTMLButtonElement)
  const cell = (month: string) => root.querySelector<HTMLButtonElement>(`[data-month-text="${month}"]`)
  for (const month of [start, end]) {
    if (!cell(month)) fireEvent.click(root.querySelector('[aria-label="다음 해"]') as HTMLButtonElement)
    fireEvent.click(cell(month) as HTMLButtonElement)
  }
  before()
  fireEvent.click(root.querySelector('.capa-month-apply') as HTMLButtonElement)
}

function envelope(data: unknown, alerts: unknown[] = []): Response {
  return new Response(JSON.stringify({ data, alerts, versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

const SAVED_NOTE = {
  id: 'n1',
  code: 'FL-01',
  kind: 'event',
  level: 'success',
  short: '모두의 기본 조회 조건을 저장했습니다',
  full: '모두의 기본 조회 조건을 저장했습니다 — 26.12 ~ 27.01 · 공정 1개.',
  page: '필요 단축 일정',
  href: 'required_shortening',
}

beforeAll(() => {
  HTMLDialogElement.prototype.showModal ??= function showModal(this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close ??= function close(this: HTMLDialogElement) {
    this.removeAttribute('open')
  }
})

beforeEach(() => {
  screenValues.setState({ values: {} })
})

afterEach(() => {
  cleanup()
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
})

describe('조건 카드 「공용 설정」 묶음 끝 저장 단추', () => {
  it('관리자부터(canShare)만 서고 서버 글을 단다 · 누르면 부른 쓰기가 끝날 때까지 잠근다', async () => {
    let release: () => void = () => undefined
    const onShare = vi.fn<() => Promise<void>>(() => new Promise<void>((resolve) => (release = resolve)))
    const view = body({ canShare: true, onShare })
    const button = view.container.querySelector('button[data-key="equipment_shortening_share_default"]') as HTMLButtonElement
    expect(button).not.toBeNull()
    expect(button.textContent).toContain('모두의 기본으로 저장')
    fireEvent.click(button)
    expect(onShare).toHaveBeenCalledTimes(1)
    expect(button.disabled).toBe(true)
    fireEvent.click(button)
    expect(onShare).toHaveBeenCalledTimes(1)
    await act(async () => release())
    expect(button.disabled).toBe(false)
  })

  it('화면 값으로 다시 읽는 동안(shareLocked)은 단추가 잠긴다 — 카드가 앞 값인 채 눌리지 않게', () => {
    const onShare = vi.fn<() => Promise<void>>(() => Promise.resolve())
    const view = body({ canShare: true, onShare, locked: true })
    const button = view.container.querySelector('button[data-key="equipment_shortening_share_default"]') as HTMLButtonElement
    expect(button.disabled).toBe(true)
    fireEvent.click(button)
    expect(onShare).not.toHaveBeenCalled()
  })

  it('아래 등급(canShare 거짓)에는 단추가 없다 — 지금처럼 화면 값만', () => {
    const view = body({ canShare: false, onShare: () => Promise.resolve() })
    expect(view.container.querySelector('[data-key="equipment_shortening_share_default"]')).toBeNull()
  })

  it('단추는 공정 판 뒤 · UPEH 가정 묶음 앞(「공용 설정」 묶음 끝)에 선다', () => {
    const view = body({ canShare: true, onShare: () => Promise.resolve() })
    const section = view.container.querySelector('.shk-dialog-section') as HTMLElement
    const order = [...section.children].map((child) =>
      child.matches('[data-key="equipment_shortening_share_default"], .st-tipwrap')
        ? 'share'
        : child.querySelector('[data-key="equipment_shortening_process_popover"], .shk-popover')
          ? 'picker'
          : child.textContent?.includes('UPEH')
            ? 'upeh'
            : 'other',
    )
    const share = order.indexOf('share')
    expect(share).toBeGreaterThan(order.indexOf('picker'))
    expect(share).toBeLessThan(order.lastIndexOf('upeh'))
  })

  it('기간을 고르는 동안은 아무것도 걸지 않고, 「적용」 이 두 달을 함께 화면 값(patch)에만 건다 — 저장 단추 쓰기는 부르지 않는다', () => {
    const patch = vi.fn<(next: Partial<Ask>) => void>()
    const onShare = vi.fn<() => Promise<void>>(() => Promise.resolve())
    const view = body({ canShare: true, patch, onShare })
    pickMonths(view.container, '2026-12', '2027-01', () => expect(patch).not.toHaveBeenCalled())
    expect(patch.mock.calls).toEqual([[{ start: 202612, end: 202701 }]])
    expect(onShare).not.toHaveBeenCalled()
  })
})

describe('필요 단축 일정 화면 — 고름은 내 화면만 · 저장 단추로 모두에게', () => {
  it('고른 뒤 새 카드가 오기 전(다시 읽는 중)에는 단추가 잠겨 앞 카드 값이 PUT 되지 않는다', async () => {
    const methods: string[] = []
    let release: () => void = () => undefined
    vi.stubGlobal(
      'fetch',
      vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>((input, init) => {
        const method = init?.method ?? 'GET'
        methods.push(method)
        const answer = () =>
          envelope({
            blocks: {
              'required_shortening/title': { items: ['필요 단축 일정'] },
              'required_shortening/card.conditions': { items: ['필요 단축 일정 조건', '공용 설정'], icon: 'tune' },
              'required_shortening/card.values': card(true),
            },
            meta: { revision: 'r1', level: 1.1, basis: 'Static', months: [] },
          })
        if (method === 'PUT') return Promise.resolve(envelope({ result: 'saved', message: '' }))
        if (String(input).includes('start=202612')) return new Promise<Response>((resolve) => (release = () => resolve(answer())))
        return Promise.resolve(answer())
      }),
    )
    act(() => appStore.getState().resolve('r1', [202611, 202701]))
    const slot = document.createElement('div')
    document.body.appendChild(slot)
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        {createElement(CardSlotContext.Provider, { value: slot }, <RequiredShortening />)}
      </QueryClientProvider>,
    )
    await waitFor(() => expect(monthCell(slot)).not.toBeNull())
    pickMonths(slot, '2026-12', '2027-01')
    const button = await waitFor(() => {
      const found = slot.querySelector('button[data-key="equipment_shortening_share_default"]') as HTMLButtonElement
      expect(found.disabled).toBe(true)
      return found
    })
    fireEvent.click(button)
    expect(methods.filter((method) => method === 'PUT')).toEqual([])
    await act(async () => release())
    await waitFor(() => expect((slot.querySelector('button[data-key="equipment_shortening_share_default"]') as HTMLButtonElement).disabled).toBe(false))
  })

  it('기간을 고르면 창구 쓰기 없이 화면 값(같은 탭 Space 「필요 단축」 이 읽는 칸)에만 · 단추를 누르면 보인 기간 · 공정을 함께 PUT 하고 결과를 알림창에', async () => {
    const calls: { method: string; url: string; body: unknown }[] = []
    let shown = card(true)
    vi.stubGlobal(
      'fetch',
      vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>((input, init) => {
        const url = String(input)
        const method = init?.method ?? 'GET'
        calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : null })
        if (method === 'PUT') return Promise.resolve(envelope({ result: 'saved', message: SAVED_NOTE.full }, [SAVED_NOTE]))
        // 질의의 달을 카드에 되비춘다(서버가 화면 값으로 다시 세움).
        const start = new URL(url, 'http://x').searchParams.get('start')
        if (start) shown = { ...shown, start: Number(start) } as CardValues
        return Promise.resolve(
          envelope({
            blocks: {
              'required_shortening/title': { items: ['필요 단축 일정'] },
              'required_shortening/card.conditions': { items: ['필요 단축 일정 조건', '공용 설정'], icon: 'tune' },
              'required_shortening/card.values': shown,
            },
            meta: { revision: 'r1', level: 1.1, basis: 'Static', months: [] },
          }),
        )
      }),
    )
    act(() => appStore.getState().resolve('r1', [202611, 202701]))
    const slot = document.createElement('div')
    document.body.appendChild(slot)
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        {createElement(CardSlotContext.Provider, { value: slot }, <RequiredShortening />)}
      </QueryClientProvider>,
    )
    await waitFor(() => expect(monthCell(slot)).not.toBeNull())
    pickMonths(slot, '2026-12', '2027-01')
    await waitFor(() => expect(calls.some((call) => call.method === 'GET' && call.url.includes('start=202612'))).toBe(true))
    expect(calls.filter((call) => call.method !== 'GET')).toEqual([])
    expect(readScreenValue<Ask>('required_shortening', 'ask', FIRST_ASK).start).toBe(202612)

    await waitFor(() => expect(monthCell(slot)?.textContent).toBe('26.12 → 27.01'))
    fireEvent.click(screen.getByRole('button', { name: /모두의 기본으로 저장/ }))
    await waitFor(() => expect(calls.filter((call) => call.method === 'PUT')).toHaveLength(1))
    const put = calls.find((call) => call.method === 'PUT')
    expect(put?.url).toContain('/shortening/filter-profile?')
    expect(put?.url).toContain('start=202612')
    expect(put?.body).toEqual({ start: 202612, end: 202701, processes: ['DEMO_B'] })
    await waitFor(() => expect(alertsStore.getState().rows.some((row) => row.full === SAVED_NOTE.full)).toBe(true))
  })
})
