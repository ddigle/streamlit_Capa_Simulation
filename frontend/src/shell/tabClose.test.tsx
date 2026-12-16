// Purpose: 화면 탭 닫기 — × · 탭 메뉴(오른쪽 누름 · 메뉴 키 · Shift+F10)의 「다른 탭 모두 닫기」 · 「모두 닫기」 가 적용 전 편집이 사라질 때만 앱 안 확인창으로 한 번 묻고(확인 = 모두 · 취소 · Esc = 하나도), 묻는 동안 다른 탭으로 가거나 닫을 탭이 없어지면 물음을 걷고, 새로 사라질 편집이 생기면 다시 묻고, 초점이 연 자리나 남은 탭으로 돌아가며, 고정 탭은 남고 탭 줄 밖은 가로채지 않는다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { HOME_SCREEN } from '../router/router.ts'
import { localEditsStore } from '../state/localEdits.ts'
import { createShellStore, useShell, type ShellStore, type TabKey } from '../state/shell.ts'
import { LEAVING_EVENT } from './navigate.ts'
import { closingTabs, useTabClose } from './tabClose.tsx'
import { PageTabs } from './PageTabs.tsx'
import type { Manifest } from '../api/types.ts'

// 지금 탭 줄 글(page_tabs.TEXT) + React 전용 새 글(api/shell_texts.py) — 껍데기 목록이 싣는 그 글.
const TEXTS: Manifest['texts']['tabs'] = {
  nav: '열린 화면',
  close: '{label} 닫기',
  pin: '{label} 고정',
  limit: '',
  moved: '{label} 탭을 {index}번째로 옮겼습니다',
  wip: '구현중',
  dirty: '저장·적용하지 않은 것이 있습니다',
  leave: '적용하지 않은 편집이 사라집니다 — {list}\n이 화면을 떠날까요?',
  menu: '{label} 탭 메뉴',
  close_others: '다른 탭 모두 닫기',
  close_all: '모두 닫기',
  lost: '적용하지 않은 편집이 사라집니다 — {list}',
  discard: '버리고 닫기',
}
const LABELS: Record<string, string> = {
  [HOME_SCREEN]: 'HOME',
  static_capa: 'Static Capa',
  production_plan: '생산 계획',
  calculation_result: '산출 결과',
  scenario_management: '시나리오 관리',
  standard_target_capa: '표준 목표',
}
const labelOf = (key: TabKey) => LABELS[key] ?? key
const moved = vi.fn<(active: TabKey) => void>()

function Harness(props: { store: ShellStore }) {
  const tabs = useShell(props.store, (state) => state.tabs)
  const pinned = useShell(props.store, (state) => state.pinned)
  const active = useShell(props.store, (state) => state.active)
  const { close, confirm } = useTabClose(props.store, TEXTS, labelOf, moved)
  const views = tabs.map((key) => ({
    key,
    label: labelOf(key),
    icon: null,
    pinned: pinned.includes(key),
    implementing: false,
    // 시나리오 관리는 주황 점만(서버 편집본 — 닫아도 남아 묻지 않음).
    dirty: key === 'scenario_management' ? '적어 둔 답변 2건' : undefined,
  }))
  return (
    <>
      <PageTabs
        tabs={views}
        active={active}
        texts={TEXTS}
        onGo={(key) => props.store.getState().open(key)}
        onClose={close}
        onPin={(key) => props.store.getState().togglePin(key)}
        onMove={(key, index) => props.store.getState().move(key, index)}
        onCloseMany={close}
      />
      {confirm}
    </>
  )
}

const edit = (page: string, name: string) => ({ page, names: [name], top: '' })

/** HOME(고정) + 다섯 = 탭 여섯 — 생산 계획에 적용 전 편집(작은 편집표 DEMO-PKG-A 칸) 하나, 지금 탭은 표준 목표. */
function six(): ShellStore {
  const store = createShellStore(HOME_SCREEN)
  for (const key of ['static_capa', 'production_plan', 'calculation_result', 'scenario_management', 'standard_target_capa']) store.getState().open(key)
  localEditsStore.getState().set('production_plan', edit('생산 계획', 'PKG PLAN'))
  return store
}

const tab = (root: HTMLElement, key: string) => root.querySelector<HTMLElement>(`[data-tab="${key}"]`) as HTMLElement
const label = (root: HTMLElement, key: string) => tab(root, key).querySelector<HTMLElement>('.capa-page-tab-label') as HTMLElement
const cross = (root: HTMLElement, key: string) => tab(root, key).querySelector<HTMLElement>('.capa-page-tab-close') as HTMLElement
const menu = () => document.querySelector<HTMLElement>('[data-testid="capa-tab-menu"]')
const item = (name: string) => [...document.querySelectorAll<HTMLButtonElement>('[role="menuitem"]')].find((node) => node.textContent === name) as HTMLButtonElement
const box = () => document.querySelector<HTMLDialogElement>('dialog[data-key="tab_close"]') as HTMLDialogElement
const ask = () => (box().open ? [box().querySelector('h2')?.textContent, box().querySelector('.kit-dialog-body')?.textContent] : null)
const answer = (which: 'confirm' | 'cancel') => fireEvent.click(document.querySelector(`[data-key="tab_close_${which}"]`) as HTMLElement)
const frame = () => act(async () => void (await new Promise((done) => requestAnimationFrame(() => done(null)))))

/** 키보드처럼 누른다 — 초점을 두고 누름(브라우저는 누른 단추에 초점을 준다). */
function press(node: HTMLElement): void {
  node.focus()
  fireEvent.click(node)
}

const leaving = vi.fn<() => void>()

beforeEach(() => {
  localEditsStore.setState({ edits: {} })
  moved.mockReset()
  leaving.mockReset()
  window.addEventListener(LEAVING_EVENT, leaving)
})

afterEach(() => {
  cleanup()
  window.removeEventListener(LEAVING_EVENT, leaving)
})

describe('화면 탭 × 닫기', () => {
  it('적용 전 편집이 있는 탭은 앱 안 확인창이 묻는다 — 제목은 누른 이름, 본문은 사라지는 편집, 확인하면 그 탭만 닫히고 편집 표지도 걷힌다', () => {
    const store = six()
    const native = vi.fn<() => boolean>(() => true)
    vi.stubGlobal('confirm', native)
    const view = render(<Harness store={store} />)
    press(cross(view.container, 'production_plan'))
    expect(native).not.toHaveBeenCalled()
    expect(ask()).toEqual(['생산 계획 닫기', '적용하지 않은 편집이 사라집니다 — 생산 계획 · PKG PLAN'])
    expect([...box().querySelectorAll('.kit-dialog-foot button')].map((node) => node.textContent)).toEqual(['버리고 닫기', '취소'])
    expect(store.getState().tabs).toContain('production_plan')
    answer('confirm')
    expect(store.getState().tabs).toEqual([HOME_SCREEN, 'static_capa', 'calculation_result', 'scenario_management', 'standard_target_capa'])
    expect(localEditsStore.getState().edits.production_plan).toBeUndefined()
    expect(ask()).toBeNull()
    expect(moved).not.toHaveBeenCalled()
    vi.unstubAllGlobals()
  })

  it('취소 · Esc · × 는 아무것도 닫지 않고 편집도 그대로이며, 초점은 누른 × 로 돌아간다', () => {
    const store = six()
    const view = render(<Harness store={store} />)
    const back = cross(view.container, 'production_plan')
    const ways = [
      () => answer('cancel'),
      () => fireEvent(box(), new Event('cancel', { cancelable: true })),
      () => fireEvent.click(box().querySelector('.kit-dialog-close') as HTMLElement),
    ]
    for (const way of ways) {
      press(back)
      expect(document.activeElement).toBe(box())
      way()
      expect(ask()).toBeNull()
      expect(document.activeElement).toBe(back)
      expect(store.getState().tabs).toHaveLength(6)
      expect(localEditsStore.getState().edits.production_plan).toBeDefined()
    }
  })

  it('확인해 닫으면 누른 × 가 사라져 초점은 지금 탭 단추에 선다 — 지금 탭을 닫았으면 이웃 탭이고 주소를 그 탭으로 옮기라고 알린다', () => {
    const store = six()
    store.getState().open('production_plan')
    const view = render(<Harness store={store} />)
    press(cross(view.container, 'production_plan'))
    // 떠나기 신호는 누른 때 한 번(붙들던 칸 확인이 물음 앞에 나간다) — 확인 때 다시 쏘지 않는다.
    expect(leaving).toHaveBeenCalledTimes(1)
    answer('confirm')
    expect(leaving).toHaveBeenCalledTimes(1)
    expect(store.getState().active).toBe('calculation_result')
    expect(moved.mock.calls).toEqual([['calculation_result']])
    expect(document.activeElement).toBe(label(view.container, 'calculation_result'))
  })

  it('떠나기 신호로 그 자리에서 적힌 편집도 물음이 센다 — 신호가 셈보다 먼저다', () => {
    const store = six()
    const commit = () => localEditsStore.getState().set('standard_target_capa', edit('표준 목표', '가용대수'))
    window.addEventListener(LEAVING_EVENT, commit)
    const view = render(<Harness store={store} />)
    press(cross(view.container, 'standard_target_capa'))
    window.removeEventListener(LEAVING_EVENT, commit)
    expect(ask()?.[1]).toBe('적용하지 않은 편집이 사라집니다 — 표준 목표 · 가용대수')
  })

  it('적용 전 편집이 없으면(주황 점만 있어도) 묻지 않고 곧바로 닫는다', () => {
    const store = six()
    const view = render(<Harness store={store} />)
    press(cross(view.container, 'scenario_management'))
    expect(ask()).toBeNull()
    expect(store.getState().tabs).not.toContain('scenario_management')
  })
})

describe('확인창이 선 동안', () => {
  it('다른 탭으로 가면(뒤로 · 알림 「그 화면으로」 — 모달이 막지 못하는 길) 물음을 걷고 아무것도 닫지 않는다', () => {
    const store = six()
    const view = render(<Harness store={store} />)
    press(cross(view.container, 'production_plan'))
    expect(ask()).not.toBeNull()
    act(() => void store.getState().open('static_capa'))
    expect(ask()).toBeNull()
    expect(store.getState().tabs).toHaveLength(6)
    expect(localEditsStore.getState().edits.production_plan).toBeDefined()
    // 다시 그 탭으로 와도 낡은 물음이 되살지 않는다.
    act(() => void store.getState().open('standard_target_capa'))
    expect(ask()).toBeNull()
  })

  it('다른 닫기는 받지 않는다 — 물음이 겹치거나 묻지 않고 닫히지 않는다', () => {
    const store = six()
    const view = render(<Harness store={store} />)
    press(cross(view.container, 'production_plan'))
    fireEvent.click(cross(view.container, 'static_capa'))
    expect(store.getState().tabs).toHaveLength(6)
    expect(ask()?.[0]).toBe('생산 계획 닫기')
    answer('cancel')
    // 물음이 걷히면 다시 받는다.
    fireEvent.click(cross(view.container, 'static_capa'))
    expect(store.getState().tabs).not.toContain('static_capa')
  })

  it('닫으려던 탭이 그 사이 닫히거나 고정되면 물음을 걷는다', () => {
    for (const change of ['close', 'togglePin'] as const) {
      const store = six()
      const view = render(<Harness store={store} />)
      press(cross(view.container, 'production_plan'))
      act(() => store.getState()[change]('production_plan'))
      expect(ask()).toBeNull()
      cleanup()
    }
  })

  it('그 사이 새로 사라질 편집이 생기면 확인이 닫지 않고 그것까지 적어 다시 묻는다', () => {
    const store = six()
    const view = render(<Harness store={store} />)
    fireEvent.contextMenu(tab(view.container, 'calculation_result'), { clientX: 420, clientY: 90 })
    fireEvent.click(item('다른 탭 모두 닫기'))
    act(() => localEditsStore.getState().set('static_capa', edit('Static Capa', 'DEMO 표')))
    answer('confirm')
    expect(store.getState().tabs).toHaveLength(6)
    expect(ask()?.[1]).toBe('적용하지 않은 편집이 사라집니다 — Static Capa · DEMO 표, 생산 계획 · PKG PLAN')
    answer('confirm')
    expect(store.getState().tabs).toEqual([HOME_SCREEN, 'calculation_result'])
  })
})

describe('탭 메뉴 여럿 닫기', () => {
  it('탭을 오른쪽 누르면 메뉴(role=menu — 이름 「<탭> 탭 메뉴」) — 「다른 탭 모두 닫기」 는 적용 전 편집이 섞이면 한 번 묻고, 확인이면 고정 HOME · 누른 탭만 남는다', async () => {
    const store = six()
    const view = render(<Harness store={store} />)
    fireEvent.contextMenu(tab(view.container, 'calculation_result'), { clientX: 420, clientY: 90 })
    expect(menu()?.getAttribute('role')).toBe('menu')
    expect(menu()?.getAttribute('aria-label')).toBe('산출 결과 탭 메뉴')
    expect([...document.querySelectorAll('[role="menuitem"]')].map((node) => node.textContent)).toEqual(['다른 탭 모두 닫기', '모두 닫기'])
    fireEvent.click(item('다른 탭 모두 닫기'))
    expect(menu()).toBeNull()
    expect(ask()).toEqual(['다른 탭 모두 닫기', '적용하지 않은 편집이 사라집니다 — 생산 계획 · PKG PLAN'])
    answer('confirm')
    await frame()
    expect(store.getState().tabs).toEqual([HOME_SCREEN, 'calculation_result'])
    expect(store.getState().active).toBe('calculation_result')
    // 확인해 닫은 탭의 적용 전 편집 표지는 걷힌다.
    expect(localEditsStore.getState().edits.production_plan).toBeUndefined()
    expect(document.activeElement).toBe(label(view.container, 'calculation_result'))
  })

  it('취소 · Esc 면 하나도 닫지 않고 초점이 누른 탭 단추로 돌아간다 — 확인창이 선 동안 초점을 밖으로 빼지 않는다', async () => {
    const store = six()
    const view = render(<Harness store={store} />)
    for (const way of [() => answer('cancel'), () => fireEvent(box(), new Event('cancel', { cancelable: true }))]) {
      // 키보드 길 — 탭 단추에서 Shift+F10, 메뉴 첫 줄 Enter(누름).
      label(view.container, 'static_capa').focus()
      fireEvent.keyDown(label(view.container, 'static_capa'), { key: 'F10', shiftKey: true })
      fireEvent.click(item('다른 탭 모두 닫기'))
      await frame()
      expect(document.activeElement).toBe(box())
      way()
      expect(document.activeElement).toBe(label(view.container, 'static_capa'))
      expect(store.getState().tabs).toHaveLength(6)
      expect(localEditsStore.getState().edits.production_plan).toBeDefined()
    }
  })

  it('적용 전 편집이 없으면(주황 점만 있어도) 묻지 않고, 「모두 닫기」 도 고정 탭은 남고 초점은 지금 탭 단추에 선다', async () => {
    const store = six()
    localEditsStore.setState({ edits: {} })
    const view = render(<Harness store={store} />)
    fireEvent.contextMenu(tab(view.container, 'standard_target_capa'), { clientX: 600, clientY: 90 })
    fireEvent.click(item('모두 닫기'))
    expect(ask()).toBeNull()
    expect(store.getState().tabs).toEqual([HOME_SCREEN])
    expect(store.getState().active).toBe(HOME_SCREEN)
    expect(moved.mock.calls).toEqual([[HOME_SCREEN]])
    await frame()
    expect(document.activeElement).toBe(label(view.container, HOME_SCREEN))
  })

  it('메뉴 키 · Shift+F10 으로도 열고(첫 항목 초점 · 화살표로 옮김), Esc 면 닫고 그 탭 단추로 초점', () => {
    const store = six()
    const view = render(<Harness store={store} />)
    const button = label(view.container, 'static_capa')
    button.focus()
    fireEvent.keyDown(button, { key: 'ContextMenu' })
    expect(menu()).not.toBeNull()
    expect(document.activeElement?.textContent).toBe('다른 탭 모두 닫기')
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'ArrowDown' })
    expect(document.activeElement?.textContent).toBe('모두 닫기')
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'Escape' })
    expect(menu()).toBeNull()
    expect(document.activeElement).toBe(button)
    fireEvent.keyDown(button, { key: 'F10', shiftKey: true })
    expect(menu()?.getAttribute('aria-label')).toBe('Static Capa 탭 메뉴')
    // 같은 탭에 키 뒤 브라우저가 쏜 오른쪽 누름이 또 와도 메뉴는 하나.
    fireEvent.contextMenu(tab(view.container, 'static_capa'))
    expect(document.querySelectorAll('[data-testid="capa-tab-menu"]')).toHaveLength(1)
  })

  it('탭 줄 밖 오른쪽 누름은 가로채지 않는다(브라우저 메뉴 그대로) · 메뉴 밖 누름은 닫기만', () => {
    const store = six()
    const view = render(
      <>
        <p>DEMO 본문</p>
        <Harness store={store} />
      </>,
    )
    const outside = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: 50, clientY: 400 })
    act(() => {
      view.getByText('DEMO 본문').dispatchEvent(outside)
    })
    expect(outside.defaultPrevented).toBe(false)
    expect(menu()).toBeNull()
    fireEvent.contextMenu(tab(view.container, 'static_capa'), { clientX: 200, clientY: 90 })
    fireEvent.pointerDown(view.getByText('DEMO 본문'))
    expect(menu()).toBeNull()
    expect(store.getState().tabs).toHaveLength(6)
  })

  it('닫을 탭이 없으면 흐린 항목 — 고정 HOME 과 탭 하나뿐이면 「다른 탭 모두 닫기」 는 누를 수 없다', () => {
    const store = createShellStore(HOME_SCREEN)
    store.getState().open('static_capa')
    const view = render(<Harness store={store} />)
    fireEvent.contextMenu(tab(view.container, 'static_capa'), { clientX: 200, clientY: 90 })
    expect(item('다른 탭 모두 닫기').disabled).toBe(true)
    expect(item('모두 닫기').disabled).toBe(false)
    expect(closingTabs(store.getState(), 'static_capa', 'others')).toEqual([])
  })

  it('고정 탭이 하나도 없을 때 「모두 닫기」 는 지금 탭 하나를 남기고(마지막 탭은 닫지 않음) 그 탭의 적용 전 편집 표지도 둔다', () => {
    const store = six()
    localEditsStore.getState().set('standard_target_capa', edit('표준 목표', '가용대수'))
    store.getState().togglePin(HOME_SCREEN)
    const view = render(<Harness store={store} />)
    fireEvent.contextMenu(tab(view.container, 'static_capa'), { clientX: 200, clientY: 90 })
    fireEvent.click(item('모두 닫기'))
    // 남는 탭의 편집은 사라지지 않으므로 물음에 적지 않는다.
    expect(ask()?.[1]).toBe('적용하지 않은 편집이 사라집니다 — 생산 계획 · PKG PLAN')
    answer('confirm')
    expect(store.getState().tabs).toEqual(['standard_target_capa'])
    expect(store.getState().active).toBe('standard_target_capa')
    expect(Object.keys(localEditsStore.getState().edits)).toEqual(['standard_target_capa'])
    // 하나 남은 탭의 × 는 닫지 않는다.
    expect(closingTabs(store.getState(), 'standard_target_capa', 'one')).toEqual([])
  })
})
