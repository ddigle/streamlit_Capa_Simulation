// Purpose: 시험 — 새 색 기준 칸 읽기(`readLive` · `readLiveHead` · `readLegend` · `isLiveBasis`): 모르는 부호 · 글 아닌 값은 버리고 나머지는 그대로 싣는다.
import { describe, expect, it } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { isLiveBasis, LIVE_BASES, LIVE_CODES, readLegend, readLive, readLiveHead } from './live.ts'

describe('새 색 기준 칸 읽기', () => {
  it('새 기준 둘만 새 기준이고, 있던 기준 셋과 고르지 않은 값은 아니다', () => {
    expect(LIVE_BASES.map(isLiveBasis)).toEqual([true, true])
    expect(['공정구분', '투자Capa', '필요 단축', '', null, undefined].map(isLiveBasis)).toEqual([false, false, false, false, false, false])
  })

  it('판정 칸은 부호 · 이름 · 짧은 글 · 빗금 · 들여다볼 쪽 · 줄을 그대로 싣는다', () => {
    const raw = { code: 'low2', name: '−14% · 들여다볼 설비', text: '−14%', hatch: true, watch: 'low', lines: [['무리와의 차이', '−14.2%'], ['실적 있는 날', '28일']] }
    expect(readLive(raw)).toEqual(raw)
    for (const code of LIVE_CODES) expect(readLive({ code, name: '이름', lines: [] })).toEqual({ code, name: '이름', lines: [] })
  })

  it('모르는 부호 · 판정 없는 호기는 null 이고, 글 아닌 값은 그 칸만 버린다', () => {
    for (const raw of [undefined, null, 'run', 3, [], {}, { code: 'absent', name: '상태 없음' }, { code: 4 }]) expect(readLive(raw)).toBeNull()
    expect(readLive({ code: 'run', name: 7, text: '', hatch: 'yes', watch: 'left', lines: [['상태', '가동'], ['이어진 시간', 35], '줄', [1, '2'], ['혼자']] })).toEqual({
      code: 'run',
      name: '',
      lines: [['상태', '가동']],
    })
    expect(readLive({ code: 'run', name: '가동', lines: 'x' })?.lines).toEqual([])
  })

  it('줄은 여덟까지만 싣는다', () => {
    const lines = Array.from({ length: 11 }, (_, index) => [`이름 ${index}`, '값'])
    expect(readLive({ code: 'mid', name: '±3% 안', lines })?.lines).toEqual(lines.slice(0, 8))
  })

  it('도면 머리는 종류 둘만 받고, 표지가 없으면 빈 글이다(실제 원천)', () => {
    expect(readLiveHead({ kind: 'state', mark: '가상 데이터', notes: ['09:10 에 지은 값'] })).toEqual({ kind: 'state', mark: '가상 데이터', notes: ['09:10 에 지은 값'] })
    expect(readLiveHead({ kind: 'efficiency', notes: ['최근 4주', 3, ''] })).toEqual({ kind: 'efficiency', mark: '', notes: ['최근 4주'] })
    for (const raw of [undefined, null, 'state', {}, { kind: 'short', mark: '가상 데이터' }]) expect(readLiveHead(raw)).toBeNull()
  })

  it('범례는 칸 통째에서 이름 있는 칸만 싣고 꼴이 어긋나면 빈 목록이다', () => {
    const entry = { label: '상태 모름 2대', css: 'width:14px', inner: '', look: 'fill', fill: TOKENS.palettes.light.SURFACE, hatch: true }
    expect(readLegend({ entries: [entry, { label: '들여다볼 설비 3대', css: 'a', inner: '', look: 'watch', fill: '' }, { look: 'fill' }, null, 4], asOf: '기준' })).toEqual([
      entry,
      { label: '들여다볼 설비 3대', css: 'a', inner: '', look: 'watch', fill: '' },
    ])
    expect(readLegend({ entries: [{ label: '고장 1대', fill: 3, hatch: 'x' }] })).toEqual([{ label: '고장 1대', css: '', inner: '', look: '', fill: '' }])
    for (const raw of [undefined, null, [], [entry], { entries: 'x' }]) expect(readLegend(raw)).toEqual([])
  })
})
