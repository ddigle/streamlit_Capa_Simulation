// Purpose: 개선 보고 종이 문서 짓개 한 벌 — 쪽 CSS(밝은 판 토큰 · mm), 칸 · 쪽 DOM, 잰 칸 → 쪽 나눔 칸(Block). 재는 문서 · 인쇄 문서 · 미리 보기가 이 짓개 하나를 쓴다.
// 사용자 글(제목 · 자리 · 글 · 쓴 사람)은 textContent 로만 넣는다(HTML 로 풀지 않음 · 마크다운 풀지 않음). 카드 글은 자르지 않는다 — 쪽을 넘는 카드는
// 같은 글을 잘린 창(첫 줄 from 만큼 위로 민 고정 줄 높이 창)으로 이어 그린다. 목록 줄만 한 줄 · 말줄임이다.
// 종이는 늘 흰 밝은 판이고 글꼴은 시스템 글꼴 묶음(앱 @font-face 를 쓰지 않는다 — 인쇄 문서와 미리 보기의 줄바꿈이 같게).
import type { ImproveCategory, ImproveReportCard, ImproveReportLine, ImproveReportView } from '../../improve/types.ts'
import { TOKENS } from '../../tokens/gen/tokens.ts'
import { REPORT_PAGE_MM, bodyHeightPx, type Block, type Page, type Piece, type Section } from './paginate.ts'
import { categoryColor, sketchSvg } from './sketch.ts'
import { categoryOf, shortDay, spanText, usedCategories, type ListName, type Spec, type SpecSection } from './specs.ts'
import { SHEET, STATE_TEXT } from './texts.ts'

/** CSS px / mm(1in = 96px = 25.4mm — 재는 문서 · 인쇄 문서 · 미리 보기가 같은 셈). */
export const PX_PER_MM = 96 / 25.4
/** 쪽 틀 · 칸 치수(mm) — 머리 띠 · 쪽 번호 줄 · 카드 글 한 줄 · 목록 줄 · 사진 한 장. */
export const SHEET_MM = { band: 15, folio: 6, line: 4.6, row: 6.2, photoW: 46, photoH: 34.5 } as const

const LIGHT = TOKENS.palettes.light
const FONT = TOKENS.constants.FONT_FAMILY

/** 칸을 놓을 쪽 몸 높이(px) — 쪽 안 위 · 아래 여백(paginate)에서 머리 띠 · 쪽 번호 줄을 뺀다. */
export function sheetBodyPx(): number {
  return bodyHeightPx(PX_PER_MM) - (SHEET_MM.band + SHEET_MM.folio) * PX_PER_MM
}

/** 사진 칸 — 받음(blob 주소) · 없음(끝내 못 읽음) · 일시 실패 · 받는 중. */
export type PhotoCell = { kind: 'got'; url: string } | { kind: 'missing' } | { kind: 'later' } | { kind: 'wait' }
export type SheetInput = { view: ImproveReportView; photos: ReadonlyMap<string, PhotoCell> }

/** 종이 글 언어 — 재는 칸 · 쪽에 단다(앱 문서는 en 이라 한글 대체 글꼴이 달라지면 미리 보기 · 인쇄가 잰 줄과 다르게 접힌다). */
const PAPER_LANG = 'ko'

/** 쪽 CSS — 재는 문서 · 인쇄 문서는 문서 전체에, 미리 보기는 그림자 뿌리에 싣는다. */
export const SHEET_CSS = `
.rp-page, .rp-measure { box-sizing: border-box; font-family: ${FONT}; font-size: 3.2mm; line-height: 1.35; color: ${LIGHT.TEXT}; }
.rp-page *, .rp-measure * { box-sizing: border-box; }
.rp-page { position: relative; width: ${REPORT_PAGE_MM.width}mm; height: ${REPORT_PAGE_MM.height}mm; padding: ${REPORT_PAGE_MM.top}mm ${REPORT_PAGE_MM.side}mm ${REPORT_PAGE_MM.foot}mm; background: ${LIGHT.SURFACE}; overflow: hidden; }
.rp-measure { position: absolute; left: 0; top: 0; width: ${REPORT_PAGE_MM.width - 2 * REPORT_PAGE_MM.side}mm; visibility: hidden; }
.rp-band { height: ${SHEET_MM.band}mm; padding-top: 1.5mm; border-bottom: 0.3mm solid ${LIGHT.TEXT}; overflow: hidden; }
.rp-band-line { display: flex; align-items: baseline; justify-content: space-between; gap: 4mm; }
.rp-band-title { font-size: 5.4mm; font-weight: 700; white-space: nowrap; }
.rp-band-range { font-size: 3.8mm; font-weight: 700; white-space: nowrap; }
.rp-band-sub { margin-top: 0.8mm; color: ${LIGHT.TEXT_MUTED}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rp-body { position: relative; overflow: hidden; }
.rp-piece { position: absolute; left: 0; right: 0; overflow: hidden; }
.rp-folio { position: absolute; left: ${REPORT_PAGE_MM.side}mm; right: ${REPORT_PAGE_MM.side}mm; bottom: ${REPORT_PAGE_MM.foot}mm; height: ${SHEET_MM.folio}mm; display: flex; align-items: flex-end; justify-content: space-between; color: ${LIGHT.TEXT_MUTED}; font-size: 2.8mm; }
.rp-tiles { display: grid; grid-template-columns: 1fr 4mm 1fr 4mm 1fr 1fr; gap: 0 2mm; align-items: center; padding-top: 4mm; }
.rp-tile { border: 0.3mm solid ${LIGHT.BORDER}; border-radius: 2mm; padding: 2mm 3mm; background: ${LIGHT.SURFACE_SUBTLE}; }
.rp-tile[data-dash] { border-style: dashed; border-color: ${LIGHT.BORDER_STRONG}; background: ${LIGHT.SURFACE}; margin-left: 2mm; }
.rp-tile-name { color: ${LIGHT.TEXT_MUTED}; }
.rp-tile-value { font-size: 7mm; font-weight: 700; line-height: 1.15; }
.rp-tile-op { text-align: center; color: ${LIGHT.TEXT_MUTED}; }
.rp-bars { display: grid; grid-template-columns: 1fr 1fr; gap: 0 8mm; padding-top: 5mm; }
.rp-bars-title, .rp-caption { font-size: 3.6mm; font-weight: 700; }
.rp-caption { padding-top: 5mm; padding-bottom: 1mm; }
.rp-bar { display: grid; grid-template-columns: 22mm 1fr 8mm; gap: 2mm; align-items: center; height: 6.5mm; }
.rp-bar-name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rp-bar-track { height: 3mm; }
.rp-bar-fill { height: 100%; border-radius: 1.5mm; min-width: 1mm; }
.rp-bar-count { font-weight: 700; }
.rp-sketches { display: grid; grid-template-columns: repeat(3, 1fr); gap: 3mm; padding-top: 1mm; }
.rp-sketch-name { font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; padding-bottom: 0.8mm; }
.rp-sketch-box { height: 42mm; border: 0.3mm solid ${LIGHT.BORDER}; border-radius: 1.5mm; padding: 1.5mm; }
.rp-sketch-svg { display: block; width: 100%; height: 100%; }
.rp-legend { display: flex; flex-wrap: wrap; gap: 1.5mm 5mm; padding-top: 3mm; color: ${LIGHT.TEXT}; }
.rp-legend-item { display: inline-flex; align-items: center; gap: 1.2mm; white-space: nowrap; }
.rp-dot { display: inline-flex; align-items: center; justify-content: center; flex: none; width: 3.6mm; height: 3.6mm; border-radius: 50%; border: 0.45mm solid currentColor; color: ${LIGHT.SURFACE}; font-size: 2.2mm; font-weight: 700; line-height: 1; }
.rp-dot[data-hollow] { background: ${LIGHT.SURFACE}; }
.rp-none { color: ${LIGHT.TEXT_MUTED}; padding: 1mm 0; }
.rp-row { display: grid; grid-template-columns: 1.7fr 1.4fr 0.9fr 0.6fr 0.9fr; gap: 0 2mm; align-items: center; height: ${SHEET_MM.row}mm; border-bottom: 0.2mm solid ${LIGHT.BORDER}; }
.rp-row > span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }
.rp-row-title { display: flex; align-items: center; gap: 1.5mm; font-weight: 700; }
.rp-row-title > span:last-child { overflow: hidden; text-overflow: ellipsis; }
.rp-row-place, .rp-row-author { color: ${LIGHT.TEXT_MUTED}; }
.rp-row-span { text-align: right; color: ${LIGHT.TEXT_MUTED}; font-variant-numeric: tabular-nums; }
.rp-card { display: grid; grid-template-columns: ${2 * SHEET_MM.photoW + 3}mm 1fr; gap: 0 4mm; padding: 3.5mm 0; border-bottom: 0.3mm solid ${LIGHT.BORDER}; }
.rp-card[data-cont] { padding-top: 0; }
.rp-card-photos { display: grid; grid-template-columns: ${SHEET_MM.photoW}mm ${SHEET_MM.photoW}mm; gap: 3mm; align-self: start; }
.rp-photo { margin: 0; }
.rp-photo-box { width: ${SHEET_MM.photoW}mm; height: ${SHEET_MM.photoH}mm; border-radius: 1.5mm; overflow: hidden; background: ${LIGHT.SURFACE_SUBTLE}; border: 0.3mm solid ${LIGHT.BORDER}; display: flex; align-items: center; justify-content: center; color: ${LIGHT.TEXT_MUTED}; font-size: 2.8mm; text-align: center; }
.rp-photo-box[data-mark] { border-style: dashed; border-color: ${LIGHT.BORDER_STRONG}; color: ${LIGHT.TEXT}; font-weight: 700; }
.rp-photo-box > img { display: block; width: 100%; height: 100%; object-fit: cover; }
.rp-photo-cap { margin-top: 0.8mm; color: ${LIGHT.TEXT_MUTED}; font-size: 2.8mm; }
.rp-card-main { min-width: 0; }
.rp-card-head { padding-bottom: 1.5mm; }
.rp-card-title { font-size: 4.2mm; font-weight: 700; overflow-wrap: anywhere; }
.rp-card-place { color: ${LIGHT.TEXT_MUTED}; overflow-wrap: anywhere; }
.rp-card-meta { display: flex; align-items: center; gap: 1.5mm; color: ${LIGHT.TEXT_MUTED}; overflow-wrap: anywhere; }
.rp-card-mark { display: inline-block; margin-top: 1mm; padding: 0.3mm 1.5mm; border: 0.3mm dashed ${LIGHT.BORDER_STRONG}; font-weight: 700; }
.rp-card-window { overflow: hidden; }
.rp-card-text { white-space: pre-wrap; overflow-wrap: anywhere; line-height: ${SHEET_MM.line}mm; font-size: 3.3mm; }
`

/** 인쇄 문서에만 — 쪽 크기 · 여백 0 · 쪽마다 끊음 · 색 그대로(앱 전역 @page 와 부딪히지 않게 숨은 문서 안에서만). */
export const PRINT_CSS = `
@page { size: ${REPORT_PAGE_MM.width}mm ${REPORT_PAGE_MM.height}mm; margin: 0; }
html, body { margin: 0; padding: 0; background: ${LIGHT.SURFACE}; }
* { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.rp-page { break-after: page; }
.rp-page:last-child { break-after: auto; }
`

/** 쪽 CSS 를 문서 · 그림자 뿌리에 단다 — 만든 서식표(CSP style-src 'self' 아래에서도 선다 — space/bridge 와 같은 길, 서식표는 그 문서의
 *  창에서 만든다), 못 쓰면 <style>. 다시 부르면 앞 것을 갈아 끼운다. */
export function adoptSheetCss(root: Document | ShadowRoot, css: string): void {
  const doc: Document = root.nodeType === Node.DOCUMENT_NODE ? (root as Document) : (root as ShadowRoot).ownerDocument
  const Sheet = (doc.defaultView as (Window & typeof globalThis) | null)?.CSSStyleSheet
  if (Sheet && 'replaceSync' in Sheet.prototype && Array.isArray(root.adoptedStyleSheets)) {
    const sheet = new Sheet()
    sheet.replaceSync(css)
    root.adoptedStyleSheets = [sheet]
    return
  }
  const style = doc.createElement('style')
  style.dataset.rpSheet = ''
  style.textContent = css
  const host = root.nodeType === Node.DOCUMENT_NODE ? (root as Document).head : (root as ShadowRoot)
  host.querySelector('style[data-rp-sheet]')?.remove()
  host.prepend(style)
}

function el<K extends keyof HTMLElementTagNameMap>(doc: Document, tag: K, className: string, text?: string): HTMLElementTagNameMap[K] {
  const node = doc.createElement(tag)
  if (className) node.className = className
  if (text !== undefined) node.textContent = text
  return node
}

/** 분류 점 — 분류 색 + 글자 하나(UI-ACC-03). 분류 없음은 회색 빈 점. hollow 는 진행 중(흰 속 · 색 테 · 색 글자). */
function dot(doc: Document, category: ImproveCategory | null, hollow = false): HTMLElement {
  const node = el(doc, 'span', 'rp-dot', category?.letter ?? '')
  const color = categoryColor(category)
  node.style.borderColor = color
  if (hollow || !category) {
    node.dataset.hollow = ''
    node.style.color = color
  } else node.style.background = color
  node.setAttribute('aria-hidden', 'true')
  return node
}

function categoryName(category: ImproveCategory | null): string {
  return category?.name ?? SHEET.noCategory
}

function rangeText(view: ImproveReportView): string {
  return `${shortDay(view.range.from)} ~ ${shortDay(view.range.to)}`
}

function tile(doc: Document, name: string, value: number, dash = false): HTMLElement {
  const node = el(doc, 'div', 'rp-tile')
  if (dash) node.dataset.dash = ''
  node.append(el(doc, 'div', 'rp-tile-name', name), el(doc, 'div', 'rp-tile-value', String(value)))
  return node
}

function tiles(doc: Document, view: ImproveReportView): HTMLElement {
  const node = el(doc, 'div', 'rp-tiles')
  const { tally } = view
  node.append(
    tile(doc, SHEET.total, tally.total),
    el(doc, 'span', 'rp-tile-op', '='),
    tile(doc, SHEET.done, tally.done),
    el(doc, 'span', 'rp-tile-op', '+'),
    tile(doc, SHEET.doing, tally.doing),
    tile(doc, SHEET.started, tally.started, true),
  )
  return node
}

function barColumn(doc: Document, title: string, items: readonly { name: string; count: number; color: string; category?: ImproveCategory | null }[]): HTMLElement {
  const column = el(doc, 'div', 'rp-bars-col')
  column.append(el(doc, 'div', 'rp-bars-title', title))
  const most = Math.max(1, ...items.map((item) => item.count))
  for (const item of items) {
    const line = el(doc, 'div', 'rp-bar')
    const track = el(doc, 'div', 'rp-bar-track')
    const fill = el(doc, 'div', 'rp-bar-fill')
    fill.style.width = `${(item.count / most) * 100}%`
    fill.style.background = item.color
    track.append(fill)
    const name = el(doc, 'span', 'rp-bar-name')
    if (item.category !== undefined) name.append(dot(doc, item.category), doc.createTextNode(` ${item.name}`))
    else name.textContent = item.name
    line.append(name, track, el(doc, 'span', 'rp-bar-count', String(item.count)))
    column.append(line)
  }
  return column
}

function bars(doc: Document, view: ImproveReportView): HTMLElement {
  const node = el(doc, 'div', 'rp-bars')
  const floors = view.tally.by_floor.map((item) => ({ name: item.label, count: item.count, color: LIGHT.BORDER_STRONG }))
  const cats = view.tally.by_cat.map((item) => {
    const category = categoryOf(view.categories, item.cat)
    return { name: categoryName(category), count: item.count, color: categoryColor(category), category }
  })
  node.append(barColumn(doc, SHEET.byFloor, floors), barColumn(doc, SHEET.byCat, cats))
  return node
}

function sketches(doc: Document, view: ImproveReportView, group: Extract<Spec, { draw: 'sketches' }>['sketches']): HTMLElement {
  const node = el(doc, 'div', 'rp-sketches')
  for (const sketch of group) {
    const name = `${sketch.label} · ${sketch.pins.length}`
    const figure = el(doc, 'div', 'rp-sketch')
    const box = el(doc, 'div', 'rp-sketch-box')
    box.append(sketchSvg(doc, sketch, view.categories, name))
    figure.append(el(doc, 'div', 'rp-sketch-name', name), box)
    node.append(figure)
  }
  return node
}

function legend(doc: Document, view: ImproveReportView): HTMLElement {
  const node = el(doc, 'div', 'rp-legend')
  const item = (mark: HTMLElement, text: string) => {
    const span = el(doc, 'span', 'rp-legend-item')
    span.append(mark, doc.createTextNode(text))
    node.append(span)
  }
  for (const category of usedCategories(view)) item(dot(doc, category), categoryName(category))
  const plain = { id: 0, name: '', letter: '', order: 0, retired: false, color: 'gray' }
  item(dot(doc, plain), SHEET.done)
  item(dot(doc, plain, true), SHEET.doing)
  return node
}

/** 층 · 그때 이름 — 빈 쪽은 뺀다(그때 이름이 없는 카드가 「C1 2F · 」 로 끝나지 않게). */
export function placeText(line: Pick<ImproveReportLine, 'floor_label' | 'place'>): string {
  return [line.floor_label, line.place].filter(Boolean).join(' · ')
}

function row(doc: Document, view: ImproveReportView, list: ListName, line: ImproveReportLine): HTMLElement {
  const node = el(doc, 'div', 'rp-row')
  node.dataset.list = list
  node.dataset.no = String(line.no)
  const title = el(doc, 'span', 'rp-row-title')
  title.append(dot(doc, categoryOf(view.categories, line.cat), line.state === 'doing'), el(doc, 'span', '', line.title))
  node.append(
    title,
    el(doc, 'span', 'rp-row-place', placeText(line)),
    el(doc, 'span', 'rp-row-author', line.author),
    el(doc, 'span', 'rp-row-state', STATE_TEXT[line.state]),
    el(doc, 'span', 'rp-row-span', spanText(line.before, line.after)),
  )
  return node
}

function photo(doc: Document, input: SheetInput, path: string | null, caption: string): HTMLElement {
  const figure = el(doc, 'figure', 'rp-photo')
  const box = el(doc, 'div', 'rp-photo-box')
  const cell = path ? input.photos.get(path) : undefined
  if (!path) box.textContent = SHEET.noPhoto
  else if (cell?.kind === 'got') {
    const image = el(doc, 'img', '')
    image.alt = caption
    image.decoding = 'sync'
    image.src = cell.url
    box.append(image)
  } else if (cell?.kind === 'missing') {
    box.dataset.mark = 'missing'
    box.textContent = SHEET.photoMissing
  } else if (cell?.kind === 'later') {
    box.dataset.mark = 'later'
    box.textContent = SHEET.photoLater
  } else box.dataset.wait = ''
  figure.append(box, el(doc, 'figcaption', 'rp-photo-cap', caption))
  return figure
}

/** 카드 칸 — slice 를 주면 그 조각(머리 · 줄 창 · 꼬리)만, 없으면 칸 전체(재기). */
function card(doc: Document, input: SheetInput, item: ImproveReportCard, slice?: { head: boolean; from: number; to: number; line: number }): HTMLElement {
  const node = el(doc, 'div', 'rp-card')
  node.dataset.no = String(item.no)
  const head = slice ? slice.head : true
  const photos = el(doc, 'div', 'rp-card-photos')
  const main = el(doc, 'div', 'rp-card-main')
  if (head) {
    photos.append(
      photo(doc, input, item.cover.before, `${SHEET.before} ${shortDay(item.before)}`),
      photo(doc, input, item.cover.after, item.after ? `${SHEET.after} ${shortDay(item.after)}` : SHEET.after),
    )
    const top = el(doc, 'div', 'rp-card-head')
    const category = categoryOf(input.view.categories, item.cat)
    const meta = el(doc, 'div', 'rp-card-meta')
    meta.append(dot(doc, category), el(doc, 'span', '', `${categoryName(category)} · ${SHEET.author(item.author)}`))
    top.append(el(doc, 'div', 'rp-card-title', item.title), el(doc, 'div', 'rp-card-place', placeText(item)), meta)
    if (item.text === null) top.append(el(doc, 'div', 'rp-card-mark', SHEET.textMissing))
    main.append(top)
  } else node.dataset.cont = ''
  const window = el(doc, 'div', 'rp-card-window')
  const text = el(doc, 'div', 'rp-card-text', item.text ?? '')
  if (slice) {
    window.style.height = `${(slice.to - slice.from) * slice.line}px`
    text.style.marginTop = `${-slice.from * slice.line}px`
  }
  window.append(text)
  main.append(window)
  node.append(photos, main)
  return node
}

/** 칸 하나(재기 — 칸 전체). */
export function buildSpec(doc: Document, spec: Spec, input: SheetInput): HTMLElement {
  const { view } = input
  if (spec.kind === 'row') return row(doc, view, spec.list, spec.line)
  if (spec.kind === 'card') return card(doc, input, spec.card)
  switch (spec.draw) {
    case 'tiles':
      return tiles(doc, view)
    case 'bars':
      return bars(doc, view)
    case 'caption':
      return el(doc, 'div', 'rp-caption', spec.text)
    case 'sketches':
      return sketches(doc, view, spec.sketches)
    case 'legend':
      return legend(doc, view)
    case 'none':
      return el(doc, 'div', 'rp-none', spec.text)
  }
}

/** 카드 칸 잰 값 → 쪽 나눔 칸. head = 글 첫 줄 위까지, foot = 칸 끝 − 글 끝, least = 사진 칸 끝(첫 조각이 사진을 다 담게). */
export function cardBlock(id: string, node: HTMLElement, line: number): Block {
  const box = node.getBoundingClientRect()
  const text = node.querySelector('.rp-card-text')?.getBoundingClientRect()
  const photos = node.querySelector('.rp-card-photos')?.getBoundingClientRect()
  const head = text ? text.top - box.top : box.height
  const lines = text && line > 0 ? Math.round(text.height / line) : 0
  const foot = Math.max(0, box.height - head - lines * line)
  const least = photos ? photos.bottom - box.top : 0
  return { kind: 'card', id, head, line, lines, foot, least }
}

/** 칸 목록을 재는 문서에서 재어 쪽 나눔 섹션으로 — 문서는 SHEET_CSS 를 실은 것(글꼴이 선 뒤). */
export function measureSections(doc: Document, sections: readonly SpecSection[], input: SheetInput): Section[] {
  const host = el(doc, 'div', 'rp-measure')
  host.lang = PAPER_LANG
  doc.body.append(host)
  try {
    const built = sections.map((section) => section.specs.map((spec) => ({ spec, node: host.appendChild(buildSpec(doc, spec, input)) })))
    const probe = host.querySelector('.rp-card-text')
    const view = doc.defaultView
    const style = probe && view ? Number.parseFloat(view.getComputedStyle(probe).lineHeight) : Number.NaN
    const line = Number.isFinite(style) && style > 0 ? style : SHEET_MM.line * PX_PER_MM
    return sections.map((section, index) => ({
      id: section.id,
      blocks: (built[index] ?? []).map(({ spec, node }): Block => {
        if (spec.kind === 'card') return cardBlock(spec.id, node, line)
        const height = node.getBoundingClientRect().height
        if (spec.kind === 'row') return { kind: 'row', id: spec.id, list: spec.list, height }
        return { kind: 'fixed', id: spec.id, height, keep: spec.keep ?? false }
      }),
    }))
  } finally {
    host.remove()
  }
}

const SECTION_TITLE: Record<Page['section'], string> = { summary: SHEET.title, done: SHEET.doneTitle, lists: SHEET.listsTitle }

function band(doc: Document, view: ImproveReportView, section: Page['section']): HTMLElement {
  const node = el(doc, 'div', 'rp-band')
  const line = el(doc, 'div', 'rp-band-line')
  line.append(el(doc, 'span', 'rp-band-title', SECTION_TITLE[section]), el(doc, 'span', 'rp-band-range', rangeText(view)))
  const parts = [view.filter.head, SHEET.made(shortDay(view.range.made))]
  if (view.range.view_day !== view.range.to) parts.push(SHEET.viewDay(shortDay(view.range.view_day)))
  node.append(line, el(doc, 'div', 'rp-band-sub', parts.join(' · ')))
  return node
}

function continuesText(view: ImproveReportView, continues: string): string {
  if (continues === 'done' || continues === 'doing' || continues === 'listed') return SHEET.continues(SHEET.listName[continues])
  const no = Number(continues.replace(/^card-/, ''))
  const item = view.done.find((one) => one.no === no)
  return SHEET.continues(item ? item.title : continues)
}

/** 쪽 하나 — 머리 띠 · 몸(조각마다 잰 자리 · 높이) · 쪽 번호 줄. specs 는 칸 id → 칸, line 은 카드 글 한 줄(px). */
export function buildPage(doc: Document, input: SheetInput, page: Page, at: { index: number; count: number }, specs: ReadonlyMap<string, Spec>, line: number): HTMLElement {
  const node = el(doc, 'section', 'rp-page')
  node.lang = PAPER_LANG
  node.dataset.section = page.section
  if (page.overflow) node.dataset.overflow = ''
  const body = el(doc, 'div', 'rp-body')
  body.style.height = `${sheetBodyPx()}px`
  for (const piece of page.pieces) body.append(pieceNode(doc, input, piece, specs, line))
  const folio = el(doc, 'div', 'rp-folio')
  folio.append(el(doc, 'span', '', page.continues ? continuesText(input.view, page.continues) : ''), el(doc, 'span', '', SHEET.folio(at.index + 1, at.count)))
  node.append(band(doc, input.view, page.section), body, folio)
  return node
}

function pieceNode(doc: Document, input: SheetInput, piece: Piece, specs: ReadonlyMap<string, Spec>, line: number): HTMLElement {
  const holder = el(doc, 'div', 'rp-piece')
  holder.style.top = `${piece.top}px`
  holder.style.height = `${piece.height}px`
  holder.dataset.id = piece.id
  const spec = specs.get(piece.id)
  if (!spec) return holder
  if (piece.kind === 'card' && spec.kind === 'card') holder.append(card(doc, input, spec.card, { head: piece.head, from: piece.from, to: piece.to, line }))
  else holder.append(buildSpec(doc, spec, input))
  return holder
}

/** 칸 id → 칸(쪽 짓기가 조각에서 칸을 찾는다). */
export function specIndex(sections: readonly SpecSection[]): Map<string, Spec> {
  return new Map(sections.flatMap((section) => section.specs.map((spec) => [spec.id, spec] as const)))
}

/** 카드 글 한 줄(px) — 잰 섹션의 첫 카드 칸 값, 없으면 치수 그대로. */
export function lineOf(sections: readonly Section[]): number {
  for (const section of sections) {
    for (const block of section.blocks) if (block.kind === 'card') return block.line
  }
  return SHEET_MM.line * PX_PER_MM
}
