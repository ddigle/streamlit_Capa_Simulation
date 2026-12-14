// Purpose: 시나리오 목록 두 칸의 왼쪽 몫 하한은 틀의 오른쪽 칸 상한 몫(--capa-split-right-max)과 상한 폭(--capa-split-right-cap)에서 읽는다 — 지금 0.75 · 상한 폭 없음(왼쪽 0.25), iX 테마 층 0.5 · 760px(보드 MA-NUM ③ 가).
import { describe, expect, it } from 'vitest'
import { leftFloor, leftFloorAt, rightCapPx } from './ListManagement.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/screens/'))
const value = (path: string, name: string) => new RegExp(`${name}:\\s*([^;]+);`).exec(fs.readFileSync(`${src}/${path}`, 'utf8'))?.[1]?.trim()

describe('시나리오 목록 두 칸 — 오른쪽 칸 상한', () => {
  it('틀에 선 이름에서 읽고, 없거나 틀리면 지금 하한 0.25 이다', () => {
    const node = document.createElement('div')
    document.body.append(node)
    expect(leftFloor(node)).toBe(0.25)
    node.style.setProperty('--capa-split-right-max', '0.5')
    expect(leftFloor(node)).toBe(0.5)
    node.style.setProperty('--capa-split-right-max', '0.9')
    expect(leftFloor(node)).toBe(0.25)
    expect(leftFloor(null)).toBe(0.25)
    node.remove()
  })

  it('틀은 지금 값 0.75, 테마 층은 옆 판 상한 몫 원천(--t-side-max-share)에 잇는다', () => {
    expect(value('styles/shell.css', '--capa-split-right-max')).toBe('0.75')
    expect(value('styles/skin-ix.css', '--capa-split-right-max')).toBe('var(--t-side-max-share)')
  })

  it('오른쪽 칸 상한 폭 — 틀은 창 폭(상한 없음), 테마 층은 원천 760px(--t-side-max-w)이고 왼쪽 칸 그리기가 같은 셈으로 막는다(검토 R6)', () => {
    expect(value('styles/shell.css', '--capa-split-right-cap')).toBe('100vw')
    expect(value('styles/skin-ix.css', '--capa-split-right-cap')).toBe('var(--t-side-max-w)')
    expect(value('screens/scenario_management/scenario.css', '\\.smg-left \\{\\s*flex')).toBe(
      '0 0 max(calc(var(--smg-left) - 12px), calc(100% - 24px - var(--capa-split-right-cap)))',
    )
    const node = document.createElement('div')
    document.body.append(node)
    expect(rightCapPx(node)).toBeNull()
    node.style.setProperty('--capa-split-right-cap', '100vw')
    expect(rightCapPx(node)).toBeNull()
    node.style.setProperty('--capa-split-right-cap', '760px')
    expect(rightCapPx(node)).toBe(760)
    node.style.setProperty('--capa-split-right-max', '0.5')
    Object.defineProperty(node, 'clientWidth', { configurable: true, value: 1594 })
    expect(leftFloorAt(node)).toBeCloseTo(1 - 772 / 1594, 6)
    Object.defineProperty(node, 'clientWidth', { configurable: true, value: 1100 })
    expect(leftFloorAt(node)).toBe(0.5)
    Object.defineProperty(node, 'clientWidth', { configurable: true, value: 0 })
    expect(leftFloorAt(node)).toBe(0.5)
    node.remove()
  })
})
