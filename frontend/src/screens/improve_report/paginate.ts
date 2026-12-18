// Purpose: 개선 보고 쪽 나눔 — 잰 높이(px)로 A4 쪽에 칸을 나눈다. 카드 글은 줄 단위로 다음 쪽에 잇고, 목록 줄이 넘치면 「이어짐」 쪽을 더한다.
// 높이는 인쇄 문서에서 글꼴이 선 뒤 실제 칸을 잰 값을 받는다(재기 전 어림으로 나누지 않는다). 카드 글은 자르지 않는다 — 쪽을 넘으면
// 남은 줄을 다음 쪽 맨 위에 잇는다. 목록 줄은 높이가 고정된 한 줄(말줄임)이다. 쪽 본문은 위 · 좌우 5mm · 아래 1cm 띠(쪽 번호 · 프린터가
// 찍는 자리 — 레이아웃 인쇄 A4 `stamp` 와 같음)를 뺀 자리다.

/** A4 쪽 · 여백(mm) — 위 · 좌우는 레이아웃 인쇄 기본 여백, 아래는 레이아웃 인쇄 A4 `stamp`(print_fit.js)와 같은 1cm 띠. */
export const REPORT_PAGE_MM = { width: 210, height: 297, top: 5, side: 5, foot: 10 } as const

/** 쪽 본문 높이 = (height − top − foot) × pxPerMm. */
export function bodyHeightPx(pxPerMm: number): number {
  return (REPORT_PAGE_MM.height - REPORT_PAGE_MM.top - REPORT_PAGE_MM.foot) * pxPerMm
}

/** 나눌 칸 — 높이는 잰 px.
 *  - fixed: 머리 · 타일 · 막대 · 그림 줄 — 쪼개지 않는다. keep 이면 다음 칸의 첫 조각과 한 쪽에 둔다(목록 머리가 쪽 끝에 홀로 남지 않게).
 *  - row: 목록 한 줄(높이 고정 · 말줄임) — list 는 목록 이름(「이어짐」 표지).
 *  - card: 완료 카드 칸 — head(사진 · 제목 · 자리 줄) + 글 줄 lines 개(한 줄 높이 line) + foot(쓴 사람 줄 등). least 를 주면 첫 조각은 그
 *    높이보다 낮게 끊지 않는다(글 곁에 선 사진 칸 — 첫 조각이 사진 칸을 다 담게). */
export type Block =
  | { kind: 'fixed'; id: string; height: number; keep?: boolean }
  | { kind: 'row'; id: string; list: string; height: number }
  | { kind: 'card'; id: string; head: number; line: number; lines: number; foot: number; least?: number }
export type Section = { id: 'summary' | 'done' | 'lists'; blocks: readonly Block[] }
export type Piece =
  | { kind: 'fixed'; id: string; top: number; height: number }
  | { kind: 'row'; id: string; list: string; top: number; height: number }
  | { kind: 'card'; id: string; top: number; height: number; from: number; to: number; head: boolean; foot: boolean }
/** 쪽 — continues 는 앞 쪽에서 이어진 목록 이름(row) 또는 카드 id(card), overflow 는 한 쪽보다 큰 칸을 홀로 둔 쪽. */
export type Page = { section: Section['id']; pieces: Piece[]; continues: string | null; overflow: boolean }

/** 잰 높이의 끝수 차이 — 합이 본문 높이와 이만큼 안이면 든 것으로 본다. */
export const FIT_EPS = 1e-6

/** 높이 · 줄 수 — 유한하지 않거나 음수면 0(줄 수는 정수로 내림). */
function size(value: number): number {
  return Number.isFinite(value) && value > 0 ? value : 0
}

function count(value: number): number {
  return Number.isFinite(value) && value > 0 ? Math.floor(value) : 0
}

/** 카드 첫 조각의 가장 적은 줄 수 — 한 줄, least 를 주면 머리 + 줄이 least 에 닿는 줄 수(줄 수 · 남은 줄 안). */
function leastLines(block: Extract<Block, { kind: 'card' }>): number {
  const lines = count(block.lines)
  const line = size(block.line)
  const short = size(block.least ?? 0) - size(block.head)
  const need = line > 0 && short > FIT_EPS ? Math.ceil((short - FIT_EPS) / line) : 1
  return Math.min(lines, Math.max(1, need))
}

/** 칸이 쪽 맨 위에서 시작할 때 함께 들어야 하는 첫 조각 높이 — 카드는 머리 + 첫 줄(least 를 주면 그 줄 수, 다 들면 꼬리까지 · 줄이 없으면
 *  머리 + 꼬리). */
function firstChunk(block: Block): number {
  if (block.kind !== 'card') return size(block.height)
  const head = size(block.head)
  const lines = count(block.lines)
  if (lines === 0) return head + size(block.foot)
  const first = leastLines(block)
  return first >= lines ? head + lines * size(block.line) + size(block.foot) : head + first * size(block.line)
}

class Pager {
  readonly pages: Page[] = []
  private page: Page | null = null
  private used = 0
  /** 바로 앞에 놓은 조각이 목록 줄이면 그 목록 이름(「이어짐」 판정). */
  private lastList: string | null = null

  private readonly body: number

  constructor(body: number) {
    this.body = body
  }

  /** 새 쪽 — 섹션 첫 쪽이면 continues 는 null 이다. */
  open(section: Section['id'], continues: string | null = null): void {
    this.page = { section, pieces: [], continues, overflow: false }
    this.pages.push(this.page)
    this.used = 0
    this.lastList = null
  }

  private current(): Page {
    if (!this.page) throw new Error('쪽 없음')
    return this.page
  }

  get empty(): boolean {
    return this.current().pieces.length === 0
  }

  get top(): number {
    return this.used
  }

  get room(): number {
    return this.body - this.used
  }

  fits(height: number): boolean {
    return this.used + height <= this.body + FIT_EPS
  }

  /** 같은 섹션의 다음 쪽. */
  turn(continues: string | null): void {
    this.open(this.current().section, continues)
  }

  /** 들지 않으면 다음 쪽(빈 쪽이면 그대로 둔다 — 한 쪽보다 큰 칸은 빈 쪽에 홀로 선다). */
  ensure(height: number, continues: string | null = null): void {
    if (this.fits(height) || this.empty) return
    this.turn(continues)
  }

  put(piece: Piece): void {
    const page = this.current()
    page.pieces.push(piece)
    this.used += piece.height
    if (this.used > this.body + FIT_EPS) page.overflow = true
    this.lastList = piece.kind === 'row' ? piece.list : null
  }

  continuing(list: string): boolean {
    return this.lastList === list
  }
}

function placeFixed(pager: Pager, block: Extract<Block, { kind: 'fixed' }>, next: Block | undefined): void {
  const height = size(block.height)
  // keep 이면 다음 칸의 첫 조각까지 함께 들 때만 이 쪽에 둔다(목록 머리가 쪽 끝에 홀로 남지 않게).
  const together = block.keep && next ? height + firstChunk(next) : height
  pager.ensure(together)
  pager.put({ kind: 'fixed', id: block.id, top: pager.top, height })
}

function placeRow(pager: Pager, block: Extract<Block, { kind: 'row' }>): void {
  const height = size(block.height)
  pager.ensure(height, pager.continuing(block.list) ? block.list : null)
  pager.put({ kind: 'row', id: block.id, list: block.list, top: pager.top, height })
}

function placeCard(pager: Pager, block: Extract<Block, { kind: 'card' }>): void {
  const head = size(block.head)
  const line = size(block.line)
  const lines = count(block.lines)
  const foot = size(block.foot)
  const least = leastLines(block)
  pager.ensure(firstChunk(block))
  let from = 0
  let withHead = true
  for (;;) {
    const lead = withHead ? head : 0
    const rest = lines - from
    // 남은 줄 + 꼬리가 다 들면 마지막 조각이다.
    const whole = lead + rest * line + foot
    if (pager.fits(whole)) {
      pager.put({ kind: 'card', id: block.id, top: pager.top, height: whole, from, to: lines, head: withHead, foot: true })
      return
    }
    let take = line > 0 ? Math.min(rest, Math.floor((pager.room - lead + FIT_EPS) / line)) : rest
    // 첫 조각은 least 줄보다 적게 끊지 않는다 — 빈 쪽이면 그대로 두어 overflow 다.
    if (withHead && take < least) take = pager.empty ? least : 0
    if (take <= 0 && pager.empty) {
      // 빈 쪽에도 머리 + 한 줄(줄이 없으면 머리 + 꼬리)이 들지 않는다 — 홀로 두고 overflow 다.
      if (rest === 0) {
        pager.put({ kind: 'card', id: block.id, top: pager.top, height: whole, from, to: lines, head: withHead, foot: true })
        return
      }
      take = 1
    }
    if (take > 0) {
      pager.put({ kind: 'card', id: block.id, top: pager.top, height: lead + take * line, from, to: from + take, head: withHead, foot: false })
      from += take
      withHead = false
    }
    pager.turn(withHead ? null : block.id)
  }
}

/**
 * 섹션마다 새 쪽에서 시작한다. `summary` 는 비어도 한 쪽을 두고, 빈 `done` · `lists` 는 쪽을 만들지 않는다(받은 섹션 차례 그대로 —
 * 없는 섹션을 지어 넣지 않는다).
 * 보증: 모든 `row` · 모든 카드 줄 `0 … lines-1` 이 정확히 한 번 놓이고, overflow 쪽 밖에서는 조각 합 ≤ body(+FIT_EPS)다.
 */
export function paginate(sections: readonly Section[], body: number): Page[] {
  const pager = new Pager(size(body))
  for (const section of sections) {
    if (section.blocks.length === 0 && section.id !== 'summary') continue
    pager.open(section.id)
    section.blocks.forEach((block, index) => {
      if (block.kind === 'fixed') placeFixed(pager, block, section.blocks[index + 1])
      else if (block.kind === 'row') placeRow(pager, block)
      else placeCard(pager, block)
    })
  }
  return pager.pages
}
