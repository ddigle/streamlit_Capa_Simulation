// Purpose: 시험 — 그림 창구 받기.
import { describe, expect, it } from 'vitest'
import { figureBlock, figureKey, figureSearch } from './useFigure.ts'

describe('그림 창구 받기', () => {
  it('질의에 테마를 싣고 빈 값은 빼며 여러 값은 되풀이한다', () => {
    expect(figureSearch({ source: '', from: '202601', process: ['A', 'B'], to: undefined }, 'dark')).toBe(
      'from=202601&process=A&process=B&theme=dark',
    )
  })

  it('쿼리 키에 테마가 들어 테마마다 다른 칸이다', () => {
    expect(figureKey('/figures/x', {}, 'light')).not.toEqual(figureKey('/figures/x', {}, 'dark'))
  })

  it('그림 꼴만 덩이로 꺼낸다', () => {
    const figure = { data: [], layout: {}, config: {}, chart: { schema: 's', theme: 'light', traces: [], click: null } }
    const bundle = { blocks: { a: figure, b: { items: ['빈 글'] } }, meta: {} }
    expect(figureBlock(bundle, 'a')).toBe(figure)
    expect(figureBlock(bundle, 'b')).toBeNull()
    expect(figureBlock(undefined, 'a')).toBeNull()
  })
})
