// Purpose: 시험 — HOME 오른쪽 차례(D3-Q4 가 home same — 사용자 명시 답): Capa LOB 현황 · 계획 세부수량 · 주요공정 확보율 · 상세 B/N 공정 구획 제목 줄마다 한 줄(서버 구획 이름 그대로), 화면은 본문을 레일 틀로 감싼다.
import { describe, expect, it } from 'vitest'
import { homeRail } from './rail.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const INDEX = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/index.tsx`, 'utf8')

describe('HOME 오른쪽 차례', () => {
  it('구획 제목 줄마다 한 줄 — 고르개는 그 제목 줄', () => {
    const items = homeRail({ lob: 'Capa LOB 현황', plan_detail: '계획 세부수량', key_process: '주요공정 확보율', bottleneck: '상세 B/N 공정', bottleneck_mark: null })
    expect(items.map((item) => [item.label, item.target, item.section])).toEqual([
      ['Capa LOB 현황', '[data-key="lob_title_row"]', true],
      ['계획 세부수량', '[data-key="plan_detail_title_row"]', true],
      ['주요공정 확보율', '[data-key="key_process_title_row"]', true],
      ['상세 B/N 공정', '[data-key="bottleneck_title_row"]', true],
    ])
    expect(homeRail(undefined)).toEqual([])
  })

  it('화면은 본문을 레일 틀로 감싸고 머리 글은 「구획 n」 — 멈춘 회차는 줄이 없다', () => {
    expect(INDEX).toMatch(/<RailFrame[\s\S]*?name=\{SCREEN\}[\s\S]*?items=\{rail\}/)
    expect(INDEX).toContain('title={`구획 ${rail.length}`}')
    expect(INDEX).toContain('homeRail(!error && layout && axis ? sections : undefined)')
  })
})
