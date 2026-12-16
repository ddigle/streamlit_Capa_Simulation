// Purpose: 설비 마스터 불러오기 줄 — 설비명 찾기 · 조건 번호 풀기(파이썬 encode_codes 짝) · 찾기 칸 · 공정별 · 조건별 · 일정 확인 · 값 줄 · 빈 상자.
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { screenValues } from '../../state/screenValues.ts'
import { popoverShift } from '../../grid/core/equip/place.ts'
import { Loader, type LoadBody } from './Loader.tsx'
import { decodeCodes, loaderFit, loaderModel, matchConditions, matchNames, resolvePicks } from './loaderModel.ts'
import type { LoaderPayload } from './masterTypes.ts'

afterEach(() => {
  cleanup()
  screenValues.setState({ values: {} })
})

const ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_'

// 파이썬 `equipment_grid.encode_codes` 와 같은 꼴(높은 자리 먼저 · 고정 폭).
function encode(codes: number[], width: number): string {
  return codes
    .map((code) => {
      let rest = code
      const digits: string[] = []
      for (let k = 0; k < width; k += 1) {
        digits.unshift(ALPHABET[rest % ALPHABET.length] ?? '0')
        rest = Math.floor(rest / ALPHABET.length)
      }
      return digits.join('')
    })
    .join('')
}

const NAMES = ['DA-01', 'DA-02', 'WBA-10', 'NEW-1']
// 조건 칸 셋(공정소분류 · 동 · 층) — 줄마다 값 번호.
const COLUMNS = ['공정소분류', '동', '층', 'Qual상태']
const VALUES = [['Die Attach', 'Wire Bond'], ['C1', 'C2'], ['1F', '2F'], ['계획', '']]
const CODES = [
  [0, 0, 1, 0],
  [0, 1, 0, 0],
  [0, 0, 1, 1],
  [0, 1, 0, 1],
]

function payload(over: Partial<LoaderPayload> = {}): LoaderPayload {
  return {
    names: NAMES,
    ids: { '3': 'n:NEW-1' },
    processes: [
      ['Die Attach', 3],
      ['Wire Bond', 1],
    ],
    conditions: { columns: COLUMNS, values: VALUES, codes: CODES.map((codes) => encode(codes, 1)), widths: [1, 1, 1, 1] },
    loaded: [],
    loadedCount: 0,
    alertIds: ['s:DA-02'],
    total: 4,
    limit: 1000,
    missing: [],
    firstData: false,
    newEnabled: true,
    newRowsLocked: false,
    ...over,
  }
}

function draw(over: Partial<LoaderPayload> = {}) {
  const onLoad = vi.fn<(body: LoadBody) => void>()
  const onClear = vi.fn<() => void>()
  const onImport = vi.fn<() => void>()
  const onNew = vi.fn<() => void>()
  render(<Loader loader={payload(over)} ready onLoad={onLoad} onClear={onClear} onImport={onImport} onNew={onNew} menu={<button type="button">엑셀·CSV</button>} />)
  return { onLoad, onClear, onImport, onNew }
}

describe('loaderModel', () => {
  it('조건 번호는 파이썬 encode_codes 와 같은 64자 고정 폭으로 풀고, 행 id 는 s: + 설비명이 아닌 자리만 실려 온다', () => {
    expect(decodeCodes(encode([0, 63, 64, 4095], 2), 2)).toEqual([0, 63, 64, 4095])
    const model = loaderModel(payload())
    expect(model.ids).toEqual(['s:DA-01', 's:DA-02', 's:WBA-10', 'n:NEW-1'])
    expect(model.codes[1]).toEqual([0, 1, 0, 0])
  })

  it('낱말 하나는 대소문자 무시 부분 일치, 여럿이면 낱말마다 같음 · 앞부분 일치이고 못 찾은 낱말을 돌려준다', () => {
    expect(matchNames('da', NAMES)).toEqual({ found: [0, 1], missing: [], list: false })
    expect(matchNames('zz', NAMES)).toEqual({ found: [], missing: ['zz'], list: false })
    expect(matchNames('DA-01, wba, X-9', NAMES)).toEqual({ found: [0, 2], missing: ['X-9'], list: true })
  })

  it('조건은 값 글로 기억해 번호가 밀려도 같은 값을 고르고, 사라진 값은 풀린다', () => {
    const picks = resolvePicks(
      [
        { col: 1, text: 'C2' },
        { col: 3, text: '없는 값' },
      ],
      VALUES,
    )
    expect(picks).toEqual([
      { col: 1, value: 1 },
      { col: 3, value: null },
    ])
    expect(matchConditions(CODES, picks, 4)).toEqual([1])
  })

  it('줄 꼴 — 메뉴 자리까지 못 들면 stack, 찾기 칸 혼자도 못 들면 tight', () => {
    expect(loaderFit(800, 109)).toBe('')
    expect(loaderFit(380, 109)).toBe('stack')
    expect(loaderFit(250, 109)).toBe('tight')
    expect(popoverShift(700, 300, 900, 8)).toBe(-108)
    expect(popoverShift(10, 300, 900, 8)).toBe(0)
  })
})

describe('Loader', () => {
  it('찾기 칸 — 제안에 공정 · 동 층과 「불러옴」 이 서고, Enter 는 맞는 호기를 「친 글」 머리로 불러온다', () => {
    const { onLoad } = draw({ loaded: ['s:DA-01'], loadedCount: 1 })
    const input = screen.getByRole('textbox', { name: '설비명으로 불러오기' })
    const go = screen.getByRole('button', { name: '불러오기' })
    expect((go as HTMLButtonElement).disabled).toBe(true)
    // 까닭은 지금 grid.js tipWrap 의 표 부품 풍선(감싼 칸 안 role=tooltip 글 상자 — title 아님), 꺼진 동안 감싼 칸이 탭 자리를 맡는다.
    expect(go.parentElement?.querySelector('[role="tooltip"]')?.textContent).toBe('설비명을 치면 누를 수 있습니다')
    expect(go.parentElement?.getAttribute('title')).toBeNull()
    expect(go.parentElement?.getAttribute('tabindex')).toBe('0')
    fireEvent.focus(input)
    fireEvent.change(input, { target: { value: 'da' } })
    const list = screen.getByRole('listbox', { name: '맞는 설비명' })
    const options = within(list).getAllByRole('option')
    expect(options.map((option) => option.textContent)).toEqual(['DA-01Die Attach · C1 1F불러옴', 'DA-02Die Attach · C2 1F', '맞는 2대 모두 불러오기Enter'])
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(onLoad).toHaveBeenCalledWith({ kind: 'names', ids: ['s:DA-01', 's:DA-02'], missing: [], label: '「da」' })
    expect((input as HTMLInputElement).value).toBe('')
  })

  it('여러 설비명 붙여넣기는 쉼표로 잇고 「설비명 목록」 머리 · 못 찾은 낱말을 싣는다', () => {
    const { onLoad } = draw()
    const input = screen.getByRole('textbox', { name: '설비명으로 불러오기' })
    fireEvent.paste(input, { clipboardData: { getData: () => 'DA-01\r\nNEW-1\nX-9\n' } })
    expect((input as HTMLInputElement).value).toBe('DA-01, NEW-1, X-9')
    fireEvent.click(screen.getByRole('button', { name: '불러오기' }))
    expect(onLoad).toHaveBeenCalledWith({ kind: 'names', ids: ['s:DA-01', 'n:NEW-1'], missing: ['X-9'], label: '설비명 목록' })
  })

  it('공정별 — 공정 이름 찾기로 좁히고 누르면 그 공정 호기를 「공정 이름」 머리로 불러온다', () => {
    const { onLoad } = draw()
    fireEvent.click(screen.getByRole('button', { name: /공정별/ }))
    const panel = screen.getByRole('region', { name: '공정으로 불러오기' })
    fireEvent.change(within(panel).getByRole('textbox', { name: '공정 이름 찾기' }), { target: { value: 'die' } })
    const option = within(panel).getByRole('button', { name: /Die Attach/ })
    expect(within(panel).queryByRole('button', { name: /Wire Bond/ })).toBeNull()
    expect(option.textContent).toBe('Die Attach3대')
    fireEvent.click(option)
    expect(onLoad).toHaveBeenCalledWith({ kind: 'process', ids: ['s:DA-01', 's:DA-02', 'n:NEW-1'], missing: [], label: '공정 Die Attach' })
    expect(screen.queryByRole('region', { name: '공정으로 불러오기' })).toBeNull()
  })

  it('조건별 — 앞 조건에 맞는 값만 수와 함께 고르고, 「맞는 n대 불러오기」 가 조건 머리 글로 불러온다', () => {
    const { onLoad } = draw()
    fireEvent.click(screen.getByRole('button', { name: /조건별/ }))
    const panel = screen.getByRole('region', { name: '조건으로 불러오기' })
    const go = within(panel).getByRole('button', { name: '맞는 0대 불러오기' })
    expect(go.parentElement?.querySelector('[role="tooltip"]')?.textContent).toBe('조건을 고르면 누를 수 있습니다')
    expect(go.parentElement?.getAttribute('title')).toBeNull()
    const values = within(panel).getByRole('combobox', { name: '조건 값 1' })
    expect(within(values).getAllByRole('option').map((option) => option.textContent)).toEqual(['값 고르기', 'C1 (3)', 'C2 (1)'])
    fireEvent.change(values, { target: { value: '0' } })
    fireEvent.click(within(panel).getByRole('button', { name: '+ 조건 더하기' }))
    const second = within(panel).getByRole('combobox', { name: '조건 값 2' })
    // 동 C1 셋 가운데 Qual상태 — 계획 2 · (빈칸) 1.
    expect(within(second).getAllByRole('option').map((option) => option.textContent)).toEqual(['값 고르기', '계획 (2)', '(빈칸) (1)'])
    fireEvent.change(second, { target: { value: '1' } })
    fireEvent.click(within(panel).getByRole('button', { name: '맞는 1대 불러오기' }))
    expect(onLoad).toHaveBeenCalledWith({ kind: 'conditions', ids: ['n:NEW-1'], missing: [], label: '조건 「동 C1 · Qual상태 (빈칸)」' })
  })

  it('「일정 확인 n대」 는 그 호기를 불러오고 0대면 꺼진다 — 값 줄 · 못 찾은 설비명 · 전체 불러오기 잠금', () => {
    const { onLoad, onClear } = draw({ loaded: ['s:DA-01', 's:DA-02', 's:WBA-10', 'n:NEW-1'], loadedCount: 4, missing: ['X-9', 'Y-1'] })
    fireEvent.click(screen.getByRole('button', { name: '일정 확인 1대' }))
    expect(onLoad).toHaveBeenCalledWith({ kind: 'alerts', ids: ['s:DA-02'], missing: [], label: '일정 확인' })
    const info = screen.getByTestId('equipment_loader_info')
    expect(info.textContent).toContain('불러온 호기 4대 / 전체 4대')
    expect(info.textContent).toContain('못 찾은 설비명: X-9, Y-1')
    const all = within(info).getByRole('button', { name: '전체 4대 불러오기' })
    expect((all as HTMLButtonElement).disabled).toBe(true)
    expect(all.parentElement?.querySelector('[role="tooltip"]')?.textContent).toBe('전체를 불러왔습니다')
    expect(all.parentElement?.getAttribute('title')).toBeNull()
    fireEvent.click(within(info).getByRole('button', { name: '목록 비우기' }))
    expect(onClear).toHaveBeenCalled()
    expect(screen.queryByTestId('equipment_loader_empty')).toBeNull()
  })

  it('표에서 줄을 고른 동안은 찾기 줄 · 메뉴를 숨기는 표지가 선다(값 줄은 남는다)', () => {
    const props = { loader: payload({ loaded: ['s:DA-01'], loadedCount: 1 }), ready: true, onLoad: vi.fn<(body: LoadBody) => void>(), onClear: vi.fn<() => void>(), onImport: vi.fn<() => void>(), onNew: vi.fn<() => void>(), menu: null }
    const { rerender } = render(<Loader {...props} />)
    const root = screen.getByTestId('equipment_grid_loader')
    expect(root.hasAttribute('data-selecting')).toBe(false)
    rerender(<Loader {...props} selecting />)
    expect(root.getAttribute('data-selecting')).toBe('true')
    expect(screen.getByTestId('equipment_loader_info').textContent).toContain('불러온 호기 1대')
  })

  it('불러온 호기가 없으면 점선 빈 상자 — 일정 확인 · 전체 불러오기, 저장된 데이터가 없으면 엑셀·CSV · 새 호기', () => {
    const first = draw({ alertIds: [] })
    const box = screen.getByTestId('equipment_loader_empty')
    expect(box.textContent).toContain('불러온 호기가 없습니다')
    expect((within(box).getByRole('button', { name: '일정 확인 0대 불러오기' }) as HTMLButtonElement).disabled).toBe(true)
    expect((screen.getByRole('button', { name: '일정 확인 0대' }) as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(within(box).getByRole('button', { name: '전체 4대 불러오기' }))
    expect(first.onLoad).toHaveBeenCalledWith({ kind: 'all', ids: [], missing: [], label: '전체' })
    cleanup()
    const fresh = draw({ firstData: true, names: [], total: 0, alertIds: [] })
    const start = screen.getByTestId('equipment_loader_empty')
    expect(start.textContent).toContain('저장된 설비 데이터가 없습니다')
    fireEvent.click(within(start).getByRole('button', { name: '엑셀·CSV로 한꺼번에' }))
    fireEvent.click(within(start).getByRole('button', { name: '+ 새 호기' }))
    expect(fresh.onImport).toHaveBeenCalled()
    expect(fresh.onNew).toHaveBeenCalled()
  })
})
