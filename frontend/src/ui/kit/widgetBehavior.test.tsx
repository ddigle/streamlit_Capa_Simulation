// Purpose: 화면의 고르기 묶음 · 칩 고르기 · 토글 · 탭 줄 · 펼침이 공용 부품으로 그려도 그림에 보이지 않는 거동 — 고른 것을 다시 누름 · 다시 눌러 비움 · 잠긴 것 · 접힌 몸을 그려 두나는 옮기기 전 그대로이고, 고르기 묶음 · 탭 줄의 글쇠는 어느 화면에서나 한 벌이다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ScreenTabs, Segmented as EqSegmented } from '../../screens/available_equipment_status/controls.tsx'
import { Expander as CalcExpander, InnerTabs, Segmented as CalcSegmented, Toggle as CalcToggle } from '../../screens/calculation_result/controls.tsx'
import { Segmented as ConstraintSegmented, Toggle as ConstraintToggle } from '../../screens/constraint_simulation/widgets.tsx'
import { Expander as HomeExpander } from '../../screens/home/index.tsx'
import { Expander as DetailExpander, Pills as DetailPills, Segmented as DetailSegmented, Toggle as DetailToggle } from '../../screens/process_capa_detail/Controls.tsx'
import { Expander as ShorteningExpander } from '../../screens/required_shortening/parts.tsx'
import { StPills, StSegmented } from '../../screens/space_status/LayerParts.tsx'
import { StExpander, StRadio, StToggle } from '../../screens/space_status/widgets.tsx'
import { Expander as TargetExpander, Segmented as TargetSegmented } from '../../screens/standard_target_capa/widgets.tsx'
import { Expander as WidgetExpander } from '../controls.tsx'
import { Expander as LikeExpander, Segmented as LikeSegmented, Tabs } from '../stlike/stlike.tsx'
import { PICK_SETTLE_MS } from './roving.ts'

afterEach(() => {
  vi.useRealTimers()
  cleanup()
})

const AB = ['A', 'B']
const PAIRS: [string, string][] = [
  ['A', 'A'],
  ['B', 'B'],
]
const TEXTS = [
  { value: 'A', text: 'A' },
  { value: 'B', text: 'B' },
]
type Pick = (value: string | null) => void

/** 갈래의 누르는 것 — 단추 꼴은 단추, 숨은 라디오 꼴은 그 입력 칸. */
function items(box: HTMLElement): HTMLElement[] {
  const radios = [...box.querySelectorAll<HTMLElement>('input[type=radio]')]
  return radios.length ? radios : [...box.querySelectorAll<HTMLElement>('button[aria-pressed]')]
}

describe('고르기 묶음 — 고른 것을 다시 누르면', () => {
  const GROUPS: [string, (pick: Pick) => ReactElement, string[]][] = [
    ['산출 결과 — 다시 알린다', (pick) => <CalcSegmented label="보기" options={AB} value="A" onPick={pick} name="demo" />, ['A', 'B']],
    ['가용설비 — 다시 알린다', (pick) => <EqSegmented label="보기" options={AB} value="A" onChange={pick} testId="demo" />, ['A', 'B']],
    ['표준 목표 — 그대로', (pick) => <TargetSegmented label="보기" options={AB} value="A" onChange={pick} />, ['B']],
    ['제약 시뮬레이션 — 그대로', (pick) => <ConstraintSegmented name="demo" label="보기" options={TEXTS} value="A" onChange={pick} />, ['B']],
    ['Space 층 — 그대로', (pick) => <StSegmented label="보기" options={AB} value="A" onChange={pick} />, ['B']],
    ['지금 앱 꼴(숨은 라디오) — 그대로', (pick) => <LikeSegmented label="보기" options={AB} value="A" onChange={pick} />, ['B']],
    ['공정 Capa 상세 — 그대로', (pick) => <DetailSegmented label="보기" options={PAIRS} value="A" dataKey="demo" onChange={pick} />, ['B']],
    ['Space 색 기준(라디오) — 그대로', (pick) => <StRadio label="보기" options={AB} value="A" onChange={pick} />, ['B']],
  ]
  it.each(GROUPS)('%s', (_name, draw, told) => {
    const pick = vi.fn<Pick>()
    const { container } = render(draw(pick))
    for (const item of items(container)) fireEvent.click(item)
    expect(pick.mock.calls.map(([value]) => value)).toEqual(told)
  })

  it('잠긴 묶음 · 잠긴 갈래는 알리지 않는다', () => {
    const pick = vi.fn<Pick>()
    const { container, rerender } = render(<ConstraintSegmented name="demo" label="보기" disabled options={TEXTS} value="A" onChange={pick} />)
    for (const item of items(container)) fireEvent.click(item)
    rerender(<StRadio label="보기" options={AB} value="A" onChange={pick} disabledOptions={{ B: '까닭' }} />)
    expect(items(container).map((item) => (item as HTMLInputElement).disabled)).toEqual([false, true])
    expect(pick).not.toHaveBeenCalled()
  })
})

describe('고르기 묶음 글쇠', () => {
  // 화면의 감싸개마다 — Tab 한 번으로 고른 갈래에 닿고, → 는 다음 갈래로 옮겨 멈춘 뒤 한 번 알린다.
  // 숨은 라디오는 브라우저가 묶음에 한 번만 닿아 tabindex 를 두지 않는다.
  const ROVING = [0, -1]
  const NATIVE = [0, 0]
  const WRAPPED: [string, (pick: Pick) => ReactElement, number[]][] = [
    ['산출 결과', (pick) => <CalcSegmented label="보기" options={AB} value="A" onPick={pick} name="demo" />, ROVING],
    ['가용설비', (pick) => <EqSegmented label="보기" options={AB} value="A" onChange={pick} testId="demo" />, ROVING],
    ['표준 목표', (pick) => <TargetSegmented label="보기" options={AB} value="A" onChange={pick} />, ROVING],
    ['제약 시뮬레이션', (pick) => <ConstraintSegmented name="demo" label="보기" options={TEXTS} value="A" onChange={pick} />, ROVING],
    ['Space 층', (pick) => <StSegmented label="보기" options={AB} value="A" onChange={pick} />, ROVING],
    ['지금 앱 꼴(숨은 라디오)', (pick) => <LikeSegmented label="보기" options={AB} value="A" onChange={pick} />, NATIVE],
    ['공정 Capa 상세', (pick) => <DetailSegmented label="보기" options={PAIRS} value="A" dataKey="demo" onChange={pick} />, ROVING],
  ]
  it.each(WRAPPED)('%s', (_name, draw, stops) => {
    vi.useFakeTimers()
    const pick = vi.fn<Pick>()
    const { container } = render(draw(pick))
    const [first, second] = items(container)
    expect([first?.tabIndex, second?.tabIndex]).toEqual(stops)
    act(() => first?.focus())
    fireEvent.keyDown(first as HTMLElement, { key: 'ArrowRight' })
    expect([document.activeElement, pick.mock.calls.length]).toEqual([second, 0])
    act(() => vi.advanceTimersByTime(PICK_SETTLE_MS))
    expect(pick.mock.calls.map(([value]) => value)).toEqual(['B'])
  })
})

describe('칩 고르기', () => {
  it('Space 공정 칩은 고른 것을 다시 누르면 비운다', () => {
    const pick = vi.fn<Pick>()
    const { container } = render(<StPills label="이 층 공정" options={TEXTS} value="A" onChange={pick} />)
    for (const item of items(container)) fireEvent.click(item)
    expect(pick.mock.calls.map(([value]) => value)).toEqual([null, 'B'])
  })

  it('공정 Capa 상세 칩은 여럿 고르기라 누를 때마다 그 값을 넘긴다', () => {
    const pick = vi.fn<Pick>()
    const { container } = render(<DetailPills label="표시" options={PAIRS} selected={['A']} dataKey="demo" onToggle={pick} />)
    expect(items(container).map((item) => item.getAttribute('aria-pressed'))).toEqual(['true', 'false'])
    for (const item of items(container)) fireEvent.click(item)
    expect(pick.mock.calls.map(([value]) => value)).toEqual(['A', 'B'])
  })
})

describe('토글', () => {
  it('누르면 바뀐 값을 넘긴다 — 이름 글을 눌러도 같다', () => {
    const change = vi.fn<(value: boolean) => void>()
    const { container, rerender } = render(<CalcToggle label="GAP" value onChange={change} name="demo" />)
    fireEvent.click(container.querySelector('input') as HTMLElement)
    rerender(<ConstraintToggle label="보유만" value={false} onChange={change} name="demo" />)
    fireEvent.click(container.querySelector('button[role=switch]') as HTMLElement)
    const named = container.querySelector('label') as HTMLLabelElement
    expect(named.htmlFor).toBe((container.querySelector('button[role=switch]') as HTMLElement).id)
    rerender(<DetailToggle label="한눈에" on={false} onChange={change} dataKey="demo" />)
    fireEvent.click(container.querySelector('input') as HTMLElement)
    expect(change.mock.calls.map(([value]) => value)).toEqual([false, true, true])
  })

  it('Space 토글은 잠긴 동안 켠 값을 쥐고도 끈 칸으로 보인다', () => {
    const { container } = render(<StToggle label="반입 일정" checked disabled onChange={() => undefined} help="까닭" />)
    const box = container.querySelector('input') as HTMLInputElement
    expect([box.checked, box.disabled, box.getAttribute('aria-checked')]).toEqual([false, true, 'false'])
  })
})

describe('탭 줄 글쇠', () => {
  // 어느 화면에서나 — 한 번에 닿고 ← → · Home · End 로 옮긴다(끝에서 돎).
  const three = ['a', 'b', 'c']
  const STRIPS: [string, (pick: Pick) => ReactElement][] = [
    ['시나리오 관리', (pick) => <Tabs label="탭" tabs={three.map((key) => ({ key, label: key }))} value="a" onChange={pick} />],
    ['산출 결과', (pick) => <InnerTabs tabs={three.map((label) => ({ label, icon: 'list' }))} active="a" onPick={pick} />],
    ['가용설비', (pick) => <ScreenTabs label="탭" items={three.map((id) => ({ id, label: id, icon: 'list' }))} value="a" onChange={pick} testId="demo" />],
  ]
  it.each(STRIPS)('%s', (_name, draw) => {
    vi.useFakeTimers()
    const pick = vi.fn<Pick>()
    const { container } = render(draw(pick))
    const tabs = [...container.querySelectorAll<HTMLElement>('[role=tab]')]
    expect(tabs.map((tab) => tab.tabIndex)).toEqual([0, -1, -1])
    const out = ['ArrowRight', 'ArrowLeft', 'End', 'Home'].map((key) => {
      act(() => tabs[0]?.focus())
      fireEvent.keyDown(tabs[0] as HTMLElement, { key })
      act(() => vi.advanceTimersByTime(PICK_SETTLE_MS))
      const told = [pick.mock.calls.at(-1)?.[0] ?? null, tabs.indexOf(document.activeElement as HTMLElement)]
      pick.mockClear()
      return told
    })
    expect(out).toEqual([
      ['b', 1],
      ['c', 2],
      ['c', 2],
      [null, 0],
    ])
  })
})

describe('펼침 — 접힌 몸', () => {
  const body = <input aria-label="안 칸" />
  const none = () => undefined
  const EXPANDERS: [string, (open: boolean) => ReactElement, boolean, boolean][] = [
    // [이름, 그림, 접어도 속을 그려 두나, 접어도 몸 칸이 남나]
    ['공용 위젯', (open) => <WidgetExpander label="글" open={open} onToggle={none}>{body}</WidgetExpander>, true, true],
    ['지금 앱 꼴', (open) => <LikeExpander label="글" open={open} onToggle={none}>{body}</LikeExpander>, true, true],
    ['산출 결과', (open) => <CalcExpander label="글" open={open} onToggle={none} name="demo">{body}</CalcExpander>, false, true],
    ['표준 목표', (open) => <TargetExpander label="글" open={open} onToggle={none}>{body}</TargetExpander>, false, true],
    ['Space 현황', (open) => <StExpander label="글" open={open}>{body}</StExpander>, false, true],
    ['공정 Capa 상세', (open) => <DetailExpander label="글" open={open} onToggle={none} dataKey="demo">{body}</DetailExpander>, false, false],
    ['필요 단축 일정(<details>)', (open) => <ShorteningExpander title="글" open={open} onToggle={none} name="demo">{body}</ShorteningExpander>, true, true],
  ]
  it.each(EXPANDERS)('%s', (_name, draw, kept, boxed) => {
    const { container, rerender } = render(draw(false))
    expect(container.querySelector('input') !== null).toBe(kept)
    expect(container.querySelector('[class$="-expander-body"]') !== null).toBe(boxed)
    rerender(draw(true))
    expect(container.querySelector('input')).not.toBeNull()
  })

  it('HOME 펼침은 브라우저 <details> 라 화면이 걷히면 접힌다', () => {
    const { container, unmount } = render(<HomeExpander label="글" name="demo">{body}</HomeExpander>)
    const box = container.querySelector('details') as HTMLDetailsElement
    expect([box.open, container.querySelector('input') !== null]).toEqual([false, true])
    box.open = true
    unmount()
    expect(box.open).toBe(false)
  })
})
