// Purpose: 시험 — HOME 「라인 그룹」 단추 · 공정 필터 팝업 그룹 단추가 이번 선택지 밖(조회기간에 보이지 않는) 공정을 건드리지 않고 공용 공정 값에는 선택지 안 것만 보낸다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { createElement } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CardSlotContext } from '../../shell/slots.tsx'
import { homeStore, HOME_TOGGLE_DEFAULTS } from '../../state/home.ts'
import { sharedProcessStore } from '../../state/sharedProcess.ts'
import type { HomeView } from './api.ts'
import { ProcessFilterDialog } from './HomeDialogs.tsx'
import { HomeViewCard } from './HomeSidebar.tsx'
import type { LineClass, ProcessFilter, ViewCard } from './types.ts'

// 지금 시험(test_home_page)의 차림 — 이번 선택지 네 공정 · 세션 값에만 남은(이번 기간에 보이지 않는) 켜진 공정 하나.
const OPTIONS = ['DEMO_A', 'DEMO_B', 'DEMO_C', 'DEMO_D']
const [O0, O1, O2] = OPTIONS as [string, string, string, string]
const HIDDEN_ON = 'DEMO_HIDDEN_ON'

function card(line: LineClass): ViewCard {
  return {
    items: ['LOB 표시 조건', '라인 그룹', ...line.items.map((item) => item.group)],
    label: 'LOB 표시 조건',
    icon: 'tune',
    chips: null,
    line_class: line,
    toggles: { items: [], basis: { label: '제품별 비중 단위', options: ['Wafer'], value: 'Wafer' } },
  }
}

/** 서버 `line_class` 와 같은 칠함 — 판정 대상 가운데 이번 선택지 안 공정이 그룹 공정과 같은 집합. */
function lineRow(include: readonly string[]): LineClass {
  const applied = OPTIONS.filter((process) => include.includes(process))
  const members = [O0, O2]
  const painted = members.length === applied.length && members.every((process) => applied.includes(process))
  return {
    name: '라인 그룹',
    columns: null,
    items: [{ group: 'FRONT', members, painted, disabled: false, help: null }],
    stopped: false,
    options: OPTIONS,
    applied,
  }
}

function mountCard(include: readonly string[]) {
  const slot = document.createElement('div')
  document.body.appendChild(slot)
  const tree = (value: readonly string[]) =>
    createElement(CardSlotContext.Provider, { value: slot }, createElement(HomeViewCard, { card: card(lineRow(value)), onCase: () => undefined }))
  const view = render(tree(include))
  return { slot, rerender: (value: readonly string[]) => view.rerender(tree(value)) }
}

function frontButton(slot: HTMLElement): HTMLButtonElement {
  return slot.querySelector('[data-key=home_line_class_group_0]') as HTMLButtonElement
}

beforeEach(() => {
  homeStore.setState({ include: null, lineClassBase: null, openDialog: null })
  sharedProcessStore.getState().clear()
  HTMLDialogElement.prototype.showModal ??= function showModal(this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close ??= function close(this: HTMLDialogElement) {
    this.removeAttribute('open')
  }
})

afterEach(() => {
  cleanup()
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
})

describe('「라인 그룹」 단추 — 이번 기간에 보이지 않는 공정', () => {
  it('누르면 그 그룹 공정만 남기고 숨은 켜진 공정은 그대로 · 다시 누르면 기준값(선택지 안) + 숨은 공정', () => {
    // 그룹 공정에 하나 더 켜진 판정 대상(칠하지 않음).
    const before = [O2, O0, O1, HIDDEN_ON]
    homeStore.getState().applyProcesses(before)
    const { slot, rerender } = mountCard(before)
    expect(frontButton(slot).dataset.kind).toBe('secondary')

    fireEvent.click(frontButton(slot))
    const pressed = homeStore.getState().include
    expect(pressed).toEqual([O0, O2, HIDDEN_ON])
    // 공용 공정 값에는 이번 선택지 안 것만.
    expect(sharedProcessStore.getState().values).toEqual([O0, O2])
    expect(homeStore.getState().lineClassBase).toEqual([O0, O1, O2])

    // 서버가 그 판정 대상으로 다시 그리면 칠한다.
    rerender(pressed ?? [])
    expect(frontButton(slot).dataset.kind).toBe('primary')
    fireEvent.click(frontButton(slot))
    expect(homeStore.getState().include).toEqual([O0, O1, O2, HIDDEN_ON])
    expect(sharedProcessStore.getState().values).toEqual([O0, O1, O2])
    expect(homeStore.getState().lineClassBase).toBeNull()
  })
})

describe('공정 필터 팝업 그룹 단추 — 이번 기간에 보이지 않는 공정', () => {
  const picker: ProcessFilter = {
    title: '공정 필터',
    help: 'B/N·확보율 판정에 넣을 공정',
    apply_help: '눌러야 대시보드에 반영됩니다. 닫으면 고른 초안은 버립니다.',
    options: OPTIONS,
    // 판정 대상 — 선택지 전부 + 세션 값에만 남은 켜진 공정(그룹 PKG 에 든다).
    applied: [...OPTIONS, HIDDEN_ON],
    included: OPTIONS,
    sections: [{ group: 'sufficient', title: '확보 기준 충족' }],
    no_shortfall: null,
    items: OPTIONS.map((process) => ({
      process,
      label: process,
      group: 'sufficient' as const,
      rate: '110%',
      mark: null,
      tip_on: `${process} · ON · 누르면 제외`,
      tip_off: `${process} · OFF · 누르면 포함`,
    })),
    // 서버 `process_group_buttons` — 그룹의 이번 선택지 안 공정만(숨은 FRONT 공정 · 숨은 PKG 공정은 빠짐).
    group_buttons: [
      { group: 'FRONT', members: [O1], disabled: false, help: null },
      { group: 'PKG', members: [O0], disabled: false, help: null },
    ],
    labels: {},
  }

  it('FRONT 단추 → 초안은 이번 선택지 안 FRONT 공정만 · 그룹 줄은 그대로 · 적용하면 숨은 켜진 공정은 그대로 · 공용 값은 선택지 안 것만', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve(
          new Response(JSON.stringify({ data: { blocks: { 'home/process_filter': picker }, meta: {} } }), {
            status: 200,
            headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
          }),
        ),
      ),
    )
    homeStore.getState().applyProcesses([...OPTIONS, HIDDEN_ON])
    homeStore.getState().open('process_filter')
    const view: HomeView = {
      toggles: { ...HOME_TOGGLE_DEFAULTS },
      basis: null,
      preset: null,
      include: [...OPTIONS, HIDDEN_ON],
      seen: null,
      comparison: null,
      theme: 'light',
    }
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      createElement(
        QueryClientProvider,
        { client },
        createElement(ProcessFilterDialog, { open: true, source: { revision: 'r1', period: [202601, 202612] }, view }),
      ),
    )
    const front = (await screen.findByText('FRONT')) as HTMLButtonElement
    expect(document.querySelector('.capa-home-picker-head')?.textContent).toContain('선택 4 / 4')
    await act(async () => {
      fireEvent.click(front)
    })
    expect(document.querySelector('.capa-home-picker-head')?.textContent).toContain('선택 1 / 4')
    expect([...document.querySelectorAll('[data-key^=dashboard_bottleneck_process_group_]')].map((b) => b.textContent)).toEqual([
      'FRONT',
      'PKG',
    ])
    await act(async () => {
      fireEvent.click(document.querySelector('[data-key=dashboard_bottleneck_process_apply]') as HTMLElement)
    })
    await waitFor(() => expect(homeStore.getState().openDialog).toBeNull())
    expect(homeStore.getState().include).toEqual([O1, HIDDEN_ON])
    expect(sharedProcessStore.getState().values).toEqual([O1])
  })
})
