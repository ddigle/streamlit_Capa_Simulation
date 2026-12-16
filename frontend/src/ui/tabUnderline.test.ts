// Purpose: 화면 안 탭 줄 다섯(부하 환산 · 시나리오 관리 · 산출 결과 · 가용설비 현황 · HOME 설정)이 공용 탭 줄을 규격 겉으로 쓰고, 화면 서식이 탭 줄 꼴(높이 · 선 · 간격)을 따로 쥐지 않는지 소스로 지킨다.
import { describe, expect, it } from 'vitest'

// 저장소 파일은 node fs 로 읽는다(시험에서만 — 이 파일 경로에서 frontend/src 뿌리를 센다).
const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const SRC = here.slice(0, here.lastIndexOf('/ui/'))
const read = (path: string) => fs.readFileSync(`${SRC}/${path}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

// [탭 줄을 그리는 소스, 그 화면 서식, 걷은 옛 탭 줄 이름]
const BARS: [string, string, string][] = [
  ['screens/load_conversion/index.tsx', 'screens/load_conversion/load_conversion.css', 'capa-st-tab'],
  ['ui/stlike/stlike.tsx', 'ui/stlike/stlike.css', 'stl-tab'],
  ['screens/calculation_result/controls.tsx', 'screens/calculation_result/calc.css', 'calc-tab'],
  ['screens/available_equipment_status/controls.tsx', 'screens/available_equipment_status/equipment.css', 'eq-tab'],
  ['screens/home_settings/index.tsx', 'screens/home_settings/settings.css', 'hs-tab'],
]

describe('화면 안 탭 줄 — 공용 탭 줄 한 꼴', () => {
  it.each(BARS)('%s 는 공용 탭 줄을 부르고, %s 에 탭 · 탭 줄 꼴이 없다', (source, css, old) => {
    expect(read(source)).toMatch(/<(?:Kit)?Tabs[\s>]/)
    expect(read(css).match(new RegExp(`\\.${old}s?(?![\\w-])`, 'g'))).toBeNull()
  })

  it('탭 높이 · 안 여백 · 굵기 · 간격 · 선은 바탕 토큰에서 온다 — 낱값이 없다', () => {
    const css = read('ui/kit/tabs.css')
    for (const token of ['--t-tab-h', '--t-tab-pad-x', '--t-tab-weight', '--t-tab-gap', '--t-tab-box-border', '--t-tab-underline-h', '--t-tab-indicator', '--t-tab-selected-text']) {
      expect([token, css.includes(`var(${token})`)]).toEqual([token, true])
    }
    expect(css.match(/\d+(?:\.\d+)?(?:px|rem)/g)).toBeNull()
  })
})
