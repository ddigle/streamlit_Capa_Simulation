// Purpose: 기준 정보 화면 칸은 편집 표 보기에서 아래 여백을 두지 않는다(STEP 구성 보기는 그대로) — 편집 표가 창 아래 끝까지 맞춘 높이(EditGrid fitHeight)라 화면 칸 아래 여백을 더하면 칸이 넘쳐 표 밖 휠에 화면이 들썩인다(보드 D7-NEXT 결함 — 두 앱 장면 20px).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/screens/'))

function rule(file: string, selector: string): string {
  const text = fs.readFileSync(`${src}/${file}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if ((match[1] ?? '').trim() === selector) return (match[2] ?? '').replace(/\s+/g, ' ').trim()
  }
  return ''
}

describe('기준 정보 화면 칸 아래 여백', () => {
  it('공용 화면 칸 아래 여백(40px)을 기준 정보 편집 표 보기에서만 걷는다(STEP 구성 보기는 그대로) — 표 아래 틈은 맞춘 높이(FIT_BOTTOM_GAP)가 쥔다', () => {
    expect(rule('styles/shell.css', '.capa-screen')).toContain('padding: 1rem 1.25rem 40px;')
    expect(rule('screens/reference_data/reference.css', '.capa-screen:has(.capa-reference):not(:has(.capa-reference-steps))')).toBe('padding-bottom: 0;')
    // 기준 정보 화면 칸 전체에 걸지 않는다 — 맞춘 높이 표가 없는 「STEP 구성」 보기는 낮은 창에서 끝까지 굴렸을 때 아래 여백(40px)이 남는다.
    expect(rule('screens/reference_data/reference.css', '.capa-screen:has(.capa-reference)')).toBe('')
    // 걷는 칸을 가르는 표지는 기준 정보 화면 뿌리(.capa-reference) · STEP 구성 보기(.capa-reference-steps) — 맞춘 높이를 쓰는 다른
    // 화면(생산 계획 편집 표) 칸은 그대로다.
    const screen = fs.readFileSync(`${src}/screens/reference_data/index.tsx`, 'utf8')
    expect(screen).toContain('className="capa-reference"')
    expect(screen).toContain('className="capa-reference-steps"')
  })
})
