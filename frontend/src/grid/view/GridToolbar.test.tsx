// Purpose: 표 도구 막대 — 지금 범용 그리드 eg_toolbar.js 와 같은 차례 · 같은 글 · 같은 동작(찾기 · 되돌리기 · 칸 폭 맞춤 · 적용 전 서랍 · 전체 화면)과 값 칸 머리 풍선을 happy-dom 위에서 본다.
// 실제 그리기 · 한 줄 꼴 · top layer 는 머리 없는 브라우저 확인(worklog entry_check.py) 몫이다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { GridOp } from '../core/outbox.ts'
import { LocalTransport } from '../demo/localTransport.ts'
import { OpSender, type OpsBody, type OpsReply, type Transport } from '../history/sender.ts'
import { GridStore, type GridShell } from '../model/store.ts'
import { EditGrid } from './EditGrid.tsx'
import { findKeyAction } from './GridToolbar.tsx'

// 서버 글 표(services/edit_grid_texts.texts)의 막대 몫 그대로.
const TEXTS = {
  toolbar: '데모 표 도구',
  find: '찾기',
  findCount: '{i}/{n}',
  findNone: '없음',
  undo: '되돌리기',
  redo: '다시 실행',
  fit: '칸 폭 맞춤',
  changes: '적용 전 변경',
  changesButton: '적용 전',
  full: '전체 화면',
  fullExit: '전체 화면 닫기 (Esc)',
  findHint: '표에서 찾기 (Ctrl+F) — Enter 다음 · Shift+Enter 이전 · Esc 지움',
  findPrev: '이전 일치 (Shift+Enter)',
  findNext: '다음 일치 (Enter)',
  undoHint: '되돌리기 (Ctrl+Z)',
  redoHint: '다시 실행 (Ctrl+Y)',
  fitHint: '모든 칸 폭을 글에 맞춥니다 — 머리 경계를 끌면 그 칸 폭, 두 번 누르면 그 칸만 맞춤',
  fitDone: '칸 폭 맞춤 — {n}칸',
  resizeHint: '끌어 칸 폭 바꾸기 · 두 번 눌러 맞춤',
  widthDone: '칸 폭 {width}px',
  changesTitle: '{label} {n}칸',
  changesEmpty: '적용 전 변경이 없습니다',
  changesMore: '외 {n}개 — 목록은 앞 500개만 보입니다',
  changesHidden: '지금 보기(필터)에 없는 줄입니다 — 표 조건을 풀면 보입니다',
  changesBlank: '빈칸',
  changesClose: '닫기',
  revertHint: '{where} 되돌리기',
  fullLabel: '데모 전체 화면',
  sortHint: '눌러서 정렬',
  errorCount: '고칠 칸 {n}',
  errors: { num: '숫자가 아닙니다' },
}

function shell(rows: number): GridShell {
  const valueCols = ['202701', '202702', '202703']
  return {
    table: 'RQ_DEMO',
    title: '데모',
    keyCols: [{ name: '공정' }, { name: '구분' }],
    valueCols,
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows,
    keys: Array.from({ length: rows }, (_, r) => `DEMO_P${r}\u001f양산`),
    keyText: [Array.from({ length: rows }, (_, r) => `DEMO_P${r}`), Array.from({ length: rows }, () => '양산')],
    values: Array.from({ length: rows }, (_row, r) => valueCols.map((_col, c) => r * 10 + c)),
    texts: TEXTS,
  }
}

class EchoServer implements Transport {
  bodies: OpsBody[] = []
  private local: LocalTransport

  constructor(table: GridShell) {
    this.local = new LocalTransport(table)
  }

  async send(body: OpsBody): Promise<OpsReply> {
    this.bodies.push(body)
    return this.local.send(body)
  }

  ops(): GridOp[] {
    return this.bodies.flatMap((body) => body.ops)
  }
}

function setup(options: { valueHelp?: string; toolbar?: boolean } = {}) {
  const store = new GridStore(shell(12))
  const server = new EchoServer(store.shell)
  const sender = new OpSender(store, server, { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const view = render(
    <EditGrid store={store} sender={sender} label="데모 표" height={300} toolbar={options.toolbar ?? true} valueHelp={options.valueHelp ?? null} widthHost="demo_grid" />,
  )
  const input = view.container.querySelector('textarea') as HTMLTextAreaElement
  act(() => input.focus())
  return { store, server, sender, view, input }
}

async function settle(ms = 0) {
  await act(async () => {
    if (ms) await new Promise((resolve) => setTimeout(resolve, ms))
    for (let k = 0; k < 5; k += 1) await Promise.resolve()
  })
}

const active = (input: HTMLTextAreaElement) => /-r(\d+)-c(\d+)$/.exec(input.getAttribute('aria-activedescendant') ?? '')?.slice(1).map(Number)

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('표 도구 막대', () => {
  it('지금 그리드와 같은 차례 · 같은 이름으로 선다(찾기 · ▲ · ▼ | 되돌리기 · 다시 실행 | 칸 폭 맞춤 · 적용 전 (n) · 단축키 · 전체 화면 — 단축키는 grid-01)', () => {
    const { view } = setup()
    const bar = view.getByTestId('cg-toolbar')
    expect(bar.getAttribute('aria-label')).toBe('데모 표 도구')
    const names = [...bar.querySelectorAll('input,button')].map((node) => node.getAttribute('aria-label') ?? node.textContent)
    expect(names).toEqual([TEXTS.findHint, TEXTS.findPrev, TEXTS.findNext, '되돌리기', '다시 실행', '칸 폭 맞춤', '적용 전 (0)', '단축키', '전체 화면'])
    expect(bar.querySelectorAll('.cg-tb-sep')).toHaveLength(2)
    // 고칠 것이 없으면 되돌리기 · 다시 실행은 꺼진 꼴(누를 수는 있다 — 지금 is-off).
    expect(bar.querySelector('[aria-label="되돌리기"]')?.getAttribute('aria-disabled')).toBe('true')
  })

  it('막대를 끈 표는 지금처럼 막대 없이 서고 상태 줄이 「적용 전 (n)」 을 센다', async () => {
    const { view, input } = setup({ toolbar: false })
    expect(view.queryByTestId('cg-toolbar')).toBeNull()
    fireEvent.input(input, { target: { value: '7' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(view.container.querySelector('.cg-status-counts')?.textContent).toContain('적용 전 (1)')
  })

  it('찾기 — 친 글이 쉬면 지금 칸이나 그 뒤의 첫 일치로 가고 「i/n」 을 적으며, Enter 다음 · Shift+Enter 이전 · Esc 지움', async () => {
    const { view, input } = setup()
    const find = view.container.querySelector('input.cg-tb-q') as HTMLInputElement
    fireEvent.change(find, { target: { value: 'demo_p1' } })
    await settle(180)
    // DEMO_P1 · DEMO_P10 · DEMO_P11 — 분류 칸 글에서 대소문자 무시 부분 일치(보기 좌표 줄 우선 차례).
    expect(view.container.querySelector('.cg-tb-count')?.textContent).toBe('1/3')
    expect(active(input)).toEqual([1, 0])
    expect(view.container.querySelectorAll('.cg-cell.is-match')).toHaveLength(3)
    expect(view.container.querySelectorAll('.cg-cell.is-match-now')).toHaveLength(1)
    fireEvent.keyDown(find, { key: 'Enter' })
    await settle()
    expect(view.container.querySelector('.cg-tb-count')?.textContent).toBe('2/3')
    expect(active(input)).toEqual([10, 0])
    fireEvent.keyDown(find, { key: 'Enter', shiftKey: true })
    await settle()
    expect(active(input)).toEqual([1, 0])
    fireEvent.keyDown(find, { key: 'Escape' })
    await settle()
    expect(find.value).toBe('')
    expect(view.container.querySelectorAll('.cg-cell.is-match')).toHaveLength(0)
  })

  it('찾는 글이 없으면 「없음」, 찾을 글 없이 ▼ 를 누르면 찾기 칸에 초점', async () => {
    const { view } = setup()
    const find = view.container.querySelector('input.cg-tb-q') as HTMLInputElement
    fireEvent.click(view.getByRole('button', { name: TEXTS.findNext, hidden: true }), { detail: 1 })
    expect(document.activeElement).toBe(find)
    fireEvent.change(find, { target: { value: 'zzz' } })
    await settle(180)
    expect(view.container.querySelector('.cg-tb-count')?.textContent).toBe('없음')
  })

  it('표에서 Ctrl+F 는 찾기 칸, F3 은 다음 일치', async () => {
    const { view, input } = setup()
    fireEvent.keyDown(input, { key: 'f', code: 'KeyF', ctrlKey: true })
    const find = view.container.querySelector('input.cg-tb-q') as HTMLInputElement
    expect(document.activeElement).toBe(find)
    expect(findKeyAction({ key: 'F3', shiftKey: true, ctrlKey: false, metaKey: false, altKey: false })).toBe('prev')
    expect(findKeyAction({ key: 'Enter', shiftKey: false, ctrlKey: false, metaKey: false, altKey: false, isComposing: true })).toBeNull()
  })

  it('고친 수는 막대 「적용 전 (n)」 이 말하고 상태 줄은 거듭 적지 않는다 — 서랍은 옛 값 → 새 값, ✕ 는 그 칸 revert', async () => {
    const { view, input, server, store } = setup()
    fireEvent.input(input, { target: { value: '123' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    const changes = view.getByRole('button', { name: '적용 전 (1)', hidden: true })
    expect(view.container.querySelector('.cg-status-counts')?.textContent).not.toContain('적용 전')
    fireEvent.click(changes, { detail: 1 })
    const drawer = view.getByTestId('cg-drawer')
    expect(drawer.getAttribute('aria-label')).toBe('적용 전 변경')
    expect(drawer.textContent).toContain('적용 전 변경 1칸')
    expect(drawer.textContent).toContain('DEMO_P0 · 양산 · 202701')
    expect(drawer.querySelector('.cg-chg-old')?.textContent).toBe('0')
    expect(drawer.querySelector('.cg-chg-new')?.textContent).toBe('123')
    expect(changes.getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(drawer.querySelector('.cg-chg-x') as HTMLElement)
    // 미리보기는 양식 값으로 먼저 칠한다(답 전) — 그 칸은 고치지 않은 칸으로 보이고 서랍은 빈다. 서버 답은 서버 시험 몫(데모 운반은 revert 를 흉내 내지 않는다).
    expect(store.isDirty(0, 0)).toBe(false)
    expect(view.getByTestId('cg-drawer').textContent).toContain('적용 전 변경이 없습니다')
    await settle()
    expect(server.ops().at(-1)).toMatchObject({ op: 'revert', rows: ['DEMO_P0\u001f양산'], cols: ['202701'] })
  })

  it('서랍 줄을 누르면 그 칸으로 간다', async () => {
    const { view, input } = setup()
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.input(input, { target: { value: '9' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    fireEvent.keyDown(input, { key: 'ArrowUp' })
    fireEvent.keyDown(input, { key: 'ArrowUp' })
    fireEvent.keyDown(input, { key: 'ArrowUp' })
    fireEvent.click(view.getByRole('button', { name: '적용 전 (1)', hidden: true }), { detail: 1 })
    fireEvent.click(view.getByTestId('cg-drawer').querySelector('.cg-chg-go') as HTMLElement)
    expect(active(input)).toEqual([2, 3])
  })

  it('되돌리기 단추는 Ctrl+Z 와 같은 길(서버 undo op)', async () => {
    const { view, input, server } = setup()
    fireEvent.input(input, { target: { value: '5' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    fireEvent.click(view.getByRole('button', { name: '되돌리기', hidden: true }), { detail: 1 })
    await settle()
    expect(server.ops().at(-1)).toMatchObject({ op: 'undo' })
  })

  it('칸 폭 맞춤은 모든 칸을 맞춰 표마다 브라우저에 저장하고 알린다', () => {
    const { view } = setup()
    fireEvent.click(view.getByRole('button', { name: '칸 폭 맞춤', hidden: true }), { detail: 1 })
    expect(view.container.querySelector('.cg-status-note')?.textContent).toBe('칸 폭 맞춤 — 5칸')
    const saved = JSON.parse(window.localStorage.getItem('capa-edit-grid-v1:demo_grid:RQ_DEMO:widths') ?? '{}') as Record<string, number>
    expect(Object.keys(saved)).toEqual(['k:공정', 'k:구분', 'v:202701', 'v:202702', 'v:202703'])
  })

  it('머리마다 경계(끌어 폭 · 두 번 눌러 맞춤)가 서고, 두 번 누르면 그 칸만 맞춘다', () => {
    const { view } = setup()
    const edges = view.container.querySelectorAll('.cg-edge')
    expect(edges).toHaveLength(5)
    expect(edges[0]?.getAttribute('title')).toBe(TEXTS.resizeHint)
    fireEvent.doubleClick(edges[2] as HTMLElement)
    expect(view.container.querySelector('.cg-status-note')?.textContent).toMatch(/^칸 폭 \d+px$/)
  })

  it('전체 화면 단추는 이름 · 눌림을 바꾼다(열린 그릇은 브라우저 확인 몫)', async () => {
    const { view } = setup()
    const full = view.getByRole('button', { name: '전체 화면', hidden: true })
    fireEvent.click(full)
    await settle()
    expect(full.getAttribute('aria-pressed')).toBe('true')
    expect(full.getAttribute('aria-label')).toBe('전체 화면 닫기 (Esc)')
    expect(full.textContent).toBe('fullscreen_exit')
  })
})

describe('값 칸 머리 풍선', () => {
  it('풍선이 있으면 값 칸 머리는 풍선이 말하고(aria-describedby), 분류 칸은 「이름 · 눌러서 정렬」', async () => {
    const { view } = setup({ valueHelp: 'Main 행은 UPEH, MI 행은 ST(분)' })
    const heads = [...view.container.querySelectorAll('[role="columnheader"]')]
    expect(heads[0]?.getAttribute('title')).toBe('공정 · 눌러서 정렬')
    const value = heads[2] as HTMLElement
    expect(value.getAttribute('title')).toBeNull()
    const tip = view.getByRole('tooltip', { hidden: true })
    expect(value.getAttribute('aria-describedby')).toBe(tip.id)
    expect(tip.hidden).toBe(true)
    fireEvent.pointerOver(value)
    await settle(1100)
    expect(tip.hidden).toBe(false)
    expect(tip.textContent).toBe('Main 행은 UPEH, MI 행은 ST(분)')
    fireEvent.pointerOut(value, { relatedTarget: document.body })
    await settle()
    expect(tip.hidden).toBe(true)
  })

  it('풍선이 없으면 모든 머리가 「이름 · 눌러서 정렬」', () => {
    const { view } = setup()
    const heads = [...view.container.querySelectorAll('[role="columnheader"]')]
    expect(heads[2]?.getAttribute('title')).toBe('202701 · 눌러서 정렬')
    expect(view.queryByRole('tooltip', { hidden: true })).toBeNull()
  })
})

describe('적용 전 변경 목록(저장소)', () => {
  it('서버 초안 · 못 읽은 칸 · 미리보기를 보기 차례로 — 미리보기는 pending, 보기에 없는 줄은 뒤에', () => {
    const store = new GridStore(shell(4))
    store.replaceDraft({ cells: [[2, 1, 99]], bad: [[0, 2, 'x', 'num']] })
    store.paintLocal([{ r: 1, vc: 0, value: 7, bad: null }])
    const listing = store.changeListing(Int32Array.from([0, -1, 1, 2]), 10)
    expect(listing.total).toBe(3)
    expect(listing.entries.map((entry) => [entry.row, entry.col, entry.pending])).toEqual([
      [0, 2, false],
      [2, 1, false],
      [1, 0, true],
    ])
    expect(listing.entries[0]?.bad).toEqual({ text: 'x', code: 'num' })
    expect(listing.entries[1]).toMatchObject({ before: 21, after: 99 })
    expect(store.changeListing(null, 1).entries).toHaveLength(1)
  })
})
