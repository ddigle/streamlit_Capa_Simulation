// Purpose: 시험 — 풍선 마크다운 풀기.
import { describe, expect, it } from 'vitest'
import { inline, parse } from './markdown.ts'

describe('풍선 마크다운 풀기', () => {
  it('굵게 · 코드는 표지로, 나머지는 글자로', () => {
    expect(inline('Static 은 **약속**입니다 `실행 관리`')).toEqual([
      { kind: 'text', text: 'Static 은 ' },
      { kind: 'strong', text: '약속' },
      { kind: 'text', text: '입니다 ' },
      { kind: 'code', text: '실행 관리' },
    ])
    expect(inline('<b>x</b>')).toEqual([{ kind: 'text', text: '<b>x</b>' }])
  })

  it('머리 · 문단 · 글머리표 · 표를 가른다', () => {
    const blocks = parse(
      [
        '첫 줄', '이어진 줄', '', '#### 두 상자', '', '- 하나', '  이어짐', '- 둘', '',
        '| 조건 | 뜻 |', '|---|---|', '| 시나리오 | 계산 대상 |', '', '끝',
      ].join('\n'),
    )
    expect(blocks.map((block) => block.kind)).toEqual(['paragraph', 'heading', 'list', 'table', 'paragraph'])
    expect(blocks[0]).toEqual({ kind: 'paragraph', inline: [{ kind: 'text', text: '첫 줄 이어진 줄' }] })
    expect(blocks[2]).toEqual({
      kind: 'list',
      items: [[{ kind: 'text', text: '하나 이어짐' }], [{ kind: 'text', text: '둘' }]],
    })
    const table = blocks[3]
    expect(table?.kind === 'table' && table.rows.length).toBe(1)
  })
})
