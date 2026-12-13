// Purpose: 탭 줄 여섯(Admin · 부하 환산 · 시나리오 관리 · 산출 결과 · 가용설비 현황 · HOME 설정)의 고른 표시가 지금 st.tabs 처럼 아래 선 위에 같은 두께(2px)로 겹치는지 서식 소스로 지킨다.
import { describe, expect, it } from 'vitest'

// 저장소 파일은 node fs 로 읽는다(시험에서만 — 이 파일 경로에서 frontend/src 뿌리를 센다).
const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const SRC = here.slice(0, here.lastIndexOf('/ui/'))

/** 선택자 하나가 든 규칙들의 선언(주석 걷음 · 뒤 규칙이 앞을 덮음 · @media 안 규칙도 든다). */
function rule(path: string, selector: string): Record<string, string> {
  const css = fs.readFileSync(`${SRC}/${path}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
  const out: Record<string, string> = {}
  for (const match of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const heads = (match[1] ?? '').split(',').map((part) => part.replace(/\s+/g, ' ').trim())
    if (!heads.includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

const BARS: [string, string, string][] = [
  ['screens/admin_area/admin.css', '.adm-tabs', '.adm-tab'],
  ['screens/load_conversion/load_conversion.css', '.capa-st-tabs', '.capa-st-tab'],
  ['ui/stlike/stlike.css', '.stl-tabs', '.stl-tab'],
  ['screens/calculation_result/calc.css', '.calc-tabs', '.calc-tab'],
  ['screens/available_equipment_status/equipment.css', '.eq-tabs', '.eq-tab'],
  ['screens/home_settings/settings.css', '.hs-tabs', '.hs-tab'],
]

describe('탭 줄 고른 표시(지금 st.tabs — 아래 선 위에 같은 두께로 겹침)', () => {
  it.each(BARS)('%s — 아래 선은 칸 안쪽 그림자 2px, 탭 밑줄 2px 은 음수 margin 없이 그 선 위에 선다(세로 넘침 · 자르기 없음)', (path, list, tab) => {
    const bar = rule(path, list)
    expect(bar['box-shadow']).toMatch(/^inset 0 -2px 0 var\(--[a-z-]+\)$/)
    expect(bar['border-bottom']).toBeUndefined()
    expect(bar['overflow-y']).toBeUndefined()
    const item = rule(path, tab)
    expect(item['border-bottom']).toBe('2px solid transparent')
    expect(item['margin-bottom']).toBeUndefined()
    expect(rule(path, `${tab}[aria-selected='true']`)['border-bottom-color']).toMatch(/^var\(--/)
  })
})
