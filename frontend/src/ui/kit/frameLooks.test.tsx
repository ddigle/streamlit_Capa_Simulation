// Purpose: 공용 KPI 칸 · 달 · 주차 표 · 월 시트 틀로 옮긴 자리(옛 겉 look)가 옮기기 전 코드로 뜬 글과 한 글자도 다르지 않은지 — 칸 글 · 클래스 · 표지 · 잰 값 · 차례를 이름마다 견준다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { appStore } from '../../state/app.ts'
import { CASES } from './frameLooks.cases.tsx'
import { FRAME_LOOKS } from './frameLooks.table.ts'

const reading = vi.hoisted(() => ({ on: false }))
vi.mock('../newColumns.ts', async (load) => ({ ...(await load<typeof import('../newColumns.ts')>()), useScreenFetching: () => reading.on }))

afterEach(cleanup)

describe('옛 겉 자리 — 옮기기 전과 같은 글', () => {
  it('표와 견본의 이름이 같다', () => {
    expect(Object.keys(CASES)).toEqual(Object.keys(FRAME_LOOKS))
  })

  it.each(Object.keys(FRAME_LOOKS))('%s', (name) => {
    reading.on = name.endsWith('뼈대')
    appStore.getState().resolve('r1', [202610, 202702])
    const view = render(CASES[name]!())
    expect(view.container.innerHTML).toBe(FRAME_LOOKS[name])
  })
})
