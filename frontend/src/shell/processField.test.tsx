// Purpose: 시험 — 사이드바 「공정」 칸이 여는 공용 공정 판: 여러 개 따라감은 「적용」 이 이 화면에 없는 공용 값을 남기고 「전체」 가 모든 화면 거름을 지우며(지울 것이 없으면 잠김), 하나 고름은 고른 공정만 부르는 쪽에 넘기고 「전체 합계」 를 공정 수에 세지 않는다. 잠긴 줄 · 칸 밖 누름은 열지 않고, 화면이 숨으면 닫힌다.
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { sharedProcessStore } from '../state/sharedProcess.ts'
import { SharedProcessPicker, SingleProcessPicker, type ProcessFieldRow } from './processField.tsx'

const ROW: ProcessFieldRow = { options: ['DEMO_P01', 'DEMO_P02', 'DEMO_P03'], texts: ['표시 1', 'DEMO_P02', '표시 1 (DEMO_P03)'], selected: ['DEMO_P02'] }

beforeEach(() => {
  sharedProcessStore.setState({ values: ['DEMO_P02', 'DEMO_OUT'], selected: [], origin: 'HOME', version: 1, labels: {}, drawn: {}, seen: {}, followed: {} })
  const field = document.createElement('button')
  field.dataset.key = 'sidebar_process_field'
  document.body.append(field)
})
afterEach(() => {
  cleanup()
  document.body.replaceChildren()
})

const field = () => document.querySelector('[data-key=sidebar_process_field]') as HTMLButtonElement
const box = () => document.querySelector<HTMLDialogElement>('dialog[data-key=sidebar_process_dialog]')
const key = (name: string) => document.querySelector(`[data-key=sidebar_process_${name}]`) as HTMLButtonElement
const state = () => {
  const { values, origin } = sharedProcessStore.getState()
  return { values, origin }
}

describe('여러 개 따라감', () => {
  it('칸을 누르면 걸린 공정을 켠 판이 서고, 「적용」 은 이 화면 몫만 바꿔 보낸 화면 이름과 보이는 글자를 적는다', () => {
    render(<SharedProcessPicker row={ROW} screen="산출 결과" />)
    expect(box()).toBeNull()
    fireEvent.click(document.body)
    expect(box()).toBeNull()
    fireEvent.click(field())
    expect(box()?.open).toBe(true)
    expect(screen.getAllByRole('option').map((node) => node.getAttribute('aria-selected'))).toEqual(['false', 'true', 'false'])
    fireEvent.click(screen.getByRole('option', { name: /표시 1 \(DEMO_P03\)/ }))
    fireEvent.click(key('apply'))
    expect(state()).toEqual({ values: ['DEMO_P02', 'DEMO_P03', 'DEMO_OUT'], origin: '산출 결과' })
    expect(sharedProcessStore.getState().labels.DEMO_P03).toBe('표시 1 (DEMO_P03)')
    expect(box()).toBeNull()
  })

  it('원본 이름만 쓰는 화면(Space)의 「적용」 은 다른 화면이 실은 표시명을 덮지 않는다', () => {
    sharedProcessStore.setState({ labels: { DEMO_P02: '표시 2' } })
    render(<SharedProcessPicker row={{ ...ROW, texts: ROW.options ?? [] }} screen="Space" />)
    fireEvent.click(field())
    fireEvent.click(screen.getByRole('option', { name: /DEMO_P01/ }))
    fireEvent.click(key('apply'))
    expect(state().values).toEqual(['DEMO_P01', 'DEMO_P02', 'DEMO_OUT'])
    expect(sharedProcessStore.getState().labels).toEqual({ DEMO_P02: '표시 2' })
  })

  it('이 화면 공정을 모두 켜면 이 화면 몫은 전체다 — 판이 일부만 보이는 화면(whole)에서는 고른 그대로 보낸다', () => {
    const turnAll = () => {
      fireEvent.click(field())
      for (const tile of screen.getAllByRole('option')) if (tile.getAttribute('aria-selected') !== 'true') fireEvent.click(tile)
      fireEvent.click(key('apply'))
    }
    render(<SharedProcessPicker row={ROW} screen="산출 결과" />)
    turnAll()
    expect(state().values).toEqual(['DEMO_OUT'])
    cleanup()
    render(<SharedProcessPicker row={ROW} screen="표준 목표" whole={[...(ROW.options ?? []), 'DEMO_P04']} />)
    turnAll()
    expect(state().values).toEqual(['DEMO_P01', 'DEMO_P02', 'DEMO_P03', 'DEMO_OUT'])
  })

  it('「전체」 는 이 화면에 없는 것까지 모든 화면의 거름을 지우고 닫는다 — 지울 것이 없으면 잠긴다', () => {
    render(<SharedProcessPicker row={ROW} screen="Space" />)
    fireEvent.click(field())
    fireEvent.click(key('all'))
    expect(state()).toEqual({ values: [], origin: '' })
    expect(box()).toBeNull()
    fireEvent.click(field())
    expect(key('all').disabled).toBe(true)
  })

  it('잠긴 줄 · 줄이 없는 회차는 열지 않고, 화면이 숨으면 닫혀 돌아와도 닫힌 채다', () => {
    const { rerender } = render(<SharedProcessPicker row={{ ...ROW, disabled: true }} screen="Space" />)
    fireEvent.click(field())
    expect(box()).toBeNull()
    rerender(<SharedProcessPicker row={null} screen="Space" />)
    expect(box()).toBeNull()
    cleanup()
    const shown = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <SharedProcessPicker row={ROW} screen="Space" />
      </Activity>
    )
    const view = render(shown('visible'))
    fireEvent.click(field())
    expect(box()?.open).toBe(true)
    act(() => view.rerender(shown('hidden')))
    fireEvent.click(field())
    act(() => view.rerender(shown('visible')))
    expect(box()).toBeNull()
  })
})

describe('하나 고름', () => {
  it('누르면 곧 고름이고 지금 공정은 넘기지 않으며, 공용 값은 건드리지 않는다 — 「전체 합계」 는 맨 앞이고 공정 수에 세지 않는다', () => {
    const onPick = vi.fn<(process: string) => void>()
    render(<SingleProcessPicker options={[['DEMO_P01', '표시 1'], ['DEMO_P02', 'DEMO_P02']]} current="DEMO_P01" whole="전체 합계" onPick={onPick} />)
    fireEvent.click(field())
    expect(screen.getAllByRole('option').map((node) => node.dataset.value)).toEqual(['전체 합계', 'DEMO_P01', 'DEMO_P02'])
    expect(document.querySelector('.kit-proc-count')?.textContent).toBe('2개 공정')
    fireEvent.click(screen.getByRole('option', { name: /표시 1/ }))
    expect([onPick.mock.calls.length, box()?.open]).toEqual([0, true])
    fireEvent.click(screen.getByRole('option', { name: /전체 합계/ }))
    expect(onPick.mock.calls).toEqual([['전체 합계']])
    expect(box()).toBeNull()
    expect(state()).toEqual({ values: ['DEMO_P02', 'DEMO_OUT'], origin: 'HOME' })
  })
})
