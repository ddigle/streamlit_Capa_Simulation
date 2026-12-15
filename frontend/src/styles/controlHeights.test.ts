// Purpose: 화면 고유 단추 · 칸 높이는 단추 높이 단계 이름(보통 --st-min-element-height · 작은 --capa-control-h-sm · 큰 --capa-control-h-lg — 틀 35 · 28 · 40, iX 32 · 24 · 40)을 읽고 같은 줄 이웃 단추와 한 높이 · 한 세로 가운데에 선다(보드 NB-IX-HEIGHT 가 · UI-CON-07).
// 낱값 높이 28 · 30 · 34 · 35 · 36 · 38 · 40px(2rem · 2.5rem)은 단추 · 칸이 아닌 자리(탭 · 제목 줄 · 표 머리 · 띄움 · 얼굴 그림 · 겹친 칸의 안쪽 조각 · 표 안 칸 ·
// 메뉴 항목 줄 · 달력 칸 · 차례 판 · 값 띠 · 글 줄)에만 남는다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as {
  readFileSync(path: string, encoding: 'utf8'): string
  readdirSync(path: string, options: { recursive: true }): string[]
}
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/styles/'))

/** 단추 · 칸이 아니라 낱값 높이가 남는 자리 — 선택자 : 까닭. */
const NOT_CONTROLS: Record<string, string> = {
  '.calc-tab': '산출 결과 안쪽 탭 줄(탭 높이)',
  '.capa-st-tab': '생산 계획 안쪽 탭 줄(탭 높이)',
  '.calc-heading': '산출 결과 표 제목 줄(제목 줄 높이)',
  '.stc-heading-row': '표준 목표 표 제목 줄(제목 줄 높이)',
  '.capa-home-summary > summary': 'HOME 「Capa 요약」 펼침 제목 줄',
  '.st-widgets .st-dataframe th': 'Space 층 목록 표 머리(표 단계 — UI-CON-07 예외)',
  '.qcalc-clearance': '필요 단축 표 도구 막대 띄움(빈 자리)',
  '.capa-voc-avatar': 'VOC 글쓴이 얼굴 그림',
  '.smg-upload-icon': '시나리오 DB 등록 올림 그림(누르지 않음)',
  '.smg-edit-input': '시나리오 목록 표 안 칸 고침(표 줄 높이 몫 — UI-CON-07 예외)',
  '.cs-multi-input': '제약 시뮬레이션 여럿 고르기 상자 안 글 칸(바깥 상자가 보통 높이)',
  '.stc-multi-open': '표준 목표 여럿 고르기 상자 안 여는 칸(바깥 상자가 높이)',
  '.hs-chip-add': 'HOME 설정 여럿 고르기 상자 안 글 칸(바깥 상자가 큰 높이)',
  '.eql-search input': '가용설비 불러오기 찾기 칸 안 글 칸(바깥 찾기 칸 42 가 높이)',
  '.eql-option': '가용설비 불러오기 찾기 목록 항목 줄(메뉴 항목)',
  '.calc-download-item': '산출 결과 「내려받기 ▾」 메뉴 항목 줄',
  '.capa-date-day': '기간 고르기 달력 날 칸(여섯 줄 늘 같은 달력 칸)',
  '.capa-rail-head': '옆 차례 판 머리 줄',
  '.capa-rail-item': '옆 차례 판 항목 줄(차례 줄)',
  '.capa-band-item': '값 띠 칸(조작 원소 아님)',
  '.shk-cum': '필요 단축 누적 값 글 줄(조작 원소 아님)',
}

function literalHeights(): string[] {
  const found: string[] = []
  for (const name of fs.readdirSync(src, { recursive: true }).map((item) => String(item).replace(/\\/g, '/'))) {
    if (!name.endsWith('.css') || name.startsWith('dev/') || name.startsWith('tokens/gen/') || name.startsWith('grid/demo/')) continue
    const text = fs.readFileSync(`${src}/${name}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
    for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
      if (!/(^|[;\s])(min-)?height:\s*(28px|30px|34px|35px|36px|38px|40px|2\.5rem|2rem)\s*(;|$)/.test(match[2] ?? '')) continue
      found.push(...(match[1] ?? '').split(',').map((part) => part.trim().replace(/\s+/g, ' ')))
    }
  }
  return found
}

/** 선택자 하나만 머리로 든 규칙들의 선언(뒤 규칙이 앞을 덮음 · 주석과 @media 덩이는 걷음). */
function declarations(css: string, selector: string): Record<string, string> {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, '').replace(/@media[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}/g, '')
  const out: Record<string, string> = {}
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim().replace(/\s+/g, ' ')).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

describe('화면 고유 단추 · 칸 높이(UI-CON-07)', () => {
  it('낱값 28 · 30 · 34 · 35 · 36 · 38 · 40 높이는 단추 · 칸이 아닌 자리에만 남는다 — 단추 · 칸은 단계 이름을 읽는다', () => {
    expect([...new Set(literalHeights())].sort()).toEqual(Object.keys(NOT_CONTROLS).sort())
  })

  it('설비 마스터 띄운 판(값 넣기 · 일정 밀기) 고르기 상자 · 칸은 보통 이름 — 같은 줄 띠 단추(32)와 한 높이, 판 안 칸만 덮는 규칙이 없다', () => {
    const master = fs.readFileSync(`${src}/screens/available_equipment_status/master.css`, 'utf8')
    expect(declarations(master, '.eqm-pop-panel select')['min-height']).toBe('var(--st-min-element-height)')
    expect(declarations(master, '.eqm-input')['min-height']).toBe('var(--st-min-element-height)')
    expect(declarations(master, '.eqm-pop-panel .eqm-input')).toEqual({})
    expect(declarations(master, '.eqm-band .capa-button.capa-button-small')['height']).toBe('32px')
  })

  it('불러오기 줄 「엑셀·CSV」 여는 단추는 찾기 칸 줄 가운데 — 위 틈이 찾기 칸 높이에서 여는 단추 높이(보통)를 뺀 반이다', () => {
    const loader = fs.readFileSync(`${src}/screens/available_equipment_status/loader.css`, 'utf8')
    const search = declarations(loader, '.eql-search')['height']
    expect(search).toBe('42px')
    expect(declarations(loader, '.eql-tools > .stl-popover > .stl-button')['height']).toBe('var(--st-min-element-height)')
    expect(declarations(loader, '.eql-tools')['top']).toBe(`calc((${search} - var(--st-min-element-height)) / 2)`)
  })

  it('단계 이름의 틀 값은 보통 2.5rem · 작은 28px · 큰 40px 이다 — iX 테마 층이 32 · 24 · 40 으로 잇는다', () => {
    expect(/--st-min-element-height:\s*([^;]+);/.exec(fs.readFileSync(`${src}/tokens/gen/tokens.css`, 'utf8'))?.[1]?.trim()).toBe('2.5rem')
    const shell = fs.readFileSync(`${src}/styles/shell.css`, 'utf8')
    expect(/--capa-control-h-sm:\s*([^;]+);/.exec(shell)?.[1]?.trim()).toBe('28px')
    expect(/--capa-control-h-lg:\s*([^;]+);/.exec(shell)?.[1]?.trim()).toBe('40px')
    const skin = fs.readFileSync(`${src}/styles/skin-ix.css`, 'utf8')
    expect(skin).toContain('--st-min-element-height: var(--t-control-h);')
    expect(skin).toContain('--capa-control-h-sm: var(--t-control-h-sm);')
    expect(skin).toContain('--capa-control-h-lg: var(--t-control-h-lg);')
  })
})
