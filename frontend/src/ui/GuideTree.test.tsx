// Purpose: Guide 글 나무 그리기 시험 — 서버 나무를 정해 둔 태그로만 그리고, 모르는 태그 · 글 속 꺾쇠는 태그가 되지 않는다.
import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { GuideNode } from '../api/queries.ts'
import { GuideTree } from './GuideTree.tsx'

describe('Guide 글 나무', () => {
  it('겹친 목록 · 번호 목록 시작 · 표 정렬을 그대로 그린다', () => {
    const blocks: GuideNode[] = [
      { tag: 'h5', children: ['머리'] },
      { tag: 'ul', children: [{ tag: 'li', children: ['위', { tag: 'ul', children: [{ tag: 'li', children: [{ tag: 'strong', children: ['안'] }] }] }] }] },
      { tag: 'ol', start: 3, children: [{ tag: 'li', children: ['셋'] }] },
      {
        tag: 'table',
        children: [
          { tag: 'thead', children: [{ tag: 'tr', children: [{ tag: 'th', align: 'right', children: ['값'] }] }] },
          { tag: 'tbody', children: [{ tag: 'tr', children: [{ tag: 'td', align: 'right', children: [{ tag: 'code', children: ['1'] }] }] }] },
        ],
      },
    ]
    const { container } = render(<GuideTree blocks={blocks} />)
    expect(container.querySelector('h5')?.textContent).toBe('머리')
    expect(container.querySelector('ul ul li strong')?.textContent).toBe('안')
    expect(container.querySelector('ol')?.getAttribute('start')).toBe('3')
    expect(container.querySelector('.capa-markdown-table > table th')?.getAttribute('scope')).toBe('col')
    expect((container.querySelector('td') as HTMLElement).style.textAlign).toBe('right')
  })

  it('모르는 태그는 버리고 글 속 꺾쇠는 글자로 남는다', () => {
    const blocks = [{ tag: 'script', children: ['x'] }, { tag: 'p', children: ['<b>굵게</b>'] }] as unknown as GuideNode[]
    const { container } = render(<GuideTree blocks={blocks} />)
    expect(container.querySelector('script')).toBeNull()
    expect(container.querySelector('b')).toBeNull()
    expect(container.querySelector('p')?.textContent).toBe('<b>굵게</b>')
  })
})
