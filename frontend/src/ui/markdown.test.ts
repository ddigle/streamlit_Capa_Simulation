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

  it('역빗금으로 막은 구두점은 글자 그대로 — 굵게 표지로 읽지 않고 역빗금은 걷는다(코드 칸 안은 역빗금째)', () => {
    // 지금 앱 literal_markdown 이 막아 보낸 이름(「가정*R6*B」 · 「Die-Attach」) — 지금 Streamlit 풍선은 역빗금 없이 글자만.
    expect(inline('공정: 가정\\*R6\\*B, Die\\-Attach')).toEqual([{ kind: 'text', text: '공정: 가정*R6*B, Die-Attach' }])
    expect(inline('\\*\\*안 굵게\\*\\* **굵게 \\* 별**')).toEqual([
      { kind: 'text', text: '**안 굵게** ' },
      { kind: 'strong', text: '굵게 * 별' },
    ])
    expect(inline('`a\\*b` 역빗금\\\\')).toEqual([
      { kind: 'code', text: 'a\\*b' },
      { kind: 'text', text: ' 역빗금\\' },
    ])
    // 구두점이 아닌 글자 앞 역빗금은 글자 그대로.
    expect(inline('C:\\폴더')).toEqual([{ kind: 'text', text: 'C:\\폴더' }])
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
