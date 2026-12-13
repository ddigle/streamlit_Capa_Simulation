// Purpose: 시험 — 누적 진척 기록을 못 읽은 회차의 띠 자리(StripErrorSlot)는 띠를 그린 적이 없으면 고정 64px 대신 띠 접힌 높이 CSS 변수를 지키고(감싼 칸 폭마다 계단 — 390 창 160px), 잰 값이 있으면 그 값을 지킨다(views-25). 띠 끝 「주차별」 단추는 좁아진 본문에서도 한 줄이다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { STRIP_CLOSED_HEIGHT, StripErrorSlot } from './parts.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const dir = here.slice(0, here.lastIndexOf('/'))
const CSS = fs.readFileSync(`${dir}/shortening.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
const INDEX = fs.readFileSync(`${dir}/index.tsx`, 'utf8')

afterEach(() => cleanup())

/** 한 고르개의 선언(주석 뺀 CSS — 같은 고르개를 여러 규칙이 말하면 뒤가 덮음). */
function rule(selector: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const match of CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

/** 띠 접힌 높이 — 기본값과 컨테이너 물음 계단(최대 폭 → 높이)을 읽어 감싼 칸 폭 하나의 값을 낸다(뒤 규칙이 앞을 덮음). */
function closedHeightAt(width: number): number {
  const base = /\.shk-strip-slot > \.capa-state-box\s*\{\s*--shk-strip-closed-height:\s*(\d+)px;\s*\}/.exec(CSS)
  let value = Number(base?.[1] ?? NaN)
  for (const step of CSS.matchAll(/@container \(max-width: ([\d.]+)px\)\s*\{\s*\.shk-strip-slot > \.capa-state-box\s*\{\s*--shk-strip-closed-height:\s*(\d+)px;\s*\}\s*\}/g)) {
    if (width <= Number(step[1])) value = Number(step[2])
  }
  return value
}

describe('누적 진척 기록을 못 읽은 회차의 띠 자리', () => {
  it('띠를 그린 적이 없으면 마크 그릇이 띠 접힌 높이 CSS 변수를 최소 높이로 지키고, 감싼 칸이 그 폭을 재는 컨테이너다', () => {
    const view = render(<StripErrorSlot measured={null} mark="데이터 Error" next="Alarm 확인 필요" />)
    const box = view.container.querySelector<HTMLElement>('.shk-strip-slot > .capa-state-box[data-state="error"]')
    expect(box).not.toBeNull()
    expect(box?.style.minHeight).toBe(STRIP_CLOSED_HEIGHT)
    expect(STRIP_CLOSED_HEIGHT).toBe('var(--shk-strip-closed-height)')
    expect((box?.querySelector('.capa-data-error-mark') as HTMLElement | null)?.dataset['code']).toBe('RS-01')
    expect(/\.shk-strip-slot\s*\{\s*container-type:\s*inline-size;\s*\}/.test(CSS)).toBe(true)
  })

  it('띠를 그린 회차가 있으면 그 접힌 높이를 잰 값을 지킨다', () => {
    const view = render(<StripErrorSlot measured={133} mark="데이터 Error" next="Alarm 확인 필요" />)
    expect(view.container.querySelector<HTMLElement>('.shk-strip-slot > .capa-state-box')?.style.minHeight).toBe('133px')
  })

  it('띠 끝 「주차별」 단추(풍선 칸)는 제 폭을 지켜 한 줄 — 좁아진 본문(차례 레일을 편 1280 창)에서도 「주차 / 별」 로 꺾이지 않는다', () => {
    expect(rule('.shk-cum-line > .capa-button').flex).toBe('none')
    expect(rule('.shk-cum-line > .shk-weeks-tip').flex).toBe('none')
    expect(rule('.shk-cum-line > .capa-button')['white-space']).toBe('nowrap')
    expect(rule('.shk-cum-line > .shk-weeks-tip > .capa-button')['white-space']).toBe('nowrap')
  })

  it('접힌 높이는 띠 상자 폭이 좁을수록 계단으로 높다 — 합성 누적 기록으로 문턱 곁 1px 간격으로 잰 값(1440 창 64 · 차례를 편 1280 창 95 · 520 창 122 · 768 창 133 · 390 창 160 · 320 창 185)', () => {
    expect([1101, 876, 875, 781, 490, 489, 481, 480, 433, 413, 412, 358, 333, 332, 288].map(closedHeightAt)).toEqual([
      64, 64, 95, 95, 95, 122, 122, 133, 133, 133, 160, 160, 160, 185, 185,
    ])
    expect(INDEX).not.toMatch(/STRIP_FALLBACK_HEIGHT|useState\(64\)/)
    expect(INDEX).toMatch(/<StripErrorSlot measured=\{stripHeight\}/)
  })
})
