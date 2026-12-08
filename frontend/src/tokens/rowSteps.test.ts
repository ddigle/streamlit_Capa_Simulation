// Purpose: 표 줄 높이 단계 토큰(촘촘 27 · 보통 30 · 넉넉 34 — UI-ACC-01)을 표 부품이 낱값 대신 읽는지 · 단계마다 어느 표가 서는지 지킨다.
import { describe, expect, it } from 'vitest'
import { TOKENS } from './gen/tokens.ts'

// 저장소 파일은 node fs 로 읽는다(시험에서만 — 이 파일 경로에서 frontend/src 뿌리를 센다).
const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as {
  readFileSync(path: string, encoding: 'utf8'): string
  readdirSync(path: string, options: { withFileTypes: true }): { name: string; isDirectory(): boolean }[]
}
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const SRC = here.slice(0, here.lastIndexOf('/tokens/'))
const read = (path: string): string => fs.readFileSync(`${SRC}/${path}`, 'utf8')

/** frontend/src 아래 파일(생성물 · 시험 파일 뺌) — 뿌리에서 잰 경로. */
function walk(dir = ''): string[] {
  const out: string[] = []
  for (const entry of fs.readdirSync(`${SRC}${dir ? `/${dir}` : ''}`, { withFileTypes: true })) {
    const path = dir ? `${dir}/${entry.name}` : entry.name
    if (entry.isDirectory()) {
      if (entry.name !== 'gen' && entry.name !== 'node_modules') out.push(...walk(path))
    } else if (!/\.test\.[a-z]+$/.test(entry.name)) out.push(path)
  }
  return out
}

/** 주석을 걷은 규칙 — [선택자 글, 선언 몸]. */
function rules(css: string): [string, string][] {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, '')
  return [...text.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((match) => [(match[1] ?? '').replace(/\s+/g, ' ').trim(), match[2] ?? ''])
}

/** 선택자 하나가 든 규칙들의 선언(뒤 규칙이 앞을 덮음). */
function rule(css: string, selector: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const [heads, body] of rules(css)) {
    if (!heads.split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of body.split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

// 표 칸 · 줄 선택자 — 끝이 td · th · tr 이거나 칸 이름표(-td · -th) 꼴.
const TABLE_PART = /(^|[\s>+~])(td|th|tr)(?=$|[\s:[.>+~])|-(td|th)$/
const ROW_HEIGHT = /(?:^|;)\s*(height|min-height|line-height)\s*:\s*(\d+(?:\.\d+)?)px\s*(?=;|$)/g
// 이름 붙인 보류 목록(31px 표 — 30 · 34 어느 단계인지는 다음 보드). 이 밖의 31 낱값은 빨강이다.
const HELD_CSS: readonly string[] = ['screens/space_status/space_status.css .st-widgets .st-dataframe th', 'screens/space_status/space_status.css .st-widgets .st-dataframe td']
const HELD_TS: readonly string[] = ['ui/DataTable.tsx ROW_PX', 'grid/view/EditGrid.tsx EDITOR_ROW_H']
const STEP_VALUES = new Set([27, 30, 34])

describe('표 줄 높이 단계 토큰', () => {
  it('단계는 셋 — 촘촘 27 · 보통 30 · 넉넉 34px, 테마 무관 칸에 --capa-row-step-<단계> 로 선다', () => {
    expect(TOKENS.rowSteps).toEqual({ compact: 27, regular: 30, relaxed: 34 })
    const css = read('tokens/gen/tokens.css')
    const root = css.slice(css.indexOf(':root {'), css.indexOf('}', css.indexOf(':root {')))
    for (const [name, value] of Object.entries(TOKENS.rowSteps)) expect(root).toContain(`  --capa-row-step-${name}: ${value}px;\n`)
    // 지금 이름(지금 앱 · HOME 월 축 표 · 그림 시트가 읽는 값)은 그대로 남는다.
    expect(TOKENS.constants.TABLE_ROW_HEIGHT_PX).toBe(TOKENS.rowSteps.compact)
    expect(TOKENS.constants.MONTH_GRID_ROW_HEIGHT_PX).toBe(TOKENS.rowSteps.regular)
  })

  it('표 칸 · 줄 CSS 규칙에 줄 높이 낱값 27 · 30 · 34px 가 없고, 31px 는 이름 붙인 보류 목록에만 있다', () => {
    const literals: string[] = []
    const held: string[] = []
    for (const path of walk().filter((name) => name.endsWith('.css'))) {
      for (const [heads, body] of rules(read(path))) {
        for (const head of heads.split(',').map((part) => part.trim())) {
          if (!TABLE_PART.test(head)) continue
          for (const match of body.matchAll(ROW_HEIGHT)) {
            const value = Number(match[2])
            if (STEP_VALUES.has(value)) literals.push(`${path} ${head} ${match[1]}: ${value}px`)
            if (value === 31) held.push(`${path} ${head}`)
          }
        }
      }
    }
    expect(literals).toEqual([])
    expect(held.filter((item) => !HELD_CSS.includes(item))).toEqual([])
  })

  it('표 부품 TS 의 줄 · 머리 높이 상수에 27 · 30 · 34 낱값이 없고, 31 은 이름 붙인 보류 목록에만 있다', () => {
    const literals: string[] = []
    const held: string[] = []
    for (const path of walk().filter((name) => /\.tsx?$/.test(name))) {
      for (const match of read(path).matchAll(/\b((?:[A-Z]+_)*(?:ROW|HEAD)_(?:PX|H))\s*=\s*(\d+)\b/g)) {
        const value = Number(match[2])
        if (STEP_VALUES.has(value)) literals.push(`${path} ${match[1]} = ${value}`)
        if (value === 31) held.push(`${path} ${match[1]}`)
      }
    }
    expect(literals).toEqual([])
    expect(held.filter((item) => !HELD_TS.includes(item))).toEqual([])
  })

  it('표 종류마다 한 단계를 읽는다 — 단계 값을 바꾸면 그 단계 표가 함께 바뀐다(머리도 줄과 같은 단계)', () => {
    const steps: [string, string, keyof typeof TOKENS.rowSteps][] = [
      // 촘촘 — 산출 결과 월 표 · 표준 목표 주차 표(머리 = 줄).
      ['screens/calculation_result/calc.css', '.calc-mt th', 'compact'],
      ['screens/calculation_result/calc.css', '.calc-mt td', 'compact'],
      ['screens/standard_target_capa/standard_target.css', '.stc-week thead th', 'compact'],
      ['screens/standard_target_capa/standard_target.css', '.stc-week tbody td', 'compact'],
      // 보통 — 시나리오 관리 DB 등록 고르기 표 · Qual 월별 목표 편집 표(머리 = 줄).
      ['screens/scenario_management/scenario.css', '.smg-pick th', 'regular'],
      ['screens/scenario_management/scenario.css', '.smg-pick td', 'regular'],
      ['screens/required_shortening/shortening.css', '.qcalc-editor td', 'regular'],
      ['screens/required_shortening/shortening.css', '.qcalc-editor thead th', 'regular'],
      // 넉넉 — 설비 마스터 줄(머리는 두 줄 머리라 42 그대로 — 리드 L15) · 시나리오 관리 목록.
      ['screens/available_equipment_status/master.css', '.eq-grid-table.eqm-grid-table td', 'relaxed'],
      ['screens/scenario_management/scenario.css', '.smg-th', 'relaxed'],
      ['screens/scenario_management/scenario.css', '.smg-td', 'relaxed'],
    ]
    for (const [path, selector, step] of steps) expect([path, selector, rule(read(path), selector)['height']]).toEqual([path, selector, `var(--capa-row-step-${step})`])
    const master = read('screens/available_equipment_status/MasterGrid.tsx')
    expect(master).toMatch(/export const ROW_PX = TOKENS\.rowSteps\.relaxed\n/)
    expect(master).toMatch(/export const HEAD_PX = 42\n/)
    expect(read('screens/required_shortening/qual.tsx')).toMatch(/const RESULT_ROW_PX = TOKENS\.rowSteps\.regular\n/)
  })

  it('쓰는 곳 없는 .qcalc-table 은 줄 · 머리 높이 규칙에서 걷었다(.qcalc-editor 만 남음)', () => {
    const css = read('screens/required_shortening/shortening.css')
    const sized = rules(css).filter(([heads, body]) => /height/.test(body) && /\b(td|th)\b/.test(heads))
    expect(sized.length).toBeGreaterThan(0)
    expect(sized.filter(([heads]) => /\.qcalc-table/.test(heads))).toEqual([])
    expect(walk().filter((name) => /\.tsx?$/.test(name) && read(name).includes('qcalc-table'))).toEqual([])
  })

  it('쓰는 곳 없는 .qcalc-table 선택자는 필요 단축 서식 어디에도 남지 않는다 — 판정 · 마감 칸 칠과 붙박은 칸은 .qcalc-result · .qcalc-editor 몫', () => {
    const css = read('screens/required_shortening/shortening.css')
    expect(rules(css).filter(([heads]) => /\.qcalc-table\b/.test(heads))).toEqual([])
    expect(walk().filter((name) => read(name).includes('qcalc-table'))).toEqual([])
    for (const tone of ["td[data-tone='ok']", "td[data-tone='warn']", "td[data-tone='bad']", "td[data-deadline='past']", "td[data-deadline='due']"]) {
      const body = rule(css, `.qcalc-result ${tone}`)
      expect(body['background'] ?? body['color']).toBeTruthy()
    }
    expect(rule(css, '.qcalc-editor tbody th')['position']).toBe('sticky')
  })
})
