// Purpose: 생산 계획 창구 주소 — 편집본 번호 · 환산 조건 · 조회기간이 질의에 그대로 실리고 기본값(상세 · EDP 꺼짐)은 싣지 않는다.
import { describe, expect, it } from 'vitest'
import { conversionQuery, csvHref, gridStamp, PLAN, TABLE_PATH, templateHref, YIELD } from './api.ts'

describe('load_conversion api', () => {
  it('builds the conversion query from the workspace, choice and period', () => {
    const query = new URLSearchParams(conversionQuery('w1', [202611, 202812], { basis: 'Wafer', aggregation: 'home', detail: true, edp: false }, 'dark'))
    expect(query.get('source')).toBe('draft:w1')
    expect(query.get('basis')).toBe('Wafer')
    expect(query.get('aggregation')).toBe('home')
    expect(query.get('detail')).toBe('1')
    expect(query.has('edp')).toBe(false)
    expect(query.get('from')).toBe('202611')
    expect(query.get('to')).toBe('202812')
    expect(query.get('theme')).toBe('dark')
  })

  it('leaves the period to the server when the app has none yet', () => {
    const query = new URLSearchParams(conversionQuery('w1', null, { basis: 'PKG', aggregation: 'total', detail: false, edp: false }))
    expect(query.has('from')).toBe(false)
    expect(query.has('theme')).toBe(false)
  })

  it('points the downloads at the server routes', () => {
    expect(csvHref('conversion.csv', 'w1', null, { basis: 'PKG', aggregation: 'total', detail: false, edp: false })).toMatch(
      /^\/api\/v1\/views\/load-conversion\/conversion\.csv\?source=draft%3Aw1/,
    )
    expect(templateHref('w1', PLAN, [202601, 202612])).toBe('/api/v1/plan/workspaces/w1/paste/pkg/template.csv?from=202601&to=202612')
    expect(TABLE_PATH[YIELD]).toBe('yield')
  })

  it('reopens the grid when the shared display order changes, like the next run of the page', () => {
    const ws = { ws: 'w1', epoch: 2, order_digest: 'o1' }
    expect(gridStamp(ws, [202611, 202812])).toBe(gridStamp({ ...ws }, [202611, 202812]))
    expect(gridStamp({ ...ws, order_digest: 'o2' }, [202611, 202812])).not.toBe(gridStamp(ws, [202611, 202812]))
    expect(gridStamp({ ...ws, epoch: 3 }, [202611, 202812])).not.toBe(gridStamp(ws, [202611, 202812]))
    expect(gridStamp(ws, null)).not.toBe(gridStamp(ws, [202611, 202812]))
  })
})
