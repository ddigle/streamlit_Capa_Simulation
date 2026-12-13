// Purpose: 시험 — Space 저장 줄(켜기 · 「적용」 · 「버리기 ▾」 메뉴 · 칠한 다음 걸음)과 「변경 내용」 팝오버 두 펼침 열림이 지금 화면과 같은지.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { IslandEdits } from '../../space/bridge.ts'
import type { DraftSummary } from './api.ts'
import { UnsavedPanel } from './UnsavedPanel.tsx'

const SUMMARY: DraftSummary = {
  pending: true,
  idle: { mark: '저장할 배치 변경 없음', detailsHelp: '', saveHelp: '', discardHelp: '' },
  notePlaceholder: '메모',
  noteLabel: '메모',
  savedByLabel: '저장자',
  savedByPlaceholder: '저장자',
  draftId: 'd-1',
  generation: 1,
  rebuilt: null,
  parts: ['호기 배치 1건', '이름 바꿈 1건'],
  title: '저장 안 한 배치 변경',
  detailsHelp: '바뀐 호기',
  saveHelp: '저장',
  saveDisabled: false,
  changes: { columns: [{ name: '설비명', kind: 'text', help: null }, { name: 'X좌표', kind: 'figure', help: null }], rows: [['U-1', 12.5]], csv: null },
  changesLabel: '바뀐 호기 1건',
  names: { columns: [{ name: '바꾸기 전', kind: 'text', help: null }, { name: '바꾼 뒤', kind: 'text', help: null }], rows: [['U-1', 'U-1R']], csv: null },
  namesNote: { icon: 'badge', text: '같은 호기 · 저장하면 새 이름', help: '이름 바꾸기는 같은 호기입니다' },
  namesLabel: '이름 바꿈 1건',
}

afterEach(() => cleanup())

const IDLE: DraftSummary = {
  pending: false,
  idle: { mark: '저장할 배치 변경 없음', detailsHelp: '바뀐 것 없음', saveHelp: '저장할 것 없음', discardHelp: '버릴 배치 변경이 없습니다.' },
  cancelHelp: '적용 안 한 변경을 모두 버립니다',
  notePlaceholder: '메모',
  noteLabel: '메모',
  savedByLabel: '저장자',
  savedByPlaceholder: '저장자',
  draftId: null,
  generation: 0,
  rebuilt: null,
}

const EDITS: IslandEdits = { epoch: 'e-1', changed: 0, applyLock: '적용할 변경 없음', resetLock: '버릴 변경 없음', cell: false }

type ShowOptions = {
  summary?: DraftSummary
  editing?: boolean
  edits?: IslandEdits | null
  onApply?: () => void
  onCancel?: () => void
  onDiscard?: (scope: 'all' | 'fab' | 'layout' | 'layout_latest') => void
  onFocusDrawing?: () => void
}

function panel(client: QueryClient, options: ShowOptions) {
  return (
    <QueryClientProvider client={client}>
      <UnsavedPanel
        summary={options.summary ?? SUMMARY}
        toggle={<span data-testid="row-toggle">배치 편집</span>}
        editing={options.editing ?? true}
        edits={options.edits === undefined ? null : options.edits}
        saving={false}
        onSave={() => undefined}
        onDiscard={options.onDiscard ?? (() => undefined)}
        onApply={options.onApply ?? (() => undefined)}
        onCancel={options.onCancel ?? (() => undefined)}
        onFocusDrawing={options.onFocusDrawing ?? (() => undefined)}
      />
    </QueryClientProvider>
  )
}

function show(options: ShowOptions = {}) {
  const client = new QueryClient()
  const view = render(panel(client, options))
  return Object.assign(view, { again: (next: ShowOptions) => view.rerender(panel(client, next)) })
}

const frame = () => new Promise<void>((done) => requestAnimationFrame(() => done()))

const pressable = (view: ReturnType<typeof show>, id: string) => view.getByTestId(id) as HTMLButtonElement
const kind = (view: ReturnType<typeof show>, id: string) => (pressable(view, id).classList.contains('st-button-primary') ? 'primary' : 'secondary')
const menuHeads = () => [...document.querySelectorAll('.st-popover-body .capa-space-menu-head')].map((head) => head.textContent)

describe('Space 저장 줄', () => {
  it('켜기가 줄 왼쪽 끝이고 줄은 상자 없는 한 줄 — 켜기 · 건수 · 변경 내용 · 적용 · 배치 저장 · 버리기 차례', () => {
    const view = show({ edits: { ...EDITS, changed: 0, applyLock: '적용할 변경 없음' } })
    const row = view.getByTestId('capa-space-unsaved').querySelector('.capa-space-saverow') as HTMLElement
    expect(view.getByTestId('capa-space-unsaved').classList.contains('st-bordered')).toBe(false)
    expect(row.firstElementChild?.getAttribute('data-testid')).toBe('row-toggle')
    const order = [...row.querySelectorAll('[data-testid]')].map((node) => node.getAttribute('data-testid'))
    expect(order).toEqual(['row-toggle', 'capa-space-unsaved-title', 'capa-space-details', 'capa-space-apply', 'capa-space-save', 'capa-space-discard'])
  })

  it('저장할 것이 없으면 켜기 뒤 자리는 글 없이 비고(「저장할 배치 변경 없음」 걷음 — 보드 D7-LINES ③ 가), 생기면 셈 글이 선다', () => {
    const view = show({ summary: IDLE, edits: EDITS })
    const row = view.getByTestId('capa-space-unsaved').querySelector('.capa-space-saverow') as HTMLElement
    expect(row.textContent).not.toContain('저장할 배치 변경 없음')
    expect(row.querySelector('.st-caption')).toBeNull()
    expect(row.children[1]?.classList.contains('capa-space-spacer')).toBe(true)
    // 잠긴 단추의 까닭 풍선(서버 쉬는 글)은 그대로다.
    expect(pressable(view, 'capa-space-details').disabled).toBe(true)
    view.again({ summary: SUMMARY, edits: EDITS })
    expect(view.getByTestId('capa-space-unsaved-title').querySelector('.capa-space-unsaved-text')?.textContent).toBe('저장 안 한 배치 변경 — 호기 배치 1건 · 이름 바꿈 1건')
  })

  it('「화면 고정」 중에도 저장 줄이 도구 줄 · 도면과 한 틀로 남게 줄 뿌리가 섬의 고정 맞춤 자리 표지를 단다(D6-BULK ① 가)', () => {
    const view = show({ edits: EDITS })
    expect(view.getByTestId('capa-space-unsaved').hasAttribute('data-space-lock-frame')).toBe(true)
    expect(view.getByTestId('capa-space-unsaved').querySelectorAll('[data-space-lock-frame]')).toHaveLength(0)
  })

  it('칠한 단추는 다음 걸음 하나 — 적용 전 변경이 있으면 「적용」, 없으면 「배치 저장」', () => {
    const onApply = vi.fn<() => void>()
    const view = show({ edits: { ...EDITS, changed: 2, applyLock: '' }, onApply })
    expect([kind(view, 'capa-space-apply'), kind(view, 'capa-space-save')]).toEqual(['primary', 'secondary'])
    fireEvent.click(pressable(view, 'capa-space-apply'))
    expect(onApply).toHaveBeenCalledTimes(1)
    cleanup()
    const idle = show({ edits: EDITS })
    expect(pressable(idle, 'capa-space-apply').disabled).toBe(true)
    expect([kind(idle, 'capa-space-apply'), kind(idle, 'capa-space-save')]).toEqual(['secondary', 'primary'])
  })

  it('섬이 아직 알리지 않았으면 「적용」 은 잠기고, 막힌 칸이 있으면 그 까닭으로 잠긴다', () => {
    expect(pressable(show({ edits: null }), 'capa-space-apply').disabled).toBe(true)
    cleanup()
    const view = show({ edits: { ...EDITS, changed: 1, applyLock: '「호기 정보」 막힌 칸 1개' } })
    expect(pressable(view, 'capa-space-apply').disabled).toBe(true)
    expect(kind(view, 'capa-space-apply')).toBe('primary')
  })

  it('「호기 정보」 칸이 열려 있으면 「적용」 이 선다 — 누름이 칸을 확정하고 적용한다', () => {
    const onApply = vi.fn<() => void>()
    const view = show({ summary: IDLE, edits: { ...EDITS, cell: true }, onApply })
    expect(pressable(view, 'capa-space-apply').disabled).toBe(false)
    fireEvent.click(pressable(view, 'capa-space-apply'))
    expect(onApply).toHaveBeenCalledTimes(1)
  })

  it('칸에 막힌 값을 친 채여도 칸이 열린 동안은 「적용」 이 선다 — 한 번 누르면 칸 확정과 적용을 함께 하고, 섬이 막힌 까닭을 알리면 그 까닭으로 잠긴다(D6-BULK ③ 가)', () => {
    const onApply = vi.fn<() => void>()
    const blocked = { ...EDITS, changed: 1, applyLock: '「호기 정보」 막힌 칸 1개', resetLock: '' }
    const view = show({ summary: IDLE, edits: { ...blocked, cell: true }, onApply })
    expect(pressable(view, 'capa-space-apply').disabled).toBe(false)
    fireEvent.click(pressable(view, 'capa-space-apply'))
    expect(onApply).toHaveBeenCalledTimes(1)
    // 누름이 칸을 확정해 섬이 칸을 닫고 막힌 까닭을 알린다 — 「적용」 이 잠기고 풍선이 까닭이다(섬도 잠긴 숨은 단추를 누르지 않는다).
    view.again({ summary: IDLE, edits: blocked, onApply })
    expect(pressable(view, 'capa-space-apply').disabled).toBe(true)
    expect(onApply).toHaveBeenCalledTimes(1)
  })

  it('「버리기 ▾」 — 편집 중에는 「적용 전」 편집 취소 · 「저장 전」 모두 버리기, 누르면 메뉴가 닫힌다', () => {
    const onCancel = vi.fn<() => void>()
    const onDiscard = vi.fn<(scope: 'all' | 'fab' | 'layout' | 'layout_latest') => void>()
    const view = show({ edits: { ...EDITS, changed: 1, applyLock: '', resetLock: '' }, onCancel, onDiscard })
    fireEvent.click(pressable(view, 'capa-space-discard'))
    expect(menuHeads()).toEqual(['적용 전', '저장 전'])
    expect(pressable(view, 'capa-space-cancel').disabled).toBe(false)
    expect(view.getByTestId('capa-space-cancel').textContent).toBe('편집 취소')
    fireEvent.click(pressable(view, 'capa-space-cancel'))
    expect(onCancel).toHaveBeenCalledTimes(1)
    expect(view.queryByTestId('capa-space-cancel')).toBeNull()
    fireEvent.click(pressable(view, 'capa-space-discard'))
    fireEvent.click(pressable(view, 'capa-space-discard-all'))
    expect(onDiscard).toHaveBeenCalledWith('all')
    expect(view.queryByTestId('capa-space-discard-all')).toBeNull()
  })

  it('버릴 것이 없으면 「버리기 ▾」 는 잠기고, 「호기 정보」 칸이 열려 있으면 선다(누르면 칸이 확정되고 메뉴가 열린다)', () => {
    expect(pressable(show({ summary: IDLE, edits: EDITS }), 'capa-space-discard').disabled).toBe(true)
    cleanup()
    const view = show({ summary: IDLE, edits: { ...EDITS, cell: true } })
    expect(pressable(view, 'capa-space-discard').disabled).toBe(false)
    fireEvent.click(pressable(view, 'capa-space-discard'))
    expect(pressable(view, 'capa-space-cancel').disabled).toBe(true)
    expect(pressable(view, 'capa-space-discard-all').disabled).toBe(true)
  })

  it('칸을 확정해 버릴 것이 없어져도 누름이 끝날 때까지 · 메뉴가 열린 동안은 「버리기 ▾」 가 잠기지 않는다 — 닫으면 잠기고 초점은 도면으로', async () => {
    const onFocusDrawing = vi.fn<() => void>()
    const cell = { ...EDITS, cell: true }
    const view = show({ summary: IDLE, edits: cell, onFocusDrawing })
    // 느린 누름 — 누르는 사이에 섬이 칸을 확정해 알린다(버릴 것 없음).
    fireEvent.pointerDown(pressable(view, 'capa-space-discard'))
    view.again({ summary: IDLE, edits: EDITS, onFocusDrawing })
    expect(pressable(view, 'capa-space-discard').disabled).toBe(false)
    fireEvent.pointerUp(window)
    fireEvent.click(pressable(view, 'capa-space-discard'))
    await new Promise((done) => setTimeout(done, 0))
    expect(pressable(view, 'capa-space-discard').getAttribute('aria-expanded')).toBe('true')
    expect(pressable(view, 'capa-space-discard').disabled).toBe(false)
    expect(pressable(view, 'capa-space-cancel').disabled).toBe(true)
    expect(pressable(view, 'capa-space-discard-all').disabled).toBe(true)
    // 같은 단추로 닫는다 — 닫히면 잠기고 갈 곳 잃은 초점은 도면으로.
    fireEvent.click(pressable(view, 'capa-space-discard'))
    expect(pressable(view, 'capa-space-discard').getAttribute('aria-expanded')).toBe('false')
    expect(pressable(view, 'capa-space-discard').disabled).toBe(true)
    await frame()
    expect(onFocusDrawing).toHaveBeenCalledTimes(1)
  })

  it('「편집 취소」 뒤 초점 — 저장 전 변경이 남으면 「버리기 ▾」 단추로, 없으면 도면으로', async () => {
    const onFocusDrawing = vi.fn<() => void>()
    const live = { ...EDITS, changed: 1, applyLock: '', resetLock: '' }
    const view = show({ edits: live, onFocusDrawing })
    fireEvent.click(pressable(view, 'capa-space-discard'))
    fireEvent.click(pressable(view, 'capa-space-cancel'))
    await frame()
    expect(document.activeElement).toBe(pressable(view, 'capa-space-discard'))
    expect(onFocusDrawing).not.toHaveBeenCalled()
    cleanup()
    const idle = show({ summary: IDLE, edits: live, onFocusDrawing })
    fireEvent.click(pressable(idle, 'capa-space-discard'))
    fireEvent.click(pressable(idle, 'capa-space-cancel'))
    idle.again({ summary: IDLE, edits: EDITS, onFocusDrawing })
    await frame()
    expect(onFocusDrawing).toHaveBeenCalledTimes(1)
  })

  it('보기(편집 아님) · 저장할 배치 변경이 있으면 「적용」 · 「적용 전」 묶음이 없고 섬 상태는 쓰지 않는다', () => {
    const view = show({ editing: false, edits: { ...EDITS, changed: 3, applyLock: '' } })
    expect(view.queryByTestId('capa-space-apply')).toBeNull()
    expect(kind(view, 'capa-space-save')).toBe('primary')
    fireEvent.click(pressable(view, 'capa-space-discard'))
    expect(menuHeads()).toEqual([])
    expect(view.queryByTestId('capa-space-cancel')).toBeNull()
    expect(pressable(view, 'capa-space-discard-all').disabled).toBe(false)
  })
})

const heads = () => [...document.querySelectorAll('.st-popover-body .capa-exp-head')] as HTMLButtonElement[]
const opened = () => heads().map((head) => [head.textContent?.replace(/^(expand_more|expand_less|keyboard_arrow_down|keyboard_arrow_right)/, '').trim(), head.getAttribute('aria-expanded')])

describe('저장 안 한 배치 상자 「변경 내용」 팝오버', () => {
  it('팝오버 안 두 표는 읽기 표 막대(칸 보이기 · 숨기기 · 찾기 — 전체 화면 없음) · 선택 칸 없음, 수 칸은 오른쪽 맞춤 글 · 이름 바꿈 아래 한 마디', () => {
    const view = show()
    fireEvent.click(view.getByTestId('capa-space-details'))
    for (const head of heads()) fireEvent.click(head)
    const tools = [...document.querySelectorAll('.st-popover-body .capa-table-tools')].map((box) => [...box.querySelectorAll('button')].map((button) => button.getAttribute('aria-label')))
    expect(tools).toEqual([
      ['칸 보이기 · 숨기기', '찾기'],
      ['칸 보이기 · 숨기기', '찾기'],
    ])
    const changes = view.getByTestId('capa-space-changes-table')
    expect(changes.querySelector('.st-df-select')).toBeNull()
    const cells = [...changes.querySelectorAll('tbody td')]
    expect(cells.map((cell) => [cell.textContent, cell.getAttribute('data-kind')])).toEqual([
      ['U-1', 'text'],
      ['12.5', 'figure'],
    ])
    expect(changes.querySelector('tbody tr')?.hasAttribute('tabindex')).toBe(false)
    expect(document.querySelector('.st-popover-body')?.textContent).toContain('같은 호기 · 저장하면 새 이름')
  })

  it('두 펼침을 연 채 팝오버를 닫았다 열면 「바뀐 호기」(키 단 펼침)는 연 채, 「이름 바꿈」(키 없는 펼침)은 접힌 채 선다 — 단추 · Esc 모두', () => {
    const view = show()
    const toggle = view.getByTestId('capa-space-details')
    fireEvent.click(toggle)
    for (const head of heads()) fireEvent.click(head)
    expect(opened()).toEqual([
      ['바뀐 호기 1건', 'true'],
      ['이름 바꿈 1건', 'true'],
    ])
    fireEvent.click(toggle)
    fireEvent.click(toggle)
    expect(opened()).toEqual([
      ['바뀐 호기 1건', 'true'],
      ['이름 바꿈 1건', 'false'],
    ])
    fireEvent.click(heads()[1] as HTMLButtonElement)
    fireEvent.keyDown(document, { key: 'Escape' })
    fireEvent.click(toggle)
    expect(opened()).toEqual([
      ['바뀐 호기 1건', 'true'],
      ['이름 바꿈 1건', 'false'],
    ])
  })
})
