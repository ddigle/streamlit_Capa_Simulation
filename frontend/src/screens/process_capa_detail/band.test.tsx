// Purpose: 시험 — 공정 Capa 상세 지표 넷은 한 줄 값 띠(D3-Q5 줄 1 다 · UI-LAY-13 · UI-TXT-04): 이름 · 값 · 판정 낱말 · (최저 확보율 그 달 알약), 회색 줄 · 비교 셋 · 설명은 ⓘ 풍선(서버 글 그대로), 옛 KPI 카드는 서지 않는다.
import { describe, expect, it } from 'vitest'
import type { KpiItem } from './api.ts'
import { kpiBandItem } from './band.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const INDEX = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/index.tsx`, 'utf8')

const LOWEST: KpiItem = {
  label: '최저 확보율',
  value: '76.0%',
  tone: 'critical',
  note: '28.05',
  help: null,
  verdict: { text: '부족', tone: 'shortage' },
  compare: [
    { label: '앞 달 대비', value: '−12.0%', mark: '▼', tone: 'increase' },
    { label: '확보 기준 대비', value: '−34.0%' },
  ],
  spark: { points: [[0, 0.5], [1, 0.2]], goal: 0.3, alt: '26.11–28.12 달별 확보율 꺾은선' },
}

describe('공정 Capa 상세 값 띠', () => {
  it('최저 확보율 — 판정 낱말 · 그 달 알약, 비교 셋은 ⓘ 글머리표', () => {
    const item = kpiBandItem(LOWEST)
    expect(item).toMatchObject({ label: '최저 확보율', value: '76.0%', tone: 'critical', verdict: { text: '부족', tone: 'shortage' }, chip: '28.05' })
    expect(item.help).toBe('- 앞 달 대비 ▼ −12.0%\n- 확보 기준 대비 −34.0%')
  })

  it('다른 칸 — 회색 줄 · 설명은 ⓘ, 알약 없음', () => {
    const item = kpiBandItem({ label: '확보 기준 미달', value: '3개월', tone: 'attention', note: '월 최대 −3대', help: '판정이 확보가 아닌 달 수입니다.' })
    expect(item).toMatchObject({ label: '확보 기준 미달', value: '3개월', tone: 'attention', chip: null })
    expect(item.help).toBe('월 최대 −3대\n\n판정이 확보가 아닌 달 수입니다.')
    expect(kpiBandItem({ label: '대책', value: '목표 충족', tone: 'neutral', note: null, help: null }).help).toBeNull()
  })

  it('화면은 지표 넷을 값 띠 하나로 — 옛 KPI 카드 줄은 서지 않는다', () => {
    expect(INDEX).toMatch(/<ValueBand[\s\S]*?dataKey="process_detail_kpis"/)
    expect(INDEX).not.toContain('KpiCard')
    expect(INDEX).not.toContain('capa-metric-row pcd-kpis')
  })

  it('접힌 산출 근거 펴기 단추는 값 띠 오른쪽 끝 자리에 선다', () => {
    expect(INDEX).toContain('actions={<span ref={setRailSlot} className="pcd-side-slot" />}')
    expect(INDEX).toMatch(/<SidePane[\s\S]*?railSlot=\{railSlot\}/)
  })
})
