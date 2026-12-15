// Purpose: 시험 — HOME 「Capa LOB 현황」 제목 줄의 「요약 엑셀 만들기」 단추 아래 테두리가 그 아래 손잡이 줄(가로 손잡이 · 달 넘기기 단추)에 덮이지 않는다 — 제목 줄 → 손잡이 줄 틈을 CSS 값으로 셈한다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const folder = here.slice(0, here.lastIndexOf('/'))
const src = here.slice(0, here.lastIndexOf('/screens/'))
const home = fs.readFileSync(`${folder}/home.css`, 'utf8')
const overlay = fs.readFileSync(`${folder}/overlay.css`, 'utf8')
const shell = fs.readFileSync(`${src}/styles/shell.css`, 'utf8')
const skin = fs.readFileSync(`${src}/styles/skin-ix.css`, 'utf8')
const kit = JSON.parse(fs.readFileSync(`${src}/tokens/kit/ix.json`, 'utf8')) as { density: Record<'work' | 'view', Record<string, string>> }

/** 서버 덩이 home/layout(api/home_view.layout) 값 — 글줄 DASHBOARD_TITLE_LINE_PX · 손잡이 SCROLLBAR_HEIGHT_PX · 상자 gap DASHBOARD_PANEL_TITLE_GAP_PX. */
const SERVER = { title_line: 24, scrollbar: 10, panel_gap: 0 }

function rule(css: string, selector: string): string {
  const at = css.indexOf(`${selector} {`)
  expect(at).toBeGreaterThanOrEqual(0)
  return css.slice(at, css.indexOf('}', at))
}

function px(body: string, name: string): number {
  const found = new RegExp(`(?:^|[\\s;{])${name}:\\s*([0-9.]+)px;`).exec(body)
  expect(found).not.toBeNull()
  return Number(found?.[1])
}

/** 단추 높이 — 낱값이면 그 값 하나, 작은 단추 높이 이름이면 틀 값(shell.css)과 iX 값(skin-ix.css 가 잇는 이 화면 밀도의 --t-control-h-sm) 둘(보드 NB-IX-HEIGHT 가). */
function heights(body: string): number[] {
  const value = /(?:^|[\s;{])height:\s*([^;]+);/.exec(body)?.[1]?.trim() ?? ''
  if (/^[0-9.]+px$/.test(value)) return [Number.parseFloat(value)]
  expect(value).toBe('var(--capa-control-h-sm)')
  expect(skin).toContain('--capa-control-h-sm: var(--t-control-h-sm);')
  const frame = px(rule(shell, ':root'), '--capa-control-h-sm')
  const ix = Number.parseFloat(kit.density.view['--t-control-h-sm'] ?? 'NaN')
  expect(ix).toBeGreaterThan(0)
  return [frame, ix]
}

describe('HOME 「Capa LOB 현황」 제목 줄 → 손잡이 줄 틈', () => {
  it('요약 엑셀 단추 아래 끝이 손잡이와 그 위로 삐져나온 달 넘기기 단추보다 위에 선다 — 틈은 간격 계단 토큰', () => {
    const gapRule = rule(home, '.capa-home-panel > .capa-home-title-row')
    const token = /margin-bottom:\s*var\((--t-[a-z-]+)(?:,\s*([0-9.]+)px)?\);/.exec(gapRule)
    expect(token).not.toBeNull()
    const name = token?.[1] ?? ''
    // HOME 은 「한 단계 덜」(view) 밀도 — 그 칸에서 풀리는 값과 토큰이 없을 때 물러서는 값이 같다.
    const gap = Number.parseFloat(kit.density.view[name] ?? 'NaN')
    expect(gap).toBe(Number(token?.[2]))
    expect([2, 4, 8, 12, 16, 24, 32, 48]).toContain(gap)

    // 제목 줄 위끝을 0 으로 — 단추는 글줄 가운데(align-items: center), 달 넘기기 단추는 손잡이 줄 가운데(top 50% · translateY(-50%)).
    expect(rule(home, '.capa-home-title-row')).toContain('align-items: center;')
    const step = rule(overlay, '.capa-home-month-step')
    expect(step).toContain('top: 50%;')
    expect(step).toContain('transform: translateY(-50%);')
    const buttons = heights(rule(home, '.capa-home-sheet'))
    const keys = px(step, 'height')
    const barTop = SERVER.title_line + gap + SERVER.panel_gap
    const keysTop = barTop + SERVER.scrollbar / 2 - keys / 2
    // 지금 값: 단추 아래 틀 26 · iX 24 · 달 넘기기 위 28 · 손잡이 위 32 — 두 테마 모두 단추 아래 테두리보다 아래.
    for (const button of buttons) {
      const buttonBottom = SERVER.title_line / 2 + button / 2
      expect(keysTop - buttonBottom).toBeGreaterThan(0)
      expect(barTop - buttonBottom).toBeGreaterThan(0)
    }
  })

  it('틈은 제목 줄 하나에만 — 라벨 칸 안 구획 제목 띠(위에 손잡이 없음)는 높이 · 여백 그대로', () => {
    expect(home).not.toMatch(/\.capa-home-title-row\[data-band\][^{]*\{[^}]*margin-bottom/)
    expect(home).not.toMatch(/(?:^|\n)\.capa-home-title-row\s*\{[^}]*margin/)
  })
})
