// Purpose: 「그 화면으로」 안쪽 탭 — 바깥부터 한 칸씩 이름이 맞는 탭 단추를 누르고, 이미 고른 칸은 누르지 않으며, 길 끝에서 대상을 남긴다.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { GOTO_TARGET, gotoStore, gotoTarget, settleStep, tabMatches, tabStep, takeGotoTarget } from './goto.ts'
import { readScreenValue, writeScreenValue } from './screenValues.ts'

afterEach(() => {
  gotoStore.setState({ pending: null })
  writeScreenValue('available_equipment_status', GOTO_TARGET, null)
  document.body.replaceChildren()
})

function tabs(names: string[], selected: string): HTMLElement {
  const root = document.createElement('section')
  for (const name of names) {
    const button = document.createElement('button')
    button.setAttribute('role', 'tab')
    button.setAttribute('aria-selected', String(name === selected))
    button.textContent = `inventory_2${name}`
    root.append(button)
  }
  document.body.append(root)
  return root
}

describe('탭 길', () => {
  it('글 끝으로 견주고 길을 첫 칸 · 나머지로 가른다', () => {
    expect(tabMatches('inventory_2 Summary', 'Summary')).toBe(true)
    expect(tabMatches('Summary', '')).toBe(false)
    expect(tabStep('Summary › Static 대비 일정')).toEqual(['Summary', 'Static 대비 일정'])
  })

  it('바깥 탭을 누르고 안 탭이 서면 다음 걸음에 누른다 — 길 끝에서 대상을 남긴다', () => {
    const outer = tabs(['Main', 'Summary'], 'Main')
    const clicks = vi.fn<() => void>()
    outer.addEventListener('click', clicks)
    gotoStore.getState().start('available_equipment_status', 'Summary › 일정', { kind: 'k', scenario: 's', revision: 'r' })
    expect(settleStep(outer)).toBe('next')
    expect(clicks).toHaveBeenCalledTimes(1)
    expect(settleStep(outer)).toBe('wait')
    const inner = tabs(['표', '일정'], '일정')
    expect(settleStep(inner)).toBe('done')
    // 대상은 그 화면 값 칸 하나로 간다(시나리오 관리 「점검」 칸이 화면 값으로 받는 것과 같은 칸).
    expect(readScreenValue<{ kind: string } | null>('available_equipment_status', GOTO_TARGET, null)?.kind).toBe('k')
    expect(takeGotoTarget('available_equipment_status', 'other')).toBeNull()
    expect(takeGotoTarget('available_equipment_status', 'k')).toEqual({ kind: 'k', scenario: 's', revision: 'r' })
    expect(takeGotoTarget('available_equipment_status', 'k')).toBeNull()
  })

  it('시간을 넘기면 버리고 탭도 대상도 없으면 맡기지 않는다', () => {
    gotoStore.getState().start('x', 'Summary', null, 0)
    expect(settleStep(null, 10_000)).toBe('lost')
    gotoStore.getState().start('x', '', null)
    expect(gotoStore.getState().pending).toBeNull()
  })

  it('대상 꼴은 세 칸이 모두 비지 않은 글일 때만', () => {
    expect(gotoTarget({ kind: 'a', scenario: 'b', revision: 'c', extra: 1 })).toEqual({ kind: 'a', scenario: 'b', revision: 'c' })
    expect(gotoTarget({ kind: 'a', scenario: '', revision: 'c' })).toBeNull()
    expect(gotoTarget(null)).toBeNull()
  })
})
