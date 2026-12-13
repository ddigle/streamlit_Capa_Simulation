// Purpose: 시험 — Static Capa 현황 요약 오른쪽 차례(D3-Q4 가 static same — 사용자 명시 답): 두 결과 상자(경고 기준 미달 · 확보 기준 추가 확보)마다 한 줄 — 상자 제목 · 첫 지표 값(서버 글 그대로), 화면은 본문을 레일 틀로 감싼다.
import { describe, expect, it } from 'vitest'
import type { ViewData } from '../../api/queries.ts'
import { staticRail } from './rail.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const INDEX = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/index.tsx`, 'utf8')

const data = {
  meta: {},
  blocks: {
    'static_capa/warning.heading': { icon: 'priority_high', text: '경고 기준 미달', badge: { text: '집중 관리', color: 'red' } },
    'static_capa/warning.metrics': { items: [{ label: '미달 공정·월', value: '9건' }] },
    'static_capa/secure.heading': { icon: 'trending_up', text: '확보 기준 추가 확보', badge: { text: '계획 관리', color: 'orange' } },
    'static_capa/secure.metrics': { items: [] },
  },
} as unknown as ViewData

describe('Static Capa 현황 요약 오른쪽 차례', () => {
  it('결과 상자마다 제목 · 첫 지표 값 — 고르개는 그 상자', () => {
    const items = staticRail(data)
    expect(items.map((item) => [item.label, item.value ?? null, item.target])).toEqual([
      ['경고 기준 미달', '9건', '[data-key="static_capa_warning"]'],
      ['확보 기준 추가 확보', null, '[data-key="static_capa_secure"]'],
    ])
    expect(staticRail(undefined)).toEqual([])
  })

  it('화면은 본문을 레일 틀로 감싸고 머리 글은 「구획 n」', () => {
    expect(INDEX).toMatch(/<RailFrame[\s\S]*?name=\{SCREEN\}[\s\S]*?items=\{rail\}/)
    expect(INDEX).toContain('title={`구획 ${rail.length}`}')
  })
})
