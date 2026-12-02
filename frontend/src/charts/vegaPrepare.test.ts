// Purpose: 시험 — Altair 그림 명세 손질(지금 Streamlit 브라우저 쪽과 같은 차례).
import { describe, expect, it } from 'vitest'
import { mergeConfig, prepareVegaSpec, vegaHeight } from './vegaPrepare.ts'
import type { VegaPayload } from './vegaTypes.ts'

function payload(spec: Record<string, unknown>, config: Record<string, unknown> = {}): VegaPayload {
  return {
    spec,
    datasets: { abc: [{ 주: 'W45', 대수: 1 }] },
    config,
    chart: { schema: 'capa-vega/1', theme: 'light', embed: { ast: true }, padding_bottom: 20 },
  }
}

describe('Altair 그림 명세 손질(지금 Streamlit 브라우저 쪽과 같은 차례)', () => {
  it('폭 맞춤이면 그림 칸 폭을 넣고, 아래 여백이 없으면 20 을 넣는다', () => {
    const spec = prepareVegaSpec(payload({ data: { name: 'abc' }, height: 300, mark: { type: 'bar' } }), 900)
    expect(spec.width).toBe(900)
    expect(spec.height).toBe(300)
    expect(spec.padding).toEqual({ bottom: 20 })
  })

  it('폭을 아직 모르면(0) 폭을 넣지 않고, 0 이하 폭 · 높이는 지운다', () => {
    const spec = prepareVegaSpec(payload({ width: 0, height: -1 }), 0)
    expect('width' in spec).toBe(false)
    expect('height' in spec).toBe(false)
  })

  it('있는 아래 여백 · 다른 여백은 그대로 둔다', () => {
    expect(prepareVegaSpec(payload({ padding: { bottom: 4, left: 2 } }), 500).padding).toEqual({ bottom: 4, left: 2 })
    expect(prepareVegaSpec(payload({ padding: { top: 3 } }), 500).padding).toEqual({ top: 3, bottom: 20 })
  })

  it('테마 설정을 명세 설정 밑에 깔고(명세가 이긴다) 배열은 통째로 바꾼다', () => {
    const theme = { background: 'bg', axis: { labelColor: 'gray', gridColor: 'line' }, range: { category: ['a', 'b', 'c'] } }
    const spec = prepareVegaSpec(payload({ config: { axis: { gridColor: 'mine' }, range: { category: ['z'] } } }, theme), 400)
    expect(spec.config).toEqual({ background: 'bg', axis: { labelColor: 'gray', gridColor: 'mine' }, range: { category: ['z'] } })
    // 서버 덩이는 건드리지 않는다(다시 그릴 때 같은 입력).
    expect(mergeConfig(theme, undefined)).toEqual(theme)
  })

  it('제목 글은 객체가 되고 길이 한도는 칸 폭 - 40, 세로로 쌓은 단순 그림은 칸마다 폭을 받는다', () => {
    const spec = prepareVegaSpec(payload({ title: '제목', vconcat: [{ mark: 'bar' }, { hconcat: [] }] }), 300)
    expect(spec.title).toEqual({ text: '제목', limit: 260 })
    expect(spec.vconcat).toEqual([{ mark: 'bar', width: 300 }, { hconcat: [] }])
  })

  it('자료를 명세 안에 실은 덩이는 거절한다(자료는 이름마다 따로 넣는다)', () => {
    expect(() => prepareVegaSpec(payload({ datasets: { abc: [] } }), 300)).toThrow('자료는 명세 밖')
  })

  it('그리기 전 자리 높이는 명세 높이다', () => {
    expect(vegaHeight(payload({ height: 300 }))).toBe(300)
    expect(vegaHeight(payload({}))).toBeUndefined()
    expect(vegaHeight(null)).toBeUndefined()
  })
})
