// Purpose: 개선 보고 층 작은 그림 — 보고 답 sketches 한 층을 인라인 SVG 하나로 짓는다(바깥 테 · 설비 상자 · 기둥 · 핀 점). 이름표는 싣지 않는다(UI-ACC-04 — 덮을 바에는 숨김).
// 좌표는 칸 단위 · 원점 왼쪽 아래(서버 그대로)라 SVG 에서는 y 를 뒤집는다. 점은 분류 색 + 분류 글자 하나(UI-ACC-03), 상태는 모양이다 — 완료는 찬 점, 진행 중은 흰 속 · 색 테.
// 색은 늘 밝은 판(종이는 어두운 테마에서도 흼)이고 글자는 DOM 글자 마디로만 넣는다.
import type { ImproveCategory, ImproveSketch } from '../../improve/types.ts'
import { TOKENS } from '../../tokens/gen/tokens.ts'

const SVG = 'http://www.w3.org/2000/svg'
const LIGHT = TOKENS.palettes.light
/** 점 반지름 — 캔버스 긴 변에 대한 몫(그림이 줄어도 점이 같은 몫으로 선다). */
export const PIN_SHARE = 0.022
/** 테 · 상자 선 굵기(그림 단위가 아니라 종이 mm 꼴 — non-scaling-stroke 의 px). */
const LINE_PX = 0.6

type MarkColors = Record<string, string>

/** 분류 색 열쇠 → 밝은 판 색(모르는 열쇠 · 분류 없음은 회색). */
export function categoryColor(category: ImproveCategory | null): string {
  const colors = LIGHT.SPACE_MARK_TEXT_COLORS as MarkColors
  return (category && colors[category.color]) || colors.gray || LIGHT.TEXT_MUTED
}

function node(doc: Document, name: string, attrs: Record<string, string | number>): SVGElement {
  const element = doc.createElementNS(SVG, name) as SVGElement
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, String(value))
  return element
}

/** 층 한 장 SVG — viewBox 는 캔버스 그대로, 비율을 지켜 칸 가운데에 선다. */
export function sketchSvg(doc: Document, sketch: ImproveSketch, categories: readonly ImproveCategory[], label: string): SVGElement {
  const width = sketch.w > 0 ? sketch.w : 1
  const height = sketch.h > 0 ? sketch.h : 1
  const svg = node(doc, 'svg', { viewBox: `0 0 ${width} ${height}`, preserveAspectRatio: 'xMidYMid meet', role: 'img', class: 'rp-sketch-svg' })
  svg.setAttribute('aria-label', label)
  const flip = (y: number, h: number) => height - y - h
  const stroke = { 'vector-effect': 'non-scaling-stroke', 'stroke-width': LINE_PX }
  svg.append(node(doc, 'rect', { x: 0, y: 0, width, height, fill: LIGHT.SPACE_CANVAS, stroke: LIGHT.BORDER_STRONG, ...stroke }))
  for (const box of sketch.units) {
    svg.append(node(doc, 'rect', { x: box.x, y: flip(box.y, box.h), width: box.w, height: box.h, fill: LIGHT.SPACE_BLOCK_FILL, stroke: LIGHT.SPACE_BORDER, ...stroke }))
  }
  for (const box of sketch.columns) {
    svg.append(node(doc, 'rect', { x: box.x, y: flip(box.y, box.h), width: box.w, height: box.h, fill: LIGHT.SPACE_HATCH }))
  }
  const radius = Math.max(width, height) * PIN_SHARE
  for (const pin of sketch.pins) {
    const category = pin.cat === null ? null : (categories.find((item) => item.id === pin.cat) ?? null)
    const color = categoryColor(category)
    const done = pin.state === 'done'
    const group = node(doc, 'g', { class: 'rp-pin', 'data-no': pin.no, 'data-state': pin.state })
    group.append(
      node(doc, 'circle', {
        cx: pin.x,
        cy: height - pin.y,
        r: radius,
        fill: done ? color : LIGHT.SURFACE,
        stroke: color,
        'stroke-width': radius * 0.32,
      }),
    )
    if (category?.letter) {
      const letter = node(doc, 'text', {
        x: pin.x,
        y: height - pin.y,
        'font-size': radius * 1.15,
        'font-weight': 700,
        'text-anchor': 'middle',
        'dominant-baseline': 'central',
        fill: done ? LIGHT.SURFACE : color,
      })
      letter.textContent = category.letter
      group.append(letter)
    }
    svg.append(group)
  }
  return svg
}
