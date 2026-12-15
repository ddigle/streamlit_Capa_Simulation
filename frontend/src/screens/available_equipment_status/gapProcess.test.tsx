// Purpose: 시험 — 「Static 대비 일정」 탭이 다른 화면에서 고른 공정 하나를 한 번 따라 열고(여럿 · 없는 공정이면 보던 공정), 여기서 고른 공정 · 「전체 합계」 는 이 탭만 바꾸는 것.
import { act, cleanup, fireEvent, render, renderHook, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { markOf, sharedProcessStore } from '../../state/sharedProcess.ts'
import { GAP_EMPTY, type GapPicks } from './api.ts'
import { GAP_NAME, GapProcessPicker, useFollowGap, useGapProcessRow, type GapProcessRow } from './GapProcess.tsx'

const OPTIONS = ['Saw', 'DA', 'Mold']

/** 서버 줄 — 지금 공정이 선택지에 없으면 「전체 합계」. */
function rowOf(process: string | null): GapProcessRow {
  const picked = process !== null && OPTIONS.includes(process) ? process : null
  return {
    slug: 'process',
    name: '공정',
    status: null,
    value: picked ?? '전체 합계',
    pending: false,
    options: OPTIONS,
    texts: OPTIONS.map((name) => `${name} 공정`),
    selected: picked === null ? [] : [picked],
    whole: '전체 합계',
    from: '{origin} 에서',
  }
}

function open(initial: GapPicks = GAP_EMPTY, ready = true) {
  return renderHook(
    (props: { ready: boolean }) => {
      const [picks, setPicks] = useState<GapPicks>(initial)
      const row = rowOf(picks.process)
      useFollowGap(row, props.ready, picks, setPicks)
      return { picks, setPicks, row: useGapProcessRow(row) }
    },
    { initialProps: { ready } },
  )
}

const from = (origin: string, ...processes: string[]) => act(() => sharedProcessStore.getState().set(processes, origin))

beforeEach(() => {
  sharedProcessStore.setState({ values: [], selected: [], origin: '', version: 0, labels: {}, drawn: {}, seen: {}, followed: {} })
})
afterEach(() => {
  cleanup()
  document.body.replaceChildren()
})

describe('「Static 대비 일정」 — 하나 · 받기만', () => {
  it('다른 화면에서 공정 하나로 좁히면 그 공정을 한 번 열고 출처를 단다 — 열어 둔 근거 칸은 닫는다', () => {
    from('HOME', 'Mold')
    const tab = open({ ...GAP_EMPTY, cell: ['fp', 202612, 'x'] }).result
    expect(tab.current.picks).toMatchObject({ process: 'Mold', cell: null })
    expect(tab.current.row).toMatchObject({ accent: true, status: { text: 'HOME 에서' }, icon: 'filter_alt' })
    // 「전체 합계」 로 돌려도 공용 값은 그대로이고 같은 값으로 다시 따라 열지 않는다.
    act(() => tab.current.setPicks({ ...tab.current.picks, process: null }))
    expect(tab.current.picks.process).toBeNull()
    expect(tab.current.row).toMatchObject({ accent: false, status: null })
    expect(sharedProcessStore.getState().values).toEqual(['Mold'])
  })

  it('여럿이거나 이 탭에 없는 공정이면 보던 공정을 둔다 — 없는 공정은 값 칸 아이콘이 알린다', () => {
    from('HOME', 'Saw', 'Mold')
    const tab = open({ ...GAP_EMPTY, process: 'DA' }).result
    expect(tab.current.picks.process).toBe('DA')
    from('산출 결과', 'PMC')
    expect(tab.current.picks.process).toBe('DA')
    expect(tab.current.row?.icon).toBe('filter_alt_off')
  })

  it('탭이 보이지 않거나 앞 답을 잠시 둔 동안은 따라 열지 않고, 보이면 연다', () => {
    from('HOME', 'Mold')
    const hook = open(GAP_EMPTY, false)
    expect(hook.result.current.picks.process).toBeNull()
    hook.rerender({ ready: true })
    expect(hook.result.current.picks.process).toBe('Mold')
  })

  it('따로 이름으로 받아 같은 화면 Main 갈래의 탭 표지를 바꾸지 않는다', () => {
    act(() => sharedProcessStore.getState().noteDrawn('가용설비', 'multi', ['Saw', 'Mold']))
    from('HOME', 'Mold')
    const before = markOf(sharedProcessStore.getState(), 'available_equipment_status')
    open()
    expect(sharedProcessStore.getState().followed[GAP_NAME]).toBe('Mold')
    expect(markOf(sharedProcessStore.getState(), 'available_equipment_status')).toEqual(before)
    expect(sharedProcessStore.getState().drawn[GAP_NAME]).toBeUndefined()
  })
})

describe('고르기 판 — 맨 앞 「전체 합계」 타일', () => {
  function Host() {
    const [picks, setPicks] = useState<GapPicks>({ ...GAP_EMPTY, process: 'Mold' })
    return (
      <>
        <button type="button" data-key="sidebar_process_field">
          {picks.process ?? '합계'}
        </button>
        <GapProcessPicker row={rowOf(picks.process)} picks={picks} setPicks={setPicks} />
      </>
    )
  }
  const field = () => document.querySelector<HTMLButtonElement>('[data-key="sidebar_process_field"]') as HTMLButtonElement

  it('타일 누름이 곧 고름이고, 고른 공정 · 「전체 합계」 는 공용 값에 보내지도 지우지도 않는다', () => {
    from('HOME', 'Mold')
    const version = sharedProcessStore.getState().version
    render(<Host />)
    fireEvent.click(field())
    const tiles = screen.getAllByRole('option').map((tile) => tile.textContent)
    expect(tiles.map((text) => text?.replace(/^(check|remove)/, ''))).toEqual(['전체 합계', 'Saw 공정', 'DA 공정', 'Mold 공정'])
    expect(document.querySelector('.calc-picker-count')?.textContent).toBe('3개 공정')
    fireEvent.click(screen.getByRole('option', { name: /DA 공정/ }))
    expect(field().textContent).toBe('DA')
    fireEvent.click(field())
    fireEvent.click(screen.getByRole('option', { name: /전체 합계/ }))
    expect(field().textContent).toBe('합계')
    expect(sharedProcessStore.getState()).toMatchObject({ values: ['Mold'], origin: 'HOME', version })
  })
})
