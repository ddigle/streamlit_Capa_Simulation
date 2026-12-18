// Purpose: 시험 — 개선 보고 쪽 재료 · 종이 짓개 · 층 작은 그림: 섹션 칸 차례 · 날짜 꼴 · 대표 사진 경로, 사용자 글은 글자로만(HTML 로 풀리지 않음) · 표 없음, 사진 칸 넷(받음 · 없음 · 일시 · 사진 없음), 카드 조각 창 · 잰 값 → 쪽 나눔 칸, 쪽 틀(머리 띠 · 쪽 번호 · 이어짐), 종이는 흰 밝은 판 · @page 는 인쇄 문서에만, SVG y 뒤집기 · 점 모양(완료 찬 · 진행 중 빈) · 분류 글자, 쪽 CSS 는 만든 서식표 하나(없는 창은 <style> 하나).
import { describe, expect, it } from 'vitest'
import type { ImproveCategory, ImproveReportCard, ImproveReportLine, ImproveReportView } from '../../improve/types.ts'
import { TOKENS } from '../../tokens/gen/tokens.ts'
import { bodyHeightPx, type Page } from './paginate.ts'
import { PRINT_CSS, PX_PER_MM, SHEET_CSS, SHEET_MM, adoptSheetCss, buildPage, buildSpec, cardBlock, lineOf, measureSections, placeText, sheetBodyPx, specIndex, type PhotoCell } from './sheet.ts'
import { categoryColor, sketchSvg } from './sketch.ts'
import { coverPaths, reportSpecs, shortDay, spanText, usedCategories, type Spec, type SpecWords } from './specs.ts'
import { SHEET } from './texts.ts'

const CATEGORIES: ImproveCategory[] = [
  { id: 2, name: '분류 2', letter: '2', order: 2, retired: false, color: 'rose' },
  { id: 1, name: '분류 1', letter: '1', order: 1, retired: false, color: 'blue' },
]

function line(no: number, extra: Partial<ImproveReportLine> = {}): ImproveReportLine {
  return { no, title: `합성 카드 ${no}`, floor: 'C1-2F', floor_label: 'C1 2F', place: 'DEMO-EQP-01 곁', cat: 1, state: 'done', before: '2026-11-20', after: '2026-12-05', author: 'DEMO 사용자 A', ...extra }
}

function card(no: number, extra: Partial<ImproveReportCard> = {}): ImproveReportCard {
  return { ...line(no), text: '합성 글', cover: { before: `/improve/photos/${no}/1.t.jpg`, after: `/improve/photos/${no}/2.t.jpg` }, ...extra }
}

function view(extra: Partial<ImproveReportView> = {}): ImproveReportView {
  return {
    range: { from: '2026-11-18', to: '2026-12-18', view_day: '2026-12-18', made: '2026-12-18' },
    filter: { floors: [], cats: [], head: '공식 배치 · 층 모두' },
    tally: { total: 3, done: 2, doing: 1, started: 2, by_floor: [{ floor: 'C1-2F', label: 'C1 2F', count: 3 }], by_cat: [{ cat: 1, count: 2 }, { cat: null, count: 1 }] },
    sketches: [
      {
        floor: 'C1-2F',
        label: 'C1 2F',
        w: 100,
        h: 50,
        units: [{ x: 10, y: 5, w: 20, h: 10 }],
        columns: [{ x: 50, y: 25, w: 2, h: 2 }],
        pins: [
          { no: 3, x: 15, y: 40, state: 'done', cat: 1 },
          { no: 7, x: 60, y: 5, state: 'doing', cat: null },
        ],
      },
    ],
    done: [card(3), card(5, { cover: { before: '/improve/photos/5/1.t.jpg', after: null }, after: null })],
    doing: [line(7, { state: 'doing', after: null, cat: null })],
    listed: [line(3), line(5), line(7, { state: 'doing', after: null, cat: null })],
    unreadable: [],
    mail: '개선 보고 26.11.18 ~ 26.12.18 (공식 배치 · 층 모두)\r\n자세한 내용은 붙임 PDF',
    categories: CATEGORIES,
    store: { state: 'ready', error: null, next: null, why: null },
    ver: 12,
    floor_list: [{ floor: 'C1-2F', label: 'C1 2F' }],
    meta: { today: '2026-12-18', period: null, revision: null, source: null },
    ...extra,
  }
}

const WORDS: SpecWords = { sketches: SHEET.sketches, doneList: SHEET.doneList, doingList: SHEET.doingList, listed: SHEET.listed, noDone: SHEET.noDone, noDoing: SHEET.noDoing }
const ids = (sections: ReturnType<typeof reportSpecs>) => sections.map((section) => [section.id, section.specs.map((spec) => spec.id)])
const input = (report: ImproveReportView, photos: ReadonlyMap<string, PhotoCell> = new Map()) => ({ view: report, photos })
const specOf = (report: ImproveReportView, id: string): Spec => {
  const found = specIndex(reportSpecs(report, WORDS)).get(id)
  if (!found) throw new Error(id)
  return found
}

describe('쪽 재료', () => {
  it('1쪽 → 완료 카드 → 목록 섹션 차례, 그림 · 목록 머리는 keep', () => {
    const sections = reportSpecs(view(), WORDS)
    expect(ids(sections)).toEqual([
      ['summary', ['tiles', 'bars', 'sketches-caption', 'sketches-0', 'legend', 'done-caption', 'done-3', 'done-5']],
      ['done', ['card-3', 'card-5']],
      ['lists', ['doing-caption', 'doing-7', 'listed-caption', 'listed-3', 'listed-5', 'listed-7']],
    ])
    const keeps = sections.flatMap((section) => section.specs).filter((spec) => spec.kind === 'fixed' && spec.keep)
    expect(keeps.map((spec) => spec.id)).toEqual(['sketches-caption', 'done-caption', 'doing-caption', 'listed-caption'])
  })

  it('완료 없음 · 기간에 든 카드 없음이면 1쪽만, 그림은 한 줄 셋', () => {
    const empty = view({ done: [], doing: [], listed: [], sketches: [] })
    expect(ids(reportSpecs(empty, WORDS))).toEqual([['summary', ['tiles', 'bars', 'done-caption', 'done-none']]])
    const sketch = view().sketches[0]
    if (!sketch) throw new Error('sketch')
    const four = reportSpecs(view({ sketches: [sketch, sketch, sketch, sketch] }), WORDS)[0]?.specs.filter((spec) => spec.kind === 'fixed' && spec.draw === 'sketches')
    expect(four?.map((spec) => (spec.kind === 'fixed' && spec.draw === 'sketches' ? spec.sketches.length : 0))).toEqual([3, 1])
    const noDoing = reportSpecs(view({ doing: [] }), WORDS)[2]
    expect(noDoing?.specs.map((spec) => spec.id).slice(0, 2)).toEqual(['doing-caption', 'doing-none'])
  })

  it('날짜 꼴 「26.11.16」 · 줄 날짜 「11.20 → 12.05」 · 진행 중 「11.20 →」', () => {
    expect(shortDay('2026-11-16')).toBe('26.11.16')
    expect(shortDay('모름')).toBe('모름')
    expect(spanText('2026-11-20', '2026-12-05')).toBe('11.20 → 12.05')
    expect(spanText('2026-11-20', null)).toBe('11.20 →')
  })

  it('대표 사진 경로 — 완료 카드 차례 전 · 후, 빈 칸 · 겹침 없이 · 쓰인 분류는 분류 차례 + 분류 없음 끝', () => {
    const report = view({ done: [card(3), card(4, { cover: { before: '/improve/photos/3/1.t.jpg', after: null } })] })
    expect(coverPaths(report)).toEqual(['/improve/photos/3/1.t.jpg', '/improve/photos/3/2.t.jpg'])
    expect(usedCategories(view()).map((item) => item?.id ?? null)).toEqual([1, null])
    expect(usedCategories(view({ listed: [line(1, { cat: 2 }), line(2, { cat: 1 })] })).map((item) => item?.id ?? null)).toEqual([1, 2])
  })
})

describe('종이 짓개', () => {
  it('사용자 글은 글자로만 — 제목 · 자리 · 글 · 쓴 사람의 꼬리표가 요소로 풀리지 않는다', () => {
    const hostile = '<img src=x onerror="window.capaReportHit=1"><script>window.capaReportHit=2</script>'
    const report = view({ done: [card(3, { title: hostile, place: hostile, text: `${hostile}\n**굵게**`, author: hostile })], listed: [line(3, { title: hostile })] })
    for (const id of ['card-3', 'listed-3']) {
      const node = buildSpec(document, specOf(report, id), input(report))
      expect(node.querySelector('img, script')).toBeNull()
      expect(node.textContent).toContain(hostile)
    }
    expect(buildSpec(document, specOf(report, 'card-3'), input(report)).querySelector('.rp-card-text')?.textContent).toBe(`${hostile}\n**굵게**`)
    expect((window as unknown as { capaReportHit?: number }).capaReportHit).toBeUndefined()
  })

  it('층 · 그때 이름 — 빈 쪽은 빼서 「C1 2F · 」 처럼 가운뎃점으로 끝나지 않는다', () => {
    expect([placeText({ floor_label: 'C1 2F', place: 'DEMO-EQP-01 곁' }), placeText({ floor_label: 'C1 2F', place: '' }), placeText({ floor_label: '', place: 'DEMO 베이 A' })]).toEqual([
      'C1 2F · DEMO-EQP-01 곁',
      'C1 2F',
      'DEMO 베이 A',
    ])
    const report = view({ done: [card(3, { place: '' })], listed: [line(3, { place: '' })] })
    expect(buildSpec(document, specOf(report, 'card-3'), input(report)).querySelector('.rp-card-place')?.textContent).toBe(report.done[0]?.floor_label)
    expect(buildSpec(document, specOf(report, 'listed-3'), input(report)).querySelector('.rp-row-place')?.textContent).toBe(report.listed[0]?.floor_label)
  })

  it('쪽 어디에도 <table> 이 없다 — 목록 줄은 고정 높이 격자', () => {
    const report = view()
    const sections = reportSpecs(report, WORDS)
    const pages: Page[] = sections.map((section) => ({
      section: section.id,
      pieces: section.specs.map((spec) => (spec.kind === 'card' ? { kind: 'card', id: spec.id, top: 0, height: 10, from: 0, to: 1, head: true, foot: true } : { kind: 'fixed', id: spec.id, top: 0, height: 10 })),
      continues: null,
      overflow: false,
    }))
    const built = pages.map((page, index) => buildPage(document, input(report), page, { index, count: pages.length }, specIndex(sections), 17))
    expect(built.some((node) => node.querySelector('table'))).toBe(false)
    expect(built.flatMap((node) => [...node.querySelectorAll('.rp-row')]).length).toBe(6)
    expect(SHEET_CSS).toContain(`height: ${SHEET_MM.row}mm`)
  })

  it('사진 칸 넷 — 받음은 그림, 끝내 못 읽음은 「사진 못 읽음」 마크, 일시는 「사진 받지 못함」, 대표가 없으면 「사진 없음」 · 캡션은 전 · 후 날짜', () => {
    const report = view({ done: [card(3, { cover: { before: '/a.t.jpg', after: '/b.t.jpg' } }), card(4, { cover: { before: '/c.t.jpg', after: null }, after: null })] })
    const photos = new Map<string, PhotoCell>([
      ['/a.t.jpg', { kind: 'got', url: 'blob:capa-a' }],
      ['/b.t.jpg', { kind: 'missing' }],
      ['/c.t.jpg', { kind: 'later' }],
    ])
    const first = buildSpec(document, specOf(report, 'card-3'), input(report, photos))
    const boxes = [...first.querySelectorAll('.rp-photo-box')]
    expect(boxes[0]?.querySelector('img')?.getAttribute('src')).toBe('blob:capa-a')
    expect([boxes[1]?.textContent, boxes[1]?.getAttribute('data-mark')]).toEqual([SHEET.photoMissing, 'missing'])
    expect([...first.querySelectorAll('.rp-photo-cap')].map((cap) => cap.textContent)).toEqual(['전 26.11.20', '후 26.12.05'])
    const second = buildSpec(document, specOf(report, 'card-4'), input(report, photos))
    expect([...second.querySelectorAll('.rp-photo-box')].map((box) => box.textContent)).toEqual([SHEET.photoLater, SHEET.noPhoto])
    expect(second.querySelectorAll('.rp-photo-cap')[1]?.textContent).toBe('후')
  })

  it('글을 못 읽은 카드는 「글 못 읽음」 표지 · 빈 글 칸', () => {
    const report = view({ done: [card(3, { text: null })], unreadable: [3] })
    const node = buildSpec(document, specOf(report, 'card-3'), input(report))
    expect(node.querySelector('.rp-card-mark')?.textContent).toBe(SHEET.textMissing)
    expect(node.querySelector('.rp-card-text')?.textContent).toBe('')
  })

  it('카드 조각 — 줄 창 높이 = 줄 수 × 한 줄, 글을 from 줄만큼 위로 민다 · 이어진 조각은 사진 · 머리 없이 같은 칸 폭', () => {
    const report = view()
    const spec = specOf(report, 'card-3')
    const page: Page = { section: 'done', pieces: [{ kind: 'card', id: 'card-3', top: 0, height: 60, from: 4, to: 7, head: false, foot: true }], continues: 'card-3', overflow: false }
    const node = buildPage(document, input(report), page, { index: 1, count: 3 }, new Map([[spec.id, spec]]), 20)
    const piece = node.querySelector<HTMLElement>('.rp-piece')
    expect([piece?.style.top, piece?.style.height]).toEqual(['0px', '60px'])
    expect(node.querySelector<HTMLElement>('.rp-card-window')?.style.height).toBe('60px')
    expect(node.querySelector<HTMLElement>('.rp-card-text')?.style.marginTop).toBe('-80px')
    expect(node.querySelector('.rp-card')?.hasAttribute('data-cont')).toBe(true)
    expect(node.querySelector('.rp-card-head, .rp-photo')).toBeNull()
    expect(node.querySelector('.rp-card-photos')).not.toBeNull()
    expect(node.querySelector('.rp-folio')?.textContent).toBe(`${SHEET.continues('합성 카드 3')}2 / 3`)
  })

  it('잰 카드 → 쪽 나눔 칸: head = 글 첫 줄 위, lines = 글 높이 ÷ 한 줄, foot = 남는 아래, least = 사진 칸 끝', () => {
    const report = view()
    const node = buildSpec(document, specOf(report, 'card-3'), input(report))
    const rect = (top: number, height: number) => () => ({ top, bottom: top + height, height, left: 0, right: 0, width: 0, x: 0, y: top, toJSON: () => ({}) }) as DOMRect
    node.getBoundingClientRect = rect(100, 200)
    const text = node.querySelector<HTMLElement>('.rp-card-text')
    const photos = node.querySelector<HTMLElement>('.rp-card-photos')
    if (!text || !photos) throw new Error('card')
    text.getBoundingClientRect = rect(150, 80)
    photos.getBoundingClientRect = rect(110, 140)
    expect(cardBlock('card-3', node, 20)).toEqual({ kind: 'card', id: 'card-3', head: 50, line: 20, lines: 4, foot: 70, least: 150 })
  })

  it('재기 — 섹션 칸 수 그대로 · 재는 그릇은 걷힌다 · 카드가 없으면 한 줄은 치수 값', () => {
    const report = view()
    const sections = measureSections(document, reportSpecs(report, WORDS), input(report))
    expect(sections.map((section) => [section.id, section.blocks.map((block) => block.kind)])).toEqual([
      ['summary', ['fixed', 'fixed', 'fixed', 'fixed', 'fixed', 'fixed', 'row', 'row']],
      ['done', ['card', 'card']],
      ['lists', ['fixed', 'row', 'fixed', 'row', 'row', 'row']],
    ])
    expect(sections[0]?.blocks.find((block) => block.id === 'done-caption')).toMatchObject({ keep: true })
    expect(document.querySelector('.rp-measure')).toBeNull()
    expect(lineOf([{ id: 'summary', blocks: [] }])).toBeCloseTo(SHEET_MM.line * PX_PER_MM, 9)
  })

  it('쪽 틀 — 섹션마다 머리 띠 제목 · 기간 · 조건 줄(보는 날이 끝과 다르면 함께), 몸 높이 = 쪽 몸 − 머리 띠 − 쪽 번호 줄', () => {
    const report = view({ range: { from: '2026-12-01', to: '2026-12-31', view_day: '2026-12-18', made: '2026-12-18' } })
    const titles = (['summary', 'done', 'lists'] as const).map((section) => {
      const node = buildPage(document, input(report), { section, pieces: [], continues: null, overflow: false }, { index: 0, count: 1 }, new Map(), 17)
      return node.querySelector('.rp-band-title')?.textContent
    })
    expect(titles).toEqual([SHEET.title, SHEET.doneTitle, SHEET.listsTitle])
    const node = buildPage(document, input(report), { section: 'lists', pieces: [], continues: 'listed', overflow: true }, { index: 2, count: 3 }, new Map(), 17)
    expect(node.querySelector('.rp-band-range')?.textContent).toBe('26.12.01 ~ 26.12.31')
    expect(node.querySelector('.rp-band-sub')?.textContent).toBe('공식 배치 · 층 모두 · 만든 날 26.12.18 · 보는 날 26.12.18')
    expect(node.querySelector('.rp-folio')?.textContent).toBe(`${SHEET.continues(SHEET.listName.listed)}3 / 3`)
    expect(node.hasAttribute('data-overflow')).toBe(true)
    expect(sheetBodyPx()).toBeCloseTo(bodyHeightPx(PX_PER_MM) - (SHEET_MM.band + SHEET_MM.folio) * PX_PER_MM, 9)
    expect(Number.parseFloat(node.querySelector<HTMLElement>('.rp-body')?.style.height ?? '')).toBeCloseTo(sheetBodyPx(), 3)
  })

  it('종이는 흰 밝은 판(앱 테마 변수를 읽지 않음) · @page 는 인쇄 문서 CSS 에만(210mm 297mm · 여백 0 · 쪽마다 끊음)', () => {
    expect(SHEET_CSS).not.toContain('var(--')
    expect(SHEET_CSS).not.toContain('@page')
    expect(SHEET_CSS).toMatch(new RegExp(`\\.rp-page \\{[^}]*background: ${TOKENS.palettes.light.SURFACE}`))
    expect(SHEET_CSS).toContain(`color: ${TOKENS.palettes.light.TEXT}`)
    expect(PRINT_CSS).toContain('@page { size: 210mm 297mm; margin: 0; }')
    expect(PRINT_CSS).toContain('break-after: page')
    expect(PRINT_CSS).toContain('print-color-adjust: exact')
  })
})

describe('층 작은 그림', () => {
  it('y 를 뒤집어 그린다 — 설비 상자 · 기둥 · 바깥 테, 이름은 aria-label', () => {
    const report = view()
    const sketch = report.sketches[0]
    if (!sketch) throw new Error('sketch')
    const svg = sketchSvg(document, sketch, report.categories, 'C1 2F · 2')
    expect([svg.getAttribute('viewBox'), svg.getAttribute('aria-label'), svg.getAttribute('role')]).toEqual(['0 0 100 50', 'C1 2F · 2', 'img'])
    const rects = [...svg.querySelectorAll('rect')]
    expect(rects).toHaveLength(3)
    expect(rects[1]?.getAttribute('y')).toBe('35')
    expect(rects[2]?.getAttribute('y')).toBe('23')
  })

  it('점 — 완료는 분류 색으로 찬 점 + 흰 글자, 진행 중은 흰 속 · 색 테, 분류 없음은 회색 · 글자 없음', () => {
    const report = view()
    const sketch = report.sketches[0]
    if (!sketch) throw new Error('sketch')
    const svg = sketchSvg(document, sketch, report.categories, 'C1 2F')
    const pins = [...svg.querySelectorAll('.rp-pin')]
    const blue = TOKENS.palettes.light.SPACE_MARK_TEXT_COLORS.blue
    const gray = TOKENS.palettes.light.SPACE_MARK_TEXT_COLORS.gray
    const done = pins[0]?.querySelector('circle')
    expect([pins[0]?.getAttribute('data-state'), done?.getAttribute('fill'), done?.getAttribute('stroke'), done?.getAttribute('cy')]).toEqual(['done', blue, blue, '10'])
    expect(pins[0]?.querySelector('text')?.textContent).toBe('1')
    const doing = pins[1]?.querySelector('circle')
    expect([pins[1]?.getAttribute('data-state'), doing?.getAttribute('fill'), doing?.getAttribute('stroke')]).toEqual(['doing', TOKENS.palettes.light.SURFACE, gray])
    expect(pins[1]?.querySelector('text')).toBeNull()
    expect(categoryColor({ id: 9, name: 'x', letter: 'x', order: 9, retired: false, color: 'unknown' })).toBe(gray)
  })
})

describe('쪽 CSS 달기', () => {
  it('만든 서식표가 되면 그것 하나로 갈아 끼우고 <style> 을 두지 않는다', () => {
    const host = document.createElement('div')
    const root = host.attachShadow({ mode: 'open' })
    adoptSheetCss(root, '.rp-page { color: red; }')
    adoptSheetCss(root, '.rp-page { color: blue; }')
    expect(root.adoptedStyleSheets).toHaveLength(1)
    expect(root.querySelector('style')).toBeNull()
  })

  it('만든 서식표가 없는 창이면 <style> 하나를 앞에 두고 다시 부르면 갈아 끼운다', () => {
    const doc = document.implementation.createHTMLDocument('')
    Object.defineProperty(doc, 'defaultView', { value: null })
    adoptSheetCss(doc, PRINT_CSS)
    adoptSheetCss(doc, SHEET_CSS + PRINT_CSS)
    const styles = doc.head.querySelectorAll('style')
    expect(styles).toHaveLength(1)
    expect(styles[0]?.textContent).toBe(SHEET_CSS + PRINT_CSS)
  })
})
