// Purpose: Guide 글 나무 그리기 — 서버가 원문 마크다운을 푼 나무(api/guide_text — 지금 st.markdown 과 같은 풀이)를 정해 둔 태그로만 그린다.
// 글자는 텍스트 마디로만 넣는다(innerHTML 없음). 넓은 표는 제 상자 안에서 가로로 민다(지금 page_guide 의 표 칸 — 390px 창).
import { createElement, type ReactNode } from 'react'
import type { GuideNode } from '../api/queries.ts'

// 서버 나무의 태그(guide_text.TAGS)와 같다 — tests/test_web_guide_text.py 가 맞댄다.
export const GUIDE_TAGS = new Set(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'ul', 'ol', 'li', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'strong', 'em', 'del', 'code', 'pre'])

function draw(node: GuideNode, key: number): ReactNode {
  if (typeof node === 'string') return node
  if (!GUIDE_TAGS.has(node.tag)) return null
  const props: Record<string, unknown> = { key }
  if (node.tag === 'ol' && node.start !== undefined) props.start = node.start
  if (node.tag === 'th') props.scope = 'col'
  if ((node.tag === 'th' || node.tag === 'td') && node.align) props.style = { textAlign: node.align }
  const element = createElement(node.tag, props, ...node.children.map(draw))
  return node.tag === 'table' ? (
    <div key={key} className="capa-markdown-table">
      {element}
    </div>
  ) : (
    element
  )
}

export function GuideTree(props: { blocks: readonly GuideNode[] }) {
  return <div className="capa-markdown capa-guide">{props.blocks.map(draw)}</div>
}
