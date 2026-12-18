// Purpose: 시험 — 개선 보고 쪽 나눔(2,000자 카드가 쪽을 넘어 줄이 빠짐없이 · 모든 목록 줄이 한 번 · 섹션마다 새 쪽 · 「이어짐」 · overflow 0 · 쪽 아래 1cm = 레이아웃 인쇄 A4 stamp).
import { describe, expect, it } from 'vitest'
import { FIT_EPS, REPORT_PAGE_MM, bodyHeightPx, paginate, type Block, type Page, type Section } from './paginate.ts'

// 저장소 파일은 node fs 로 읽는다(시험에서만 — 이 파일 경로에서 저장소 뿌리를 센다).
const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const ROOT = here.slice(0, here.lastIndexOf('/frontend/src/'))
const PRINT_FIT = fs.readFileSync(`${ROOT}/src/capa_simulation/components/space_layout_editor_assets/print_fit.js`, 'utf8')

// ---------------------------------------------------------------- 맞대 보기

type CardPiece = Extract<Page['pieces'][number], { kind: 'card' }>

/** 쪽 나눔 보증 — 모든 row 가 한 번, 카드 줄이 차례대로 빠짐없이 한 번, 머리는 첫 조각 · 꼬리는 끝 조각에만, top 은 앞 조각 합,
 *  overflow 아닌 쪽은 합 ≤ body. 어긋난 곳을 글로 모아 한 번에 견준다. */
function guaranteeErrors(sections: readonly Section[], pages: readonly Page[], body: number): string[] {
  const errors: string[] = []
  const rows = new Map<string, number>()
  const cards = new Map<string, CardPiece[]>()
  pages.forEach((page, number) => {
    let top = 0
    for (const piece of page.pieces) {
      if (Math.abs(piece.top - top) > FIT_EPS) errors.push(`쪽 ${number} ${piece.id} top ${piece.top} ≠ ${top}`)
      top += piece.height
      if (piece.kind === 'row') rows.set(piece.id, (rows.get(piece.id) ?? 0) + 1)
      if (piece.kind === 'card') cards.set(piece.id, [...(cards.get(piece.id) ?? []), piece])
    }
    if (!page.overflow && top > body + FIT_EPS) errors.push(`쪽 ${number} 합 ${top} > ${body}`)
  })
  for (const section of sections) {
    for (const block of section.blocks) {
      if (block.kind === 'row' && rows.get(block.id) !== 1) errors.push(`줄 ${block.id} ${rows.get(block.id) ?? 0}번`)
      if (block.kind !== 'card') continue
      const pieces = cards.get(block.id) ?? []
      if (pieces.length === 0) errors.push(`카드 ${block.id} 없음`)
      let next = 0
      pieces.forEach((piece, index) => {
        if (piece.from !== next || piece.to < piece.from) errors.push(`카드 ${block.id} 조각 ${index} [${piece.from}, ${piece.to}) ≠ ${next}부터`)
        if (piece.head !== (index === 0)) errors.push(`카드 ${block.id} 조각 ${index} 머리 ${piece.head}`)
        if (piece.foot !== (index === pieces.length - 1)) errors.push(`카드 ${block.id} 조각 ${index} 꼬리 ${piece.foot}`)
        next = piece.to
      })
      if (pieces.length > 0 && next !== Math.floor(block.lines)) errors.push(`카드 ${block.id} 줄 ${next} / ${block.lines}`)
    }
  }
  return errors
}

function checkGuarantees(sections: readonly Section[], pages: readonly Page[], body: number) {
  expect(guaranteeErrors(sections, pages, body)).toEqual([])
}

function rowsOf(list: string, n: number, height: number): Block[] {
  return Array.from({ length: n }, (_, index) => ({ kind: 'row' as const, id: `${list}-${index}`, list, height }))
}

/** 같은 씨앗이면 같은 수열(mulberry32). */
function seeded(seed: number): () => number {
  let state = seed >>> 0
  return () => {
    state = (state + 0x6d2b79f5) >>> 0
    let t = state
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

// ---------------------------------------------------------------- 시험

describe('쪽 꼴', () => {
  it('A4 210 × 297 · 위 · 좌우 5mm · 아래 1cm', () => {
    expect(REPORT_PAGE_MM).toEqual({ width: 210, height: 297, top: 5, side: 5, foot: 10 })
  })

  it('쪽 아래 1cm 는 레이아웃 인쇄 A4 stamp, 위 · 좌우 5mm 는 레이아웃 인쇄 기본 여백과 같다(print_fit.js 글로 읽어 맞댐)', () => {
    const a4 = /\{\s*id:\s*'A4',\s*w:\s*(\d+),\s*h:\s*(\d+),\s*stamp:\s*(\d+)\s*\}/.exec(PRINT_FIT)
    expect(a4?.slice(1).map(Number)).toEqual([REPORT_PAGE_MM.width, REPORT_PAGE_MM.height, REPORT_PAGE_MM.foot])
    const margin = /^\s*margin:\s*(\d+),\s*$/m.exec(PRINT_FIT)
    expect(Number(margin?.[1])).toBe(REPORT_PAGE_MM.top)
    expect(REPORT_PAGE_MM.side).toBe(REPORT_PAGE_MM.top)
  })

  it('본문 높이 = (297 − 5 − 10) × px/mm', () => {
    expect(bodyHeightPx(1)).toBe(282)
    expect(bodyHeightPx(96 / 25.4)).toBeCloseTo(282 * (96 / 25.4), 9)
  })
})

describe('섹션', () => {
  it('섹션마다 새 쪽 · 빈 summary 는 한 쪽 · 빈 done · lists 는 쪽이 없다', () => {
    const empty = paginate(
      [
        { id: 'summary', blocks: [] },
        { id: 'done', blocks: [] },
        { id: 'lists', blocks: [] },
      ],
      100,
    )
    expect(empty).toEqual([{ section: 'summary', pieces: [], continues: null, overflow: false }])
    const pages = paginate(
      [
        { id: 'summary', blocks: [{ kind: 'fixed', id: 'tiles', height: 10 }] },
        { id: 'done', blocks: [{ kind: 'card', id: 'c1', head: 10, line: 5, lines: 2, foot: 5 }] },
        { id: 'lists', blocks: [{ kind: 'fixed', id: 'doing-head', height: 10 }] },
      ],
      100,
    )
    expect(pages.map((page) => [page.section, page.pieces.map((piece) => piece.id)])).toEqual([
      ['summary', ['tiles']],
      ['done', ['c1']],
      ['lists', ['doing-head']],
    ])
  })

  it('없는 섹션을 지어 넣지 않는다(받은 차례 그대로)', () => {
    const pages = paginate([{ id: 'lists', blocks: rowsOf('doing', 2, 10) }], 100)
    expect(pages.map((page) => page.section)).toEqual(['lists'])
  })
})

describe('fixed · row', () => {
  it('남은 높이에 들지 않으면 새 쪽 — 끝에 딱 맞으면 든다', () => {
    const pages = paginate(
      [
        {
          id: 'summary',
          blocks: [
            { kind: 'fixed', id: 'a', height: 60 },
            { kind: 'fixed', id: 'b', height: 40 },
            { kind: 'fixed', id: 'c', height: 1 },
          ],
        },
      ],
      100,
    )
    expect(pages.map((page) => page.pieces.map((piece) => [piece.id, piece.top]))).toEqual([
      [
        ['a', 0],
        ['b', 60],
      ],
      [['c', 0]],
    ])
    expect(pages.every((page) => page.continues === null && !page.overflow)).toBe(true)
  })

  it('한 쪽보다 큰 fixed 는 홀로 한 쪽 · overflow, 다음 칸은 새 쪽', () => {
    const pages = paginate(
      [
        {
          id: 'summary',
          blocks: [
            { kind: 'fixed', id: 'a', height: 10 },
            { kind: 'fixed', id: 'big', height: 150 },
            { kind: 'fixed', id: 'b', height: 10 },
          ],
        },
      ],
      100,
    )
    expect(pages.map((page) => [page.pieces.map((piece) => piece.id), page.overflow])).toEqual([
      [['a'], false],
      [['big'], true],
      [['b'], false],
    ])
  })

  it('목록 줄이 넘치면 「이어짐」 쪽 — continues = 목록 이름, 다른 목록 머리로 넘어간 쪽은 null', () => {
    const blocks: Block[] = [
      { kind: 'fixed', id: 'doing-head', height: 20 },
      ...rowsOf('doing', 12, 10),
      { kind: 'fixed', id: 'listed-head', height: 20 },
      ...rowsOf('listed', 3, 10),
    ]
    const pages = paginate([{ id: 'lists', blocks }], 100)
    expect(pages.map((page) => [page.continues, page.pieces.map((piece) => piece.id)])).toEqual([
      [null, ['doing-head', ...Array.from({ length: 8 }, (_, index) => `doing-${index}`)]],
      ['doing', ['doing-8', 'doing-9', 'doing-10', 'doing-11', 'listed-head', 'listed-0', 'listed-1', 'listed-2']],
    ])
    checkGuarantees([{ id: 'lists', blocks }], pages, 100)
  })

  it('keep 머리는 다음 칸 첫 조각과 함께 들지 않으면 새 쪽으로 간다 — 그 쪽은 「이어짐」 이 아니다', () => {
    const blocks: Block[] = [
      ...rowsOf('doing', 8, 10),
      { kind: 'fixed', id: 'listed-head', height: 20, keep: true },
      ...rowsOf('listed', 2, 10),
    ]
    const pages = paginate([{ id: 'lists', blocks }], 100)
    expect(pages.map((page) => [page.continues, page.pieces.map((piece) => piece.id)])).toEqual([
      [null, rowsOf('doing', 8, 10).map((row) => row.id)],
      [null, ['listed-head', 'listed-0', 'listed-1']],
    ])
    const loose = paginate([{ id: 'lists', blocks: blocks.map((block) => (block.kind === 'fixed' ? { ...block, keep: false } : block)) }], 100)
    expect(loose[0]?.pieces.at(-1)?.id).toBe('listed-head')
  })
})

describe('card', () => {
  it('2,000자 카드 — 글을 자르지 않고 쪽을 넘어 줄이 빠짐없이 한 번 · 머리는 첫 조각 · 꼬리는 끝 조각 · 이어진 쪽 continues = 카드', () => {
    // 2,000자 ÷ 한 줄 약 11자 = 182줄(어림 — 실제 줄 수는 화면이 잰다).
    const card: Block = { kind: 'card', id: 'card-12', head: 180, line: 18, lines: 182, foot: 22 }
    const sections: Section[] = [{ id: 'done', blocks: [{ kind: 'card', id: 'card-11', head: 180, line: 18, lines: 4, foot: 22 }, card] }]
    const body = bodyHeightPx(96 / 25.4)
    const pages = paginate(sections, body)
    checkGuarantees(sections, pages, body)
    const pieces = pages.flatMap((page) => page.pieces).filter((piece) => piece.id === 'card-12')
    expect(pieces.length).toBeGreaterThan(2)
    const spill = pages.filter((page) => page.pieces.some((piece) => piece.id === 'card-12')).slice(1)
    expect(spill.every((page) => page.continues === 'card-12' && page.pieces[0]?.id === 'card-12')).toBe(true)
    expect(pages.some((page) => page.overflow)).toBe(false)
  })

  it('머리 + 첫 줄이 남은 높이에 들지 않으면 새 쪽에서 시작한다(그 쪽은 「이어짐」 이 아니다)', () => {
    const sections: Section[] = [
      {
        id: 'done',
        blocks: [
          { kind: 'card', id: 'a', head: 50, line: 10, lines: 3, foot: 10 },
          { kind: 'card', id: 'b', head: 15, line: 10, lines: 3, foot: 10 },
        ],
      },
    ]
    const pages = paginate(sections, 100)
    expect(pages.map((page) => [page.continues, page.pieces.map((piece) => piece.id)])).toEqual([
      [null, ['a']],
      [null, ['b']],
    ])
  })

  it('줄은 다 들고 꼬리만 넘치면 다음 쪽 맨 위에 from = to = lines 조각', () => {
    const sections: Section[] = [{ id: 'done', blocks: [{ kind: 'card', id: 'a', head: 20, line: 10, lines: 8, foot: 10 }] }]
    const pages = paginate(sections, 100)
    expect(pages.map((page) => [page.continues, page.pieces])).toEqual([
      [null, [{ kind: 'card', id: 'a', top: 0, height: 100, from: 0, to: 8, head: true, foot: false }]],
      ['a', [{ kind: 'card', id: 'a', top: 0, height: 10, from: 8, to: 8, head: false, foot: true }]],
    ])
  })

  it('글이 빈 카드는 머리 + 꼬리 한 조각', () => {
    const pages = paginate([{ id: 'done', blocks: [{ kind: 'card', id: 'a', head: 30, line: 10, lines: 0, foot: 10 }] }], 100)
    expect(pages[0]?.pieces).toEqual([{ kind: 'card', id: 'a', top: 0, height: 40, from: 0, to: 0, head: true, foot: true }])
  })

  it('끝나는 길 — 머리 + 한 줄 · 한 줄 · 꼬리가 한 쪽보다 커도 줄을 하나씩 놓고 overflow 로 둔다', () => {
    const cases: Section[] = [
      { id: 'done', blocks: [{ kind: 'card', id: 'head', head: 95, line: 10, lines: 3, foot: 5 }] },
      { id: 'done', blocks: [{ kind: 'card', id: 'line', head: 10, line: 120, lines: 3, foot: 5 }] },
      { id: 'done', blocks: [{ kind: 'card', id: 'foot', head: 10, line: 10, lines: 3, foot: 150 }] },
      { id: 'done', blocks: [{ kind: 'card', id: 'flat', head: 10, line: 0, lines: 30, foot: 5 }] },
      { id: 'done', blocks: [{ kind: 'card', id: 'nan', head: Number.NaN, line: -4, lines: 2.7, foot: Number.POSITIVE_INFINITY }] },
    ]
    for (const section of cases) {
      const pages = paginate([section], 100)
      checkGuarantees([section], pages, 100)
      expect(pages.length).toBeLessThan(10)
    }
    expect(paginate([cases[0] as Section], 100).map((page) => page.overflow)).toEqual([true, false])
    expect(paginate([cases[1] as Section], 100).map((page) => page.overflow)).toEqual([true, true, true, false])
    expect(paginate([cases[2] as Section], 100).map((page) => page.overflow)).toEqual([false, true])
    expect(paginate([cases[3] as Section], 100).map((page) => page.overflow)).toEqual([false])
  })
})

describe('card least — 글 곁 사진 칸', () => {
  it('첫 조각은 least 보다 낮게 끊지 않는다 — 남은 높이가 모자라면 새 쪽에서 시작한다', () => {
    const blocks: Block[] = [
      { kind: 'fixed', id: 'a', height: 55 },
      { kind: 'card', id: 'c', head: 10, line: 10, lines: 8, foot: 5, least: 40 },
    ]
    const pages = paginate([{ id: 'done', blocks }], 100)
    // 남은 45 에 머리 + 3줄(40)은 들지만 least 가 없으면 들 머리 + 1줄과 달리, 첫 조각은 머리 + 3줄부터다.
    expect(pages[0]?.pieces.map((piece) => [piece.id, piece.height])).toEqual([
      ['a', 55],
      ['c', 40],
    ])
    const tight = paginate([{ id: 'done', blocks: [{ kind: 'fixed', id: 'a', height: 65 }, blocks[1] as Block] }], 100)
    // 남은 35 — 머리 + 2줄(30)은 들어도 least 40 에 못 닿아 새 쪽.
    expect(tight.map((page) => [page.continues, page.pieces.map((piece) => piece.id)])).toEqual([
      [null, ['a']],
      [null, ['c']],
    ])
    checkGuarantees([{ id: 'done', blocks }], pages, 100)
  })

  it('least 가 꼬리까지 다 든 칸보다 크면 칸 전체가 첫 조각이다 · 빈 쪽에도 안 들면 overflow', () => {
    const short: Block = { kind: 'card', id: 's', head: 10, line: 10, lines: 2, foot: 25, least: 45 }
    const pages = paginate([{ id: 'done', blocks: [{ kind: 'fixed', id: 'a', height: 40 }, short] }], 100)
    expect(pages[0]?.pieces.map((piece) => [piece.id, piece.height])).toEqual([
      ['a', 40],
      ['s', 55],
    ])
    // 남은 50 — 머리 + 2줄(30)은 들어도 칸 전체(55)가 첫 조각이라 새 쪽.
    const moved = paginate([{ id: 'done', blocks: [{ kind: 'fixed', id: 'a', height: 50 }, short] }], 100)
    expect(moved.map((page) => page.pieces.map((piece) => piece.id))).toEqual([['a'], ['s']])
    const huge: Section = { id: 'done', blocks: [{ kind: 'card', id: 'h', head: 10, line: 10, lines: 20, foot: 5, least: 150 }] }
    const over = paginate([huge], 100)
    checkGuarantees([huge], over, 100)
    expect(over[0]?.overflow).toBe(true)
    expect(over.slice(1).every((page) => !page.overflow)).toBe(true)
  })

  it('씨앗 고정 무작위 200 벌 — least 를 줘도 줄은 빠짐없이 한 번 · 첫 조각 ≥ least(빈 쪽 overflow 밖)', () => {
    const random = seeded(20261219)
    const between = (low: number, high: number) => low + random() * (high - low)
    for (let round = 0; round < 200; round += 1) {
      const body = between(300, 1100)
      const blocks: Block[] = Array.from({ length: Math.floor(between(1, 20)) }, (_, index) => {
        const head = between(20, 80)
        const line = between(14, 22)
        const lines = Math.floor(between(0, 120))
        const least = between(60, 140)
        return { kind: 'card' as const, id: `card-${index}`, head, line, lines, foot: Math.max(0, least - (head + lines * line)) + 10, least }
      })
      const sections: Section[] = [{ id: 'done', blocks }]
      const pages = paginate(sections, body)
      checkGuarantees(sections, pages, body)
      expect(pages.filter((page) => page.overflow)).toEqual([])
      for (const page of pages) {
        for (const piece of page.pieces) {
          const block = blocks.find((item) => item.id === piece.id)
          if (piece.kind !== 'card' || !piece.head || block?.kind !== 'card') continue
          expect(piece.height + FIT_EPS).toBeGreaterThanOrEqual(Math.min(block.least ?? 0, block.head + block.lines * block.line + block.foot))
        }
      }
    }
  })
})

describe('보증 — 씨앗 고정 무작위', () => {
  it('보고 꼴 섹션 300 벌 — 모든 줄 · 카드 줄이 한 번, 쪽 합 ≤ body, 칸이 모두 한 쪽 안이면 overflow 0', () => {
    const random = seeded(20261218)
    const between = (low: number, high: number) => low + random() * (high - low)
    for (let round = 0; round < 300; round += 1) {
      const body = between(400, 1100)
      const summary: Block[] = [
        { kind: 'fixed', id: 'tiles', height: between(40, 120) },
        { kind: 'fixed', id: 'bars', height: between(60, 200) },
        ...Array.from({ length: Math.floor(between(0, 4)) }, (_, index) => ({ kind: 'fixed' as const, id: `sketch-${index}`, height: between(100, 300) })),
        { kind: 'fixed', id: 'done-head', height: between(16, 30), keep: true },
        ...rowsOf('done-lines', Math.floor(between(0, 120)), between(14, 24)),
      ]
      const done: Block[] = Array.from({ length: Math.floor(between(0, 30)) }, (_, index) => ({
        kind: 'card' as const,
        id: `card-${index}`,
        head: between(80, 240),
        line: between(14, 22),
        lines: Math.floor(between(0, 200)),
        foot: between(0, 30),
      }))
      const lists: Block[] = [
        { kind: 'fixed', id: 'doing-head', height: between(16, 30), keep: true },
        ...rowsOf('doing', Math.floor(between(0, 150)), between(14, 24)),
        { kind: 'fixed', id: 'listed-head', height: between(16, 30), keep: true },
        ...rowsOf('listed', Math.floor(between(0, 300)), between(14, 24)),
      ]
      const sections: Section[] = [
        { id: 'summary', blocks: summary },
        { id: 'done', blocks: done },
        { id: 'lists', blocks: lists },
      ]
      const pages = paginate(sections, body)
      checkGuarantees(sections, pages, body)
      expect(pages.filter((page) => page.overflow)).toEqual([])
      expect(pages[0]?.section).toBe('summary')
      expect(pages.filter((page) => page.pieces.length === 0).map((page) => page.section)).toEqual(summary.length === 0 ? ['summary'] : [])
      for (const page of pages) {
        if (page.continues === null) continue
        const first = page.pieces[0]
        expect(first && (first.kind === 'row' ? first.list : first.id)).toBe(page.continues)
      }
    }
  })
})
