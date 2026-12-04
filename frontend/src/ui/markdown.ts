// Purpose: 풍선(help=) 글 풀기 — 서버가 준 짧은 마크다운의 꼴만.
// 머리(#…) · 문단 · 글머리표(- ) · 표(| … |) · 굵게(**) · 코드(`) · 역빗금 막음(\\*). Guide 는 서버가 푼 나무(GuideTree).
// HTML 을 짓지 않고 구조 값으로 풀어 React 가 글자로만 넣는다(사용자 글을 innerHTML 로 넣지 않는 규칙).

export type Inline = { kind: 'text' | 'strong' | 'code'; text: string }

export type Block =
  | { kind: 'heading'; level: number; inline: Inline[] }
  | { kind: 'paragraph'; inline: Inline[] }
  | { kind: 'list'; items: Inline[][] }
  | { kind: 'table'; head: Inline[][]; rows: Inline[][][] }

const INLINE = /(\*\*[^*]+\*\*|`[^`]+`)/g

/** 역빗금 막음(CommonMark — 역빗금 뒤 ASCII 구두점은 글자 그대로). 서버가 사람 이름을 마크다운 자리에 실을 때 지금 앱
 *  literal_markdown 처럼 구두점마다 역빗금을 붙여 보낸다(「Die\-Attach」 · 「가정\*R6\*B」) — 지금 Streamlit 풍선은 역빗금을 걷고
 *  글자만 보인다. 풀기 앞에 막은 글자를 사용 영역 글자(U+E000 + 코드)로 바꿔 굵게 · 코드 표지로 읽히지 않게 하고, 뒤에 되돌린다
 *  (코드 칸 안은 막음이 듣지 않아 역빗금째). */
const ESCAPED = /\\([!-/:-@[-`{-~])/g
const HELD = /[\uE000-\uE07F]/g
const hold = (text: string): string => text.replace(ESCAPED, (_, mark: string) => String.fromCharCode(0xe000 + mark.charCodeAt(0)))
const release = (text: string, code: boolean): string =>
  text.replace(HELD, (mark) => (code ? '\\' : '') + String.fromCharCode(mark.charCodeAt(0) - 0xe000))

export function inline(text: string): Inline[] {
  const out: Inline[] = []
  for (const part of hold(text).split(INLINE)) {
    if (!part) continue
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) out.push({ kind: 'strong', text: release(part.slice(2, -2), false) })
    else if (part.startsWith('`') && part.endsWith('`') && part.length > 2) out.push({ kind: 'code', text: release(part.slice(1, -1), true) })
    else out.push({ kind: 'text', text: release(part, false) })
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
