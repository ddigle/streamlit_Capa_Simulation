// Purpose: 편집 표 부품 — happy-dom 위에서 칸 편집 · 한글 조합(두 사건 차례) · 붙여넣기 · 복사 · 지우기 · 채우기 · 되돌리기 · 읽기 전용 · 가상 스크롤을 본다.
// 실제 한글 입력기 · 실제 브라우저 그리기는 머리 없는 브라우저 확인(demo/check_browser.py)과 사람 확인 몫이다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import type { GridOp } from '../core/outbox.ts'
import { OpSender, type OpsBody, type OpsReply, type Transport } from '../history/sender.ts'
import { LocalTransport } from '../demo/localTransport.ts'
import { GridStore, type GridShell } from '../model/store.ts'
import { EditGrid } from './EditGrid.tsx'

// 서버 글 표(`services/edit_grid_texts.texts` + 보내기 상태 글)의 일부 — 부품은 글을 짓지 않고 `{n}` 만 채운다.
const TEXTS = {
  locked: '분류 칸은 고칠 수 없습니다',
  copied: '{n}칸 복사함 — 붙여넣을 칸에서 Ctrl+V',
  cut: '잘라내기는 없습니다 — 복사(Ctrl+C) 뒤 Delete 로 지우세요',
  cleared: '{n}칸 비움',
  pasted: '{n}칸 붙여넣음',
  pasteSkipped: '분류 칸 {n}칸은 건너뛰었습니다',
  clipped: '표 끝을 넘은 {n}칸은 버렸습니다',
  filled: '{n}칸 채움',
  filledAll: '{n}칸에 같은 값을 넣음',
  fillNoSource: '채울 원본이 없습니다 — 두 줄(칸) 이상 고르거나, 바로 위(Ctrl+D)·왼쪽(Ctrl+R)에 값 칸이 있어야 합니다',
  changesButton: '적용 전',
  errorCount: '고칠 칸 {n}',
  errors: { num: '숫자가 아닙니다' },
  undone: '되돌림',
  redone: '다시 실행함',
  undoEmpty: '되돌릴 편집이 없습니다',
  redoEmpty: '다시 실행할 편집이 없습니다',
  sortHint: '눌러서 정렬',
  sortedAsc: '오름차순 정렬',
  sortedDesc: '내림차순 정렬',
  sortCleared: '정렬 풂',
  refused: '서버가 고침을 받지 않아 읽기 전용으로 바꿨습니다 — 표를 다시 여세요',
  empty: '이 기간에 행이 없습니다',
}

function shell(rows: number, months = 4): GridShell {
  const valueCols = Array.from({ length: months }, (_, k) => String(202701 + k))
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

// 서버 흉내 — 보낸 본문을 쥐고, 껍데기를 받으면 시연용 흉내(write · clear · undo · redo)로 바뀐 칸을 돌려준다(미리보기 겹은
// 답이 오면 걷히므로 답이 칸을 칠해야 값이 남는다).
class FakeServer implements Transport {
  bodies: OpsBody[] = []
  rev = 0
  private local: LocalTransport | null = null

  useShell(table: GridShell): void {
    this.local = new LocalTransport(table)
  }

  async send(body: OpsBody): Promise<OpsReply> {
    this.bodies.push(body)
    this.rev += 1
    const last = body.ops[body.ops.length - 1]
    const echoed = this.local ? await this.local.send(body) : null
    return {
      acks: { [body.mount]: last ? Number(last.seq) : 0 },
      rev: this.rev,
      gen: 'g1',
      patch: echoed ? echoed.patch : [],
      full: null,
      counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 },
      toasts: [],
    }
  }

  ops(): GridOp[] {
    return this.bodies.flatMap((body) => body.ops)
  }
}

class HeldServer extends FakeServer {
  private gates: (() => void)[] = []

  override async send(body: OpsBody): Promise<OpsReply> {
    const reply = await super.send(body)
    await new Promise<void>((resolve) => this.gates.push(resolve))
    // 서버가 다듬은 값으로 덧칠 — 첫 칸(0, 0)을 5 로.
    return { ...reply, patch: [{ r: 0, c: 0, v: 5, dirty: true, bad: null }] }
  }

  release(): void {
    this.gates.shift()?.()
  }
}

function setup(options: { rows?: number; readOnly?: boolean; server?: FakeServer } = {}) {
  const store = new GridStore(shell(options.rows ?? 20))
  const server = options.server ?? new FakeServer()
  server.useShell(store.shell)
  const sender = new OpSender(store, server, { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const view = render(<EditGrid store={store} sender={sender} readOnly={options.readOnly ?? false} label="데모 표" height={300} />)
  const input = view.container.querySelector('textarea') as HTMLTextAreaElement
  act(() => input.focus())
  return { store, server, sender, view, input }
}

async function settle() {
  await act(async () => {
    for (let k = 0; k < 5; k += 1) await Promise.resolve()
  })
}

const active = (input: HTMLTextAreaElement) => /-r(\d+)-c(\d+)$/.exec(input.getAttribute('aria-activedescendant') ?? '')?.slice(1).map(Number)

afterEach(() => cleanup())

describe('편집 표 부품', () => {
  it('머리 줄은 32px(지금 그리드 headH)이고 본문 첫 줄은 그 아래(32px)에서, 줄마다 30px 간격으로 선다', () => {
    const { view } = setup({ rows: 5 })
    const head = view.container.querySelector('.cg-head') as HTMLElement
    expect(head.style.height).toBe('32px')
    expect(head.style.getPropertyValue('--cg-head-h')).toBe('32px')
    const rows = [...view.container.querySelectorAll('.cg-row')] as HTMLElement[]
    expect(rows.slice(0, 3).map((row) => row.style.top)).toEqual(['32px', '62px', '92px'])
    expect((view.container.querySelector('.cg-sizer') as HTMLElement).style.height).toBe(`${32 + 5 * 30}px`)
  })

  it('editorLook 이면 뿌리에 st.data_editor 짝 꼴 표지(is-editor-look)를 단다 — 없으면 범용 편집 그리드 꼴', () => {
    const store = new GridStore(shell(3))
    const plain = render(<EditGrid store={store} label="데모 표" height={200} />)
    // 보내기 장치가 없으면 읽기 전용과 같다 — 표지는 editorLook 일 때만.
    expect(plain.container.querySelector('.cg-root')?.className).toBe('cg-root is-readonly')
    plain.unmount()
    const look = render(<EditGrid store={store} readOnly label="데모 표" height={200} editorLook="whole" />)
    expect(look.container.querySelector('.cg-root')?.className).toBe('cg-root is-readonly is-editor-look is-editor-whole')
    look.unmount()
    const part = render(<EditGrid store={store} label="데모 표" height={200} editorLook="partial" />)
    expect(part.container.querySelector('.cg-root')?.className).toBe('cg-root is-readonly is-editor-look is-editor-partial')
  })

  it('한 칸만 고르면 칸은 칠하지 않고(지금 칸 2px 선만) 그 칸 머리에 밑줄 표지 — 두 칸 이상 범위면 지금 칸 밖 칸만 칠하고 둘레 선(지금 eg_select)', () => {
    const { view, input } = setup({ rows: 5 })
    const cell = (r: number, c: number) =>
      view.container.querySelector(`.cg-row[aria-rowindex="${r + 2}"]`)?.querySelectorAll('.cg-cell')[c] as HTMLElement
    const head = (c: number) => view.container.querySelectorAll('.cg-head-cell')[c] as HTMLElement
    // 처음 지금 칸 = (0, 첫 값 칸 2).
    expect(cell(0, 2).className).toContain('is-active')
    expect(cell(0, 2).className).not.toContain('is-sel')
    expect(cell(0, 2).className).not.toContain('in-rng')
    expect(cell(0, 2).getAttribute('aria-selected')).toBe('true')
    expect(head(2).className).toContain('is-sel')
    expect(head(3).className).not.toContain('is-sel')
    fireEvent.keyDown(input, { key: 'ArrowRight', shiftKey: true })
    fireEvent.keyDown(input, { key: 'ArrowDown', shiftKey: true })
    // 앵커는 범위 표지(둘레 선)만, 나머지 셋은 칠 — 위 · 아래 · 왼 · 오른 끝에 그 변 표지.
    expect(cell(0, 2).className.split(' ')).toEqual(expect.arrayContaining(['in-rng', 'sel-t', 'sel-l', 'is-active']))
    expect(cell(0, 2).className).not.toContain('is-sel')
    expect(cell(0, 3).className.split(' ')).toEqual(expect.arrayContaining(['in-rng', 'is-sel', 'sel-t', 'sel-r']))
    expect(cell(1, 2).className.split(' ')).toEqual(expect.arrayContaining(['in-rng', 'is-sel', 'sel-b', 'sel-l']))
    expect(cell(1, 3).className.split(' ')).toEqual(expect.arrayContaining(['in-rng', 'is-sel', 'sel-b', 'sel-r']))
    expect(cell(2, 2).className).not.toContain('in-rng')
    expect([head(2), head(3)].every((el) => el.className.includes('is-sel'))).toBe(true)
  })

  it('st.data_editor 짝 표(editorLook)는 지금 glide 처럼 처음엔 고른 칸이 없고, 누르면 한 칸만 골라도 그 칸을 칠한다', () => {
    const store = new GridStore(shell(3))
    const look = render(<EditGrid store={store} readOnly label="데모 표" height={200} editorLook="whole" />)
    const first = () => look.container.querySelector('.cg-row[aria-rowindex="2"]')?.querySelectorAll('.cg-cell')[2] as HTMLElement
    expect(first().className).not.toContain('is-sel')
    fireEvent.pointerDown(first(), { button: 0 })
    expect(first().className.split(' ')).toEqual(expect.arrayContaining(['is-sel', 'is-active']))
    expect(first().className).not.toContain('in-rng')
  })

  it('마지막 고정 칸(머리 · 본문)에 고정 칸 끝 표지를 단다 — 지금 eg-fz-last', () => {
    const { view } = setup({ rows: 3 })
    const frozen = [...view.container.querySelectorAll('.cg-row[aria-rowindex="2"] .cg-frozen')]
    expect(frozen.length).toBeGreaterThan(0)
    const last = frozen.at(-1)
    expect(view.container.querySelectorAll('.cg-row[aria-rowindex="2"] .cg-frozen-last')).toHaveLength(1)
    expect(last?.classList.contains('cg-frozen-last')).toBe(true)
    expect(view.container.querySelectorAll('.cg-head .cg-frozen-last')).toHaveLength(1)
  })

  it('편집기 폭은 편집 중에도 그 칸 폭이다(지금 egPlaceEditor — 넓히지 않음)', () => {
    const { view, input } = setup()
    const cell = view.container.querySelector('.cg-row[aria-rowindex="2"] .cg-cell[aria-colindex="3"]') as HTMLElement
    fireEvent.input(input, { target: { value: '12345678' } })
    expect(input.className).toContain('is-editing')
    expect(input.style.width).toBe(cell.style.width)
    expect(input.style.height).toBe('30px')
  })

  it('수천 줄이어도 보이는 줄만 그린다(줄 가상 스크롤)', () => {
    const { view } = setup({ rows: 5000 })
    const grid = view.getByRole('grid')
    expect(grid.getAttribute('aria-rowcount')).toBe('5001')
    expect(grid.getAttribute('aria-colcount')).toBe('6')
    const drawn = view.container.querySelectorAll('[role="row"]').length
    expect(drawn).toBeLessThan(60)
    expect(drawn).toBeGreaterThan(5)
  })

  it('글쇠를 치면 숨은 입력 칸이 그대로 편집기가 되고 Enter 에 한 번 보낸 뒤 아래 칸으로 간다', async () => {
    const { input, server, store } = setup()
    expect(active(input)).toEqual([0, 2])
    fireEvent.input(input, { target: { value: '1,234.5' } })
    expect(input.className).toContain('is-editing')
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(server.ops()).toMatchObject([{ op: 'write', rows: ['DEMO_P0\u001f양산'], cols: ['202701'], values: [['1,234.5']], table: 'RQ_DEMO', gen: 'g1' }])
    expect(store.value(0, 0)).toBe(1234.5)
    expect(store.isDirty(0, 0)).toBe(true)
    expect(active(input)).toEqual([1, 2])
    expect(input.className).not.toContain('is-editing')
  })

  it('한글 — 조합 중 Enter 는 기억했다가 조합 끝에 한 번 확정하고, 뒤따른 Enter 는 두 번 옮기지 않는다', async () => {
    const { input, server } = setup()
    fireEvent.compositionStart(input, { data: '' })
    expect(input.className).toContain('is-editing')
    fireEvent.input(input, { target: { value: 'ㅎ' }, isComposing: true })
    fireEvent.input(input, { target: { value: '한' }, isComposing: true })
    fireEvent.input(input, { target: { value: '한글' }, isComposing: true })
    fireEvent.keyDown(input, { key: 'Enter', isComposing: true })
    expect(server.ops()).toEqual([])
    fireEvent.compositionEnd(input, { data: '한글' })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    const ops = server.ops()
    expect(ops).toHaveLength(1)
    expect(ops[0]).toMatchObject({ op: 'write', values: [['한글']] })
    expect(active(input)).toEqual([1, 2])
    // 뒤따른 Enter 는 걸러진다 — 고른 칸 Enter(편집 열기)로 읽히지 않는다.
    expect(input.className).not.toContain('is-editing')
  })

  it('한글 — 조합이 먼저 끝나고 조합 아닌 Enter 가 오는 차례도 한 번만 확정한다', async () => {
    const { input, server } = setup()
    fireEvent.compositionStart(input, { data: '' })
    fireEvent.input(input, { target: { value: '한글' }, isComposing: true })
    fireEvent.compositionEnd(input, { data: '한글' })
    expect(server.ops()).toEqual([])
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(server.ops()).toHaveLength(1)
    expect(server.ops()[0]).toMatchObject({ values: [['한글']] })
    expect(active(input)).toEqual([1, 2])
  })

  it('한글 — 조합 중 Esc · 화살표는 칸 동작이 아니다', async () => {
    const { input, server } = setup()
    fireEvent.compositionStart(input, { data: '' })
    fireEvent.input(input, { target: { value: '한' }, isComposing: true })
    fireEvent.keyDown(input, { key: 'Escape', isComposing: true })
    fireEvent.keyDown(input, { key: 'ArrowDown', isComposing: true })
    expect(input.className).toContain('is-editing')
    expect(active(input)).toEqual([0, 2])
    fireEvent.compositionEnd(input, { data: '한' })
    fireEvent.keyDown(input, { key: 'Escape' })
    await settle()
    expect(server.ops()).toEqual([])
    expect(input.className).not.toContain('is-editing')
  })

  it('엑셀 여러 칸 붙여넣기 — 기준 칸부터 펴서 한 op 로 보내고 먼저 칠한다', async () => {
    const { input, server, store } = setup()
    fireEvent.paste(input, { clipboardData: { getData: () => '1\t2\r\n3\t4\r\n' } })
    await settle()
    expect(server.ops()).toMatchObject([{ op: 'write', rows: ['DEMO_P0\u001f양산', 'DEMO_P1\u001f양산'], cols: ['202701', '202702'], values: [['1', '2'], ['3', '4']] }])
    expect([store.value(0, 0), store.value(0, 1), store.value(1, 0), store.value(1, 1)]).toEqual([1, 2, 3, 4])
  })

  it('내려받은 CSV 를 Excel 로 열어 복사한 글은 지킴을 한 겹 벗겨 붙인다', async () => {
    const { input, server } = setup()
    fireEvent.paste(input, { clipboardData: { getData: () => "'=1+1\t-5\r\n" } })
    await settle()
    expect(server.ops()).toMatchObject([{ op: 'write', values: [['=1+1', '-5']] }])
  })

  it('고른 범위를 엑셀 TSV 로 복사한다(수 칸은 원값, 분류 칸은 표시 글)', () => {
    const { input } = setup()
    fireEvent.keyDown(input, { key: 'ArrowLeft' })
    fireEvent.keyDown(input, { key: 'ArrowRight', shiftKey: true })
    fireEvent.keyDown(input, { key: 'ArrowDown', shiftKey: true })
    let copied = ''
    fireEvent.copy(input, { clipboardData: { setData: (_type: string, text: string) => (copied = text) } })
    expect(copied).toBe('양산\t0\r\n양산\t10')
  })

  it('Delete 는 고른 값 칸을 비우고 Ctrl+D 는 서버가 채우게 fill op 를 보낸다', async () => {
    const { input, server } = setup()
    fireEvent.keyDown(input, { key: 'ArrowDown', shiftKey: true })
    fireEvent.keyDown(input, { key: 'Delete' })
    fireEvent.keyDown(input, { key: 'd', code: 'KeyD', ctrlKey: true })
    await settle()
    const ops = server.ops()
    expect(ops[0]).toMatchObject({ op: 'clear', rows: ['DEMO_P0\u001f양산', 'DEMO_P1\u001f양산'], cols: ['202701'] })
    expect(ops[1]).toMatchObject({ op: 'fill', rows: ['DEMO_P1\u001f양산'], cols: ['202701'], src: { rows: ['DEMO_P0\u001f양산'], cols: ['202701'] }, dir: 'down' })
  })

  it('Ctrl+Z · Ctrl+Y(한글 자판의 Ctrl+ㅋ 도)는 서버 이력에 되돌리기 · 다시 실행을 보낸다', async () => {
    class History extends FakeServer {
      undo = 0
      redo = 0
      override async send(body: OpsBody): Promise<OpsReply> {
        for (const op of body.ops) {
          if (op.op === 'undo') [this.undo, this.redo] = [this.undo - 1, this.redo + 1]
          else if (op.op === 'redo') [this.undo, this.redo] = [this.undo + 1, this.redo - 1]
          else [this.undo, this.redo] = [this.undo + 1, 0]
        }
        return { ...(await super.send(body)), counts: { cells: 1, rows: 1, errors: 0, undo: this.undo, redo: this.redo } }
      }
    }
    const { input, server } = setup({ server: new History() })
    fireEvent.input(input, { target: { value: '7' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    fireEvent.keyDown(input, { key: 'ㅋ', code: 'KeyZ', ctrlKey: true })
    await settle()
    fireEvent.keyDown(input, { key: 'y', code: 'KeyY', ctrlKey: true })
    await settle()
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    await settle()
    fireEvent.keyDown(input, { key: 'Z', code: 'KeyZ', ctrlKey: true, shiftKey: true })
    await settle()
    expect(server.ops().map((op) => op.op)).toEqual(['write', 'undo', 'redo', 'undo', 'redo'])
  })

  it('분류 칸은 고칠 수 없고 칸 오류는 칸에 남는다', async () => {
    const { input, server, store, view } = setup()
    fireEvent.keyDown(input, { key: 'Home' })
    fireEvent.input(input, { target: { value: 'x' } })
    expect(input.className).not.toContain('is-editing')
    expect(view.container.textContent).toContain('분류 칸은 고칠 수 없습니다')
    fireEvent.keyDown(input, { key: 'End' })
    fireEvent.input(input, { target: { value: 'abc' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(server.ops()).toHaveLength(1)
    expect(store.badOf(0, 3)).toEqual({ text: 'abc', code: 'num' })
  })

  it('읽기 전용 — 고르기 · 이동 · 복사는 되고 편집 · 붙여넣기 · 되돌리기는 보내지 않는다', async () => {
    const { input, server, view } = setup({ readOnly: true })
    expect(view.getByRole('grid').getAttribute('aria-readonly')).toBe('true')
    fireEvent.input(input, { target: { value: '9' } })
    expect(input.className).not.toContain('is-editing')
    fireEvent.paste(input, { clipboardData: { getData: () => '1\t2' } })
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    fireEvent.keyDown(input, { key: 'Delete' })
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    await settle()
    expect(server.ops()).toEqual([])
    expect(active(input)).toEqual([1, 2])
  })

  it('보내는 동안 쌓인 고침은 답이 오면 한 번에 간다(표마다 요청 하나)', async () => {
    const { input, server } = setup()
    for (const value of ['1', '2', '3']) {
      fireEvent.input(input, { target: { value } })
      fireEvent.keyDown(input, { key: 'Enter' })
    }
    await settle()
    expect(server.bodies.map((body) => body.ops.map((op) => op.seq))).toEqual([[1], [2, 3]])
  })
})

describe('편집 표 부품 — 키보드로 표 빠져나가기 · 잠긴 칸 조합', () => {
  it('줄 끝에서 Tab 은 막지 않는다(초점이 표 밖으로)', () => {
    const { input } = setup()
    fireEvent.keyDown(input, { key: 'End' })
    const event = fireEvent.keyDown(input, { key: 'Tab' })
    expect(event).toBe(true)
    fireEvent.keyDown(input, { key: 'Home' })
    expect(fireEvent.keyDown(input, { key: 'Tab' })).toBe(false)
  })

  it('분류 칸에서 조합을 시작하면 편집을 열지 않고 조합이 끝난 뒤 입력 칸을 비운다', async () => {
    const { input, server } = setup()
    fireEvent.keyDown(input, { key: 'Home' })
    fireEvent.compositionStart(input, { data: '' })
    fireEvent.input(input, { target: { value: '한' }, isComposing: true })
    expect(input.className).not.toContain('is-editing')
    fireEvent.compositionEnd(input, { data: '한' })
    await settle()
    expect(input.value).toBe(' ')
    expect(server.ops()).toEqual([])
  })
})

describe('편집 표 부품 — 조합 중 서버 답', () => {
  it('조합 중에 앞 칸의 서버 답이 와도 편집기 글 · 조합이 깨지지 않는다', async () => {
    const server = new HeldServer()
    const { input, store } = setup({ server })
    fireEvent.input(input, { target: { value: '5.0' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(server.bodies).toHaveLength(1)
    fireEvent.compositionStart(input, { data: '' })
    fireEvent.input(input, { target: { value: '한' }, isComposing: true })
    server.release()
    await settle()
    expect(store.value(0, 0)).toBe(5)
    expect(input.value).toBe('한')
    expect(input.className).toContain('is-editing')
    fireEvent.input(input, { target: { value: '한글' }, isComposing: true })
    fireEvent.compositionEnd(input, { data: '한글' })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    server.release()
    await settle()
    expect(server.ops().map((op) => op.values)).toEqual([[['5.0']], [['한글']]])
    expect(active(input)).toEqual([2, 2])
  })
})

describe('편집 표 부품 — 칸 떠남 · 화면 숨김(Activity)', () => {
  it('칸 편집 중 표 밖으로 초점이 나가면(blur) 그 글을 확정한다', async () => {
    const { input, server, store } = setup()
    fireEvent.input(input, { target: { value: '42' } })
    fireEvent.blur(input)
    await settle()
    expect(server.ops()).toMatchObject([{ op: 'write', values: [['42']] }])
    expect(store.value(0, 0)).toBe(42)
    expect(input.className).not.toContain('is-editing')
  })

  it('칸 편집 중 화면이 숨었다 보이면 숨을 때 확정하고, 보인 뒤 Enter 가 칸 값을 지우지 않는다', async () => {
    const store = new GridStore(shell(50))
    const server = new FakeServer()
    server.useShell(store.shell)
    const sender = new OpSender(store, server, { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
    const ui = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <EditGrid store={store} sender={sender} label="데모 표" height={300} />
      </Activity>
    )
    const view = render(ui('visible'))
    const input = () => view.container.querySelector('textarea') as HTMLTextAreaElement
    act(() => input().focus())
    fireEvent.keyDown(input(), { key: 'ArrowDown' })
    fireEvent.keyDown(input(), { key: 'ArrowDown' })
    fireEvent.keyDown(input(), { key: 'ArrowRight' })
    fireEvent.input(input(), { target: { value: '77' } })
    view.rerender(ui('hidden'))
    await settle()
    expect(server.ops()).toMatchObject([{ op: 'write', rows: ['DEMO_P2\u001f양산'], cols: ['202702'], values: [['77']] }])
    view.rerender(ui('visible'))
    await settle()
    expect(input().className).not.toContain('is-editing')
    expect(active(input())).toEqual([2, 3])
    expect(document.activeElement).toBe(input())
    fireEvent.keyDown(input(), { key: 'Enter' })
    await settle()
    expect(server.ops().filter((op) => op.op === 'write')).toHaveLength(1)
    expect(store.value(2, 1)).toBe(77)
  })
})

describe('편집 표 부품 — 상태 줄 · 높이(B4)', () => {
  it('상태 줄 왼쪽은 고른 칸 자리 「표 › 분류 · 월」 이다(지금 egWhere — 표 이름은 껍데기 title)', () => {
    const { input, view } = setup()
    const where = () => view.container.querySelector('.cg-status-where')?.textContent ?? ''
    // 줄 몫은 첫 식별 분류 칸 — 「구분」 칸(양산)은 건너뜀(리드 L21 D8 — 서랍 거름 표지와 같은 짧은 이름).
    expect(where()).toBe('데모 › DEMO_P0 · 202701')
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    expect(where()).toBe('데모 › DEMO_P1 · 202702')
  })

  it('fitHeight 면 높이를 공용 창 끝 셈(ui/fitHeight)으로 화면 아래 끝까지 맞춘다 — 화면 칸 밖은 창 높이 − 위 끝 − 24px, 최소 360px', () => {
    const store = new GridStore(shell(20))
    const view = render(<EditGrid store={store} label="데모 표" height={300} fitHeight />)
    const box = view.container.querySelector('.cg-scroll') as HTMLDivElement
    expect(box.style.height).toBe(`${Math.max(window.innerHeight - 24, 360)}px`)
  })
})

describe('편집 표 부품 — 글은 서버 글 표에서(결정 4)', () => {
  const note = (view: ReturnType<typeof render>) => view.container.querySelector('.cg-status-note')?.textContent ?? ''

  it('복사 · 비움 · 붙여넣기 · 채우기 알림은 서버 글 틀에 칸 수만 채운다', async () => {
    const { input, view } = setup()
    fireEvent.keyDown(input, { key: 'ArrowDown', shiftKey: true })
    fireEvent.copy(input, { clipboardData: { setData: () => undefined } })
    expect(note(view)).toBe('2칸 복사함 — 붙여넣을 칸에서 Ctrl+V')
    fireEvent.keyDown(input, { key: 'Delete' })
    expect(note(view)).toBe('2칸 비움')
    fireEvent.keyDown(input, { key: 'ArrowLeft' })
    fireEvent.paste(input, { clipboardData: { getData: () => '1\t2' } })
    expect(note(view)).toBe('1칸 붙여넣음 · 분류 칸 1칸은 건너뛰었습니다')
    fireEvent.keyDown(input, { key: 'Home', ctrlKey: true })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.keyDown(input, { key: 'd', code: 'KeyD', ctrlKey: true })
    expect(note(view)).toContain('채울 원본이 없습니다')
    await settle()
  })

  it('잘라내기는 복사하지 않고 서버 글로 까닭만 알린다', () => {
    const { input, view } = setup()
    let set: string | null = null
    fireEvent.cut(input, { clipboardData: { setData: (_type: string, text: string) => (set = text) } })
    expect(set).toBeNull()
    expect(note(view)).toBe(TEXTS.cut)
    const pressed = fireEvent.keyDown(input, { key: 'x', code: 'KeyX', ctrlKey: true })
    expect(pressed).toBe(false)
    expect(note(view)).toBe(TEXTS.cut)
  })

  it('못 읽은 칸의 까닭과 적용 전 칸 수도 서버 글이다', async () => {
    class Counting extends FakeServer {
      override async send(body: OpsBody): Promise<OpsReply> {
        return { ...(await super.send(body)), counts: { cells: 1, rows: 1, errors: 1, undo: 1, redo: 0 } }
      }
    }
    const { input, view } = setup({ server: new Counting() })
    fireEvent.input(input, { target: { value: 'abc' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    fireEvent.keyDown(input, { key: 'ArrowUp' })
    await settle()
    expect(note(view)).toBe('abc — 숫자가 아닙니다')
    expect(view.container.querySelector('.cg-status-counts')?.textContent).toBe('적용 전 (1) · 고칠 칸 1')
  })
})

describe('편집 표 부품 — 지금 그리드와 같은 키 · 누름(결정 9)', () => {
  const note = (view: ReturnType<typeof render>) => view.container.querySelector('.cg-status-note')?.textContent ?? ''
  const editing = (input: HTMLTextAreaElement) => input.className.includes('is-editing')

  it('고른 칸에서 Enter 는 지금 값으로 편집을 열고, 고치지 않은 채 Enter · 칸 떠남 · Ctrl+Enter(한 칸)는 보내지 않는다', async () => {
    const { input, server } = setup()
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(editing(input)).toBe(true)
    expect(input.value).toBe('10')
    expect(active(input)).toEqual([1, 2])
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(editing(input)).toBe(false)
    expect(active(input)).toEqual([2, 2])
    fireEvent.keyDown(input, { key: 'F2' })
    fireEvent.blur(input)
    fireEvent.keyDown(input, { key: 'F2' })
    fireEvent.keyDown(input, { key: 'Enter', ctrlKey: true })
    await settle()
    expect(server.ops()).toEqual([])
    fireEvent.keyDown(input, { key: 'F2' })
    fireEvent.input(input, { target: { value: '21' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(server.ops()).toMatchObject([{ op: 'write', rows: ['DEMO_P2\u001f양산'], values: [['21']] }])
  })

  it('입력 중 Shift+화살표는 확정하지 않고 편집기 안 글을 고른다', async () => {
    const { input, server } = setup()
    fireEvent.input(input, { target: { value: '12' } })
    fireEvent.keyDown(input, { key: 'ArrowRight', shiftKey: true })
    expect(editing(input)).toBe(true)
    expect(active(input)).toEqual([0, 2])
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    await settle()
    expect(server.ops()).toMatchObject([{ op: 'write', values: [['12']] }])
    expect(active(input)).toEqual([0, 3])
  })

  it('되돌릴 · 다시 실행할 것이 없으면 보내지 않고 서버 글로 알린다', async () => {
    const { input, server, view } = setup()
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    expect(note(view)).toBe(TEXTS.undoEmpty)
    fireEvent.keyDown(input, { key: 'y', code: 'KeyY', ctrlKey: true })
    expect(note(view)).toBe(TEXTS.redoEmpty)
    await settle()
    expect(server.ops()).toEqual([])
  })

  it('분류 칸을 두 번 눌러도 편집을 열지 않는다', () => {
    const { input, view } = setup()
    const scroller = view.container.querySelector('.cg-scroll') as HTMLElement
    fireEvent.doubleClick(scroller, { clientX: 5, clientY: 45 })
    expect(editing(input)).toBe(false)
    expect(note(view)).toBe('')
  })
})

describe('편집 표 부품 — 머리 누름 정렬(지금 egSort 와 같다)', () => {
  function sortedShell(): GridShell {
    const base = shell(4, 2)
    // 첫 값 칸: 30 · 10 · 빈칸 · 20 — 오름차순이면 1 · 3 · 0 · 2(빈칸은 끝).
    base.values = [
      [30, 0],
      [10, 1],
      [null, 2],
      [20, 3],
    ]
    return base
  }
  const head = (view: ReturnType<typeof render>, c: number) => view.container.querySelectorAll('[role="columnheader"]')[c] as HTMLElement
  const firstKeys = (view: ReturnType<typeof render>) =>
    Array.from(view.container.querySelectorAll('[role="row"][aria-rowindex]'))
      .filter((row) => row.getAttribute('aria-rowindex') !== '1')
      .sort((a, b) => Number(a.getAttribute('aria-rowindex')) - Number(b.getAttribute('aria-rowindex')))
      .map((row) => row.querySelector('[role="gridcell"]')?.textContent)

  it('머리를 누르면 오름 → 내림 → 풂으로 줄을 정렬하고(빈칸은 끝) 지금 칸은 같은 원본 줄을 따라간다', async () => {
    const store = new GridStore(sortedShell())
    const server = new FakeServer()
    server.useShell(store.shell)
    const sender = new OpSender(store, server, { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
    const view = render(<EditGrid store={store} sender={sender} label="데모 표" height={300} />)
    const input = view.container.querySelector('textarea') as HTMLTextAreaElement
    act(() => input.focus())
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.pointerDown(head(view, 2), { button: 0, pointerId: 1 })
    expect(firstKeys(view)).toEqual(['DEMO_P1', 'DEMO_P3', 'DEMO_P0', 'DEMO_P2'])
    expect(head(view, 2).getAttribute('aria-sort')).toBe('ascending')
    expect(view.container.querySelector('.cg-status-note')?.textContent).toBe(TEXTS.sortedAsc)
    expect(active(input)).toEqual([0, 2])
    // 정렬된 보기에서 고친 칸은 그 원본 줄 열쇠로 간다.
    fireEvent.input(input, { target: { value: '11' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(server.ops()).toMatchObject([{ op: 'write', rows: ['DEMO_P1\u001f양산'], cols: ['202701'], values: [['11']] }])
    expect(store.value(1, 0)).toBe(11)
    expect(firstKeys(view)).toEqual(['DEMO_P1', 'DEMO_P3', 'DEMO_P0', 'DEMO_P2'])
    fireEvent.pointerDown(head(view, 2), { button: 0, pointerId: 1 })
    expect(firstKeys(view)).toEqual(['DEMO_P0', 'DEMO_P3', 'DEMO_P1', 'DEMO_P2'])
    expect(head(view, 2).getAttribute('aria-sort')).toBe('descending')
    fireEvent.pointerDown(head(view, 2), { button: 0, pointerId: 1 })
    expect(firstKeys(view)).toEqual(['DEMO_P0', 'DEMO_P1', 'DEMO_P2', 'DEMO_P3'])
    expect(head(view, 2).getAttribute('aria-sort')).toBeNull()
    expect(view.container.querySelector('.cg-status-note')?.textContent).toBe(TEXTS.sortCleared)
  })
})

describe('편집 표 부품 — 서버가 고침을 거절하면(편집본을 잃음)', () => {
  it('읽기 전용으로 바뀌고 서버 글을 보이며, 받지 않은 고침을 고친 칸으로 남기지 않는다', async () => {
    class Lost extends FakeServer {
      override send(body: OpsBody): Promise<OpsReply> {
        this.bodies.push(body)
        return Promise.reject(Object.assign(new Error('그 편집본을 찾지 못했습니다.'), { status: 404 }))
      }
    }
    const { input, server, store, view } = setup({ server: new Lost() })
    fireEvent.input(input, { target: { value: '9' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(view.getByRole('grid').getAttribute('aria-readonly')).toBe('true')
    expect(view.container.querySelector('.cg-status-counts')?.textContent).toBe(`${TEXTS.refused} · 그 편집본을 찾지 못했습니다.`)
    expect([store.value(0, 0), store.isDirty(0, 0)]).toEqual([0, false])
    fireEvent.input(input, { target: { value: '8' } })
    expect(input.className).not.toContain('is-editing')
    fireEvent.paste(input, { clipboardData: { getData: () => '1' } })
    await settle()
    expect(server.bodies).toHaveLength(1)
  })
})

describe('편집 표 부품 — 빈 표 상자(지금 그리드 eg-empty)', () => {
  it('보이는 줄이 없으면 표 아래 점선 상자에 서버 글 한 줄 — 줄이 있거나 거른 줄이 남으면 없다', () => {
    const empty = setup({ rows: 0 })
    const box = empty.view.container.querySelector('.cg-frame > .cg-empty')
    expect(box?.textContent).toBe(TEXTS.empty)
    // 표(머리)는 그대로 서고 상자는 그 아래다(지금 eg-frame 차례 — 스크롤 칸 다음).
    expect(box?.previousElementSibling?.className).toBe('cg-scroll')
    cleanup()
    const full = setup({ rows: 3 })
    expect(full.view.container.querySelector('.cg-empty')).toBeNull()
    cleanup()
    const store = new GridStore(shell(3))
    const narrowed = render(<EditGrid store={store} sender={null} readOnly label="데모 표" height={300} visibleRows={new Int32Array(0)} />)
    expect(narrowed.container.querySelector('.cg-empty')?.textContent).toBe(TEXTS.empty)
  })
})

describe('편집 표 부품 — 입력 칸에 줄바꿈이 들지 않는다', () => {
  it('조합을 Enter 로 끝낸 플랫폼이 보내는 줄바꿈 입력(insertLineBreak · insertParagraph)을 막는다', () => {
    const { input } = setup()
    for (const inputType of ['insertLineBreak', 'insertParagraph']) {
      const event = new InputEvent('beforeinput', { inputType, bubbles: true, cancelable: true })
      expect(input.dispatchEvent(event)).toBe(false)
    }
    const text = new InputEvent('beforeinput', { inputType: 'insertText', data: '1', bubbles: true, cancelable: true })
    expect(input.dispatchEvent(text)).toBe(true)
  })
})

// 공용 사례 파일의 누름 몸짓(gesture) — 지금 그리드는 같은 사례를 가짜 DOM 에서 쏜다(tests/test_edit_grid_fill_js.py
// test_the_grid_answers_the_shared_gesture_cases). 사례 파일은 frontend/ 밖이라 node fs 로 읽는다(cases.test.ts 와 같음).
interface GestureCase {
  name: string
  select: [number, number, number, number]
  do: 'handleDoubleClick' | 'cellDoubleClick' | 'rangeCtrlEnter'
  at?: [number, number]
  text?: string
  want: {
    range: [number, number, number, number]
    editing: boolean
    ops: number
    write?: { rows: number; cols: string[]; values: string[][] }
    note?: string
  }
}
const nodeFs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const testFile = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = testFile.slice(0, testFile.lastIndexOf('/frontend/src/grid/view/'))
const GESTURES = (JSON.parse(nodeFs.readFileSync(`${repoRoot}/tests/fixtures/edit_grid_cases.json`, 'utf8')) as { gesture: GestureCase[] }).gesture

describe('편집 표 부품 — 공용 사례 파일의 누름 몸짓(지금 그리드와 같은 답)', () => {
  /** 칸 (r, c) 가운데 — 줄은 style top · 높이, 칸은 앞 칸 폭의 합(흉내 DOM 은 그리지 않으므로 상자 자리는 0 이다). */
  function centre(view: ReturnType<typeof render>, r: number, c: number): { clientX: number; clientY: number } {
    const row = view.container.querySelector(`.cg-row[aria-rowindex="${r + 2}"]`) as HTMLElement
    const cells = [...row.querySelectorAll('.cg-cell')] as HTMLElement[]
    const widths = cells.map((cell) => Number.parseFloat(cell.style.width))
    const left = widths.slice(0, c).reduce((sum, width) => sum + width, 0)
    return { clientX: left + (widths[c] ?? 0) / 2, clientY: Number.parseFloat(row.style.top) + Number.parseFloat(row.style.height) / 2 }
  }

  function selectedRange(view: ReturnType<typeof render>): [number, number, number, number] {
    const picked = [...view.container.querySelectorAll('.cg-row .cg-cell[aria-selected="true"]')].map((cell) => [
      Number((cell.parentElement as HTMLElement).getAttribute('aria-rowindex')) - 2,
      Number(cell.getAttribute('aria-colindex')) - 1,
    ])
    const rs = picked.map(([r]) => r ?? 0)
    const cs = picked.map(([, c]) => c ?? 0)
    return [Math.min(...rs), Math.max(...rs), Math.min(...cs), Math.max(...cs)]
  }

  it('누른 자리는 스크롤 칸 테두리 안쪽에서 잰다(지금 cellAtPoint 의 clientLeft · clientTop) — 칸 끝 0.5px 앞 누름이 다음 칸으로 가지 않는다', () => {
    const { view } = setup()
    const scroller = view.container.querySelector('.cg-scroll') as HTMLElement
    Object.defineProperty(scroller, 'clientLeft', { configurable: true, value: 1 })
    Object.defineProperty(scroller, 'clientTop', { configurable: true, value: 1 })
    const centreOf = centre(view, 3, 3)
    const row = view.container.querySelector('.cg-row[aria-rowindex="5"]') as HTMLElement
    const cell = row.querySelectorAll('.cg-cell')[3] as HTMLElement
    // 칸 (3, 3) 오른쪽 아래 모서리 0.5px 안 — 테두리 1px 를 빼지 않으면 (4, 4) 로 간다.
    const at = {
      clientX: 1 + centreOf.clientX + Number.parseFloat(cell.style.width) / 2 - 0.5,
      clientY: 1 + Number.parseFloat(row.style.top) + Number.parseFloat(row.style.height) - 0.5,
    }
    fireEvent.pointerDown(scroller, { ...at, button: 0, pointerId: 1 })
    fireEvent.pointerUp(scroller, { ...at, button: 0, pointerId: 1 })
    expect(selectedRange(view)).toEqual([3, 3, 3, 3])
  })

  it.each(GESTURES.map((c) => [c.name, c] as const))('%s', async (_name, c) => {
    const { input, server, view } = setup()
    const scroller = view.container.querySelector('.cg-scroll') as HTMLElement
    const [r0, r1, c0, c1] = c.select
    const press = (target: Element, at: { clientX: number; clientY: number }, shiftKey = false) => {
      fireEvent.pointerDown(target, { ...at, button: 0, pointerId: 1, shiftKey })
      fireEvent.pointerUp(scroller, { ...at, button: 0, pointerId: 1 })
    }
    // 고르기 — 범위 Ctrl+Enter 는 첫 칸(편집을 여는 칸)이 at 이고 끝 칸은 맞은편 모서리, 그 밖은 (r0, c0) → (r1, c1).
    const [ar, ac] = c.do === 'rangeCtrlEnter' && c.at ? c.at : [r0, c0]
    press(scroller, centre(view, ar, ac))
    press(scroller, centre(view, ar === r0 ? r1 : r0, ac === c0 ? c1 : c0), true)
    expect(selectedRange(view)).toEqual(c.select)
    if (c.do === 'rangeCtrlEnter') {
      fireEvent.input(input, { target: { value: c.text ?? '' } })
      fireEvent.keyDown(input, { key: 'Enter', ctrlKey: true })
    } else if (c.do === 'handleDoubleClick') {
      // 손잡이를 눌러 스크롤 칸에서 놓기 두 번 → 스크롤 칸 dblclick(브라우저는 pointer capture 뒤 스크롤 칸에 쏜다). 자리는 모서리 칸.
      const at = centre(view, r1, c1)
      for (let k = 0; k < 2; k += 1) press(view.getByTestId('cg-fill-handle'), at)
      fireEvent.doubleClick(scroller, at)
    } else {
      const [r, col] = c.at ?? [0, 0]
      const at = centre(view, r, col)
      press(scroller, at)
      press(scroller, at)
      fireEvent.doubleClick(scroller, at)
    }
    await settle()
    const got: Record<string, unknown> = { range: selectedRange(view), editing: input.className.includes('is-editing'), ops: server.ops().length }
    if (c.want.write) {
      const op = server.ops().at(-1)
      got.write = op && op.op === 'write' ? { rows: (op.rows ?? []).length, cols: op.cols, values: op.values } : null
    }
    if (c.want.note !== undefined) got.note = view.container.querySelector('.cg-status-note')?.textContent ?? ''
    expect(got).toEqual(c.want)
  })
})
