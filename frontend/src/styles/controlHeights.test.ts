// Purpose: 화면 고유 단추 · 칸 높이는 단추 높이 단계 이름(보통 --st-min-element-height · 작은 --capa-control-h-sm — 틀 35 · 28, iX 32 · 24)을 읽는다(보드 NB-IX-HEIGHT 가 · UI-CON-07).
// 낱값 높이 35px · 2.5rem · 28px · 2rem 은 단추 · 칸이 아닌 자리(탭 · 제목 줄 · 표 머리 · 띄움 · 얼굴 그림 · 겹친 칸의 안쪽 조각 · 표 안 칸)에만 남는다.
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
}

function literalHeights(): string[] {
  const found: string[] = []
  for (const name of fs.readdirSync(src, { recursive: true }).map((item) => String(item).replace(/\\/g, '/'))) {
    if (!name.endsWith('.css') || name.startsWith('dev/') || name.startsWith('tokens/gen/') || name.startsWith('grid/demo/')) continue
    const text = fs.readFileSync(`${src}/${name}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
    for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
      if (!/(^|[;\s])(min-)?height:\s*(35px|2\.5rem|28px|2rem)\s*(;|$)/.test(match[2] ?? '')) continue
      found.push(...(match[1] ?? '').split(',').map((part) => part.trim().replace(/\s+/g, ' ')))
    }
  }
  return found
}

describe('화면 고유 단추 · 칸 높이(UI-CON-07)', () => {
  it('낱값 35 · 28 높이는 단추 · 칸이 아닌 자리에만 남는다 — 단추 · 칸은 단계 이름을 읽는다', () => {
    expect([...new Set(literalHeights())].sort()).toEqual(Object.keys(NOT_CONTROLS).sort())
  })

  it('단계 이름의 틀 값은 지금 앱 높이(보통 2.5rem · 작은 28px)다 — iX 테마 층이 32 · 24 로 잇는다', () => {
    expect(/--st-min-element-height:\s*([^;]+);/.exec(fs.readFileSync(`${src}/tokens/gen/tokens.css`, 'utf8'))?.[1]?.trim()).toBe('2.5rem')
    expect(/--capa-control-h-sm:\s*([^;]+);/.exec(fs.readFileSync(`${src}/styles/shell.css`, 'utf8'))?.[1]?.trim()).toBe('28px')
    const skin = fs.readFileSync(`${src}/styles/skin-ix.css`, 'utf8')
    expect(skin).toContain('--st-min-element-height: var(--t-control-h);')
    expect(skin).toContain('--capa-control-h-sm: var(--t-control-h-sm);')
  })
})
