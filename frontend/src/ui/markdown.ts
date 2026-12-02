// Purpose: 풍선(help=) 글 풀기 — 서버가 준 짧은 마크다운의 꼴만.
// 머리(#…) · 문단 · 글머리표(- ) · 표(| … |) · 굵게(**) · 코드(`). Guide 는 서버가 푼 나무(GuideTree).
// HTML 을 짓지 않고 구조 값으로 풀어 React 가 글자로만 넣는다(사용자 글을 innerHTML 로 넣지 않는 규칙).

export type Inline = { kind: 'text' | 'strong' | 'code'; text: string }

export type Block =
  | { kind: 'heading'; level: number; inline: Inline[] }
  | { kind: 'paragraph'; inline: Inline[] }
  | { kind: 'list'; items: Inline[][] }
  | { kind: 'table'; head: Inline[][]; rows: Inline[][][] }

const INLINE = /(\*\*[^*]+\*\*|`[^`]+`)/g

export function inline(text: string): Inline[] {
  const out: Inline[] = []
  for (const part of text.split(INLINE)) {
    if (!part) continue
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) out.push({ kind: 'strong', text: part.slice(2, -2) })
    else if (part.startsWith('`') && part.endsWith('`') && part.length > 2) out.push({ kind: 'code', text: part.slice(1, -1) })
    else out.push({ kind: 'text', text: part })
  }
  return out
}

function cells(line: string): string[] {
  return line
    .trim()
    .replace(/^\||\|$/g, '')
    .split('|')
    .map((cell) => cell.trim())
}

export function parse(markdown: string): Block[] {
  const lines = markdown.replace(/\r\n/g, '\n').split('\n')
  const blocks: Block[] = []
  let paragraph: string[] = []
  let list: string[] | null = null
  const flush = () => {
    if (paragraph.length) blocks.push({ kind: 'paragraph', inline: inline(paragraph.join(' ')) })
    paragraph = []
    if (list) blocks.push({ kind: 'list', items: list.map(inline) })
    list = null
  }
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index] ?? ''
    const trimmed = line.trim()
    if (!trimmed) {
      flush()
      continue
    }
    const heading = /^(#{1,6})\s+(.*)$/.exec(trimmed)
    if (heading) {
      flush()
      blocks.push({ kind: 'heading', level: heading[1]?.length ?? 4, inline: inline(heading[2] ?? '') })
      continue
    }
    if (trimmed.startsWith('|') && /^\|?\s*:?-{3,}/.test((lines[index + 1] ?? '').trim())) {
      flush()
      const head = cells(trimmed).map(inline)
      const rows: Inline[][][] = []
      index += 2
      while (index < lines.length && (lines[index] ?? '').trim().startsWith('|')) {
        rows.push(cells(lines[index] ?? '').map(inline))
        index += 1
      }
      index -= 1
      blocks.push({ kind: 'table', head, rows })
      continue
    }
    if (/^[-*]\s+/.test(trimmed)) {
      if (paragraph.length) {
        blocks.push({ kind: 'paragraph', inline: inline(paragraph.join(' ')) })
        paragraph = []
      }
      list ??= []
      list.push(trimmed.replace(/^[-*]\s+/, ''))
      continue
    }
    if (list && /^\s{2,}/.test(line)) {
      list[list.length - 1] += ` ${trimmed}`
      continue
    }
    if (list) {
      blocks.push({ kind: 'list', items: list.map(inline) })
      list = null
    }
    paragraph.push(trimmed)
  }
  flush()
  return blocks
}
