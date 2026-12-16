// Purpose: 공용 공정 고르기 판(K6) — 어느 화면에서나 같은 제목 · 폭 · 차례(찾기 → 「전체」 → 「적용」 → 타일), 여럿 · 하나 고름, 「적용」 상태, 누른 차례 지킴, 「전체」 두 갈래, 키보드(첫 Esc 는 찾기 글만 · 방향키 · Ctrl+Enter), 겹친 표시명 풍선, HOME 변형(구역 · 곁 글 · 전체 ON · OFF · 복원 · 그룹 · 다시 보냄), 팝오버 속에서는 적용 뒤에도 열린 채.
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { applyReady, ProcessBoard, ProcessPicker, stepTile, type ProcessOption } from './ProcessPicker.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/processPicker.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
/** 선택자의 선언 글. */
const rule = (selector: string) => [...CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)].find((match) => (match[1] ?? '').trim() === selector)?.[2] ?? ''

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

const OPTIONS: ProcessOption[] = [
  { value: 'DEMO_P01', label: '표시 1' },
  { value: 'DEMO_P02', label: 'DEMO_P02' },
  { value: 'DEMO_P03', label: '표시 1 (DEMO_P03)' },
  { value: 'DEMO_P04', label: 'DEMO_P04' },
]

const box = () => document.querySelector('dialog') as HTMLDialogElement
const find = () => screen.getByLabelText('공정 찾기') as HTMLInputElement
const tiles = () => [...document.querySelectorAll<HTMLButtonElement>('[role=option]')]
const tile = (value: string) => document.querySelector(`[role=option][data-value="${value}"]`) as HTMLButtonElement
const key = (name: string) => document.querySelector(`[data-key="sidebar_process_${name}"]`) as HTMLButtonElement
const on = () => tiles().filter((node) => node.getAttribute('aria-selected') === 'true').map((node) => node.dataset.value)
const count = () => document.querySelector('.kit-proc-count')?.textContent

type Props = Partial<Parameters<typeof ProcessPicker>[0]>
function show(props: Props = {}) {
  const onApply = vi.fn<(chosen: string[]) => void>()
  const onClose = vi.fn<() => void>()
  render(<ProcessPicker options={OPTIONS} selected={[]} onApply={onApply} onClose={onClose} {...props} />)
  return { onApply, onClose }
}

describe('어느 화면에서나 같은 판', () => {
  it('제목 · 폭 · 종류가 같고, Tab 차례는 찾기 → 「전체」 → 「적용」 → 타일이며 타일 판의 Tab 자리는 하나다(UI-INP-03)', async () => {
    show({ selected: ['DEMO_P02'], clear: { kind: 'outer', ready: true, run: () => undefined } })
    expect([box().className, box().dataset.size, box().dataset.kind, box().querySelector('h2')?.textContent]).toEqual(['kit-dialog', 'md', 'picker', 'filter_alt공정 고르기'])
    fireEvent.click(tile('DEMO_P04'))
    const stops = [...box().querySelectorAll<HTMLElement>('.kit-dialog-body input, .kit-dialog-body button')].filter((node) => node.tabIndex >= 0 && !(node as HTMLButtonElement).disabled)
    expect(stops.map((node) => node.getAttribute('aria-label') ?? node.dataset.key ?? node.dataset.value)).toEqual(['공정 찾기', 'sidebar_process_all', 'sidebar_process_apply', 'DEMO_P04'])
    await waitFor(() => expect(document.activeElement).toBe(find()))
  })

  it('덩이 사이는 한 틈이고(단추 줄이 타일 · 값 줄에 붙지 않음), 팝업 몸을 굴려도 찾기 · 「적용」 줄이 위에 붙으며, 타일은 폭이 같은 칸이다', () => {
    expect(rule('.kit-proc')).toMatch(/flex-direction: column;\s+gap: var\(--t-gap-block\)/)
    expect(rule(".kit-proc[data-in='dialog'] > .kit-proc-bar")).toMatch(/position: sticky;[\s\S]*top: 0;/)
    expect(rule('.kit-proc-grid')).toMatch(/repeat\(auto-fill, minmax\(min\(var\(--c-proc-tile-w\), 100%\), 1fr\)\)/)
    expect(rule('.kit-proc-name')).toMatch(/text-overflow: ellipsis/)
  })

  it('타일은 초안만 바꾸고 「적용」 이 선택지 차례로 보낸 뒤 닫는다 — 초안이 지금 값 그대로면 잠긴다', () => {
    const { onApply, onClose } = show({ selected: ['DEMO_P03'] })
    expect([count(), key('apply').disabled]).toEqual(['선택 1 / 4', true])
    fireEvent.click(tile('DEMO_P01'))
    expect([count(), on(), key('apply').disabled]).toEqual(['선택 2 / 4', ['DEMO_P01', 'DEMO_P03'], false])
    expect(onApply).not.toHaveBeenCalled()
    fireEvent.click(key('apply'))
    expect(onApply.mock.calls).toEqual([[['DEMO_P01', 'DEMO_P03']]])
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('「전체」 는 바깥 거름을 지우고 닫는다 — 지울 것이 없으면 잠긴다', () => {
    const run = vi.fn<() => void>()
    const { onApply, onClose } = show({ selected: ['DEMO_P03'], clear: { kind: 'outer', ready: true, run } })
    fireEvent.click(key('all'))
    expect([run.mock.calls.length, onApply.mock.calls.length, onClose.mock.calls.length]).toEqual([1, 0, 1])
    cleanup()
    show({ clear: { kind: 'outer', ready: false, run } })
    expect(key('all').disabled).toBe(true)
  })

  it('하나 고름 — 수만 세고(공정이 아닌 선택지는 빼고) 「전체」 · 「적용」 이 없으며, 다른 타일은 곧 적용 · 지금 공정은 보내지 않는다', () => {
    const { onApply, onClose } = show({ mode: 'single', options: [{ value: '전체 합계', label: '전체 합계', whole: true }, ...OPTIONS], selected: ['DEMO_P02'], clear: { kind: 'outer', ready: true, run: () => undefined } })
    expect([count(), key('all'), key('apply')]).toEqual(['4개 공정', null, null])
    expect(document.querySelector('[role=listbox]')?.getAttribute('aria-multiselectable')).toBe('false')
    expect(document.querySelector('.kit-proc')?.getAttribute('lang')).toBe('ko')
    fireEvent.click(tile('DEMO_P02'))
    expect([onApply.mock.calls.length, onClose.mock.calls.length]).toEqual([0, 0])
    fireEvent.click(tile('전체 합계'))
    expect([onApply.mock.calls, onClose.mock.calls.length]).toEqual([[[['전체 합계']]], 1])
  })

  it('겹친 표시명은 준 글자 그대로, 원본과 다른 이름은 풍선에 원본이 있고, 찾기는 두 이름을 함께 본다', () => {
    show()
    expect(tile('DEMO_P01').title).toBe('표시 1\n원본 공정: DEMO_P01')
    expect(tile('DEMO_P03').querySelector('.kit-proc-name')?.textContent).toBe('표시 1 (DEMO_P03)')
    expect(tile('DEMO_P02').title).toBe('DEMO_P02')
    const shown = (text: string) => {
      fireEvent.change(find(), { target: { value: text } })
      return tiles().filter((node) => !node.hidden).map((node) => node.dataset.value)
    }
    expect(shown('표시')).toEqual(['DEMO_P01', 'DEMO_P03'])
    expect(shown(' p01 ')).toEqual(['DEMO_P01'])
    expect(shown('없는')).toEqual([])
    expect(screen.getByText('찾는 공정이 없습니다')).toBeTruthy()
  })
})

describe('「적용」 상태', () => {
  it('모두 켬은 고르지 않음과 같다 — 판이 일부만 보이면 다르고, 누른 차례를 지키는 판은 차례만 바꿔도 보낼 것이 있다', () => {
    expect(applyReady(['a', 'b'], [], 2)).toBe(false)
    expect(applyReady(['a', 'b'], [], 0)).toBe(true)
    expect(applyReady(['b', 'a'], ['a', 'b'], 0)).toBe(false)
    expect(applyReady(['b', 'a'], ['a', 'b'], 0, true)).toBe(true)
    expect(applyReady([], ['a'], 2)).toBe(true)
  })

  it('누른 차례 지킴 — 켜면 끝에 붙고, 끄고 다시 켜면 차례만 바뀐 초안도 보낸다', () => {
    const { onApply } = show({ order: 'picked', wholeIsAll: false, selected: ['DEMO_P03', 'DEMO_P01'] })
    expect(key('apply').disabled).toBe(true)
    fireEvent.click(tile('DEMO_P03'))
    fireEvent.click(tile('DEMO_P03'))
    expect(key('apply').disabled).toBe(false)
    fireEvent.click(tile('DEMO_P02'))
    fireEvent.click(key('apply'))
    expect(onApply.mock.calls).toEqual([[['DEMO_P01', 'DEMO_P03', 'DEMO_P02']]])
  })
})

describe('키보드', () => {
  it('찾기 글이 있을 때 첫 Esc 는 글만 지우고 키를 막는다(눌러 둔 되풀이도) — 다음 Esc · 찾기 칸 밖 Esc 는 막지 않아 판이 닫힌다', () => {
    show()
    for (let round = 0; round < 3; round += 1) {
      fireEvent.change(find(), { target: { value: 'P02' } })
      // 막힌 keydown 은 거짓을 돌려준다 — 브라우저는 막힌 Esc 에 닫기 요청(cancel)을 세우지 않는다(cancel 은 거듭 막을 수 없다).
      expect([round, fireEvent.keyDown(find(), { key: 'Escape' })]).toEqual([round, false])
      expect(find().value).toBe('')
      expect([round, fireEvent.keyDown(find(), { key: 'Escape', repeat: true })]).toEqual([round, false])
    }
    expect(fireEvent.keyDown(find(), { key: 'Escape' })).toBe(true)
    fireEvent.change(find(), { target: { value: 'P02' } })
    for (const from of [box(), tile('DEMO_P02')]) {
      expect(fireEvent.keyDown(from, { key: 'Escape' })).toBe(true)
      expect(find().value).toBe('P02')
    }
  })

  it('찾기 칸 Enter · ↓ 는 보이는 첫 타일로, 타일에서 방향키는 이웃으로 옮기고, 한글 조합 중 Enter 는 받지 않는다', () => {
    show()
    fireEvent.change(find(), { target: { value: '표시' } })
    find().focus()
    fireEvent.keyDown(find(), { key: 'Enter', isComposing: true })
    expect(document.activeElement).toBe(find())
    fireEvent.keyDown(find(), { key: 'Enter' })
    expect(document.activeElement).toBe(tile('DEMO_P01'))
    fireEvent.keyDown(tile('DEMO_P01'), { key: 'ArrowRight' })
    expect(document.activeElement).toBe(tile('DEMO_P03'))
    fireEvent.keyDown(tile('DEMO_P03'), { key: 'Home' })
    expect(document.activeElement).toBe(tile('DEMO_P01'))
    find().focus()
    fireEvent.keyDown(find(), { key: 'ArrowDown' })
    expect(document.activeElement).toBe(tile('DEMO_P01'))
  })

  it('Ctrl(⌘)+Enter 는 판 어디서나 — 머리 · 빈 자리에 초점이 있어도 — 「적용」 이고, 보낼 것이 없으면 아무것도 하지 않는다', () => {
    const { onApply } = show({ selected: ['DEMO_P02'] })
    fireEvent.keyDown(box(), { key: 'Enter', ctrlKey: true })
    expect(onApply).not.toHaveBeenCalled()
    fireEvent.click(tile('DEMO_P01'))
    fireEvent.keyDown(box(), { key: 'Enter', metaKey: true })
    expect(onApply.mock.calls).toEqual([[['DEMO_P01', 'DEMO_P02']]])
    fireEvent.click(tile('DEMO_P04'))
    fireEvent.keyDown(tile('DEMO_P04'), { key: 'Enter', ctrlKey: true })
    expect(onApply).toHaveBeenCalledTimes(2)
  })

  it('방향키 셈 — 줄마다 타일 수가 달라도(구역이 줄을 새로 시작) 같은 칸으로, 모자라면 줄 끝 · 더 갈 줄이 없으면 처음 · 끝', () => {
    const rows = [4, 2, 3]
    expect(stepTile(rows, 0, 'ArrowRight')).toBe(1)
    expect(stepTile(rows, 0, 'ArrowLeft')).toBe(0)
    expect(stepTile(rows, 1, 'ArrowDown')).toBe(5)
    expect(stepTile(rows, 3, 'ArrowDown')).toBe(5)
    expect(stepTile(rows, 5, 'ArrowDown')).toBe(7)
    expect(stepTile(rows, 8, 'ArrowUp')).toBe(5)
    expect(stepTile(rows, 7, 'ArrowDown')).toBe(8)
    expect(stepTile(rows, 2, 'ArrowUp')).toBe(0)
    expect([stepTile(rows, 5, 'Home'), stepTile(rows, 5, 'End'), stepTile(rows, 5, 'a'), stepTile([], 0, 'End')]).toEqual([0, 8, null, null])
  })
})

describe('HOME 변형', () => {
  const home: Props = {
    name: 'home',
    options: [
      { value: 'DEMO_P01', label: 'DEMO_P01', note: '96%', marked: true, tips: { on: '켠 글\n둘째 줄', off: '끈 글' } },
      { value: 'DEMO_P02', label: 'DEMO_P02', note: '101%' },
      { value: 'DEMO_P03', label: 'DEMO_P03' },
    ],
    selected: ['DEMO_P02'],
    groups: [
      { key: 'shortfall', title: '확보 기준 미달', values: ['DEMO_P01', 'DEMO_P02'] },
      { key: 'sufficient', title: '확보 기준 충족', values: ['DEMO_P03'] },
      { key: 'unavailable', title: '확보율 없음', values: [] },
    ],
    bulk: { applied: ['DEMO_P03'] },
    presets: [
      { key: 'FRONT', label: 'FRONT', values: ['DEMO_P01'], why: null },
      { key: 'TEST', label: 'TEST', values: [], why: '이번 선택지에 없습니다' },
    ],
    notes: (draft) => (draft.includes('DEMO_P01') ? [] : ['자동 갱신이 뺀 공정 1개']),
    help: '판정에 넣을 공정',
    resend: true,
  }
  const homeKey = (name: string) => document.querySelector(`[data-key="home_${name}"]`) as HTMLButtonElement

  it('구역마다 제목과 수 · 이름 곁 글이 서고, 찾기는 구역째 걸러지며, 표식이 자동 갱신이 뺀 공정을 가른다', () => {
    show(home)
    const groups = [...document.querySelectorAll<HTMLElement>('[role=group]')]
    expect(groups.map((node) => document.getElementById(node.getAttribute('aria-labelledby') ?? '')?.textContent)).toEqual(['확보 기준 미달 · 2', '확보 기준 충족 · 1'])
    expect(tile('DEMO_P01').textContent).toBe('auto_modeDEMO_P0196%')
    fireEvent.change(find(), { target: { value: 'P03' } })
    expect(groups.map((node) => node.hidden)).toEqual([true, false])
    expect(tile('DEMO_P01').hidden).toBe(true)
  })

  it('전체 ON · OFF · 적용값 복원 · 그룹 단추는 초안만 바꾸고, 「적용」 은 같은 고름도 다시 보낸다', () => {
    const { onApply } = show(home)
    expect([on(), homeKey('apply').disabled]).toEqual([['DEMO_P02'], false])
    fireEvent.click(homeKey('all_on'))
    expect(on()).toEqual(['DEMO_P01', 'DEMO_P02', 'DEMO_P03'])
    fireEvent.click(homeKey('all_off'))
    expect(on()).toEqual([])
    fireEvent.click(homeKey('restore'))
    expect(on()).toEqual(['DEMO_P03'])
    // 값 줄은 초안을 따른다 — 사람이 다시 켠 공정은 뺀 공정으로 세지 않는다.
    expect(screen.getByText('자동 갱신이 뺀 공정 1개')).toBeTruthy()
    fireEvent.click(homeKey('group_FRONT'))
    expect(on()).toEqual(['DEMO_P01'])
    expect(screen.queryByText('자동 갱신이 뺀 공정 1개')).toBeNull()
    expect(homeKey('group_TEST').getAttribute('aria-disabled')).toBe('true')
    expect(onApply).not.toHaveBeenCalled()
    fireEvent.click(homeKey('apply'))
    expect(onApply.mock.calls).toEqual([[['DEMO_P01']]])
  })

  it('타일 풍선은 마우스를 올린 뒤 켬 · 끔에 맞는 글로 선다(브라우저 title 없음)', async () => {
    vi.useFakeTimers()
    show(home)
    const said = async () => {
      fireEvent.pointerEnter(tile('DEMO_P01'), { pointerType: 'mouse' })
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1500)
      })
      const text = document.querySelector('.kit-proc-tip')?.textContent
      fireEvent.pointerLeave(tile('DEMO_P01'), { pointerType: 'mouse' })
      return text
    }
    expect(tile('DEMO_P01').hasAttribute('title')).toBe(false)
    expect(await said()).toBe('끈 글')
    fireEvent.click(tile('DEMO_P01'))
    expect(await said()).toBe('켠 글\n둘째 줄')
  })

  it('재료가 오기 전에는 받는 중 뼈대만, 받지 못했으면 그 까닭 한 줄만 서고, 받으면 같은 팝업 안에 판이 선다', () => {
    const idle = { options: [], selected: [], onApply: () => undefined, onClose: () => undefined }
    const { rerender } = render(<ProcessPicker {...idle} waiting />)
    const held = box()
    expect([screen.getByRole('status', { name: '불러오는 중' }).textContent, document.querySelector('[role=listbox]')]).toEqual(['', null])
    rerender(<ProcessPicker {...idle} waiting failed="받지 못했습니다" />)
    expect([screen.getByText('받지 못했습니다').tagName, screen.queryByRole('status')]).toEqual(['P', null])
    rerender(<ProcessPicker options={OPTIONS} selected={['DEMO_P02']} onApply={() => undefined} onClose={() => undefined} />)
    expect([box() === held, on()]).toEqual([true, ['DEMO_P02']])
  })
})

describe('조건 카드 팝오버 속 판', () => {
  const card = { name: 'card', options: OPTIONS, selected: ['DEMO_P02'], order: 'picked', wholeIsAll: false, clear: { kind: 'draft', label: '선택 해제' } } as const
  const cardKey = (name: string) => document.querySelector(`[data-key="card_${name}"]`) as HTMLButtonElement

  it('같은 차례이고 「전체」 자리는 고름만 비우는 「선택 해제」 다 — 비운 초안은 「적용」 이 보내고, 초점은 찾기 칸으로 간다', () => {
    const onApply = vi.fn<(chosen: string[]) => void>()
    render(<ProcessBoard {...card} onApply={onApply} />)
    expect([...document.querySelectorAll('.kit-proc-bar > input, .kit-proc-bar > button')].map((node) => node.getAttribute('aria-label') ?? node.textContent)).toEqual(['공정 찾기', '선택 해제', 'check적용'])
    cardKey('clear').focus()
    fireEvent.click(cardKey('clear'))
    expect([on(), cardKey('clear').disabled, document.activeElement]).toEqual([[], true, find()])
    expect(onApply).not.toHaveBeenCalled()
    fireEvent.click(cardKey('apply'))
    expect(onApply.mock.calls).toEqual([[[]]])
  })

  it('키보드로 누른 「적용」 만 초점 둘 곳을 묻는다 — 마우스 누름은 초점을 옮기지 않는다', () => {
    const onKeyApplied = vi.fn<() => void>()
    render(<ProcessBoard {...card} onApply={() => undefined} onKeyApplied={onKeyApplied} />)
    fireEvent.click(tile('DEMO_P01'))
    fireEvent.pointerDown(cardKey('apply'))
    fireEvent.click(cardKey('apply'))
    expect(onKeyApplied).not.toHaveBeenCalled()
    fireEvent.keyDown(cardKey('apply'), { key: 'Enter' })
    fireEvent.click(cardKey('apply'))
    expect(onKeyApplied).toHaveBeenCalledTimes(1)
  })

  it('Ctrl(⌘)+Enter 도 「적용」 단추에서 눌렀으면 초점 둘 곳을 묻는다(단추가 잠겨 초점을 잃음) — 찾기 칸 · 타일에서 누르면 그 자리에 둔다', () => {
    const onKeyApplied = vi.fn<() => void>()
    const onApply = vi.fn<(chosen: string[]) => void>()
    render(<ProcessBoard {...card} onApply={onApply} onKeyApplied={onKeyApplied} />)
    fireEvent.click(tile('DEMO_P01'))
    for (const from of [find(), tile('DEMO_P03')]) fireEvent.keyDown(from, { key: 'Enter', ctrlKey: true })
    expect([onApply.mock.calls.length, onKeyApplied.mock.calls.length]).toEqual([2, 0])
    fireEvent.keyDown(cardKey('apply'), { key: 'Enter', ctrlKey: true })
    fireEvent.keyDown(cardKey('apply'), { key: 'Enter', metaKey: true })
    expect([onApply.mock.calls.length, onKeyApplied.mock.calls.length]).toEqual([4, 2])
    // 보낼 것이 없는 초안이면 적용하지 않고 묻지도 않는다.
    fireEvent.click(tile('DEMO_P01'))
    fireEvent.keyDown(cardKey('apply'), { key: 'Enter', ctrlKey: true })
    expect([onApply.mock.calls.length, onKeyApplied.mock.calls.length]).toEqual([4, 2])
  })
})
