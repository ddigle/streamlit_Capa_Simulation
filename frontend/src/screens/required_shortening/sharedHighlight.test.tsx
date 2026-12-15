// Purpose: 시험 — 필요 단축 일정이 공용 공정을 강조로만 받는 규칙(하나 → 강조 · 여럿 · 없는 공정 → 없음 · 들어온 길과 보드가 이김 · 끔 · 걷음 · 다시 강조 · 표지 선택지)과 그 강조의 질의 칸.
import { act, cleanup, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { markOf, sharedProcessStore } from '../../state/sharedProcess.ts'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { askParams, FIRST_ASK, NO_EXTRA } from './api.ts'
import { SHARED_NAME, useHighlight, useReceiveShared, type SharedBlock } from './sharedHighlight.ts'

const SCREEN = 'required_shortening'
const BLOCK: SharedBlock = { options: ['Saw', 'DA', 'Mold'] }
const HOME_OPTIONS = ['Saw', 'DA', 'Mold', 'PMC']
const home = (...processes: string[]) => act(() => sharedProcessStore.getState().publishFromHome(processes, HOME_OPTIONS))
const from = (origin: string, ...processes: string[]) => act(() => sharedProcessStore.getState().set(processes, origin))

beforeEach(() => {
  sharedProcessStore.setState({ values: [], selected: [], origin: '', version: 0, labels: {}, drawn: {}, seen: {}, followed: {} })
  screenValues.setState({ values: {} })
})
afterEach(cleanup)

/** 화면 한 벌 — 강조를 읽고 답(맞댄 공정)을 받는다. */
function open(block: SharedBlock | undefined = BLOCK) {
  return renderHook(
    (props: { block: SharedBlock | undefined }) => {
      const held = useHighlight()
      useReceiveShared(props.block, false, held.highlight)
      return held
    },
    { initialProps: { block } },
  ).result
}

describe('필요 단축 일정 — 공용 공정은 강조로만 받는다', () => {
  it('공용 값이 하나면 그 공정을 강조하고 출처를 단다 — 공용 값은 그대로', () => {
    home('Mold')
    const held = open()
    expect(held.current.highlight).toEqual({ process: 'Mold', source: 'shared', origin: 'HOME' })
    expect(sharedProcessStore.getState().values).toEqual(['Mold'])
  })

  it('여럿이면 강조하지 않는다', () => {
    home('Saw', 'Mold')
    expect(open().current.highlight).toBeNull()
  })

  it('맞댄 공정에 없는 공정이면 강조하지 않고, 머리 칩 · 탭 표지가 「이 화면에 없음」 으로 읽는다', () => {
    home('PMC')
    expect(open().current.highlight).toBeNull()
    expect(markOf(sharedProcessStore.getState(), SCREEN)).toMatchObject({ drawn: true, follows: true, on: false, missing: ['PMC'] })
  })

  it('다른 화면에서 들고 온 강조가 공용 값을 이긴다 — 그 뒤에도 바뀌지 않는다', () => {
    home('Mold')
    writeScreenValue(SCREEN, 'highlight', 'Saw')
    const held = open()
    expect(held.current.highlight).toEqual({ process: 'Saw', source: 'detail' })
    act(() => writeScreenValue(SCREEN, 'other', 1))
    expect(held.current.highlight).toEqual({ process: 'Saw', source: 'detail' })
    expect(sharedProcessStore.getState().values).toEqual(['Mold'])
  })

  it('앞서 들고 온 강조가 남아 있어도 그 뒤 다른 화면에서 새로 고른 공정 하나를 강조한다', () => {
    writeScreenValue(SCREEN, 'highlight', { process: 'Saw', source: 'space' })
    const held = open()
    expect(held.current.highlight).toEqual({ process: 'Saw', source: 'space' })
    home('Mold')
    expect(held.current.highlight).toEqual({ process: 'Mold', source: 'shared', origin: 'HOME' })
    // 화면을 닫았다 다시 열어도 같다(들어온 강조를 새 것으로 다시 세지 않는다).
    cleanup()
    expect(open().current.highlight?.process).toBe('Mold')
  })

  it('보드 줄 고르기가 공용 값을 이긴다', () => {
    home('Mold')
    const held = open()
    act(() => held.current.pickBoard('DA'))
    expect(held.current.highlight).toEqual({ process: 'DA', source: 'board' })
    expect(sharedProcessStore.getState().values).toEqual(['Mold'])
  })

  it('「강조 끄기」 는 이 화면만 끈다 — 공용 값은 남고 같은 값으로 다시 강조하지 않으며, 다른 공정으로 바뀌면 다시 강조한다', () => {
    home('Mold')
    const held = open()
    act(() => held.current.off())
    expect(held.current.highlight).toBeNull()
    expect(sharedProcessStore.getState().values).toEqual(['Mold'])
    cleanup()
    const again = open()
    expect(again.current.highlight).toBeNull()
    from('산출 결과', 'Saw')
    expect(again.current.highlight).toEqual({ process: 'Saw', source: 'shared', origin: '산출 결과' })
  })

  it('공용 값을 지우면 그 강조만 걷는다 — 다른 길로 건 강조는 그대로', () => {
    home('Mold')
    const held = open()
    act(() => sharedProcessStore.getState().clear())
    expect(held.current.highlight).toBeNull()
    act(() => held.current.pickBoard('DA'))
    home('Mold', 'Saw')
    act(() => sharedProcessStore.getState().clear())
    expect(held.current.highlight).toEqual({ process: 'DA', source: 'board' })
  })

  it('하나 → 여럿이면 걷고, 다시 하나면 새 출처로 강조한다', () => {
    from('공정 Capa 상세', 'Mold')
    const held = open()
    expect(held.current.highlight?.origin).toBe('공정 Capa 상세')
    from('산출 결과', 'Mold', 'Saw')
    expect(held.current.highlight).toBeNull()
    from('기준 정보', 'Mold')
    expect(held.current.highlight).toEqual({ process: 'Mold', source: 'shared', origin: '기준 정보' })
  })

  it('표지용 선택지 · 지금 강조 공정을 적는다 — 걸리면 켜진 표지', () => {
    home('Mold')
    open()
    expect(sharedProcessStore.getState().drawn[SHARED_NAME]).toEqual({ mode: 'single', options: BLOCK.options, selected: 'Mold' })
    expect(markOf(sharedProcessStore.getState(), SCREEN)).toMatchObject({ on: true, inside: ['Mold'], missing: [] })
  })

  it('답이 오기 전 · 앞 답을 잠시 둔 동안은 받지 않는다', () => {
    home('Mold')
    const view = renderHook(
      (props: { block: SharedBlock | undefined; placeholder: boolean }) => {
        const held = useHighlight()
        useReceiveShared(props.block, props.placeholder, held.highlight)
        return held.highlight
      },
      { initialProps: { block: undefined as SharedBlock | undefined, placeholder: false } },
    )
    expect(view.result.current).toBeNull()
    view.rerender({ block: BLOCK, placeholder: true })
    expect(view.result.current).toBeNull()
    view.rerender({ block: BLOCK, placeholder: false })
    expect(view.result.current?.process).toBe('Mold')
  })

  it('강조는 질의 highlight 칸에만 실린다 — 공정 선택 칸(processes)은 비운 채다', () => {
    const source = { revision: 'r1', period: null }
    const params = askParams(source, FIRST_ASK, { ...NO_EXTRA, highlight: { process: 'Mold', source: 'shared', origin: 'HOME' } })
    expect([params.get('highlight'), params.get('highlight_from'), params.get('highlight_origin')]).toEqual(['Mold', 'shared', 'HOME'])
    expect(params.has('processes')).toBe(false)
  })
})
