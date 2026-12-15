// Purpose: 시험 — 설비 마스터 설비명 칸 붙여넣기가 지금 grid.js onPaste 설비명 갈래와 같다: 붙인 설비명으로 줄 맞대기 · 거절 한 줄(표 위) · 잠긴 칸 까닭 · 넘친 칸 수가 op 에 실림 · 붙여넣는 중 한 줄 · 열람 등급 · 편집 칸을 닫은 뒤 초점 · 표의 Tab 차례(머리 줄 다음 표 몸 정지 하나)와 붙여넣기 받는 곳 · 줄 고르기 칸을 마우스로 누른 뒤 초점(표 몸 정지 또는 문서).
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MasterGrid, NOTE_MS } from './MasterGrid.tsx'
import { MT, type GridPayload, type MasterRow } from './masterTypes.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/screens/available_equipment_status/'))
const CUR_GRID_JS = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/equipment_master_grid_assets/grid.js`, 'utf8')
const CUR_GRID_CSS = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/equipment_master_grid_assets/grid.css`, 'utf8')
const MASTER_CSS = fs.readFileSync(`${repoRoot}/frontend/src/screens/available_equipment_status/master.css`, 'utf8')

/** 선택자 하나가 든 규칙들의 선언(뒤 규칙이 앞을 덮음 — masterLook.test.ts rule 과 같은 셈, 그 파일 시험이 여기서 다시 돌지 않게 따로 둔다). */
function rule(css: string, selector: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const match of css.replace(/\/\*[\s\S]*?\*\//g, '').matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

afterEach(() => {
  cleanup()
  window.localStorage.clear()
  vi.useRealTimers()
})

// 설비명 · 공정소분류 · Model(기본 묶음) · 반입일정(전체 묶음 — 낡은 세션이면 잠김). 표는 설비명 자연 차례(EQ-1 · EQ-2 · EQ-10).
const GRID: GridPayload = {
  base: 'b#1',
  columns: [
    { name: '설비명', kind: 'name', scope: 'common', width: 'name', help: '공통' },
    { name: '공정소분류', kind: 'text', scope: 'common', width: 'text', help: '공통' },
    { name: 'Model', kind: 'text', scope: 'common', width: 'text', help: '공통' },
    { name: '반입일정', kind: 'date', scope: 'scenario', width: 'date', help: '시나리오' },
  ],
  colSets: [
    ['basic', '기본', '공정', [1, 2]],
    ['all', '전체 39칸', '모든 칸', [3, 1, 2]],
  ],
  lockSets: { stale: [3] },
  lockReasons: { stale: '일정 없이 연 상태라 일정 칸을 잠갔습니다', module: '모듈 묶음 좌표·크기는 Space 배치 편집기에서 고칩니다' },
  rows: [],
  counts: { loaded: 3, total: 3, limit: 1000 },
  newRowsLocked: false,
  deleteLock: null,
  scenario: { name: '운영 일정', official: true },
}

const ROWS: MasterRow[] = [
  { id: 's:EQ-10', values: ['EQ-10', 'P', 'M-10', ''] },
  { id: 's:EQ-2', values: ['EQ-2', 'P', 'M-2', ''] },
  { id: 's:EQ-1', values: ['EQ-1', 'P', 'M-1', ''] },
]

type Op = Record<string, unknown>

function mount(props: { rows?: MasterRow[]; grid?: GridPayload; readOnly?: boolean; reply?: (ops: Op[]) => unknown } = {}) {
  const onOps = vi.fn<(ops: Op[]) => unknown>(props.reply ?? (() => undefined))
  const onRefuse = vi.fn<(text: string) => void>()
  render(
    <MasterGrid
      grid={props.grid ?? GRID}
      rows={props.rows ?? ROWS}
      onOps={onOps}
      readOnly={props.readOnly ?? false}
      openId={null}
      onOpen={vi.fn<(id: string) => void>()}
      onUnload={vi.fn<(ids: string[]) => void>()}
      onRefuse={onRefuse}
    />,
  )
  return { onOps, onRefuse, grid: screen.getByRole('grid', { name: '설비 마스터' }) }
}

/** 표 몸의 Tab 정지(tbody) — 지금 grid.js 의 표 몸 로빙 정지(초점 칸 하나)처럼 머리 줄 고르기 칸 · 정렬 단추 다음에 선다. */
function bodyStop(grid: HTMLElement): HTMLElement {
  return grid.querySelector('tbody') as HTMLElement
}

/** 표 상자 안에서 Tab 이 서는 것들(문서 차례) — jsdom 은 Tab 을 누르지 못해 tabIndex 로 센다. */
function tabStops(root: HTMLElement): HTMLElement[] {
  return Array.from(root.querySelectorAll<HTMLElement>('*')).filter((el) => el.tabIndex >= 0 && !(el as HTMLButtonElement).disabled)
}

/** 커서가 놓인 칸(aria-selected) — 줄 · 칸 차례 [줄 번호, 칸 번호(td 차례)]. */
function cursorAt(grid: HTMLElement): [number, number] {
  const rows = Array.from(bodyStop(grid).querySelectorAll('tr'))
  for (const [r, tr] of rows.entries()) {
    const at = Array.from(tr.querySelectorAll('td')).findIndex((td) => td.getAttribute('aria-selected') === 'true')
    if (at >= 0) return [r, at]
  }
  return [-1, -1]
}

/** 그 줄 설비명을 누른 뒤(커서가 설비명 칸) 붙인다 — 기본 동작을 막았으면 true. 사용자 길 그대로 붙여넣기는 누른 설비명 단추에서
 * 일어나 표로 올라간다(브라우저에서 사건 대상은 BUTTON.eqm-name). 첫 인자는 표(자리만 — 쏘는 곳은 단추). */
function pasteOnName(_grid: HTMLElement, name: string, text: string): boolean {
  const button = screen.getByRole('button', { name: `${name} 상세 열기` })
  fireEvent.click(button)
  return !fireEvent.paste(button, { clipboardData: { getData: () => text } })
}

/** 답을 기다리게 한 op 창구 — resolve() 로 답이 온 것처럼 한다(Master.tsx sendOps 는 답을 덮은 뒤 풀리는 약속을 돌려준다). */
function deferred(): { reply: () => Promise<void>; resolve: () => Promise<void> } {
  const waits: (() => void)[] = []
  return {
    reply: () => new Promise<void>((done) => waits.push(done)),
    resolve: async () => {
      await act(async () => {
        waits.shift()?.()
        await Promise.resolve()
      })
    },
  }
}

/** 미룬 약속(답)을 흘려보낸다. */
const flush = () => act(async () => {})

const note = () => screen.getByTestId('equipment_grid_note')
/** 한 줄 글(닫기 단추 아이콘 글자는 뺌). */
const noteText = () => note().querySelector(':scope > span')?.textContent ?? ''

describe('설비명 칸 붙여넣기 — 지금 grid.js onPaste 설비명 갈래', () => {
  it('(a) 설비명 열부터 붙인 덩이는 보이는 차례가 아니라 붙인 설비명(앞뒤 빈칸 뗌)으로 줄을 맞대고 옆 칸부터 편다 — 설비명 열은 세지 않는다', async () => {
    const { onOps, onRefuse, grid } = mount()
    expect(pasteOnName(grid, 'EQ-1', 'EQ-10\tQ\tX10\n  EQ-1  \tQ\tX1\nEQ-2\tQ\tX2\n')).toBe(true)
    expect(onOps).toHaveBeenCalledTimes(1)
    expect(onOps.mock.calls[0]?.[0]).toEqual([
      { op: 'paste', ids: ['s:EQ-10', 's:EQ-1', 's:EQ-2'], cols: ['공정소분류', 'Model'], rows: [['Q', 'X10'], ['Q', 'X1'], ['Q', 'X2']], cut: 0, skipped: 0 },
    ])
    expect(noteText()).toBe('붙여넣는 중 — 3줄')
    await flush()
    expect(note().hidden).toBe(true)
    expect(onRefuse).not.toHaveBeenCalled()
  })

  it('(a) 잠긴 칸 · 볼 칸 밖으로 넘친 칸은 넣지 못한 칸(skipped)으로 op 에 실린다 — 서버 결과 글 「넣지 못한 칸 n개」 의 재료', () => {
    window.localStorage.setItem('capa.equipmentGrid.colSet', 'all')
    const rows = ROWS.map((row) => (row.id === 's:EQ-2' ? { ...row, locks: ['stale'] } : row))
    const { onOps, grid } = mount({ rows })
    pasteOnName(grid, 'EQ-1', 'EQ-2\t2027-01-02\tQ\nEQ-1\t2027-01-01\tQ\tX1\textra\n')
    expect(onOps.mock.calls[0]?.[0]).toEqual([
      { op: 'paste', ids: ['s:EQ-2', 's:EQ-1'], cols: ['반입일정', '공정소분류', 'Model'], rows: [[null, 'Q', null], ['2027-01-01', 'Q', 'X1']], cut: 0, skipped: 2 },
    ])
  })

  it('(b) 표에 없는 이름(대소문자만 다름 · 없는 이름)이 하나라도 있으면 보내지 않고 표 위 한 줄 — 알림창으로 보내지 않는다', () => {
    const { onOps, onRefuse, grid } = mount()
    expect(pasteOnName(grid, 'EQ-2', 'EQ-2\tQ\neq-1\tQ\nEQ-99\tQ\n')).toBe(true)
    expect(onOps).not.toHaveBeenCalled()
    expect(onRefuse).not.toHaveBeenCalled()
    expect(note().hidden).toBe(false)
    expect(noteText()).toBe('붙인 설비명 2개를 표에서 찾지 못해 붙이지 않았습니다 — eq-1, EQ-99 · 찾기 칸으로 불러온 뒤 다시 붙입니다')
  })

  it('(b) 지운 줄(불러온 줄 밖)의 이름 · 머리 줄 「설비명」 도 표에서 찾지 못한 이름이다', () => {
    const rows = [...ROWS, { id: 's:EQ-3', values: ['EQ-3', 'P', 'M-3', ''], tag: 'deleted' }]
    const { onOps, grid } = mount({ rows })
    pasteOnName(grid, 'EQ-1', '설비명\t공정소분류\nEQ-3\tQ\n')
    expect(onOps).not.toHaveBeenCalled()
    expect(noteText()).toBe('붙인 설비명 2개를 표에서 찾지 못해 붙이지 않았습니다 — 설비명, EQ-3 · 찾기 칸으로 불러온 뒤 다시 붙입니다')
  })

  it('(b) 붙인 글에 같은 설비명이 두 번이면 보내지 않고 한 줄', () => {
    const { onOps, grid } = mount()
    pasteOnName(grid, 'EQ-1', 'EQ-2\tQ\nEQ-2\tR\n')
    expect(onOps).not.toHaveBeenCalled()
    expect(noteText()).toBe('붙인 글에 같은 설비명이 두 번 있어 붙이지 않았습니다 — EQ-2')
  })

  it('(b) 설비명만 붙였거나(여러 줄) 한 칸이면 붙이지 않고 「설비명은 붙여 넣지 않습니다」 — 기본 붙여넣기도 막는다', () => {
    const { onOps, grid } = mount()
    expect(pasteOnName(grid, 'EQ-1', 'EQ-2\nEQ-10\n')).toBe(true)
    expect(noteText()).toBe(MT.namePaste)
    expect(pasteOnName(grid, 'EQ-2', 'DEMO-한칸')).toBe(true)
    expect(noteText()).toBe(MT.namePaste)
    expect(onOps).not.toHaveBeenCalled()
  })

  it('(d) 넣을 칸이 모두 잠겼으면 보내지 않고 처음 만난 잠금의 까닭(서버 lockReasons)', () => {
    window.localStorage.setItem('capa.equipmentGrid.colSet', 'all')
    const rows = ROWS.map((row) => ({ ...row, locks: ['stale'] }))
    const { onOps, grid } = mount({ rows })
    pasteOnName(grid, 'EQ-1', 'EQ-2\t2027-01-02\nEQ-1\t2027-01-01\n')
    expect(onOps).not.toHaveBeenCalled()
    expect(noteText()).toBe('일정 없이 연 상태라 일정 칸을 잠갔습니다')
  })

  it('칸 수 상한을 넘으면 보내지 않고 지금 문장 그대로 한 줄', () => {
    const { onOps, grid } = mount({ grid: { ...GRID, limits: { pasteCells: 3 } } })
    pasteOnName(grid, 'EQ-1', 'EQ-2\tQ\tX\nEQ-1\tQ\tX\n')
    expect(onOps).not.toHaveBeenCalled()
    expect(noteText()).toBe('한 번에 3칸까지 붙입니다 — 더 많으면 「엑셀·CSV」 의 「엑셀·CSV로 한꺼번에」 를 씁니다')
  })

  it('(d) 열람 등급(읽기 전용)도 설비명 갈래를 탄다(지금 onPaste 는 등급으로 거르지 않음) — 한 칸은 설비명 한 줄, 맞는 덩이 · 설비명만은 등급 까닭, 못 찾은 이름은 거절 글 · 모두 op 없이 기본 붙여넣기를 막는다', () => {
    const reason = '관리자부터 설비 · Space 를 저장할 수 있습니다'
    const { onOps, grid } = mount({ readOnly: true, grid: { ...GRID, lockReasons: { ...GRID.lockReasons, grade: reason } } })
    expect(pasteOnName(grid, 'EQ-1', 'DEMO-한칸')).toBe(true)
    expect(noteText()).toBe(MT.namePaste)
    expect(pasteOnName(grid, 'EQ-1', 'EQ-2\tQ\nEQ-1\tQ\n')).toBe(true)
    expect(noteText()).toBe(reason)
    expect(pasteOnName(grid, 'EQ-1', 'EQ-2\nEQ-10\n')).toBe(true)
    expect(noteText()).toBe(reason)
    expect(pasteOnName(grid, 'EQ-1', 'EQ-2\tQ\nDEMO-없음-R\tX\n')).toBe(true)
    expect(noteText()).toBe('붙인 설비명 1개를 표에서 찾지 못해 붙이지 않았습니다 — DEMO-없음-R · 찾기 칸으로 불러온 뒤 다시 붙입니다')
    expect(onOps).not.toHaveBeenCalled()
  })

  it('설비명 갈래는 표 몸에서 일어난 붙여넣기만 받는다 — 머리 정렬 단추 · 고르기 칸 · 표 상자 자체는 받지 않고, 표 몸 Tab 정지(tbody)는 받는다', () => {
    const { onOps, grid } = mount()
    const text = 'EQ-2\tQ\nEQ-1\tR\n'
    expect(fireEvent.paste(screen.getByRole('button', { name: /공정소분류/ }), { clipboardData: { getData: () => text } })).toBe(true)
    expect(fireEvent.paste(screen.getByRole('checkbox', { name: 'EQ-1 고르기' }), { clipboardData: { getData: () => text } })).toBe(true)
    expect(fireEvent.paste(grid, { clipboardData: { getData: () => text } })).toBe(true)
    expect(onOps).not.toHaveBeenCalled()
    expect(note().hidden).toBe(true)
    expect(fireEvent.paste(bodyStop(grid), { clipboardData: { getData: () => text } })).toBe(false)
    expect(onOps.mock.calls[0]?.[0]).toEqual([{ op: 'paste', ids: ['s:EQ-2', 's:EQ-1'], cols: ['공정소분류'], rows: [['Q'], ['R']], cut: 0, skipped: 0 }])
  })

  it('(c) 설비명 밖 칸에서 붙이면 이 고침 전처럼 보이는 차례로 편다(op 꼴 그대로) — 한 줄은 지금처럼 답이 올 때까지 「붙여넣는 중」', async () => {
    const { onOps, grid } = mount()
    fireEvent.click(screen.getByRole('button', { name: 'EQ-1 상세 열기' }))
    fireEvent.keyDown(bodyStop(grid), { key: 'ArrowRight' })
    fireEvent.keyDown(bodyStop(grid), { key: 'ArrowRight' })
    expect(!fireEvent.paste(bodyStop(grid), { clipboardData: { getData: () => 'A\nB\n' } })).toBe(true)
    expect(onOps.mock.calls[0]?.[0]).toEqual([{ op: 'paste', ids: ['s:EQ-1', 's:EQ-2'], cols: ['Model'], rows: [['A'], ['B']] }])
    expect(noteText()).toBe('붙여넣는 중 — 2줄')
    await flush()
    expect(note().hidden).toBe(true)
  })

  it('거절 한 줄이 선 채 맞는 덩이를 붙이면 그 한 줄은 「붙여넣는 중 — n줄」(붙인 글 줄 수)로 갈리고 답이 오면 걷힌다 — 성공한 붙여넣기 위에 거절 글이 남지 않는다', async () => {
    const wait = deferred()
    const { onOps, grid } = mount({ reply: wait.reply })
    pasteOnName(grid, 'EQ-1', 'EQ-2\tQ\nDEMO-없음-ST\tX\n')
    expect(noteText()).toContain('DEMO-없음-ST')
    pasteOnName(grid, 'EQ-1', 'EQ-2\tQ\tDEMO-ST2\n')
    expect(onOps).toHaveBeenCalledTimes(1)
    expect(noteText()).toBe('붙여넣는 중 — 1줄')
    await flush()
    expect(noteText()).toBe('붙여넣는 중 — 1줄')
    await wait.resolve()
    expect(note().hidden).toBe(true)
  })

  it('답을 기다리는 동안 새 거절 한 줄이 갈았으면 앞 붙여넣기의 답이 와도 그 거절 글은 남는다 — 두 번 붙이면 뒤 답에 걷힌다(지금 S.noteSeq <= ack.seq)', async () => {
    const wait = deferred()
    const { grid } = mount({ reply: wait.reply })
    pasteOnName(grid, 'EQ-1', 'EQ-2\tQ\n')
    expect(noteText()).toBe('붙여넣는 중 — 1줄')
    pasteOnName(grid, 'EQ-1', 'EQ-2\tQ\nEQ-2\tR\n')
    expect(noteText()).toContain('두 번')
    await wait.resolve()
    expect(noteText()).toContain('두 번')
    pasteOnName(grid, 'EQ-1', 'EQ-2\tQ\n')
    pasteOnName(grid, 'EQ-1', 'EQ-10\tQ\nEQ-1\tQ\n')
    expect(noteText()).toBe('붙여넣는 중 — 2줄')
    await wait.resolve()
    expect(noteText()).toBe('붙여넣는 중 — 2줄')
    await wait.resolve()
    expect(note().hidden).toBe(true)
  })

  it('값 칸을 눌러 연 편집 칸을 Escape 로 닫으면 보내지 않고 초점이 표로 돌아와 ← 로 설비명 칸에 가 붙이면 이름으로 맞댄다(지금 S.wantFocus)', async () => {
    const { onOps, grid } = mount()
    const model = screen.getAllByRole('row')[1]?.querySelectorAll('td')[3] as HTMLElement
    fireEvent.mouseDown(model)
    fireEvent.click(model)
    const input = screen.getByRole('textbox', { name: 'Model' })
    expect(document.activeElement).toBe(input)
    fireEvent.change(input, { target: { value: 'DEMO-ESC' } })
    fireEvent.keyDown(input, { key: 'Escape' })
    expect(screen.queryByRole('textbox', { name: 'Model' })).toBeNull()
    expect(document.activeElement).toBe(bodyStop(grid))
    expect(onOps).not.toHaveBeenCalled()
    fireEvent.keyDown(bodyStop(grid), { key: 'ArrowLeft' })
    fireEvent.keyDown(bodyStop(grid), { key: 'ArrowLeft' })
    // 크롬은 초점이 든 표 안의 선택 영역 시작 칸(누른 값 칸)에서 사건을 쏜다 — 그 칸이 대상이어도 커서(설비명 칸)를 따른다.
    expect(!fireEvent.paste(model, { clipboardData: { getData: () => 'EQ-2\tQ\tDEMO-JK2\n' } })).toBe(true)
    expect(onOps.mock.calls[0]?.[0]).toEqual([{ op: 'paste', ids: ['s:EQ-2'], cols: ['공정소분류', 'Model'], rows: [['Q', 'DEMO-JK2']], cut: 0, skipped: 0 }])
    await flush()
  })

  it('잠긴 값 칸을 눌렀다(편집 칸 안 열림) ← 로 설비명 칸에 와 붙이면 사건이 그 값 칸에서 떠도 이름으로 맞댄다 — 빼기 칸 · 고르기 칸에서 뜬 붙여넣기는 받지 않는다', async () => {
    window.localStorage.setItem('capa.equipmentGrid.colSet', 'all')
    const rows = ROWS.map((row) => ({ ...row, locks: ['stale'] }))
    const { onOps, grid } = mount({ rows })
    const date = screen.getAllByRole('row')[1]?.querySelectorAll('td')[2] as HTMLElement
    expect(date.getAttribute('data-locked')).toBe('stale')
    fireEvent.mouseDown(date)
    fireEvent.click(date)
    expect(screen.queryByRole('textbox')).toBeNull()
    fireEvent.keyDown(bodyStop(grid), { key: 'ArrowLeft' })
    const text = 'EQ-2\tQ\tQ\tDEMO-LK2\n'
    const rm = screen.getAllByRole('button', { name: '목록에서 빼기 (지우는 것이 아닙니다)' })[0] as HTMLElement
    expect(fireEvent.paste(rm, { clipboardData: { getData: () => text } })).toBe(true)
    expect(fireEvent.paste(screen.getByRole('checkbox', { name: 'EQ-1 고르기' }), { clipboardData: { getData: () => text } })).toBe(true)
    expect(onOps).not.toHaveBeenCalled()
    expect(!fireEvent.paste(date, { clipboardData: { getData: () => text } })).toBe(true)
    expect(onOps.mock.calls[0]?.[0]).toEqual([{ op: 'paste', ids: ['s:EQ-2'], cols: ['반입일정', '공정소분류', 'Model'], rows: [[null, 'Q', 'DEMO-LK2']], cut: 0, skipped: 1 }])
    await flush()
  })

  it('편집 칸을 Enter 로 확정하면 한 번만 보내고 초점이 표로 돌아온다 — 다른 곳을 눌러 빠진 초점(blur)은 돌리지 않는다', () => {
    const { onOps, grid } = mount()
    const model = screen.getAllByRole('row')[1]?.querySelectorAll('td')[3] as HTMLElement
    fireEvent.mouseDown(model)
    fireEvent.click(model)
    const input = screen.getByRole('textbox', { name: 'Model' })
    fireEvent.change(input, { target: { value: 'DEMO-ENTER' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(document.activeElement).toBe(bodyStop(grid))
    expect(onOps).toHaveBeenCalledTimes(1)
    expect(onOps.mock.calls[0]?.[0]).toEqual([{ op: 'cell', id: 's:EQ-1', col: 'Model', text: 'DEMO-ENTER' }])
    fireEvent.mouseDown(model)
    fireEvent.click(model)
    const again = screen.getByRole('textbox', { name: 'Model' })
    const outside = document.createElement('button')
    document.body.appendChild(outside)
    outside.focus()
    fireEvent.blur(again)
    expect(document.activeElement).toBe(outside)
    outside.remove()
  })

  it('한 줄은 새 줄이 갈고 6초 뒤 걷히며 「알림 닫기」 로 닫힌다', () => {
    vi.useFakeTimers()
    const { grid } = mount()
    pasteOnName(grid, 'EQ-1', 'EQ-2\tQ\nEQ-2\tR\n')
    expect(noteText()).toContain('두 번')
    act(() => vi.advanceTimersByTime(NOTE_MS - 1000))
    pasteOnName(grid, 'EQ-1', 'DEMO-한칸')
    expect(noteText()).toBe(MT.namePaste)
    act(() => vi.advanceTimersByTime(NOTE_MS - 1))
    expect(note().hidden).toBe(false)
    act(() => vi.advanceTimersByTime(1))
    expect(note().hidden).toBe(true)
    pasteOnName(grid, 'EQ-1', 'DEMO-한칸')
    fireEvent.click(screen.getByRole('button', { name: MT.closeNote }))
    expect(note().hidden).toBe(true)
  })

  it('글 · 때는 지금 grid.js 그대로다(NAME_PASTE_NOTE · 칸 수 상한 · 붙여넣는 중 · 6초 · 답에 걷음)', () => {
    expect(CUR_GRID_JS).toContain(`const NAME_PASTE_NOTE = '${MT.namePaste}'`)
    const timer = /S\.noteTimer = setTimeout\(\(\) => clearNote\(S\), (\d+)\)/.exec(CUR_GRID_JS)
    expect(Number(timer?.[1])).toBe(NOTE_MS)
    expect(NOTE_MS).toBe(6000)
    expect(CUR_GRID_JS).toContain("if (queued) showNote(S, '붙여넣는 중 — ' + cells.length.toLocaleString() + '줄', queued.seq)")
    expect(CUR_GRID_JS).toContain('if (S.noteSeq && S.noteSeq <= ack.seq) clearNote(S)')
    expect(MT.pasting(1234)).toBe('붙여넣는 중 — 1,234줄')
    expect(CUR_GRID_JS).toContain(
      "showNote(S, '한 번에 ' + (Number((S.data.limits || {}).pasteCells) || 5000).toLocaleString() + '칸까지 붙입니다 — 더 많으면 「엑셀·CSV」 의 「엑셀·CSV로 한꺼번에」 를 씁니다')",
    )
    expect(MT.pasteTooMany(5000)).toBe('한 번에 5,000칸까지 붙입니다 — 더 많으면 「엑셀·CSV」 의 「엑셀·CSV로 한꺼번에」 를 씁니다')
  })

  it('한 줄 꼴은 지금 .emg-note.is-float(볼 칸 줄 위에 뜸 · 강조색 테두리 · 새 호기 칠)이고 닫기 단추 자리는 .emg-icon 이다', () => {
    const base = rule(CUR_GRID_CSS, '.emg-note')
    const float = rule(CUR_GRID_CSS, '.emg-note.is-float')
    const mine = rule(MASTER_CSS, '.eqm-grid-note')
    for (const name of ['position', 'left', 'right', 'top', 'z-index', 'min-height', 'box-sizing', 'border-radius']) expect([name, mine[name]]).toEqual([name, float[name]])
    for (const name of ['display', 'gap', 'align-items', 'padding']) expect([name, mine[name]]).toEqual([name, base[name]])
    expect(float['border']).toBe('1px solid var(--emg-accent)')
    expect(mine['border']).toBe('1px solid var(--capa-accent)')
    expect(base['background']).toBe('var(--emg-new-fill)')
    expect(mine['background']).toBe('var(--capa-grid-new-fill)')
    expect(rule(CUR_GRID_CSS, '.emg-note span')['flex']).toBe(rule(MASTER_CSS, '.eqm-grid-note > span')['flex'])
    expect(rule(MASTER_CSS, '.eqm-barwrap')['position']).toBe('relative')
    const CUR_CHANGES_CSS = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/grid_shared_assets/changes.css`, 'utf8')
    const close = rule(CUR_CHANGES_CSS, '.emg-icon')
    const mineClose = rule(MASTER_CSS, '.eqm-grid-note > .eqm-icon')
    // 닫기 단추 네모는 작은 단추 높이 이름(틀 28 = 지금 .emg-icon · iX 24 — 보드 NB-IX-HEIGHT 가).
    for (const name of ['width', 'height']) expect([name, close[name], mineClose[name]]).toEqual([name, '28px', 'var(--capa-control-h-sm)'])
    for (const name of ['padding', 'flex']) expect([name, mineClose[name]]).toEqual([name, close[name]])
  })
})

describe('표의 Tab 차례와 붙여넣기 받는 곳 — 지금 grid.js(머리 줄 다음 표 몸 정지 하나 · 표 몸 칸만 붙여넣기 · 반박 F5)', () => {
  it('표 안 Tab 정지는 머리 「불러온 호기 모두 고르기」 → 머리 정렬 단추(설비명 · 볼 칸) → 표 몸 정지 하나 차례이고 표 상자 자체는 정지가 아니다', () => {
    const { grid } = mount()
    const stops = tabStops(grid)
    const label = (el: HTMLElement) => (el.tagName === 'TBODY' ? 'TBODY' : (el.getAttribute('aria-label') ?? el.querySelector('span')?.textContent ?? el.tagName))
    expect(stops.map(label)).toEqual(['불러온 호기 모두 고르기', '설비명', '공정소분류', 'Model', 'TBODY'])
    expect(stops.at(-1)).toBe(bodyStop(grid))
    expect(grid.tabIndex).toBe(-1)
  })

  it('Tab 으로 든 첫 정지(모두 고르기) · 둘째 정지(정렬 단추)에서 붙이면 받지 않는다 — 커서가 설비명 칸이든 값 칸이든 op · 한 줄 없음', () => {
    const { onOps, grid } = mount()
    const [all, sortName] = tabStops(grid)
    const block = 'EQ-2\tQ\tDEMO-T1\n'
    expect(fireEvent.paste(all as HTMLElement, { clipboardData: { getData: () => block } })).toBe(true)
    expect(fireEvent.paste(sortName as HTMLElement, { clipboardData: { getData: () => block } })).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: 'EQ-1 상세 열기' }))
    fireEvent.keyDown(bodyStop(grid), { key: 'ArrowRight' })
    expect(cursorAt(grid)[1]).toBe(2)
    expect(fireEvent.paste(all as HTMLElement, { clipboardData: { getData: () => 'A\tB\nC\tD\n' } })).toBe(true)
    expect(fireEvent.paste(sortName as HTMLElement, { clipboardData: { getData: () => 'A\tB\nC\tD\n' } })).toBe(true)
    expect(onOps).not.toHaveBeenCalled()
    expect(note().hidden).toBe(true)
  })

  it('설비명 단추를 누르면 초점이 표 몸 정지로 온다(지금 grid.js 는 누른 칸이 로빙 정지 — Shift+Tab 이 머리 줄로 감) · 커서는 그 줄 설비명 칸', () => {
    const { onOps, grid } = mount()
    fireEvent.click(screen.getByRole('button', { name: 'EQ-2 상세 열기' }))
    expect(document.activeElement).toBe(bodyStop(grid))
    expect(cursorAt(grid)).toEqual([1, 1])
    expect(!fireEvent.paste(bodyStop(grid), { clipboardData: { getData: () => 'EQ-10\tQ\n' } })).toBe(true)
    expect(onOps.mock.calls[0]?.[0]).toEqual([{ op: 'paste', ids: ['s:EQ-10'], cols: ['공정소분류'], rows: [['Q']], cut: 0, skipped: 0 }])
  })

  it('Tab 으로 표 몸 정지에 들 때 크롬이 정지를 보이려고 굴린 표 상자 · 페이지 자리를 Tab 을 누른 때 자리로 되돌린다(지금 정지는 보이는 칸 단추 하나라 굴림 없음) — Tab 없이 든 초점은 건드리지 않는다', () => {
    const { grid } = mount()
    const scroller = grid.querySelector<HTMLDivElement>('.eq-grid-scroll') as HTMLDivElement
    const page = document.documentElement
    const lastHead = tabStops(grid).at(-2) as HTMLElement
    scroller.scrollLeft = 120
    // Tab 키(굴리기 전 자리를 적음) → 크롬의 초점 굴림(초점 사건 전 — 첫 줄을 머리 줄 밑으로 · 가로 · 페이지 70px) → 정지에 초점.
    fireEvent.keyDown(lastHead, { key: 'Tab' })
    scroller.scrollTop = 42
    scroller.scrollLeft = 0
    page.scrollTop = 70
    bodyStop(grid).focus()
    expect([scroller.scrollTop, scroller.scrollLeft, page.scrollTop]).toEqual([0, 120, 0])
    // Tab 없이(마우스 · 스크립트) 든 초점 · 정지 안 단추에 든 초점은 굴림을 건드리지 않는다.
    bodyStop(grid).blur()
    scroller.scrollTop = 34
    bodyStop(grid).focus()
    expect(scroller.scrollTop).toBe(34)
    bodyStop(grid).blur()
    fireEvent.keyDown(lastHead, { key: 'Tab' })
    scroller.scrollTop = 68
    screen.getByRole('button', { name: 'EQ-2 상세 열기' }).focus()
    expect(scroller.scrollTop).toBe(68)
    page.scrollTop = 0
  })

  it('표 몸 정지에서 Tab · Shift+Tab 은 막지 않는다(브라우저가 다음 · 앞 정지로 옮김) — 커서는 그대로', () => {
    const { grid } = mount()
    const before = cursorAt(grid)
    expect(fireEvent.keyDown(bodyStop(grid), { key: 'Tab' })).toBe(true)
    expect(fireEvent.keyDown(bodyStop(grid), { key: 'Tab', shiftKey: true })).toBe(true)
    expect(cursorAt(grid)).toEqual(before)
  })

  it('머리 줄 고르기 칸 · 정렬 단추에서 누른 키(Space · Enter · 화살표)는 칸 손짓으로 가지 않는다 — 커서 줄을 고르거나 상세를 열지 않는다', () => {
    const onOpen = vi.fn<(id: string) => void>()
    const onOps = vi.fn<(ops: Op[]) => unknown>()
    render(<MasterGrid grid={GRID} rows={ROWS} onOps={onOps} readOnly={false} openId={null} onOpen={onOpen} onUnload={vi.fn<(ids: string[]) => void>()} onRefuse={vi.fn<(text: string) => void>()} />)
    const grid = screen.getByRole('grid', { name: '설비 마스터' })
    const [all, sortName] = tabStops(grid) as [HTMLElement, HTMLElement]
    const before = cursorAt(grid)
    expect(fireEvent.keyDown(all, { key: ' ' })).toBe(true)
    expect(fireEvent.keyDown(all, { key: 'ArrowDown' })).toBe(true)
    expect(fireEvent.keyDown(sortName, { key: 'Enter' })).toBe(true)
    expect(fireEvent.keyDown(sortName, { key: 'ArrowRight' })).toBe(true)
    expect(onOpen).not.toHaveBeenCalled()
    expect(onOps).not.toHaveBeenCalled()
    expect(cursorAt(grid)).toEqual(before)
    expect((screen.getByRole('checkbox', { name: 'EQ-1 고르기' }) as HTMLInputElement).checked).toBe(false)
  })

  it('반박 F4 길은 그대로 받는다 — 값 칸 편집 칸을 Escape 로 닫으면 초점이 표 몸 정지로 오고 ← 로 설비명 칸에 가 붙이면(사건이 그 값 칸 TD · 표 몸 정지 어디서 떠도) 이름으로 맞댄다', async () => {
    const { onOps, grid } = mount()
    const model = screen.getAllByRole('row')[1]?.querySelectorAll('td')[3] as HTMLElement
    fireEvent.mouseDown(model)
    fireEvent.click(model)
    fireEvent.keyDown(screen.getByRole('textbox', { name: 'Model' }), { key: 'Escape' })
    expect(document.activeElement).toBe(bodyStop(grid))
    fireEvent.keyDown(bodyStop(grid), { key: 'ArrowLeft' })
    fireEvent.keyDown(bodyStop(grid), { key: 'ArrowLeft' })
    expect(cursorAt(grid)).toEqual([0, 1])
    expect(!fireEvent.paste(bodyStop(grid), { clipboardData: { getData: () => 'EQ-2\tQ\tDEMO-F4a\n' } })).toBe(true)
    expect(!fireEvent.paste(model, { clipboardData: { getData: () => 'EQ-1\tQ\tDEMO-F4b\n' } })).toBe(true)
    expect(onOps.mock.calls.map((call) => call[0])).toEqual([
      [{ op: 'paste', ids: ['s:EQ-2'], cols: ['공정소분류', 'Model'], rows: [['Q', 'DEMO-F4a']], cut: 0, skipped: 0 }],
      [{ op: 'paste', ids: ['s:EQ-1'], cols: ['공정소분류', 'Model'], rows: [['Q', 'DEMO-F4b']], cut: 0, skipped: 0 }],
    ])
    await flush()
  })

  it('칸 커서 테두리는 표 몸 정지가 키보드 초점일 때만이고 표 몸 자체에는 테두리가 없다(지금 .emg :focus-visible — 초점 칸 하나에만)', () => {
    expect(rule(MASTER_CSS, ".eqm-grid-table tbody:focus-visible td[aria-selected='true']")['outline']).toBe('2px solid var(--capa-accent)')
    expect(rule(MASTER_CSS, '.eqm-grid-table tbody:focus-visible')['outline']).toBe('none')
  })
})

describe('줄 고르기 칸을 마우스로 누른 뒤 초점 — 지금 grid.js toggleRow → paintWindow(고르기 칸이 지워져 초점이 남지 않음 · 반박 npv2-1)', () => {
  /** 크롬처럼 누르기 전에 고르기 칸이 초점을 받고(마우스 누름) 누른다 — 그동안 초점이 든 곳들을 돌려준다. */
  function clickCheck(name: string): HTMLElement[] {
    const box = screen.getByRole('checkbox', { name: `${name} 고르기` })
    const seen: HTMLElement[] = []
    const onIn = (event: Event) => seen.push(event.target as HTMLElement)
    document.addEventListener('focusin', onIn)
    box.focus()
    fireEvent.click(box)
    document.removeEventListener('focusin', onIn)
    return seen
  }

  it('표 몸에 초점이 든 적 없는 새 표: 초점은 문서로 떨어지고(지금 BODY) 크롬의 다음 Tab 출발점은 머리 줄 마지막 정렬 단추와 표 몸 정지 사이 빈 칸이다 — Tab 은 표 몸 정지 · Shift+Tab 은 그 정렬 단추 · 붙여넣기는 받지 않음', () => {
    const { onOps, grid } = mount()
    const seen = clickCheck('EQ-2')
    expect((screen.getByRole('checkbox', { name: 'EQ-2 고르기' }) as HTMLInputElement).checked).toBe(true)
    expect(document.activeElement).toBe(document.body)
    // 고르기 칸 다음에 초점이 잠깐 든 곳(크롬이 blur 뒤 출발점으로 삼는 칸) — 머리 줄 끝 빈 칸이고 tabindex 는 다시 뗀다.
    const anchor = seen.at(-1) as HTMLElement
    expect(anchor.tagName).toBe('TH')
    expect(anchor.hasAttribute('tabindex')).toBe(false)
    // 문서 차례에서 마지막 정렬 단추 뒤 · 표 몸 정지 앞이고 그 사이에 Tab 정지가 없다.
    const stops = tabStops(grid)
    const lastHead = stops.at(-2) as HTMLElement
    expect(lastHead.compareDocumentPosition(anchor) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(anchor.compareDocumentPosition(bodyStop(grid)) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(stops.at(-1)).toBe(bodyStop(grid))
    expect(fireEvent.paste(document.body, { clipboardData: { getData: () => 'EQ-10\tQ\n' } })).toBe(true)
    // 고르기 칸 초점은 「표 몸에 든 적」 으로 세지 않는다 — 한 번 더 눌러도 문서로 떨어진다.
    clickCheck('EQ-10')
    expect(document.activeElement).toBe(document.body)
    expect(onOps).not.toHaveBeenCalled()
  })

  it('표 몸에 초점이 든 적 있는 표(설비명 누름 · 값 칸 편집 · Tab 으로 듦): 초점은 표 몸 정지로 돌아온다(지금 S.focus 칸) — 커서 그대로 · 붙여넣기는 커서 칸(설비명 갈래)을 따른다', () => {
    const { onOps, grid } = mount()
    fireEvent.click(screen.getByRole('button', { name: 'EQ-2 상세 열기' }))
    clickCheck('EQ-10')
    expect(document.activeElement).toBe(bodyStop(grid))
    expect(cursorAt(grid)).toEqual([1, 1])
    expect(!fireEvent.paste(bodyStop(grid), { clipboardData: { getData: () => 'EQ-10\tQ\n' } })).toBe(true)
    expect(onOps.mock.calls[0]?.[0]).toEqual([{ op: 'paste', ids: ['s:EQ-10'], cols: ['공정소분류'], rows: [['Q']], cut: 0, skipped: 0 }])
    cleanup()
    // 값 칸을 눌러 연 편집 칸에 든 초점도 센다 — 고르기 칸을 누르면(편집 칸은 그 blur 로 닫힘) 정지로 온다.
    const second = mount()
    const model = screen.getAllByRole('row')[2]?.querySelectorAll('td')[3] as HTMLElement
    fireEvent.mouseDown(model)
    fireEvent.click(model)
    clickCheck('EQ-1')
    expect(document.activeElement).toBe(bodyStop(second.grid))
    cleanup()
    // Tab 으로 표 몸 정지에 든 적도 센다.
    const third = mount()
    bodyStop(third.grid).focus()
    bodyStop(third.grid).blur()
    clickCheck('EQ-2')
    expect(document.activeElement).toBe(bodyStop(third.grid))
  })

  it('고르기 칸에 초점이 들지 않은 누름(초점이 표 몸 밖)은 초점을 옮기지 않는다 — 지금 hadFocus 가 거짓이면 그대로', () => {
    const { grid } = mount()
    const all = tabStops(grid)[0] as HTMLElement
    all.focus()
    fireEvent.click(screen.getByRole('checkbox', { name: 'EQ-2 고르기' }))
    expect((screen.getByRole('checkbox', { name: 'EQ-2 고르기' }) as HTMLInputElement).checked).toBe(true)
    expect(document.activeElement).toBe(all)
  })
})
