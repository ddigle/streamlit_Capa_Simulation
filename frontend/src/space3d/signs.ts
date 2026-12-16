// Purpose: 설비 표지 — 덧표시(운영 비가동 「II」 · 미확인 「!」)와 표지 글(단축 일수 · 상태 · 효율 차이)을 글자판 한 장에 그려, 둘러보기는 설비 위에 뜬 표지로 걷기는 옆면 이름판 아래 판으로 세운다.
// 짜임(planSigns) · 크기와 자리(signBox) · 옆면 자리(sidePlate · signPanel)는 순수 함수라 캔버스 없이 시험한다. 뜬 표지는 설비 수와 상관없이 기하 하나 ·
// 그리기 부름 하나다 — 네 꼭짓점이 모두 윗면 가운데에 있고 꼭짓점 셰이더가 signBox 와 같은 식으로 화면 px 로 편다. 어느 쪽에서 보든 화면에 비친 이름판 위로
// 비켜 서고, 윗면이 작게 보여 자리가 없을 때만 이름판에 걸친다. 흐린 설비의 표지는 흐리지 않는다.
import * as THREE from 'three'
import { PLINTH_M, SIGN_FIT, SIGN_HIDE_PX, SIGN_LIFT, SIGN_MAX_PX, SIGN_MIN_PX, SIGN_PANEL_M, SIGN_WIDE_MIN_PX } from './dims.ts'
import { canvas2d, fontFamily, roundRect, texture, type ScenePalette } from './materials.ts'
import type { Rect, UnitBox, Vec2 } from './types.ts'
import type { UnitMark } from './unitPaint.ts'

/** 표지로 다는 덧표시(왼쪽부터) — 정지 중은 빗금이, 지연 · 보관은 면 색이 말한다. */
export const SIGN_MARKS = ['offline', 'flag'] as const satisfies readonly UnitMark[]
export type SignMark = (typeof SIGN_MARKS)[number]

/** 글자판 짜임의 기준 px(칸 높이 64 일 때) — 폭 · 표식 칸 · 글 · 글 좌우 여백 · 칸 가장자리. */
const PAGE_W = 1024
const CELL_H = 64
const PAGE_H_MAX = 2048
const MARK_W = 60
const TEXT_PX = 40
const TEXT_PAD = 28
const CELL_EDGE = 2
/** 칸 사이 틈 — 굵은 테가 칸 끝까지 닿아, 붙여 놓으면 줄여 그릴 때 이웃 칸의 테가 가는 줄로 번진다. */
export const CELL_GAP = 8

/** 표지 한 칸 — 같은 꼴은 설비가 여럿이어도 한 칸이다. x · y · w 는 기준 px(글자판 배율 scale 을 곱하기 앞). */
export type SignCell = { marks: readonly SignMark[]; text: string; fill: string; ink: string; strong: boolean; x: number; y: number; w: number }
export type SignPlan = {
  cells: readonly SignCell[]
  /** 설비 차례 → 칸(표지가 없으면 null). */
  of: readonly (number | null)[]
  /** 글자판 크기(px)와 배율 — 칸이 많으면 반으로 줄인다. */
  pageW: number
  pageH: number
  scale: number
}

/** 설비들의 표지를 칸으로 모아 왼쪽부터 놓는다 — 표지가 하나도 없으면 null(묶음을 만들지 않는다). measure 는 굵은 TEXT_PX 글의 폭. */
export function planSigns(units: readonly Pick<UnitBox, 'marks' | 'sign' | 'fill' | 'ink'>[], measure: (text: string) => number): SignPlan | null {
  const cells: SignCell[] = []
  const seen = new Map<string, number>()
  let x = 0
  let y = 0
  const of = units.map((unit) => {
    const marks = SIGN_MARKS.filter((mark) => unit.marks.includes(mark))
    const text = unit.sign?.text ?? ''
    if (marks.length === 0 && !text) return null
    const strong = unit.sign?.strong === true
    const key = JSON.stringify([marks, text, ...(text ? [unit.fill, unit.ink, strong] : [])])
    const found = seen.get(key)
    if (found !== undefined) return found
    const w = marks.length * MARK_W + (text ? Math.ceil(measure(text)) + TEXT_PAD : 0) + CELL_EDGE * 2
    if (x > 0 && x + w > PAGE_W) {
      x = 0
      y += CELL_H + CELL_GAP
    }
    cells.push({ marks, text, fill: unit.fill, ink: unit.ink, strong, x, y, w })
    seen.set(key, cells.length - 1)
    x += w + CELL_GAP
    return cells.length - 1
  })
  if (cells.length === 0) return null
  const scale = y + CELL_H > PAGE_H_MAX ? 0.5 : 1
  return { cells, of, pageW: PAGE_W * scale, pageH: 2 ** Math.ceil(Math.log2((y + CELL_H) * scale)), scale }
}

export type SignUv = { u0: number; v0: number; u1: number; v1: number }

/** 칸의 꼴 — 전체 가로세로 비 · 글만 남길 때의 비(덧표시와 글이 함께일 때만, 아니면 0) · UV · 글이 시작하는 u. */
export function signShape(plan: SignPlan, cell: SignCell): { ratio: number; textRatio: number; uv: SignUv; textU: number } {
  const [W, H] = [plan.pageW / plan.scale, plan.pageH / plan.scale]
  const textX = cell.x + CELL_EDGE + cell.marks.length * MARK_W
  return {
    ratio: cell.w / CELL_H,
    textRatio: cell.text && cell.marks.length > 0 ? (cell.x + cell.w - CELL_EDGE - textX) / CELL_H : 0,
    uv: { u0: cell.x / W, u1: (cell.x + cell.w) / W, v1: 1 - cell.y / H, v0: 1 - (cell.y + CELL_H) / H },
    textU: textX / W,
  }
}

/** 화면에 비친 윗면(px, 윗면 가운데가 원점 · 위가 +) — 이름판의 네 귀퉁이(둘레 차례)와 윗면 먼 귀퉁이의 높이. */
export type SignTop = { plate: readonly Vec2[]; far: number }

/** 이름판이 표지 폭(가운데에서 ±half) 안에서 가장 높이 올라온 자리 — 겹치는 변이 없으면 −∞. */
export function plateRise(plate: readonly Vec2[], half: number): number {
  let rise = -Infinity
  plate.forEach((a, i) => {
    const b = plate[(i + 1) % plate.length] ?? a
    const lo = Math.max(Math.min(a.x, b.x), -half)
    const hi = Math.min(Math.max(a.x, b.x), half)
    if (lo > hi) return
    const run = b.x - a.x
    const at = (x: number) => a.y + ((x - a.x) / run) * (b.y - a.y)
    rise = Math.max(rise, ...(Math.abs(run) < 0.001 ? [a.y, b.y] : [at(lo), at(hi)]))
  })
  return rise
}

/**
 * 뜬 표지의 화면 크기 · 자리 — up 은 윗면 가운데에서 먼 변까지의 화면 높이, wide 는 윗면의 화면 폭(px). 높이는 SIGN_MIN_PX ~ SIGN_MAX_PX 이되 윗면을
 * 넘지 않고, 폭이 모자라면 줄인다. 덧표시까지는 못 들고 글만 들면 글만 남긴다. 작은 상자(폭 SIGN_WIDE_MIN_PX · 표지 높이 SIGN_HIDE_PX 미만)는
 * 숨긴다(height 0). bottom 은 윗면 가운데에서 표지 아래 끝까지 — 먼 변 안쪽에 붙이고, 비스듬히 돌아 그 자리에 이름판(top)이 올라오면 이름판 위로 올린다.
 * 올려도 표지의 SIGN_MIN_PX 만큼은 윗면 먼 귀퉁이 아래에 남긴다 — 멀리서(가장 작은 표지) 윗면 밖으로 나가지 않고, 다가서도 이웃 쪽으로 조금만 내민다. 셰이더(signVertex)가
 * 같은 식이다.
 */
export function signBox(up: number, wide: number, ratio: number, textRatio: number, top: SignTop | null = null): { height: number; bottom: number; textOnly: boolean } {
  const cap = Math.min(Math.max(SIGN_MIN_PX, Math.min(SIGN_MAX_PX, up * 0.5)), up * SIGN_FIT)
  let height = Math.min(cap, wide / ratio)
  const textOnly = textRatio > 0 && height < cap
  if (textOnly) height = Math.min(cap, wide / textRatio)
  if (wide < SIGN_WIDE_MIN_PX || height < SIGN_HIDE_PX) height = 0
  const rest = Math.max(up - SIGN_LIFT * height, -0.5 * height)
  const clear = top ? Math.min(plateRise(top.plate, (height * (textOnly ? textRatio : ratio)) / 2), top.far - Math.min(height, SIGN_MIN_PX)) : rest
  return { height, bottom: Math.max(rest, clear), textOnly }
}

// ── 상자 위 자리 ─────────────────────────────────────────────────────────

/** 설비 상자 윗면의 높이 — 받침보다 낮은 상자는 없다. */
export function unitTopM(unit: Pick<UnitBox, 'height'>): number {
  return Math.max(PLINTH_M + 0.2, unit.height)
}

/** 설비 옆면 넷 — 면 가운데 · 바깥 법선 · 길이. */
export function unitFaces(r: Rect): { c: Vec2; n: Vec2; len: number }[] {
  const cx = r.x + r.w / 2
  const cz = r.y + r.h / 2
  return [
    { c: { x: cx, y: r.y + r.h }, n: { x: 0, y: 1 }, len: r.w },
    { c: { x: cx, y: r.y }, n: { x: 0, y: -1 }, len: r.w },
    { c: { x: r.x + r.w, y: cz }, n: { x: 1, y: 0 }, len: r.h },
    { c: { x: r.x, y: cz }, n: { x: -1, y: 0 }, len: r.h },
  ]
}

/** 설비 윗면 이름판 크기(4:1) — 긴 변을 따르고, 세로로 긴 상자면 돌린다. */
export function plateLayout(rect: Rect): { w: number; h: number; turned: boolean } {
  const turned = rect.h > rect.w * 1.25
  const long = turned ? rect.h : rect.w
  const short = turned ? rect.w : rect.h
  const w = Math.max(0.2, Math.min(long * 0.82, short * 0.82 * 4, 4.8))
  return { w, h: w / 4, turned }
}

/** 옆면에 붙는 판 하나 — 폭 · 높이 · 판 가운데 높이(m). */
export type SidePlate = { w: number; h: number; y: number }

/** 옆면 이름판(위쪽 띠, 4:1) — 면이 1 m 미만이거나 받침에 닿을 만큼 낮은 상자면 없다. */
export function sidePlate(len: number, height: number): SidePlate | null {
  if (len < 1) return null
  const w = Math.min(len * 0.6, 1.8)
  const h = w / 4
  const y = height - 0.2 - h / 2
  return y - h / 2 < PLINTH_M + 0.05 ? null : { w, h, y }
}

/** 옆면 표지 판 — 이름판 바로 아래(이름판이 없으면 그 자리)에, 면 폭과 받침 위 남은 높이에 맞춰 줄인다. 좁은 면 · 자리가 없으면 없다. */
export function signPanel(len: number, height: number, ratio: number): SidePlate | null {
  if (len < 0.6) return null
  const name = sidePlate(len, height)
  const top = name ? name.y - name.h / 2 - 0.06 : height - 0.2
  const h = Math.min(SIGN_PANEL_M, (len * 0.94) / ratio, top - PLINTH_M - 0.05)
  return h < 0.12 ? null : { w: h * ratio, h, y: top - h / 2 }
}

// ── 그리기(캔버스 · three — 시험은 부르지 않는다) ───────────────────────────

/** 굵은 글 TEXT_PX 의 폭을 재는 칸. */
export function signMeasure(): (text: string) => number {
  const { ctx } = canvas2d(8, 8)
  ctx.font = `700 ${TEXT_PX}px ${fontFamily()}`
  return (text) => ctx.measureText(text).width
}

/** 표지 글자판 — 덧표시는 도면과 같은 꼴(비가동 = 바탕색 원에 두 막대, 미확인 = 칠한 원에 「!」), 글은 설비 면 색 알약이고 strong 은 굵은 테를 두른다. */
export function signTexture(plan: SignPlan, palette: ScenePalette, anisotropy: number): THREE.CanvasTexture {
  const { canvas, ctx } = canvas2d(plan.pageW, plan.pageH)
  const font = fontFamily()
  ctx.scale(plan.scale, plan.scale)
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.lineJoin = 'round'
  for (const cell of plan.cells) {
    const mid = cell.y + CELL_H / 2
    let x = cell.x + CELL_EDGE
    for (const mark of cell.marks) {
      const at = x + MARK_W / 2 - 1
      ctx.beginPath()
      ctx.arc(at, mid, 25, 0, Math.PI * 2)
      ctx.fillStyle = mark === 'flag' ? palette.flagFill : palette.surface
      ctx.fill()
      ctx.lineWidth = mark === 'flag' ? 3 : 5
      ctx.strokeStyle = mark === 'flag' ? palette.surface : palette.text
      ctx.stroke()
      ctx.fillStyle = mark === 'flag' ? palette.flagInk : palette.text
      if (mark === 'flag') {
        ctx.font = `800 42px ${font}`
        ctx.fillText('!', at, mid + 2)
      } else {
        ctx.fillRect(at - 10, mid - 12, 7, 24)
        ctx.fillRect(at + 3, mid - 12, 7, 24)
      }
      x += MARK_W
    }
    if (!cell.text) continue
    const w = cell.x + cell.w - CELL_EDGE - x
    roundRect(ctx, x + 4, cell.y + 6, w - 8, CELL_H - 12, 13)
    ctx.fillStyle = cell.fill
    ctx.fill()
    ctx.lineWidth = cell.strong ? 11 : 4
    ctx.strokeStyle = palette.surface
    ctx.stroke()
    if (cell.strong) {
      ctx.lineWidth = 6
      ctx.strokeStyle = palette.imminent
      ctx.stroke()
    }
    ctx.fillStyle = cell.ink
    ctx.font = `700 ${TEXT_PX}px ${font}`
    ctx.fillText(cell.text, x + w / 2, mid + 2)
  }
  return texture(canvas, false, anisotropy)
}

/** 뜬 표지의 기하 — 설비마다 네 꼭짓점이 윗면 가운데에 있고, 펼 자리(corner) · 윗면 반 폭과 비(box) · 글만 남길 때의 u 와 비(lone) · 이름판 반 폭(plate)을 함께 싣는다. */
export function signGeometry(units: readonly Pick<UnitBox, 'rect' | 'height'>[], plan: SignPlan): THREE.BufferGeometry {
  const position: number[] = []
  const uv: number[] = []
  const corner: number[] = []
  const box: number[] = []
  const lone: number[] = []
  const name: number[] = []
  const index: number[] = []
  units.forEach((unit, i) => {
    const cell = plan.cells[plan.of[i] ?? -1]
    if (!cell) return
    const { ratio, textRatio, uv: at, textU } = signShape(plan, cell)
    const r = unit.rect
    const plate = plateLayout(r)
    const base = position.length / 3
    for (const [side, rise] of [
      [-0.5, 0],
      [0.5, 0],
      [0.5, 1],
      [-0.5, 1],
    ] as const) {
      position.push(r.x + r.w / 2, unitTopM(unit) + 0.05, r.y + r.h / 2)
      uv.push(side < 0 ? at.u0 : at.u1, rise ? at.v1 : at.v0)
      corner.push(side, rise)
      box.push(r.w / 2, r.h / 2, ratio)
      lone.push(side < 0 ? textU : at.u1, textRatio)
      name.push((plate.turned ? plate.h : plate.w) / 2, (plate.turned ? plate.w : plate.h) / 2)
    }
    index.push(base, base + 1, base + 2, base, base + 2, base + 3)
  })
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(position, 3))
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2))
  geo.setAttribute('signCorner', new THREE.Float32BufferAttribute(corner, 2))
  geo.setAttribute('signBox', new THREE.Float32BufferAttribute(box, 3))
  geo.setAttribute('signLone', new THREE.Float32BufferAttribute(lone, 2))
  geo.setAttribute('signPlate', new THREE.Float32BufferAttribute(name, 2))
  geo.setIndex(index)
  return geo
}

const glsl = (value: number) => value.toFixed(4)

/** signBox 와 같은 식 — 윗면 네 변의 가운데를 화면에 던져 먼 변까지의 높이(up)와 폭(wide)을, 윗면 · 이름판의 네 귀퉁이를 던져 비킬 높이를 잰다. */
function signVertex(source: string): string {
  return source
    .replace(
      '#include <common>',
      `#include <common>
attribute vec2 signCorner;
attribute vec3 signBox;
attribute vec2 signLone;
attribute vec2 signPlate;
uniform vec2 viewHalf;
vec2 signPx(vec4 clip) { return clip.xy / clip.w * viewHalf; }
float plateRise(vec2 a, vec2 b, float reach) {
  float lo = max(min(a.x, b.x), -reach);
  float hi = min(max(a.x, b.x), reach);
  if (lo > hi) return -1.0e5;
  float run = b.x - a.x;
  if (abs(run) < 0.001) return max(a.y, b.y);
  return a.y + max((lo - a.x) / run * (b.y - a.y), (hi - a.x) / run * (b.y - a.y));
}`,
    )
    .replace(
      '#include <project_vertex>',
      `vec4 mvPosition = modelViewMatrix * vec4(transformed, 1.0);
gl_Position = projectionMatrix * mvPosition;
mat4 toClip = projectionMatrix * modelViewMatrix;
vec2 mid = signPx(gl_Position);
vec2 east = signPx(toClip * vec4(transformed + vec3(signBox.x, 0.0, 0.0), 1.0)) - mid;
vec2 west = signPx(toClip * vec4(transformed - vec3(signBox.x, 0.0, 0.0), 1.0)) - mid;
vec2 south = signPx(toClip * vec4(transformed + vec3(0.0, 0.0, signBox.y), 1.0)) - mid;
vec2 north = signPx(toClip * vec4(transformed - vec3(0.0, 0.0, signBox.y), 1.0)) - mid;
float wide = min(max(abs(east.x), abs(south.x)), max(abs(west.x), abs(north.x))) * 2.0;
float up = max(max(east.y, west.y), max(south.y, north.y));
float cap = min(clamp(up * 0.5, ${glsl(SIGN_MIN_PX)}, ${glsl(SIGN_MAX_PX)}), up * ${glsl(SIGN_FIT)});
float high = min(cap, wide / signBox.z);
float across = signCorner.x * signBox.z;
if (signLone.y > 0.0 && high < cap) {
  high = min(cap, wide / signLone.y);
  across = signCorner.x * signLone.y;
  vMapUv.x = signLone.x;
}
if (wide < ${glsl(SIGN_WIDE_MIN_PX)} || high < ${glsl(SIGN_HIDE_PX)}) high = 0.0;
vec2 turn[4] = vec2[4](vec2(-1.0, -1.0), vec2(-1.0, 1.0), vec2(1.0, 1.0), vec2(1.0, -1.0));
vec2 plate[4];
float corner = -1.0e5;
for (int i = 0; i < 4; i++) {
  corner = max(corner, signPx(toClip * vec4(transformed + vec3(signBox.x * turn[i].x, 0.0, signBox.y * turn[i].y), 1.0)).y - mid.y);
  plate[i] = signPx(toClip * vec4(transformed + vec3(signPlate.x * turn[i].x, 0.0, signPlate.y * turn[i].y), 1.0)) - mid;
}
float rise = -1.0e5;
for (int i = 0; i < 4; i++) rise = max(rise, plateRise(plate[i], plate[(i + 1) % 4], abs(across) * high));
float foot = max(max(up - ${glsl(SIGN_LIFT)} * high, -0.5 * high), min(rise, corner - min(high, ${glsl(SIGN_MIN_PX)})));
vec2 reach = vec2(across * high, signCorner.y * high + foot);
gl_Position.xy += reach / viewHalf * gl_Position.w;
gl_Position.z -= 0.0004 * gl_Position.w;`,
    )
}

/** 뜬 표지의 재료 — viewHalf 는 캔버스 반 크기(CSS px)로 그리는 쪽이 카메라를 놓을 때마다 고친다. */
export function signMaterial(map: THREE.Texture, viewHalf: { value: THREE.Vector2 }): THREE.MeshBasicMaterial {
  const material = new THREE.MeshBasicMaterial({ map, transparent: true, alphaTest: 0.3, toneMapped: false, fog: false })
  material.onBeforeCompile = (shader) => {
    shader.uniforms['viewHalf'] = viewHalf
    shader.vertexShader = signVertex(shader.vertexShader)
  }
  return material
}
