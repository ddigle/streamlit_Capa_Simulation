// Purpose: 3D 보기의 재료 한 벌 — 테마 색 표 · 설비 테(반입 전 · 반출/이설 예정) 재료 · 캔버스로 그린 무늬(바닥 격자 · 판넬 벽 · FFU 천장 · 콘크리트 · 셔터 · 문짝 · 빗금 · 글자판)와 three 재료를 짓고 테마를 바꾸고 푼다.
// 무늬는 모두 캔버스 2D 로 그린 CanvasTexture 다(데이터 URL · blob · 외부 그림을 쓰지 않는다 — 화면 묶음 CSP default-src 'self').
// 색은 모두 디자인 토큰에서 테마마다 읽는다(모듈을 읽을 때 붙잡지 않는다 — scenePalette · patternPalette 두 곳). 3D 에만 있는 겉 ·
// 무늬 색은 SPACE3D_*, 강조 · 글자 색은 앱 토큰(ACCENT · ACCENT_TEXT · SPACE_TEXT)이다. 반투명 칠은 토큰 색에 globalAlpha 를
// 얹는다(통로 빛 결만 알파가 든 토큰 색). 순수 도우미(색 셈 · 글자판 · 격자 크기)는 캔버스 없이 시험한다.
import * as THREE from 'three'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { FLOOR_MAJOR_M, FLOOR_MINOR_M } from './dims.ts'
import type { ViewerTheme } from './types.ts'
import { STOPPED_HATCH_OPACITY, type UnitHatch } from './unitPaint.ts'

/** 바닥 격자 무늬의 그림 해상도 — 1 m 에 64 px. */
export const FLOOR_PX_PER_M = 64

/** 3D 장면의 테마 색 한 벌(모두 #RRGGBB). */
export type ScenePalette = {
  background: string
  floor: string
  floorMinor: string
  floorMajor: string
  wall: string
  skirting: string
  ceiling: string
  light: string
  column: string
  plinth: string
  pole: string
  lampOff: string
  /** 신호등의 켜진 등 — 위부터 고장 · 대기 · 가동 · PM. */
  lampDown: string
  lampIdle: string
  lampRun: string
  lampPm: string
  frame: string
  shutter: string
  door: string
  locked: string
  accent: string
  accentInk: string
  text: string
  plateBg: string
  plateInk: string
  decalDefault: string
  keepOutLine: string
  hemiSky: string
  hemiGround: string
  /** 방향광(해 · 채움 빛). */
  sun: string
  /** 무늬 위에 알파로 얹는 밝힘 · 그늘. */
  sheen: string
  shade: string
  /** 꼭짓점 색 · 재료 색이 곱해 물들이는 흰 무늬(빗금 줄). */
  tintMask: string
  keepOutStripe: string
  /** 모서리 선 — 아주 어두운 채움(보관 설비)에 글자 색이 없을 때. */
  storageInk: string
  /** 설비 테 — 반입 전 주황 · 반출/이설 예정 노랑과 그 짙은 테두리(도면과 같은 토큰). */
  ringPre: string
  ringExit: string
  ringExitOutline: string
  /** 정지 중 빗금 — 도면과 같은 토큰(설비 상태 · 효율 차이에서는 이 색 대신 그 상자 글자색이다). */
  hatch: string
  /** 표지 — 미확인 「!」 의 칠 · 글, 굵은 테(임박 · 들여다볼 설비), 「II」 원과 표지 바깥 테의 바탕색. */
  flagFill: string
  flagInk: string
  imminent: string
  surface: string
  /** 칠한 꼬리표 · 안내판 위 글자 — 밝은 바탕에 짙은 글, 어두운 바탕에 흰 글. */
  tagInkDark: string
  tagInkLight: string
}

/** 무늬 한 장 안의 칠(테마를 타지 않는 흰 바탕의 결 — 재료 색이 곱한다). 통로 빛 결만 알파가 든 색이다. */
export type PatternPalette = {
  wallPanel: { edge: string; face: string; faceEnd: string; edgeEnd: string; seam: string }
  ceilingTile: { base: string; panel: string; perforation: string; bar: string }
  concrete: { base: string; aggregate: string }
  shutterSlat: { face: string; highlight: string; groove: string }
  doorLeaf: { face: string; panelLine: string; window: string; seam: string; handle: string }
  glowStops: readonly string[]
}

/** 반입 전 설비의 반투명 몸통 불투명도(임의 값). */
export const GHOST_OPACITY = 0.35
/** 설비 빗금 재료의 불투명도 — 정지 빗금과 같다. 더 옅은 판정 빗금은 면 색과 미리 섞은 꼭짓점 색으로 맞춘다. */
export const UNIT_HATCH_OPACITY = STOPPED_HATCH_OPACITY

/** 빗금 줄의 꼭짓점 색 — 재료 불투명도(UNIT_HATCH_OPACITY)로 면 위에 그리면 줄 색이 제 불투명도만큼 얹힌 색이 된다. */
export function hatchTone(fill: string, hatch: Pick<UnitHatch, 'color' | 'opacity'>): string {
  return mixHex(fill, hatch.color, hatch.opacity / UNIT_HATCH_OPACITY)
}
/** 흐린 설비의 이름판 바탕을 바닥색 쪽으로 섞는 몫 — 글자는 그대로 둔다. */
export const FADED_PLATE = 0.6

/** 테마의 3D 색 — 부를 때마다 토큰을 읽는다. */
export function scenePalette(theme: ViewerTheme): ScenePalette {
  const t = TOKENS.palettes[theme]
  return {
    background: t.SPACE3D_BACKGROUND,
    floor: t.SPACE3D_FLOOR,
    floorMinor: t.SPACE3D_FLOOR_GRID_MINOR,
    floorMajor: t.SPACE3D_FLOOR_GRID_MAJOR,
    wall: t.SPACE3D_WALL,
    skirting: t.SPACE3D_SKIRTING,
    ceiling: t.SPACE3D_CEILING,
    light: t.SPACE3D_LIGHT,
    column: t.SPACE3D_COLUMN,
    plinth: t.SPACE3D_PLINTH,
    pole: t.SPACE3D_POLE,
    lampOff: t.SPACE3D_LAMP_OFF,
    lampDown: t.SPACE3D_LAMP_ON.down,
    lampIdle: t.SPACE3D_LAMP_ON.idle,
    lampRun: t.SPACE3D_LAMP_ON.run,
    lampPm: t.SPACE3D_LAMP_ON.pm,
    frame: t.SPACE3D_FRAME,
    shutter: t.SPACE3D_SHUTTER,
    door: t.SPACE3D_DOOR,
    locked: t.SPACE3D_LOCKED,
    accent: t.ACCENT,
    accentInk: t.ACCENT_TEXT,
    text: t.SPACE_TEXT,
    plateBg: t.SPACE3D_PLATE,
    plateInk: t.SPACE3D_PLATE_INK,
    decalDefault: t.SPACE3D_DECAL,
    keepOutLine: t.SPACE3D_KEEP_OUT_LINE,
    hemiSky: t.SPACE3D_HEMI_SKY,
    hemiGround: t.SPACE3D_HEMI_GROUND,
    sun: t.SPACE3D_SUN,
    sheen: t.SPACE3D_SHEEN,
    shade: t.SPACE3D_SHADE,
    tintMask: t.SPACE3D_TINT_MASK,
    keepOutStripe: t.SPACE3D_KEEP_OUT_STRIPE,
    storageInk: t.SPACE_UNIT_STORAGE_INK,
    ringPre: t.SPACE_RING_PRE_ARRIVAL,
    ringExit: t.SPACE_RING_EXIT,
    ringExitOutline: t.SPACE_RING_EXIT_OUTLINE,
    hatch: t.SPACE_HATCH,
    flagFill: t.SPACE_FLAG_FILL,
    flagInk: t.SPACE_FLAG_INK,
    imminent: t.SPACE_SHORT_IMMINENT,
    surface: t.SURFACE,
    // 꼬리표 글 두 벌은 테마를 타지 않는다 — 짙은 글은 어두운 테마, 흰 글은 밝은 테마의 「강조색 위 글자」다.
    tagInkDark: TOKENS.palettes.dark.ACCENT_TEXT,
    tagInkLight: TOKENS.palettes.light.ACCENT_TEXT,
  }
}

/** 테마의 무늬 칠 — 부를 때마다 토큰을 읽는다. */
export function patternPalette(theme: ViewerTheme): PatternPalette {
  const t = TOKENS.palettes[theme]
  return {
    wallPanel: { ...t.SPACE3D_WALL_PANEL },
    ceilingTile: { ...t.SPACE3D_CEILING_TILE },
    concrete: { ...t.SPACE3D_CONCRETE },
    shutterSlat: { ...t.SPACE3D_SHUTTER_SLAT },
    doorLeaf: { ...t.SPACE3D_DOOR_LEAF },
    glowStops: [...t.SPACE3D_PORTAL_GLOW_STOPS],
  }
}

/** 앱 글꼴(토큰). */
export function fontFamily(): string {
  return TOKENS.constants.FONT_FAMILY
}

// ── 색 셈(순수) ─────────────────────────────────────────────────────────────

/** `#RGB` · `#RRGGBB`(대소문자 무시)를 `#RRGGBB` 로, 아니면 fallback. */
export function parseHex(text: unknown, fallback: string): string {
  if (typeof text !== 'string') return fallback
  const raw = text.trim()
  const short = /^#([0-9a-f])([0-9a-f])([0-9a-f])$/i.exec(raw)
  if (short) return `#${short[1]}${short[1]}${short[2]}${short[2]}${short[3]}${short[3]}`.toUpperCase()
  return /^#[0-9a-f]{6}$/i.test(raw) ? raw.toUpperCase() : fallback
}

/** 세 채널(0 ~ 255) — 부르는 쪽은 토큰 · parseHex 로 맞춘 글을 넘긴다. 읽지 못한 글은 검정으로 본다. */
function channels(hex: string): [number, number, number] {
  const n = Number.parseInt(parseHex(hex, '').slice(1), 16)
  if (!Number.isFinite(n)) return [0, 0, 0]
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

function toHex(r: number, g: number, b: number): string {
  const c = (v: number) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')
  return `#${c(r)}${c(g)}${c(b)}`.toUpperCase()
}

/** 밝히기 · 어둡게 — f > 0 은 흰색 쪽으로 f 만큼, f < 0 은 검정 쪽으로 −f 만큼. */
export function shadeHex(hex: string, f: number): string {
  const [r, g, b] = channels(hex)
  const k = Math.max(-1, Math.min(1, f))
  if (k >= 0) return toHex(r + (255 - r) * k, g + (255 - g) * k, b + (255 - b) * k)
  return toHex(r * (1 + k), g * (1 + k), b * (1 + k))
}

/** a → b 를 t(0..1) 만큼 섞는다. */
export function mixHex(a: string, b: string, t: number): string {
  const [r1, g1, b1] = channels(a)
  const [r2, g2, b2] = channels(b)
  const k = Math.max(0, Math.min(1, t))
  return toHex(r1 + (r2 - r1) * k, g1 + (g2 - g1) * k, b1 + (b2 - b1) * k)
}

/** 흐린 설비에 남는 제 색의 몫(0 ~ 1) — 도면의 흐림 불투명도와 같은 토큰. */
export function dimShare(theme: ViewerTheme): number {
  return Number(TOKENS.palettes[theme].SPACE_SHORT_DIM_OPACITY)
}

/** 흐린 설비의 색 — 바닥색과 섞은 불투명한 색이다(반투명으로 두면 뒤 상자가 비쳐 겹친다). */
export function dimHex(hex: string, floor: string, share: number): string {
  return mixHex(floor, hex, share)
}

/** 상대 밝기(WCAG, 0 검정 ~ 1 흰색). */
export function luminance(hex: string): number {
  const lin = (v: number) => {
    const s = v / 255
    return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
  }
  const [r, g, b] = channels(hex)
  return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
}

/** 설비 모서리 선 색 — 채움을 어둡게 한 색, 채움이 아주 어두우면(보관 설비 따위) 글자 색. 틀린 글은 팔레트 값으로 둔다. */
export function edgeColor(fill: string, ink: string, palette: Pick<ScenePalette, 'decalDefault' | 'storageInk'>): string {
  const base = parseHex(fill, palette.decalDefault)
  if (luminance(base) < 0.05) return parseHex(ink, palette.storageInk)
  return shadeHex(base, -0.55)
}

/** 칠한 꼬리표 위 글자 색 — 밝은 바탕은 짙은 글, 어두운 바탕은 흰 글. */
export function tagInk(background: string, palette: Pick<ScenePalette, 'tagInkDark' | 'tagInkLight'>): string {
  return luminance(background) > 0.35 ? palette.tagInkDark : palette.tagInkLight
}

/** 바닥 격자 한 판의 px — 굵은 선 한 칸(majorM)을 pxPerM 로. */
export function gridTilePx(pxPerM: number, majorM: number): number {
  return Math.max(16, Math.round(pxPerM * majorM))
}

// ── 글자판(순수) ────────────────────────────────────────────────────────────

/** 글자판 묶음 그림(아틀라스) 짜임 — 칸 수에 따라 칸을 줄여 쪽 수를 적게 둔다. */
export type AtlasPlan = { cellW: number; cellH: number; cols: number; rows: number; pageW: number; pageH: number; perPage: number; pages: number }

export function labelAtlasPlan(count: number, maxTexture: number): AtlasPlan {
  const side = Math.max(256, Math.min(2048, Math.floor(maxTexture)))
  const [cellW, cellH] = count <= 128 ? [256, 64] : count <= 512 ? [192, 48] : [128, 32]
  const cols = Math.max(1, Math.floor(side / cellW))
  const rowsMax = Math.max(1, Math.floor(side / cellH))
  const perPage = cols * rowsMax
  const n = Math.max(0, Math.floor(count))
  const pages = n === 0 ? 0 : Math.ceil(n / perPage)
  const rows = n === 0 ? 0 : Math.min(rowsMax, Math.ceil(n / cols))
  return { cellW, cellH, cols, rows, pageW: cols * cellW, pageH: Math.max(1, rows) * cellH, perPage, pages }
}

/** 칸 하나의 쪽 · 그림 px 자리 · UV(캔버스 위가 v = 1 — CanvasTexture 의 flipY). */
export type AtlasCell = { page: number; px: number; py: number; u0: number; v0: number; u1: number; v1: number }

export function atlasCell(plan: AtlasPlan, index: number): AtlasCell {
  const page = Math.floor(index / plan.perPage)
  const slot = index - page * plan.perPage
  const px = (slot % plan.cols) * plan.cellW
  const py = Math.floor(slot / plan.cols) * plan.cellH
  // 칸 가장자리 반 px 을 들여 이웃 칸이 걸러져 번지지 않게 한다.
  const inset = 0.5
  return {
    page,
    px,
    py,
    u0: (px + inset) / plan.pageW,
    u1: (px + plan.cellW - inset) / plan.pageW,
    v1: 1 - (py + inset) / plan.pageH,
    v0: 1 - (py + plan.cellH - inset) / plan.pageH,
  }
}

/** 칸에 맞춘 글자 px — width100 은 100px 로 잰 글 폭. 칸 높이의 56% 를 넘지 않고, 칸 폭(안쪽 여백 뺌)에 든다. */
export function fitFontPx(width100: number, cellW: number, cellH: number): number {
  const pad = cellH * 0.22
  const byHeight = cellH * 0.56
  if (!(width100 > 0)) return byHeight
  return Math.max(1, Math.min(byHeight, ((cellW - pad * 2) / width100) * 100))
}

/** 글꼴에 적는 글자 px(0.1 단위) — 내려 적는다. 올리면 칸 폭에 꼭 맞춘 글이 칸을 넘겨 끝 글자가 「…」 로 잘린다. */
export function fontPx(size: number): string {
  return (Math.floor(size * 10) / 10).toFixed(1)
}

/** 칸보다 긴 글은 끝을 「…」 로 줄인다 — measure 는 지금 글꼴의 글 폭. */
export function truncateToFit(text: string, measure: (value: string) => number, maxWidth: number): string {
  if (measure(text) <= maxWidth) return text
  const chars = Array.from(text)
  let lo = 0
  let hi = chars.length
  while (lo < hi) {
    const mid = Math.ceil((lo + hi) / 2)
    if (measure(`${chars.slice(0, mid).join('')}…`) <= maxWidth) lo = mid
    else hi = mid - 1
  }
  return lo === 0 ? '…' : `${chars.slice(0, lo).join('')}…`
}

/** 정해진 씨앗의 가짜 난수(무늬가 그릴 때마다 같다). */
export function seededRandom(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

// ── 캔버스 무늬(그리는 쪽에서만 — 시험은 부르지 않는다) ────────────────────

export function canvas2d(width: number, height: number): { canvas: HTMLCanvasElement; ctx: CanvasRenderingContext2D } {
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('canvas 2d')
  return { canvas, ctx }
}

export function texture(canvas: HTMLCanvasElement, repeat: boolean, anisotropy: number): THREE.CanvasTexture {
  const tex = new THREE.CanvasTexture(canvas)
  tex.colorSpace = THREE.SRGBColorSpace
  tex.anisotropy = anisotropy
  if (repeat) {
    tex.wrapS = THREE.RepeatWrapping
    tex.wrapT = THREE.RepeatWrapping
  }
  return tex
}

export function roundRect(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number): void {
  const k = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + k, y)
  ctx.lineTo(x + w - k, y)
  ctx.quadraticCurveTo(x + w, y, x + w, y + k)
  ctx.lineTo(x + w, y + h - k)
  ctx.quadraticCurveTo(x + w, y + h, x + w - k, y + h)
  ctx.lineTo(x + k, y + h)
  ctx.quadraticCurveTo(x, y + h, x, y + h - k)
  ctx.lineTo(x, y + k)
  ctx.quadraticCurveTo(x, y, x + k, y)
  ctx.closePath()
}

/** 에폭시 바닥 + 격자 한 판(굵은 선 한 칸) — 판 가장자리 굵은 선은 반씩 나눠 그려 이어 붙이면 한 줄이 된다. */
function paintFloor(ctx: CanvasRenderingContext2D, size: number, palette: ScenePalette): void {
  ctx.fillStyle = palette.floor
  ctx.fillRect(0, 0, size, size)
  const rand = seededRandom(7)
  for (let i = 0; i < size * 3; i += 1) {
    const lit = rand() > 0.5
    ctx.fillStyle = lit ? palette.sheen : palette.shade
    ctx.globalAlpha = lit ? 0.1 : 0.05
    ctx.fillRect(rand() * size, rand() * size, 1.2, 1.2)
  }
  ctx.globalAlpha = 1
  const step = size / (FLOOR_MAJOR_M / FLOOR_MINOR_M)
  ctx.fillStyle = palette.floorMinor
  for (let k = 1; k < FLOOR_MAJOR_M / FLOOR_MINOR_M; k += 1) {
    const at = Math.round(k * step)
    ctx.fillRect(at - 0.75, 0, 1.5, size)
    ctx.fillRect(0, at - 0.75, size, 1.5)
  }
  ctx.fillStyle = palette.floorMajor
  ctx.fillRect(0, 0, 2, size)
  ctx.fillRect(size - 2, 0, 2, size)
  ctx.fillRect(0, 0, size, 2)
  ctx.fillRect(0, size - 2, size, 2)
}

/** 판넬 벽 한 장(폭 PANEL_M · 벽 높이 전체) — 흰 바탕에 이음 줄, 색은 재료 색이 곱한다. */
function paintWall(ctx: CanvasRenderingContext2D, w: number, h: number, palette: ScenePalette, pattern: PatternPalette): void {
  const panel = pattern.wallPanel
  const grad = ctx.createLinearGradient(0, 0, w, 0)
  grad.addColorStop(0, panel.edge)
  grad.addColorStop(0.08, panel.face)
  grad.addColorStop(0.92, panel.faceEnd)
  grad.addColorStop(1, panel.edgeEnd)
  ctx.fillStyle = grad
  ctx.fillRect(0, 0, w, h)
  ctx.fillStyle = panel.seam
  ctx.fillRect(0, 0, 1.5, h)
  ctx.fillRect(w - 1.5, 0, 1.5, h)
  ctx.fillStyle = palette.sheen
  ctx.globalAlpha = 0.9
  ctx.fillRect(2, 0, 1, h)
  // 위쪽 마감 띠(천장 쪽 몰딩) — 세로로 늘려도 가로 줄 하나로 남는다.
  ctx.fillStyle = palette.shade
  ctx.globalAlpha = 0.06
  ctx.fillRect(0, 0, w, h * 0.012)
  ctx.globalAlpha = 1
}

/** FFU 천장 판 하나 — T 바 틀 + 판 안 작은 구멍 무늬. */
function paintCeiling(ctx: CanvasRenderingContext2D, size: number, pattern: PatternPalette): void {
  const tile = pattern.ceilingTile
  ctx.fillStyle = tile.base
  ctx.fillRect(0, 0, size, size)
  const inner = size * 0.14
  ctx.fillStyle = tile.panel
  ctx.fillRect(inner, inner, size - inner * 2, size - inner * 2)
  ctx.fillStyle = tile.perforation
  ctx.globalAlpha = 0.28
  for (let y = inner + 4; y < size - inner - 2; y += 6) {
    for (let x = inner + 4; x < size - inner - 2; x += 6) ctx.fillRect(x, y, 1.4, 1.4)
  }
  ctx.globalAlpha = 1
  ctx.fillStyle = tile.bar
  const bar = 3
  ctx.fillRect(0, 0, bar, size)
  ctx.fillRect(size - bar, 0, bar, size)
  ctx.fillRect(0, 0, size, bar)
  ctx.fillRect(0, size - bar, size, bar)
}

/** 콘크리트 한 판 — 바탕 위 골재 알갱이(골재 회색에서 밝힘 쪽으로 55 단계 중 하나) + 잔 티. */
function paintConcrete(ctx: CanvasRenderingContext2D, size: number, palette: ScenePalette, pattern: PatternPalette): void {
  ctx.fillStyle = pattern.concrete.base
  ctx.fillRect(0, 0, size, size)
  const rand = seededRandom(31)
  ctx.globalAlpha = 0.55
  for (let i = 0; i < 260; i += 1) {
    ctx.fillStyle = mixHex(pattern.concrete.aggregate, palette.sheen, Math.floor(rand() * 55) / 55)
    const r = 1 + rand() * 4
    ctx.beginPath()
    ctx.arc(rand() * size, rand() * size, r, 0, Math.PI * 2)
    ctx.fill()
  }
  for (let i = 0; i < 700; i += 1) {
    const dark = rand() > 0.5
    ctx.fillStyle = dark ? palette.shade : palette.sheen
    ctx.globalAlpha = dark ? 0.08 : 0.2
    ctx.fillRect(rand() * size, rand() * size, 1, 1)
  }
  ctx.globalAlpha = 1
}

/** 셔터 살 한 칸(가로 줄무늬). */
function paintShutter(ctx: CanvasRenderingContext2D, w: number, h: number, palette: ScenePalette, pattern: PatternPalette): void {
  const slat = pattern.shutterSlat
  ctx.fillStyle = slat.face
  ctx.fillRect(0, 0, w, h)
  ctx.fillStyle = slat.highlight
  ctx.fillRect(0, 1, w, h * 0.18)
  ctx.fillStyle = slat.groove
  ctx.fillRect(0, h - 3, w, 3)
  ctx.fillStyle = palette.shade
  ctx.globalAlpha = 0.06
  ctx.fillRect(0, h * 0.5, w, h * 0.25)
  ctx.globalAlpha = 1
}

/** 두 짝 문(가운데 맞닿음 · 위쪽 작은 창 · 손잡이). */
function paintDoor(ctx: CanvasRenderingContext2D, size: number, palette: ScenePalette, pattern: PatternPalette): void {
  const leaf = pattern.doorLeaf
  ctx.fillStyle = leaf.face
  ctx.fillRect(0, 0, size, size)
  const half = size / 2
  for (const left of [0, half]) {
    ctx.strokeStyle = leaf.panelLine
    ctx.lineWidth = 3
    ctx.strokeRect(left + 10, 10, half - 20, size - 20)
    ctx.fillStyle = leaf.window
    ctx.fillRect(left + half * 0.3, size * 0.14, half * 0.4, size * 0.22)
    ctx.fillStyle = palette.sheen
    ctx.globalAlpha = 0.25
    ctx.fillRect(left + half * 0.3, size * 0.14, half * 0.12, size * 0.22)
    ctx.globalAlpha = 1
  }
  ctx.fillStyle = leaf.seam
  ctx.fillRect(half - 2, 0, 4, size)
  ctx.fillStyle = leaf.handle
  ctx.fillRect(half - 18, size * 0.52, 8, size * 0.14)
  ctx.fillRect(half + 10, size * 0.52, 8, size * 0.14)
}

/** 빗금 한 칸 — `/` 로 기운 45° 줄(이어 붙이면 끊기지 않는다). stripe 는 줄 색, share 는 줄 굵기 ÷ 줄 사이, 바탕은 비움(ground 가 있으면 그 색). */
function paintStripes(ctx: CanvasRenderingContext2D, size: number, stripe: string, share = 0.38, ground: string | null = null): void {
  ctx.clearRect(0, 0, size, size)
  if (ground) {
    ctx.fillStyle = ground
    ctx.fillRect(0, 0, size, size)
  }
  const period = size / 2
  ctx.lineWidth = period * share
  ctx.lineCap = 'butt'
  ctx.strokeStyle = stripe
  // 줄 끝을 칸 밖까지 뻗는다 — 칸 변에서 끝나면 굵은 줄의 잘린 끝이 이음매마다 톱니로 남는다.
  const over = size / 2
  for (let k = -2; k <= 4; k += 1) {
    const o = k * period
    ctx.beginPath()
    ctx.moveTo(o - size - over, size + over)
    ctx.lineTo(o + over, -over)
    ctx.stroke()
  }
}

/** 통로 빛 결 마디(토큰 SPACE3D_PORTAL_GLOW_STOPS 의 아래 · 가운데 · 위)가 서는 자리 — 0 바닥, 1 구멍 위. */
const GLOW_STOP_AT = [0, 0.45, 1] as const

/** 통로 빛 판의 위로 옅어지는 세로 빛. */
function paintGlow(ctx: CanvasRenderingContext2D, w: number, h: number, stops: readonly string[]): void {
  const grad = ctx.createLinearGradient(0, h, 0, 0)
  stops.forEach((color, i) => grad.addColorStop(GLOW_STOP_AT[i] ?? 1, color))
  ctx.fillStyle = grad
  ctx.fillRect(0, 0, w, h)
}

/** 글자판 한 칸의 꼴 — plate 설비 이름판, floor 바닥 글, tag 영역 이름 꼬리표. */
export type LabelStyle = 'plate' | 'floor' | 'tag'
/** faded 는 흐린 설비의 이름판(바탕만 바닥색 쪽으로). */
export type LabelEntry = { text: string; style: LabelStyle; color: string; faded?: boolean }

export type LabelAtlas = { plan: AtlasPlan; pages: THREE.CanvasTexture[]; cells: AtlasCell[] }

/** 글자판 묶음 그림 — 칸마다 글 하나. 쪽마다 CanvasTexture 하나. */
export function buildLabelAtlas(entries: readonly LabelEntry[], maxTexture: number, palette: ScenePalette, anisotropy: number): LabelAtlas {
  const plan = labelAtlasPlan(entries.length, maxTexture)
  const pages: THREE.CanvasTexture[] = []
  const cells: AtlasCell[] = []
  const font = fontFamily()
  let ctx: CanvasRenderingContext2D | null = null
  let page = -1
  entries.forEach((entry, index) => {
    const cell = atlasCell(plan, index)
    if (cell.page !== page) {
      const made = canvas2d(plan.pageW, plan.pageH)
      ctx = made.ctx
      page = cell.page
      pages.push(texture(made.canvas, false, anisotropy))
    }
    cells.push(cell)
    if (ctx) paintLabel(ctx, cell, plan, entry, palette, font)
  })
  return { plan, pages, cells }
}

function paintLabel(ctx: CanvasRenderingContext2D, cell: AtlasCell, plan: AtlasPlan, entry: LabelEntry, palette: ScenePalette, font: string): void {
  const { px, py } = cell
  const { cellW, cellH } = plan
  ctx.save()
  ctx.beginPath()
  ctx.rect(px, py, cellW, cellH)
  ctx.clip()
  const inset = Math.max(2, cellH * 0.06)
  if (entry.style === 'plate') {
    roundRect(ctx, px + inset, py + inset, cellW - inset * 2, cellH - inset * 2, cellH * 0.16)
    ctx.fillStyle = entry.faded ? mixHex(palette.plateBg, palette.floor, FADED_PLATE) : palette.plateBg
    ctx.fill()
    ctx.lineWidth = Math.max(1, cellH * 0.04)
    ctx.strokeStyle = parseHex(entry.color, palette.plateInk)
    ctx.stroke()
  } else if (entry.style === 'tag') {
    roundRect(ctx, px + inset, py + inset, cellW - inset * 2, cellH - inset * 2, cellH * 0.12)
    ctx.fillStyle = parseHex(entry.color, palette.decalDefault)
    ctx.fill()
  }
  ctx.font = `600 100px ${font}`
  const width100 = ctx.measureText(entry.text).width
  const size = Math.max(cellH * 0.3, fitFontPx(width100, cellW, cellH))
  ctx.font = `600 ${fontPx(size)}px ${font}`
  const pad = cellH * 0.22
  const shown = truncateToFit(entry.text, (value) => ctx.measureText(value).width, cellW - pad * 2)
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  const x = px + cellW / 2
  const y = py + cellH / 2 + size * 0.04
  if (entry.style === 'floor') {
    ctx.lineWidth = size * 0.16
    ctx.strokeStyle = palette.floor
    ctx.lineJoin = 'round'
    ctx.strokeText(shown, x, y)
    ctx.fillStyle = parseHex(entry.color, palette.text)
  } else if (entry.style === 'plate') {
    ctx.fillStyle = palette.plateInk
  } else {
    ctx.fillStyle = tagInk(parseHex(entry.color, palette.decalDefault), palette)
  }
  ctx.fillText(shown, x, y)
  ctx.restore()
}

/** 통로 안내판(512×128) — 위 작은 글(문 · 반입구 이름) · 아래 큰 글(「→ C1 2F」 · 「C2 1F · 비활성 층」). */
export function makeSignTexture(main: string, sub: string, locked: boolean, palette: ScenePalette, anisotropy: number): THREE.CanvasTexture {
  const w = 512
  const h = 128
  const { canvas, ctx } = canvas2d(w, h)
  const font = fontFamily()
  roundRect(ctx, 4, 4, w - 8, h - 8, 18)
  ctx.fillStyle = locked ? palette.locked : palette.accent
  ctx.fill()
  ctx.lineWidth = 4
  ctx.strokeStyle = palette.sheen
  ctx.globalAlpha = 0.55
  ctx.stroke()
  ctx.globalAlpha = 1
  const ink = locked ? tagInk(palette.locked, palette) : palette.accentInk
  ctx.fillStyle = ink
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  const pad = 28
  if (sub) {
    ctx.globalAlpha = 0.82
    ctx.font = `600 26px ${font}`
    ctx.fillText(truncateToFit(sub, (v) => ctx.measureText(v).width, w - pad * 2), w / 2, 34)
    ctx.globalAlpha = 1
  }
  ctx.font = `700 100px ${font}`
  const size = Math.min(sub ? 50 : 62, ((w - pad * 2) / Math.max(1, ctx.measureText(main).width)) * 100)
  ctx.font = `700 ${fontPx(size)}px ${font}`
  ctx.fillText(truncateToFit(main, (v) => ctx.measureText(v).width, w - pad * 2), w / 2, sub ? 84 : h / 2 + 2)
  return texture(canvas, false, anisotropy)
}

// ── 재료 한 벌 ──────────────────────────────────────────────────────────────

/** 바닥에 칠하는 것의 쌓는 차례 — 클수록 위(깊이 밀기 · 그리기 차례). */
export const DECAL_LAYER = { fill: 1, hatch: 2, line: 3, solid: 4, text: 5, portal: 6, status: 7, ring: 8 } as const

function decalMaterial(layer: number, opacity: number, extra: THREE.MeshBasicMaterialParameters = {}): THREE.MeshBasicMaterial {
  const mat = new THREE.MeshBasicMaterial({
    transparent: true,
    opacity,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -1 - layer,
    polygonOffsetUnits: -2 - layer * 2,
    ...extra,
  })
  return mat
}

export type MaterialKit = {
  floor: THREE.MeshStandardMaterial
  wall: THREE.MeshStandardMaterial
  skirting: THREE.MeshStandardMaterial
  ceiling: THREE.MeshBasicMaterial
  lightStrip: THREE.MeshBasicMaterial
  lightGlow: THREE.MeshBasicMaterial
  column: THREE.MeshStandardMaterial
  unitBody: THREE.MeshLambertMaterial
  unitGhost: THREE.MeshLambertMaterial
  /** 설비 빗금 한 묶음 — 색은 꼭짓점. */
  unitHatch: THREE.MeshBasicMaterial
  plinth: THREE.MeshStandardMaterial
  pole: THREE.MeshStandardMaterial
  lampOff: THREE.MeshStandardMaterial
  lampOn: THREE.MeshBasicMaterial
  edges: THREE.LineBasicMaterial
  frame: THREE.MeshStandardMaterial
  shutter: THREE.MeshStandardMaterial
  door: THREE.MeshStandardMaterial
  portalGlow: THREE.MeshBasicMaterial
  portalLocked: THREE.MeshBasicMaterial
  portalFloor: THREE.MeshBasicMaterial
  passage: THREE.MeshBasicMaterial
  decalFill: THREE.MeshBasicMaterial
  decalLine: THREE.MeshBasicMaterial
  decalSolid: THREE.MeshBasicMaterial
  hatch: THREE.MeshBasicMaterial
  keepOut: THREE.MeshBasicMaterial
  statusRing: THREE.MeshBasicMaterial
  topRing: THREE.MeshBasicMaterial
  ring: THREE.MeshBasicMaterial
  palette: ScenePalette
  /** 흐린 설비에 남는 제 색의 몫(테마를 따른다). */
  dimShare: number
  /** 캔버스 반 크기(CSS px) — 화면 px 로 펴는 표지 셰이더가 읽는다. */
  viewHalf: { value: THREE.Vector2 }
  applyTheme(theme: ViewerTheme): void
  dispose(): void
}

/** 재료 한 벌을 짓는다 — 무늬는 여기서 한 번 그리고, 테마를 바꾸면 바닥 무늬만 다시 그린다. */
export function createMaterialKit(theme: ViewerTheme, anisotropy: number): MaterialKit {
  let palette = scenePalette(theme)
  const pattern = patternPalette(theme)
  const floorSize = gridTilePx(FLOOR_PX_PER_M, FLOOR_MAJOR_M)
  const floorCanvas = canvas2d(floorSize, floorSize)
  paintFloor(floorCanvas.ctx, floorSize, palette)
  const floorTex = texture(floorCanvas.canvas, true, anisotropy)

  const wallCanvas = canvas2d(128, 512)
  paintWall(wallCanvas.ctx, 128, 512, palette, pattern)
  const wallTex = texture(wallCanvas.canvas, true, anisotropy)

  const ceilCanvas = canvas2d(128, 128)
  paintCeiling(ceilCanvas.ctx, 128, pattern)
  const ceilTex = texture(ceilCanvas.canvas, true, anisotropy)

  const concreteCanvas = canvas2d(128, 128)
  paintConcrete(concreteCanvas.ctx, 128, palette, pattern)
  const concreteTex = texture(concreteCanvas.canvas, true, anisotropy)

  const shutterCanvas = canvas2d(32, 32)
  paintShutter(shutterCanvas.ctx, 32, 32, palette, pattern)
  const shutterTex = texture(shutterCanvas.canvas, true, anisotropy)

  const doorCanvas = canvas2d(256, 256)
  paintDoor(doorCanvas.ctx, 256, palette, pattern)
  const doorTex = texture(doorCanvas.canvas, false, anisotropy)

  const hatchCanvas = canvas2d(64, 64)
  paintStripes(hatchCanvas.ctx, 64, palette.tintMask)
  const hatchTex = texture(hatchCanvas.canvas, true, anisotropy)

  const keepCanvas = canvas2d(64, 64)
  paintStripes(keepCanvas.ctx, 64, palette.keepOutStripe)
  const keepTex = texture(keepCanvas.canvas, true, anisotropy)

  // 설비 빗금 — 줄만 남기는 가림 그림(밝은 데가 줄)이라 색은 꼭짓점이 정하고, 멀리서 줄여 그려도 줄 가장자리가 검게 물들지 않는다.
  const unitHatchCanvas = canvas2d(64, 64)
  paintStripes(unitHatchCanvas.ctx, 64, palette.tintMask, 0.25, palette.shade)
  const unitHatchTex = texture(unitHatchCanvas.canvas, true, anisotropy)
  unitHatchTex.colorSpace = THREE.NoColorSpace

  const glowCanvas = canvas2d(4, 128)
  paintGlow(glowCanvas.ctx, 4, 128, pattern.glowStops)
  const glowTex = texture(glowCanvas.canvas, false, 1)

  const color = (hex: string) => new THREE.Color(hex)
  const kit: MaterialKit = {
    palette,
    dimShare: dimShare(theme),
    viewHalf: { value: new THREE.Vector2(1, 1) },
    floor: new THREE.MeshStandardMaterial({ map: floorTex, roughness: 0.62, metalness: 0 }),
    wall: new THREE.MeshStandardMaterial({ map: wallTex, color: color(palette.wall), roughness: 0.85, metalness: 0 }),
    skirting: new THREE.MeshStandardMaterial({ color: color(palette.skirting), roughness: 0.6, metalness: 0.1 }),
    ceiling: new THREE.MeshBasicMaterial({ map: ceilTex, color: color(palette.ceiling), side: THREE.FrontSide }),
    lightStrip: new THREE.MeshBasicMaterial({ color: color(palette.light), toneMapped: false }),
    lightGlow: new THREE.MeshBasicMaterial({
      color: color(palette.light),
      transparent: true,
      opacity: 0.12,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      toneMapped: false,
    }),
    column: new THREE.MeshStandardMaterial({ map: concreteTex, color: color(palette.column), roughness: 0.95, metalness: 0 }),
    // 설비 몸통 — 톤매핑 · 되비침이 없는 면이라 같은 빛에서도 윗면이 도면 상자와 같은 색으로 읽힌다(되비침은 검정을 회색으로 띄운다. 바닥 · 벽은 톤매핑 그대로).
    unitBody: new THREE.MeshLambertMaterial({ vertexColors: true, toneMapped: false }),
    unitGhost: new THREE.MeshLambertMaterial({
      vertexColors: true,
      toneMapped: false,
      transparent: true,
      opacity: GHOST_OPACITY,
      depthWrite: false,
    }),
    unitHatch: new THREE.MeshBasicMaterial({
      vertexColors: true,
      alphaMap: unitHatchTex,
      transparent: true,
      opacity: UNIT_HATCH_OPACITY,
      depthWrite: false,
      toneMapped: false,
    }),
    plinth: new THREE.MeshStandardMaterial({ color: color(palette.plinth), roughness: 0.7, metalness: 0.2 }),
    pole: new THREE.MeshStandardMaterial({ color: color(palette.pole), roughness: 0.4, metalness: 0.6 }),
    lampOff: new THREE.MeshStandardMaterial({ color: color(palette.lampOff), roughness: 0.35, metalness: 0 }),
    lampOn: new THREE.MeshBasicMaterial({ toneMapped: false }),
    edges: new THREE.LineBasicMaterial({ vertexColors: true }),
    frame: new THREE.MeshStandardMaterial({ color: color(palette.frame), roughness: 0.38, metalness: 0.65 }),
    shutter: new THREE.MeshStandardMaterial({ map: shutterTex, color: color(palette.shutter), roughness: 0.5, metalness: 0.45, side: THREE.DoubleSide }),
    door: new THREE.MeshStandardMaterial({ map: doorTex, color: color(palette.door), roughness: 0.6, metalness: 0.1, side: THREE.DoubleSide }),
    portalGlow: new THREE.MeshBasicMaterial({
      map: glowTex,
      color: color(palette.accent),
      transparent: true,
      opacity: 0.6,
      depthWrite: false,
      side: THREE.DoubleSide,
      toneMapped: false,
    }),
    portalLocked: new THREE.MeshBasicMaterial({ color: color(palette.locked), transparent: true, opacity: 0.55, depthWrite: false, side: THREE.DoubleSide }),
    portalFloor: decalMaterial(DECAL_LAYER.portal, 0.4, { vertexColors: true, toneMapped: false }),
    passage: new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide }),
    decalFill: decalMaterial(DECAL_LAYER.fill, 0.16, { vertexColors: true }),
    decalLine: decalMaterial(DECAL_LAYER.line, 0.85, { vertexColors: true }),
    decalSolid: decalMaterial(DECAL_LAYER.solid, 0.8, { vertexColors: true }),
    hatch: decalMaterial(DECAL_LAYER.hatch, 0.34, { vertexColors: true, map: hatchTex }),
    keepOut: decalMaterial(DECAL_LAYER.hatch, 0.6, { map: keepTex }),
    statusRing: decalMaterial(DECAL_LAYER.status, 1, { vertexColors: true, toneMapped: false }),
    // 윗면 테 — 깊이를 적지 않아 뒤이어 그리는 이름판이 늘 그 위에 선다.
    topRing: new THREE.MeshBasicMaterial({ vertexColors: true, toneMapped: false, depthWrite: false }),
    ring: decalMaterial(DECAL_LAYER.ring, 0.95, { color: color(palette.accent), toneMapped: false }),
    applyTheme(next: ViewerTheme) {
      palette = scenePalette(next)
      kit.palette = palette
      kit.dimShare = dimShare(next)
      paintFloor(floorCanvas.ctx, floorSize, palette)
      floorTex.needsUpdate = true
      kit.wall.color.set(palette.wall)
      kit.skirting.color.set(palette.skirting)
      kit.ceiling.color.set(palette.ceiling)
      kit.lightStrip.color.set(palette.light)
      kit.lightGlow.color.set(palette.light)
      kit.column.color.set(palette.column)
      kit.plinth.color.set(palette.plinth)
      kit.pole.color.set(palette.pole)
      kit.lampOff.color.set(palette.lampOff)
      kit.frame.color.set(palette.frame)
      kit.shutter.color.set(palette.shutter)
      kit.door.color.set(palette.door)
      kit.portalGlow.color.set(palette.accent)
      kit.portalLocked.color.set(palette.locked)
      kit.ring.color.set(palette.accent)
    },
    dispose() {
      for (const tex of [floorTex, wallTex, ceilTex, concreteTex, shutterTex, doorTex, hatchTex, keepTex, unitHatchTex, glowTex]) tex.dispose()
      for (const value of Object.values(kit)) {
        if (value instanceof THREE.Material) value.dispose()
      }
    },
  }
  return kit
}
