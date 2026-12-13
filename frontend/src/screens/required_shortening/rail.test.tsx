// Purpose: 시험 — 필요 단축 일정 오른쪽 차례(D3-Q4 가 rs same): 계획 · LOB 요약 머리 한 줄 + 공정 카드마다 한 줄(이름 · 부족 점 · 서버 값 「−N일」 · 「충족」), 진척 비교 회차는 진척 카드 이름(지연 점), 화면은 본문을 레일 틀로 감싼다.
import { describe, expect, it } from 'vitest'
import type { CardView } from './api.ts'
import type { ProgressCardView } from './progress.tsx'
import { shorteningRail } from './rail.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const INDEX = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/index.tsx`, 'utf8')

const UNITS = { axis: [], lines: [], today: null, rows: [], empty: null }
const card = (process: string, status: 'shortage' | 'secure', rail: string): CardView => ({
  process,
  name: `${process} 이름`,
  original: null,
  cutoff: 'Cut-off 7일',
  badge: { status, text: status === 'shortage' ? '최대 부족 1.00대 · 단축 1대 · 신규 0대' : '목표 충족' },
  rail,
  highlight: null,
  months: [],
  rows: [],
  units: UNITS,
  links: null,
})

describe('필요 단축 일정 오른쪽 차례', () => {
  it('계획 · LOB 요약 머리 + 공정 카드마다 이름 · 점 · 값(서버 글)', () => {
    const items = shorteningRail('계획 · LOB 요약', [card('DEMO "A"', 'shortage', '−27일'), card('DEMO B', 'secure', '충족')], undefined)
    expect(items.map((item) => [item.label, item.dot ?? null, item.value ?? null, item.section ?? false])).toEqual([
      ['계획 · LOB 요약', null, null, true],
      ['DEMO "A" 이름', 'shortage', '−27일', false],
      ['DEMO B 이름', 'secure', '충족', false],
    ])
    expect(items[0]?.target).toBe('[data-key="shk-lob"]')
    expect(items[1]?.target).toBe('.shk-card-slot[data-process="DEMO \\"A\\""]')
  })

  it('진척 비교 회차는 진척 카드 이름 — 지연이면 부족 점, 범위 밖 카드는 뺀다 · 요약이 없으면 머리 줄 없음', () => {
    const progress: ProgressCardView[] = [
      { process: 'P1', name: 'P1 이름', original: null, cutoff: null, units: { axis: [], lines: [], today: null, rows: [], empty: null }, outside: false, late: '지연 1대' },
      { process: 'P2', name: 'P2 이름', original: null, cutoff: null, units: { axis: [], lines: [], today: null, rows: [], empty: null }, outside: false },
    ] as ProgressCardView[]
    const items = shorteningRail(null, undefined, progress)
    expect(items.map((item) => [item.label, item.dot ?? null, item.value ?? null])).toEqual([
      ['P1 이름', 'shortage', null],
      ['P2 이름', null, null],
    ])
  })

  it('화면은 본문을 레일 틀로 감싸고 머리 글은 「공정 n」', () => {
    expect(INDEX).toMatch(/<RailFrame[\s\S]*?name=\{SCREEN\}[\s\S]*?items=\{rail\}/)
    expect(INDEX).toContain('title={`공정 ${rail.filter((item) => !item.section).length}`}')
  })
})
