// Purpose: 3D 보기 지도 두 벌 — 칸 오른쪽 아래 작은 지도와 「지도」 로 여는 큰 지도를 같은 캔버스 2D 그림(도면 바닥 · 설비와 그 테(반입 전 흐린 채움 · 점선, 반출/이설 예정 두 겹) · 빗금 · 흐림 · 기둥 · 통로 · 내 자리와 바라보는 쪽)으로 그리고, 누른 자리를 도면 m 로 알리며, 큰 지도 도면 위에 「설비 찾기」 줄 · 후보 테두리 · 순회 차례 번호를 세운다.
// 움직이지 않는 것은 장면 · 테마 · 크기마다 한 번 숨은 캔버스에 그려 두고, 자세가 바뀔 때는 그것을 옮겨 찍은 위에 내 자리만 그린다(새로 서면
// 곧바로 한 번 그림). 도면은 그림 버퍼를, 버퍼는 캔버스 내용 칸(테두리 안 — content-box 라 style 크기와 같음)을 꽉 채운다 — 누른 자리는
// 잰 내용 칸에 대한 몫으로 m 를 셈하므로(mapToFloor) 그린 자리 · 짚는 자리가 늘 같다. 큰 지도는 화면에서 이름이 들 만큼 큰 설비에만 이름을, 통로마다 「→ 층」 을 적고(UI-ACC-04 — 덮을 바에는 숨김),
// 설비마다 표지 글(단축 일수 · 상태 · 효율 차이)과 덧표시 「!」 · 「II」 를 자리가 있을 때만 얹고(글이 덧표시를 이긴다) 들여다볼 설비 · 임박은 글이 숨어도 상자 바깥을 굵은 테로 감싸며, 마우스를 올린 설비 · 통로를 테두리로
// 짚어 이름 · 범례 · 단계 · 테 이름(순회 설비면 차례 번호도) · 갈 층을 풍선으로 보인다(지도에 처음 들 때만 앱 풍선 지연 뒤 — 그 안에서 옮기면 곧바로 따라감, UI-NAV-04). 순회 설비에는 왼쪽 위 모서리에 차례 번호
// 동그라미를 찍는다 — 지금 차례는 칠하고 나머지는 테두리이며, 작게 그려졌거나 이름 · 통로 표와 겹치는 자리의 번호는 지금 차례만 남기고 풍선에 둔다. 번호가 표지를 이긴다 — 번호에 닿는 표지 글은 상자 안에서 비키거나 빠지고 닿는
// 덧표시는 빠진다(표지 층은 순회 차례가 바뀔 때만 다시 그린다). 누름은 두 지도 모두 같은 도우미(usePress)로 받는다 — 덜 움직이고 뗄 때 뗀 자리로 고르고, 끌거나 취소된 누름은 고르지 않는다(손가락으로 쓸어도 자리가 옮겨지지
// 않음). 색은 설비 채움 · 글자(층 보기 data)와 토큰 변수(그린 회차에 칸에서 읽음 — UI-ACC-01)만 쓴다.
// 개선 카드 핀(켰을 때 · 큰 지도만 — 작은 지도에는 싣지 않음)은 맨 위 층에 화면 px 크기 동그라미(분류 색 테 + 글자, 진행 중 빈 · 완료 찬)로 그리고, 누름 · 올림은
// 설비 · 통로보다 먼저 핀을 본다(mapHit 'pin' — 풍선은 핀 읽기 이름).
import { useCallback, useLayoutEffect, useMemo, useRef, useState, type MutableRefObject, type PointerEvent as ReactPointerEvent, type RefObject } from 'react'
import { TipBubble, useTip } from '../ui/Tip.tsx'
import { unitWords } from './DataPanel.tsx'
import { PORTAL_DEPTH_M } from './dims.ts'
import { MapFind } from './MapFind.tsx'
import { mapHit, type MapHit } from './mapPick.ts'
import { pinPaint } from './pins.ts'
import { unitRing } from './scene.ts'
import { SPACE3D_TEXT } from './texts.ts'
import { tourDots, tourSpot, type TextBox, type TourDot, type TourMark } from './tour.ts'
import type { FloorScene, Portal, Pose, UnitBox, UnitRing, ViewerPin, ViewerTheme } from './types.ts'
import { unitName } from './unitFind.ts'
import { unitHatches, type HatchSlant } from './unitPaint.ts'

/** 큰 지도 개선 카드 핀 — 반지름 · 테 굵기 · 글자 크기(px — 도면 핀 IMPROVE_PIN_LOOK 과 같은 크기, 배율을 따르지 않음). */
export const MAP_PIN_R_PX = 8
const MAP_PIN_LINE_PX = 2.5
const MAP_PIN_FONT_PX = 10
/** 큰 지도 핀 — 그리는 쪽 핀에 풍선 글(핀 읽기 이름)을 더한 것. */
export type MapPin = ViewerPin & { label: string }
const NO_PINS: readonly MapPin[] = []

/** 작은 지도의 가장 큰 폭 · 높이(CSS px). */
export const MINIMAP_MAX_W = 200
export const MINIMAP_MAX_H = 140
/** 큰 지도가 차지하는 칸(머리 조각 아래)의 몫 · 칸을 못 잰 때 쓰는 칸 크기(px). */
export const BIG_MAP_FILL = 0.92
export const BIG_MAP_FALLBACK = { w: 960, h: 600 } as const
/** 큰 지도 글 크기 · 얇은 통로 띠를 누르기 쉽게 넓혀 보는 폭(px) · 풍선이 마우스에서 떨어진 틈(px). */
export const MAP_LABEL_PX = 11
export const MAP_HIT_PAD_PX = 4
const TAG_GAP_PX = 14
/** 순회 번호 동그라미 — 가장 작은 반지름 · 글 양옆 틈 · 둘레 선 굵기(px). */
const TOUR_DOT_R_PX = 9
const TOUR_DOT_PAD_PX = 4
const TOUR_DOT_LINE_PX = 1.5
/** 큰 지도 「설비 찾기」 줄 높이(--st-min-element-height 와 같은 값) · 도면과의 틈(space3d.css 덮개 gap 과 같은 값) · 도면이 좁게 선 층의 가장
 * 좁은 줄 폭(찾기 칸 240 + 틈 8 + 곁에 설 단추 하나) · 후보 목록 높이의 위 · 아래 끝(px). */
export const MAP_FIND_ROW_PX = 32
export const MAP_FIND_GAP_PX = 8
export const MAP_FIND_ROW_MIN_PX = 328
export const MAP_FIND_LIST_MAX_PX = 320
export const MAP_FIND_LIST_MIN_PX = 96
/** 찾기 줄이 칸 양옆에서 떨어지는 틈의 합(px). */
const MAP_FIND_SIDE_PX = 16
/** 큰 지도 풍선의 가장 큰 폭 · 칸 가장자리와 두는 틈 · 마우스 아래에 세 줄이 들 높이(px). */
export const TAG_MAX_PX = 260
const TAG_EDGE_PX = 8
export const TAG_ROOM_PX = 64
/** 반입 전 설비의 흐린 채움 — 바탕에 이만큼만 섞어 이름(테마 글자색)이 어느 채움 위에서도 대비 4.5 이상이다(임의 값). */
export const MAP_PRE_ALPHA = 0.3
/** 설비 상자의 짧은 변이 이보다 작으면(px) 테를 그리지 않는다(덮을 바에는 숨김 — UI-ACC-04). */
export const MAP_RING_MIN_PX = 4
/** 이보다 짧은 변(px)의 상자에는 빗금을 치지 않는다 — 줄이 면을 다 덮는다. */
export const MAP_HATCH_MIN_PX = 4
/** 큰 지도의 덧표시 원 — 가장 큰 · 가장 작은 반지름과 상자 변에서 떨어진 틈 · 원 사이 틈(px). 도면과 같은 식이다. */
const MAP_MARK_R_PX = 7
const MAP_MARK_MIN_PX = 3
const MAP_MARK_EDGE_PX = 1.5
const MAP_MARK_GAP_PX = 1
/** 큰 지도 표지 글이 드는 상자의 가장 낮은 높이(px). */
const MAP_SIGN_MIN_H_PX = 13
/** 표지 글 양옆에 남길 틈의 합(px) — 들여다볼 설비의 네 글자(「−14%」)가 큰 층의 작은 상자에도 들게 좁게 둔다. */
const MAP_SIGN_PAD_PX = 2
/** 이름 아래 줄과의 틈(px). */
const MAP_SIGN_LINE_PX = 2
/** 굵은 테의 굵기 — 상자 짧은 변의 몫을 두 끝(px) 사이로 묶는다. */
const MAP_STRONG_SHARE = 0.1
const MAP_STRONG_MIN_PX = 1.5
const MAP_STRONG_MAX_PX = 2.5
/** 누름으로 칠 만큼 덜 움직인 끌기(px) — 두 지도와 둘러보기 칸이 함께 쓴다. */
export const PRESS_SLOP_PX = 4
/** 내 자리 부채꼴 — 반지름(m) · 반각(라디안). */
const FAN_M = 4
const FAN_HALF_RAD = 0.5

type Fit = { scale: number; w: number; h: number }

/** 도면 크기(m)를 작은 지도 칸에 맞춘 배율과 크기(px). */
export function minimapSize(size: { w: number; h: number }): Fit {
  const w = Math.max(1, size.w)
  const h = Math.max(1, size.h)
  const scale = Math.min(MINIMAP_MAX_W / w, MINIMAP_MAX_H / h)
  return { scale, w: Math.round(w * scale), h: Math.round(h * scale) }
}

/** 도면 크기(m)를 큰 지도 자리(칸에서 머리 조각 띠 · 발치 조작을 뺀 곳 — 못 쟀으면 BIG_MAP_FALLBACK)의 BIG_MAP_FILL 몫에 맞춘 배율과 크기(px). */
export function bigMapSize(size: { w: number; h: number }, room: { w: number; h: number; top?: number; bottom?: number }): Fit {
  const w = Math.max(1, size.w)
  const h = Math.max(1, size.h)
  const measured = room.w > 0 && room.h > 0
  const roomW = measured ? room.w : BIG_MAP_FALLBACK.w
  const roomH = measured ? Math.max(1, room.h - Math.max(0, room.top ?? 0) - Math.max(0, room.bottom ?? 0)) : BIG_MAP_FALLBACK.h
  const scale = Math.min((roomW * BIG_MAP_FILL) / w, (roomH * BIG_MAP_FILL) / h)
  return { scale, w: Math.max(1, Math.round(w * scale)), h: Math.max(1, Math.round(h * scale)) }
}

/** 지도 내용 칸 안 누른 자리(px)를 도면 m 로 — 그림이 내용 칸(box — 잰 폭 · 높이, 못 쟀으면 fit)을 꽉 채우므로 칸에 대한 몫으로 셈한다. */
export function mapToFloor(px: number, py: number, size: { w: number; h: number }, box: { w: number; h: number }): { x: number; y: number } {
  return { x: (px * Math.max(1, size.w)) / Math.max(1, box.w), y: (py * Math.max(1, size.h)) / Math.max(1, box.h) }
}

/** 도면을 그림 버퍼(buffer px)에 꽉 채우는 가로 · 세로 배율 — 그리는 함수는 fit.scale 로 그리고 이 배율이 버퍼에 맞춘다(칸 크기를 정수 px 로
 * 반올림한 만큼만 두 축이 다름). */
export function bufferStretch(buffer: { w: number; h: number }, size: { w: number; h: number }, scale: number): { x: number; y: number } {
  return { x: buffer.w / (Math.max(1, size.w) * scale), y: buffer.h / (Math.max(1, size.h) * scale) }
}

export type MapRingStroke = { tone: 'pre' | 'exit' | 'outline'; width: number; dash: readonly number[] }

/** 지도 설비 상자의 꼴 — 채움 세기와 테 획(그리는 차례). sidePx 는 상자의 짧은 변(px). */
export function mapRingStyle(ring: UnitRing | null, big: boolean, sidePx: number): { alpha: number; strokes: MapRingStroke[] } {
  const alpha = ring === 'pre' ? MAP_PRE_ALPHA : 1
  if (!ring || sidePx < MAP_RING_MIN_PX) return { alpha, strokes: [] }
  if (ring === 'pre') return { alpha, strokes: [big ? { tone: 'pre', width: 2.5, dash: [6, 3.5] } : { tone: 'pre', width: 1.5, dash: [3, 2] }] }
  return {
    alpha,
    strokes: [
      { tone: 'outline', width: big ? 4 : 2.5, dash: [] },
      { tone: 'exit', width: big ? 2 : 1.2, dash: [] },
    ],
  }
}

/**
 * 큰 지도에서 들여다볼 설비 · 임박(sign.strong)을 감싸는 굵은 테 — 상자 변에서 바깥으로 from 만큼 떨어진 데서 width 만큼 두른다(안쪽에 두르면 작은 상자의 색 ·
 * 글이 가린다 — 도면과 같은 자리). 이미 테를 두른 상자(반입 전 · 반출/이설 예정)는 그 테 바깥이다. strong 이 아니거나 상자가 작으면 null.
 */
export function strongRing(unit: Pick<UnitBox, 'sign' | 'pre' | 'exitPlan' | 'rect'>, scale: number): { from: number; width: number } | null {
  const side = Math.min(unit.rect.w, unit.rect.h) * scale
  if (unit.sign?.strong !== true || side < MAP_RING_MIN_PX) return null
  const held = mapRingStyle(unitRing(unit), true, side).strokes
  return { from: Math.max(0, ...held.map((stroke) => stroke.width / 2)), width: Math.min(MAP_STRONG_MAX_PX, Math.max(MAP_STRONG_MIN_PX, side * MAP_STRONG_SHARE)) }
}

/** 지도 상자 안 빗금 줄(px 토막 x0, y0, x1, y1) — 상자 밖으로 나간 끝은 그리는 쪽이 자른다. 작은 상자에는 없다. */
export function hatchLines(box: TextBox, slant: HatchSlant, big: boolean): [number, number, number, number][] {
  if (Math.min(box.w, box.h) < MAP_HATCH_MIN_PX) return []
  const gap = big ? 5 : 3.5
  const lines: [number, number, number, number][] = []
  for (let at = gap / 2 - box.h; at < box.w; at += gap) {
    const from = box.left + at
    const [bottom, top] = [box.top + box.h, box.top]
    lines.push(slant === '/' ? [from, bottom, from + box.h, top] : [from, top, from + box.h, bottom])
  }
  return lines
}

/**
 * 큰 지도 풍선 자리 — 덮개 안 마우스 자리(at, px)와 잰 칸(room — bottom 은 발치 몫). 왼 · 오른쪽 가운데 넓은 쪽에 서고(flip 이면 왼쪽), 마우스
 * 아래에 세 줄이 들지 않으면 위에 선다(up). 폭은 그쪽에 남은 만큼까지라 칸 밖으로 나가지 않는다. 칸을 못 쟀으면 오른쪽 아래 · 가장 큰 폭.
 */
export function tagPlace(at: { x: number; y: number }, room: { w: number; h: number; bottom?: number }): { x: number; y: number; flip: boolean; up: boolean; maxW: number } {
  const measured = room.w > 0 && room.h > 0
  const flip = measured && at.x > room.w - at.x
  const up = measured && room.h - Math.max(0, room.bottom ?? 0) - at.y - TAG_GAP_PX < TAG_ROOM_PX
  const side = flip ? at.x : room.w - at.x
  return {
    x: at.x + (flip ? -TAG_GAP_PX : TAG_GAP_PX),
    y: at.y + (up ? -TAG_GAP_PX : TAG_GAP_PX),
    flip,
    up,
    maxW: measured ? Math.max(1, Math.min(TAG_MAX_PX, Math.floor(side - TAG_GAP_PX - TAG_EDGE_PX))) : TAG_MAX_PX,
  }
}

/** 큰 지도 풍선 글 — 설비는 이름 · 범례 · 단계 · 테 이름(tail 이 있으면 그 뒤에 — 순회 차례), 통로는 갈 층(잠긴 통로는 까닭과 함께), 핀은 핀 읽기 이름(pins 에서). 바닥은 없음. */
export function mapHitText(hit: MapHit | null, tail = '', pins: readonly Pick<MapPin, 'no' | 'label'>[] = []): string {
  if (!hit || hit.kind === 'floor') return ''
  if (hit.kind === 'pin') return pins.find((pin) => pin.no === hit.no)?.label ?? ''
  if (hit.kind === 'unit') return SPACE3D_TEXT.unitTag(unitName(hit.unit), [...unitWords(hit.unit), ...(tail ? [tail] : [])])
  return hit.portal.locked ? SPACE3D_TEXT.portalLocked(hit.portal.target, hit.portal.locked) : SPACE3D_TEXT.portalSign(hit.portal.target)
}

function hitKey(hit: MapHit | null): string {
  if (!hit || hit.kind === 'floor') return ''
  if (hit.kind === 'pin') return `pin:${hit.no}`
  return hit.kind === 'unit' ? hit.unit.id : hit.portal.markId
}

type Look = {
  surface: string
  line: string
  text: string
  muted: string
  accent: string
  accentText: string
  ringPre: string
  ringExit: string
  ringExitOutline: string
  hatch: string
  flag: string
  flagInk: string
  /** 들여다볼 설비 · 임박의 굵은 테. */
  imminent: string
  /** 흐린 설비(필요 단축의 단축 없는 호기)에 남는 몫. */
  dim: number
  font: string
}

function readLook(node: Element): Look {
  const style = getComputedStyle(node)
  const read = (name: string) => style.getPropertyValue(name).trim()
  return {
    surface: read('--capa-surface'),
    line: read('--capa-border-strong'),
    text: read('--capa-text'),
    muted: read('--capa-text-muted'),
    accent: read('--capa-accent'),
    accentText: read('--capa-accent-text'),
    ringPre: read('--capa-space-ring-pre-arrival'),
    ringExit: read('--capa-space-ring-exit'),
    ringExitOutline: read('--capa-space-ring-exit-outline'),
    hatch: read('--capa-space-hatch'),
    flag: read('--capa-space-flag-fill'),
    flagInk: read('--capa-space-flag-ink'),
    imminent: read('--capa-space-short-imminent'),
    dim: Number(read('--capa-space-short-dim-opacity')) || 1,
    font: read('--capa-font-family'),
  }
}

function context(canvas: HTMLCanvasElement | null): CanvasRenderingContext2D | null {
  try {
    return canvas?.getContext('2d') ?? null
  } catch {
    return null
  }
}

/** 새 색 기준의 빈 면(「상태 없음」 · 「효율 없음」) — 지도 바닥과 같은 색이라 테가 없으면 설비가 없는 자리로 보인다. */
export function bareFace(scene: Pick<FloorScene, 'live'>, unit: Pick<UnitBox, 'live'>): boolean {
  return scene.live === true && unit.live === null
}

/** 상자 안 빗금 — 판정은 `\\`, 정지 중은 `/`(3D 와 같은 색 · 같은 차례). fade 는 상자에 곱한 불투명도. */
function paintHatch(ctx: CanvasRenderingContext2D, unit: UnitBox, box: TextBox, live: boolean, look: Look, big: boolean, fade: number): void {
  for (const hatch of unitHatches(unit, live, look.hatch)) {
    const lines = hatchLines(box, hatch.slant, big)
    if (lines.length === 0) return
    ctx.save()
    ctx.beginPath()
    ctx.rect(box.left, box.top, box.w, box.h)
    ctx.clip()
    ctx.globalAlpha = hatch.opacity * fade
    ctx.strokeStyle = hatch.color
    ctx.lineWidth = big ? 1.2 : 0.8
    ctx.beginPath()
    for (const [x0, y0, x1, y1] of lines) {
      ctx.moveTo(x0, y0)
      ctx.lineTo(x1, y1)
    }
    ctx.stroke()
    ctx.restore()
  }
}

/** 굵은 테 — 설비를 다 칠한 뒤에 그려 이웃 상자에 덮이지 않는다. 짙은 면에 묻히지 않게 바탕색을 한 겹 깔고 그 위에 두른다(다른 테를 감쌀 때는 그 테가 이미 떼어 놓는다). */
function paintStrong(ctx: CanvasRenderingContext2D, scene: FloorScene, scale: number, look: Look): void {
  for (const unit of scene.units) {
    const ring = strongRing(unit, scale)
    if (!ring) continue
    const out = ring.from + ring.width / 2
    const box = [unit.rect.x * scale - out, unit.rect.y * scale - out, unit.rect.w * scale + out * 2, unit.rect.h * scale + out * 2] as const
    if (ring.from === 0) {
      ctx.strokeStyle = look.surface
      ctx.lineWidth = ring.width + 2
      ctx.strokeRect(...box)
    }
    ctx.strokeStyle = look.imminent
    ctx.lineWidth = ring.width
    ctx.strokeRect(...box)
  }
}

function paintStatic(ctx: CanvasRenderingContext2D, scene: FloorScene, scale: number, look: Look, big: boolean): void {
  const { w, h } = scene.size
  ctx.fillStyle = look.surface
  ctx.fillRect(0, 0, w * scale, h * scale)
  const tones = { pre: look.ringPre, exit: look.ringExit, outline: look.ringExitOutline }
  for (const unit of scene.units) {
    const x = unit.rect.x * scale
    const y = unit.rect.y * scale
    const boxW = Math.max(1, unit.rect.w * scale)
    const boxH = Math.max(1, unit.rect.h * scale)
    const style = mapRingStyle(unitRing(unit), big, Math.min(boxW, boxH))
    const fade = unit.dim ? look.dim : 1
    ctx.globalAlpha = style.alpha * fade
    ctx.fillStyle = unit.fill
    ctx.fillRect(x, y, boxW, boxH)
    paintHatch(ctx, unit, { left: x, top: y, w: boxW, h: boxH }, scene.live === true, look, big, style.alpha * fade)
    ctx.globalAlpha = fade
    if (bareFace(scene, unit) && style.strokes.length === 0) {
      ctx.strokeStyle = look.line
      ctx.lineWidth = big ? 1 : 0.75
      ctx.strokeRect(x, y, boxW, boxH)
    }
    for (const stroke of style.strokes) {
      ctx.strokeStyle = tones[stroke.tone]
      ctx.lineWidth = stroke.width
      ctx.setLineDash([...stroke.dash])
      ctx.strokeRect(x, y, boxW, boxH)
    }
    if (style.strokes.length > 0) ctx.setLineDash([])
    ctx.globalAlpha = 1
  }
  if (big) paintStrong(ctx, scene, scale, look)
  ctx.fillStyle = look.muted
  for (const column of scene.columns) {
    ctx.fillRect(column.rect.x * scale, column.rect.y * scale, Math.max(1, column.rect.w * scale), Math.max(1, column.rect.h * scale))
  }
  for (const portal of scene.portals) {
    ctx.fillStyle = portal.locked ? look.muted : look.accent
    const { x, y, w: pw, h: ph } = portal.trigger
    ctx.fillRect(x * scale, y * scale, Math.max(2, pw * scale), Math.max(2, ph * scale))
  }
  ctx.strokeStyle = look.line
  ctx.lineWidth = 1
  ctx.strokeRect(0.5, 0.5, w * scale - 1, h * scale - 1)
}

/** 통로 이름표 자리(px) — 통로 가운데에서 방 안쪽으로 띠 깊이 + 글 한 줄 떨어진 곳. */
function portalLabelAt(portal: Portal, scale: number): { x: number; y: number } {
  const reach = PORTAL_DEPTH_M * scale + MAP_LABEL_PX
  return { x: portal.center.x * scale + portal.normal.x * reach, y: portal.center.y * scale + portal.normal.y * reach }
}

/** 큰 지도에 그려지는 설비 이름 하나 — 글 가운데(x, y)와 글자리 사각(px). */
export type NameBox = TextBox & { unit: UnitBox; name: string; x: number; y: number }

/** 이름이 그려지는 설비와 그 글자리 — 이름이 들 만큼 크게 그려진 설비만. measure 는 MAP_LABEL_PX 글의 폭(px). */
export function nameBoxes(scene: Pick<FloorScene, 'units'>, scale: number, measure: (name: string) => number): NameBox[] {
  const boxes: NameBox[] = []
  for (const unit of scene.units) {
    const name = unitName(unit)
    const w = measure(name)
    if (unit.rect.h * scale < MAP_LABEL_PX + 4 || w + 6 > unit.rect.w * scale) continue
    const x = (unit.rect.x + unit.rect.w / 2) * scale
    const y = (unit.rect.y + unit.rect.h / 2) * scale
    boxes.push({ unit, name, x, y, left: x - w / 2, top: y - MAP_LABEL_PX / 2, w, h: MAP_LABEL_PX })
  }
  return boxes
}

/** 큰 지도 설비 이름(설비 글자 색, 채움이 흐린 반입 전 · 단축 없는 호기는 테마 글자색) — 움직이지 않는 층에 한 번 그리고, 그린 글자리를 돌려준다. */
function paintNames(ctx: CanvasRenderingContext2D, scene: FloorScene, scale: number, look: Look): NameBox[] {
  ctx.font = `${MAP_LABEL_PX}px ${look.font || 'sans-serif'}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  const boxes = nameBoxes(scene, scale, (name) => ctx.measureText(name).width)
  for (const { unit, name, x, y } of boxes) {
    ctx.fillStyle = unit.pre || unit.dim ? look.text : unit.ink
    ctx.fillText(name, x, y)
  }
  return boxes
}

/** 큰 지도에 그려지는 표지 글 하나 — 글 가운데(x, y)와 글자리 사각(px). */
export type SignBox = TextBox & { unit: UnitBox; text: string; x: number; y: number }

/** 지도에 찍힌 동그라미(px) — 순회 번호. */
type Round = { x: number; y: number; r: number }

/** 동그라미가 사각에 닿나. */
function touches(dot: Round, box: TextBox): boolean {
  return Math.hypot(Math.max(box.left - dot.x, 0, dot.x - box.left - box.w), Math.max(box.top - dot.y, 0, dot.y - box.top - box.h)) < dot.r
}

/**
 * 표지 글(단축 일수 · 상태 · 효율 차이)이 그려지는 설비와 그 글자리 — 상자 가운데에 들 때만, 이름이 그려지는 상자는 이름 아래 줄에 들 때만(덮을 바에는 숨김 —
 * UI-ACC-04). 상태 낱말은 그 층에서 가장 긴 낱말이 들 때 함께 선다 — 제 글로만 가르면 좁은 지도에 짧은 「PM」 · 「?」 만 남아 「고장」 보다 튄다. 찍힌 순회 번호(dots)에 닿으면 상자 안에서 가장 덜 움직이는 빈 자리로 비키고, 그런 자리가
 * 없으면 빠진다. measure 는 굵은 MAP_LABEL_PX 글의 폭(px).
 */
export function signBoxes(scene: Pick<FloorScene, 'units'>, scale: number, measure: (text: string) => number, names: readonly NameBox[], dots: readonly Round[] = []): SignBox[] {
  const named = new Map(names.map((name) => [name.unit.id, name]))
  const boxes: SignBox[] = []
  const isWord = (text: string) => !/\d/.test(text)
  const widest = Math.max(0, ...scene.units.map((unit) => (unit.sign && isWord(unit.sign.text) ? measure(unit.sign.text) : 0)))
  for (const unit of scene.units) {
    if (!unit.sign) continue
    const w = measure(unit.sign.text)
    const high = unit.rect.h * scale
    if ((isWord(unit.sign.text) ? widest : w) + MAP_SIGN_PAD_PX > unit.rect.w * scale || high < MAP_SIGN_MIN_H_PX) continue
    const x = (unit.rect.x + unit.rect.w / 2) * scale
    const name = named.get(unit.id)
    const top = name ? name.top + name.h + MAP_SIGN_LINE_PX : (unit.rect.y + unit.rect.h / 2) * scale - MAP_LABEL_PX / 2
    const low = unit.rect.y * scale + high - MAP_LABEL_PX - 1
    if (top > low) continue
    const near = dots.filter((dot) => touches(dot, { left: unit.rect.x * scale, top: unit.rect.y * scale, w: unit.rect.w * scale, h: high }))
    const aside = (unit.rect.w * scale - w - MAP_SIGN_PAD_PX) / 2
    const tops = name ? [top, low] : [top, low, unit.rect.y * scale + 1]
    const spot = tops
      .flatMap((at) => [0, aside, -aside].map((dx) => ({ dx, top: at, far: Math.hypot(dx, at - top) })))
      .sort((a, b) => a.far - b.far)
      .find((at) => !near.some((dot) => touches(dot, { left: x + at.dx - w / 2, top: at.top, w, h: MAP_LABEL_PX })))
    if (!spot) continue
    boxes.push({ unit, text: unit.sign.text, x: x + spot.dx, y: spot.top + MAP_LABEL_PX / 2, left: x + spot.dx - w / 2, top: spot.top, w, h: MAP_LABEL_PX })
  }
  return boxes
}

/** 큰 지도 덧표시 원 하나 — 가운데와 반지름(px). */
export type MarkDot = { unit: UnitBox; kind: 'flag' | 'offline'; x: number; y: number; r: number }

/**
 * 큰 지도 덧표시 — 상자 오른쪽 위에서 왼쪽으로 미확인 「!」 · 운영 비가동 「II」(왼쪽 위는 순회 번호 자리). 작은 상자에는 없고, 글자리(texts)와 겹치거나
 * 찍힌 순회 번호(tour)에 닿는 것은 그리지 않는다 — 낱말은 풍선이 말한다.
 */
export function markDots(scene: Pick<FloorScene, 'units'>, scale: number, texts: readonly TextBox[], tour: readonly Round[] = []): MarkDot[] {
  const dots: MarkDot[] = []
  for (const unit of scene.units) {
    const kinds = (['flag', 'offline'] as const).filter((kind) => unit.marks.includes(kind))
    if (kinds.length === 0) continue
    const { x, y, w, h } = unit.rect
    const r = Math.min(MAP_MARK_R_PX, w * scale * 0.3, h * scale * 0.3)
    if (r < MAP_MARK_MIN_PX) continue
    let cx = (x + w) * scale - MAP_MARK_EDGE_PX - r
    const cy = y * scale + MAP_MARK_EDGE_PX + r
    for (const kind of kinds) {
      const hidden =
        cx - r < x * scale ||
        texts.some((box) => cx + r > box.left && cx - r < box.left + box.w && cy + r > box.top && cy - r < box.top + box.h) ||
        tour.some((dot) => Math.hypot(dot.x - cx, dot.y - cy) < dot.r + r)
      if (!hidden) dots.push({ unit, kind, x: cx, y: cy, r })
      cx -= r * 2 + MAP_MARK_GAP_PX
    }
  }
  return dots
}

/** 큰 지도 표지 글 · 덧표시 — 찍힌 순회 번호(dots)를 비켜 표지 층에 그린다. */
function paintSigns(ctx: CanvasRenderingContext2D, scene: FloorScene, scale: number, look: Look, names: readonly NameBox[], dots: readonly Round[]): void {
  const font = look.font || 'sans-serif'
  ctx.font = `600 ${MAP_LABEL_PX}px ${font}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  const boxes = signBoxes(scene, scale, (text) => ctx.measureText(text).width, names, dots)
  for (const { unit, text, x, y, left, top, w, h } of boxes) {
    if (unit.pre) {
      // 반입 전은 채움이 흐려 글자색이 서지 않는다 — 글 뒤에만 제 색을 깐다.
      ctx.fillStyle = unit.fill
      ctx.fillRect(left - 2, top - 1, w + 4, h + 2)
    }
    ctx.fillStyle = unit.ink
    ctx.fillText(text, x, y)
  }
  for (const { kind, x, y, r } of markDots(scene, scale, [...names, ...boxes], dots)) {
    ctx.beginPath()
    ctx.arc(x, y, r, 0, Math.PI * 2)
    ctx.fillStyle = kind === 'flag' ? look.flag : look.surface
    ctx.fill()
    if (kind === 'flag') {
      ctx.fillStyle = look.flagInk
      ctx.font = `700 ${r * 1.5}px ${font}`
      ctx.fillText('!', x, y + r * 0.08)
    } else {
      ctx.strokeStyle = look.text
      ctx.lineWidth = 1.2
      ctx.stroke()
      ctx.fillStyle = look.text
      ctx.fillRect(x - 0.46 * r, y - 0.45 * r, 0.28 * r, 0.9 * r)
      ctx.fillRect(x + 0.18 * r, y - 0.45 * r, 0.28 * r, 0.9 * r)
    }
  }
}

/** 큰 지도에 그려지는 통로 표 하나 — 글과 바탕 사각(px). */
type TagBox = TextBox & { portal: Portal; text: string }

/** 통로 표 자리 — 지도 안에 들게 민다. measure 는 MAP_LABEL_PX 글의 폭(px). */
export function tagBoxes(scene: Pick<FloorScene, 'portals' | 'size'>, scale: number, measure: (text: string) => number): TagBox[] {
  const width = scene.size.w * scale
  const height = scene.size.h * scale
  return scene.portals.map((portal) => {
    const text = mapHitText({ kind: 'portal', portal })
    const at = portalLabelAt(portal, scale)
    const w = measure(text) + 8
    const h = MAP_LABEL_PX + 6
    const left = Math.min(Math.max(1, at.x - w / 2), Math.max(1, width - w - 1))
    const top = Math.min(Math.max(1, at.y - h / 2), Math.max(1, height - h - 1))
    return { portal, text, left, top, w, h }
  })
}

/**
 * 큰 지도 통로 표 — 통로마다 3D 안내판과 같은 글(열린 통로 「→ 층」, 잠긴 통로 「층 · 까닭」 — 색만으로 가르지 않음, UI-ACC-03)을 바탕 ·
 * 테두리 · 글로. 내 자리 점 · 부채꼴 위에 그려 통로 앞에 서도 가리지 않는다.
 */
function paintTags(ctx: CanvasRenderingContext2D, tags: readonly TagBox[], look: Look): void {
  ctx.font = `${MAP_LABEL_PX}px ${look.font || 'sans-serif'}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  for (const { portal, text, left, top, w, h } of tags) {
    const tone = portal.locked ? look.muted : look.accent
    ctx.fillStyle = look.surface
    ctx.fillRect(left, top, w, h)
    ctx.strokeStyle = tone
    ctx.lineWidth = 1
    ctx.strokeRect(left + 0.5, top + 0.5, w - 1, h - 1)
    ctx.fillStyle = tone
    ctx.fillText(text, left + w / 2, top + h / 2)
  }
}

/** 짚는 테두리가 굵은 테를 덮지 않게 바깥으로 더 띄우는 길이(px). */
function strongReach(unit: UnitBox, scale: number): number {
  const ring = strongRing(unit, scale)
  return ring ? ring.from + ring.width : 0
}

/** 마우스를 올린 설비 · 통로 테두리(강조색 — 누를 수 있는 것). 핀은 핀 층이 테를 두른다. */
function paintHover(ctx: CanvasRenderingContext2D, hit: MapHit | null, scale: number, look: Look): void {
  if (!hit || hit.kind === 'floor' || hit.kind === 'pin') return
  const rect = hit.kind === 'unit' ? hit.unit.rect : hit.portal.trigger
  const out = 1 + (hit.kind === 'unit' ? strongReach(hit.unit, scale) : 0)
  ctx.strokeStyle = look.accent
  ctx.lineWidth = 2
  ctx.strokeRect(rect.x * scale - out, rect.y * scale - out, Math.max(2, rect.w * scale) + out * 2, Math.max(2, rect.h * scale) + out * 2)
}

/** 도면에 짚을 것 — 「설비 찾기」 후보(없으면 null) · 짚은 설비 id · 순회 차례 번호. */
export type MapMarks = { ids: ReadonlySet<string> | null; active: string | null; tour?: readonly TourMark[] | undefined }

/** 찾기 후보 설비는 1px, 짚은 후보는 올린 설비와 같은 2px 강조색 테두리 — 굵기로도 갈린다(UI-ACC-03). */
function paintFind(ctx: CanvasRenderingContext2D, scene: FloorScene, marks: MapMarks, scale: number, look: Look): void {
  if (marks.ids?.size) {
    ctx.strokeStyle = look.accent
    ctx.lineWidth = 1
    for (const unit of scene.units) {
      if (!marks.ids.has(unit.id) || unit.id === marks.active) continue
      const out = 0.5 + strongReach(unit, scale)
      ctx.strokeRect(unit.rect.x * scale - out, unit.rect.y * scale - out, Math.max(1, unit.rect.w * scale) + out * 2, Math.max(1, unit.rect.h * scale) + out * 2)
    }
  }
  const active = marks.active === null ? undefined : scene.units.find((unit) => unit.id === marks.active)
  if (active) paintHover(ctx, { kind: 'unit', unit: active }, scale, look)
}

/** 개선 카드 핀 층 — 화면 px 크기 동그라미(테 · 글자는 분류 색, 진행 중 빈 · 완료 찬). 올린 핀은 강조색 테를 한 겹 더 두른다. */
function paintPins(ctx: CanvasRenderingContext2D, pins: readonly MapPin[], scale: number, look: Look, theme: ViewerTheme, hover: number | null): void {
  if (!pins.length) return
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.font = `700 ${MAP_PIN_FONT_PX}px ${look.font}`
  for (const pin of pins) {
    const x = pin.base.x * scale
    const y = pin.base.y * scale
    const paint = pinPaint(pin, theme)
    if (hover === pin.no) {
      ctx.beginPath()
      ctx.arc(x, y, MAP_PIN_R_PX + 3, 0, Math.PI * 2)
      ctx.strokeStyle = look.accent
      ctx.lineWidth = 2
      ctx.stroke()
    }
    ctx.beginPath()
    ctx.arc(x, y, MAP_PIN_R_PX, 0, Math.PI * 2)
    ctx.fillStyle = paint.fill
    ctx.fill()
    ctx.strokeStyle = paint.ring
    ctx.lineWidth = MAP_PIN_LINE_PX
    ctx.stroke()
    if (!pin.letter) continue
    ctx.fillStyle = paint.ink
    ctx.fillText(pin.letter, x, y + 0.5)
  }
}

function paintMe(ctx: CanvasRenderingContext2D, pose: Pose, scale: number, look: Look, dot: number): void {
  const x = pose.x * scale
  const y = pose.y * scale
  ctx.fillStyle = look.accent
  ctx.globalAlpha = 0.28
  ctx.beginPath()
  ctx.moveTo(x, y)
  ctx.arc(x, y, FAN_M * scale, pose.yaw - FAN_HALF_RAD, pose.yaw + FAN_HALF_RAD)
  ctx.closePath()
  ctx.fill()
  ctx.globalAlpha = 1
  ctx.beginPath()
  ctx.arc(x, y, dot, 0, Math.PI * 2)
  ctx.fill()
  ctx.strokeStyle = look.surface
  ctx.lineWidth = 1.5
  ctx.stroke()
}

/** 순회 번호의 글꼴. */
const tourFont = (look: Look) => `700 ${MAP_LABEL_PX}px ${look.font || 'sans-serif'}`

/** 찍을 순회 번호와 그 자리 — 설비 왼쪽 위 모서리(도면 안으로 당김). 통로 표는 번호 위에 그려진다 — 표에 덮일 지금 차례 번호는 그 설비의 덜 덮이는 모서리로
 * 비킨다. 이름 · 통로 표와 겹치는 번호는 지금 차례만 남는다(tourDots). measure 는 번호 글의 폭(px). */
function tourSpots(scene: FloorScene, marks: readonly TourMark[], names: readonly TextBox[], tags: readonly TextBox[], scale: number, measure: (text: string) => number): TourDot[] {
  const size = { w: scene.size.w * scale, h: scene.size.h * scale }
  const units = new Map(scene.units.map((unit) => [unit.id, unit]))
  const dots: TourDot[] = []
  for (const mark of marks) {
    const unit = units.get(mark.id)
    if (!unit) continue
    const r = Math.max(TOUR_DOT_R_PX, measure(String(mark.n)) / 2 + TOUR_DOT_PAD_PX)
    const { x, y, w, h } = unit.rect
    const at = tourSpot({ left: x * scale, top: y * scale, w: w * scale, h: h * scale }, r, size, mark.current ? tags : [])
    dots.push({ mark, ...at, r, short: Math.min(w, h) * scale })
  }
  return tourDots(dots, [...names, ...tags])
}

/** 순회 차례 번호 동그라미 — 지금 차례는 강조색으로 칠하고 나머지는 테두리다(칠함으로도 갈림 — UI-ACC-03). */
function paintTour(ctx: CanvasRenderingContext2D, dots: readonly TourDot[], look: Look): void {
  ctx.font = tourFont(look)
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  for (const dot of dots) {
    ctx.beginPath()
    ctx.arc(dot.x, dot.y, dot.r - TOUR_DOT_LINE_PX / 2, 0, Math.PI * 2)
    ctx.fillStyle = dot.mark.current ? look.accent : look.surface
    ctx.fill()
    ctx.strokeStyle = dot.mark.current ? look.surface : look.text
    ctx.lineWidth = TOUR_DOT_LINE_PX
    ctx.stroke()
    ctx.fillStyle = dot.mark.current ? look.accentText : look.text
    ctx.fillText(String(dot.mark.n), dot.x, dot.y)
  }
}

/** 큰 지도 풍선 — 짚은 것 · 글 · 덮개 안 자리(tagPlace). */
type Tag = { key: string; text: string } & ReturnType<typeof tagPlace>

type DrawRef = MutableRefObject<((pose: Pose) => void) | null>

/** 지도 캔버스 한 장 — 크기 · 숨은 정지 그림을 짓고, 자세를 받아 그리는 함수를 drawRef 에 건 뒤 지금 자세로 한 번 그린다. */
function useMapCanvas(
  canvasRef: { readonly current: HTMLCanvasElement | null },
  scene: FloorScene,
  theme: ViewerTheme,
  fit: Fit,
  big: boolean,
  drawRef: DrawRef,
  poseRef: { readonly current: Pose },
  hoverRef: { readonly current: MapHit | null } | null,
  marksRef: { readonly current: MapMarks } | null,
  pinsRef: { readonly current: readonly MapPin[] } | null = null,
): void {
  useLayoutEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ratio = Math.min(2, window.devicePixelRatio || 1)
    canvas.width = Math.round(fit.w * ratio)
    canvas.height = Math.round(fit.h * ratio)
    const stretch = bufferStretch({ w: canvas.width, h: canvas.height }, scene.size, fit.scale)
    const ctx = context(canvas)
    // 색은 그린 테마의 토큰 값이다 — 테마가 바뀌면 다시 읽어 다시 그린다(탐침이 그린 테마를 읽는다).
    canvas.dataset['theme'] = theme
    const look = readLook(canvas)
    // 움직이지 않는 층 — 숨은 캔버스에 한 번.
    const still = document.createElement('canvas')
    still.width = canvas.width
    still.height = canvas.height
    const stillCtx = context(still)
    let names: readonly NameBox[] = []
    let tags: readonly TagBox[] = []
    if (stillCtx) {
      stillCtx.setTransform(stretch.x, 0, 0, stretch.y, 0, 0)
      paintStatic(stillCtx, scene, fit.scale, look, big)
      if (big) {
        names = paintNames(stillCtx, scene, fit.scale, look)
        tags = tagBoxes(scene, fit.scale, (text) => stillCtx.measureText(text).width)
      }
    }
    // 표지 층(큰 지도) — 찍힌 순회 번호를 비켜 서므로 순회 차례가 바뀔 때만 다시 그린다.
    const signs = big ? document.createElement('canvas') : null
    if (signs) {
      signs.width = canvas.width
      signs.height = canvas.height
    }
    const signsCtx = context(signs)
    let laid: readonly TourMark[] | undefined | null = null
    let dots: readonly TourDot[] = []
    const laySigns = (tour: readonly TourMark[] | undefined) => {
      if (!signs || !signsCtx || laid === tour) return
      laid = tour
      signsCtx.setTransform(1, 0, 0, 1, 0, 0)
      signsCtx.clearRect(0, 0, signs.width, signs.height)
      signsCtx.setTransform(stretch.x, 0, 0, stretch.y, 0, 0)
      signsCtx.font = tourFont(look)
      dots = tour?.length ? tourSpots(scene, tour, names, tags, fit.scale, (text) => signsCtx.measureText(text).width) : []
      paintSigns(signsCtx, scene, fit.scale, look, names, dots)
    }
    const draw = (pose: Pose) => {
      if (!ctx) return
      ctx.setTransform(1, 0, 0, 1, 0, 0)
      ctx.clearRect(0, 0, canvas.width, canvas.height)
      const tour = marksRef?.current.tour
      laySigns(tour)
      if (stillCtx) ctx.drawImage(still, 0, 0)
      if (signs && signsCtx) ctx.drawImage(signs, 0, 0)
      ctx.setTransform(stretch.x, 0, 0, stretch.y, 0, 0)
      if (hoverRef) paintHover(ctx, hoverRef.current, fit.scale, look)
      if (marksRef) paintFind(ctx, scene, marksRef.current, fit.scale, look)
      paintMe(ctx, pose, fit.scale, look, big ? 6 : 3.5)
      paintTour(ctx, dots, look)
      if (pinsRef) {
        const hovered = hoverRef?.current
        paintPins(ctx, pinsRef.current, fit.scale, look, theme, hovered?.kind === 'pin' ? hovered.no : null)
      }
      // 찍힌 번호(작은 차례부터) — 순회가 없으면 속성도 없다.
      if (tour?.length) canvas.dataset['tourDots'] = dots.map((dot) => dot.mark.n).sort((a, b) => a - b).join(',')
      else delete canvas.dataset['tourDots']
      if (big) paintTags(ctx, tags, look)
    }
    drawRef.current = draw
    draw(poseRef.current)
    return () => {
      if (drawRef.current === draw) drawRef.current = null
    }
  }, [canvasRef, scene, theme, fit, big, drawRef, poseRef, hoverRef, marksRef, pinsRef])
}

/** 지도 위 한 자리 — 그 캔버스와 창 px. */
type MapPoint = Pick<ReactPointerEvent<HTMLCanvasElement>, 'currentTarget' | 'clientX' | 'clientY'>

/** 누른 · 올린 자리 — 내용 칸(테두리 안쪽) 기준 px 와 도면 m(잰 내용 칸에 대한 몫 — 시험 창처럼 못 재면 fit 크기). */
function pointerAt(event: MapPoint, size: { w: number; h: number }, fit: Fit): { at: { x: number; y: number }; floor: { x: number; y: number } } {
  const canvas = event.currentTarget
  const rect = canvas.getBoundingClientRect()
  const at = { x: event.clientX - rect.left - canvas.clientLeft, y: event.clientY - rect.top - canvas.clientTop }
  const box = { w: canvas.clientWidth || fit.w, h: canvas.clientHeight || fit.h }
  return { at, floor: mapToFloor(at.x, at.y, size, box) }
}

type PressEvent = ReactPointerEvent<HTMLCanvasElement>

/** 누름 확정 — 누를 때는 쥐기만 하고, 같은 손이 PRESS_SLOP_PX 아래로 움직인 채 뗄 때 뗀 자리로 알린다(취소 · 끌기 · 누르기만은 버림). */
function usePress(onPress: (event: PressEvent) => void) {
  const heldRef = useRef<{ id: number; x: number; y: number; moved: number } | null>(null)
  return {
    onPointerDown: (event: PressEvent) => {
      event.stopPropagation()
      if (event.button !== 0) return
      heldRef.current = { id: event.pointerId, x: event.clientX, y: event.clientY, moved: 0 }
      try {
        // 지도 밖에서 떼도 이 누름을 놓치지 않게 잡는다.
        event.currentTarget.setPointerCapture?.(event.pointerId)
      } catch {
        // 잡지 못해도 지도 안에서는 이어진다.
      }
    },
    onPointerMove: (event: PressEvent) => {
      const held = heldRef.current
      if (!held || held.id !== event.pointerId) return
      held.moved += Math.abs(event.clientX - held.x) + Math.abs(event.clientY - held.y)
      held.x = event.clientX
      held.y = event.clientY
    },
    onPointerUp: (event: PressEvent) => {
      const held = heldRef.current
      if (!held || held.id !== event.pointerId) return
      heldRef.current = null
      if (held.moved < PRESS_SLOP_PX) onPress(event)
    },
    onPointerCancel: (event: PressEvent) => {
      if (heldRef.current?.id === event.pointerId) heldRef.current = null
    },
  }
}

type MapProps = {
  scene: FloorScene
  theme: ViewerTheme
  label: string
  /** 그리는 함수를 받는 자리 — 부르는 쪽이 자세가 바뀐 프레임마다 부른다. */
  drawRef: DrawRef
  /** 지금 자세 — 지도가 새로 서거나 다시 지어질 때 곧바로 그린다. */
  poseRef: { readonly current: Pose }
}

export function Minimap(props: MapProps & { onPick: (x: number, y: number) => void; mapRef?: MutableRefObject<HTMLCanvasElement | null> }) {
  const { scene, theme, drawRef, poseRef, onPick, mapRef } = props
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const fit = useMemo(() => minimapSize(scene.size), [scene.size])
  useMapCanvas(canvasRef, scene, theme, fit, false, drawRef, poseRef, null, null)
  useLayoutEffect(() => {
    if (!mapRef) return
    const canvas = canvasRef.current
    mapRef.current = canvas
    return () => {
      if (mapRef.current === canvas) mapRef.current = null
    }
  }, [mapRef])
  const press = usePress((event) => {
    const { floor } = pointerAt(event, scene.size, fit)
    onPick(floor.x, floor.y)
  })

  return (
    <canvas
      ref={canvasRef}
      className="capa-space3d-minimap"
      data-testid="capa-space3d-minimap"
      aria-label={props.label}
      style={{ width: `${fit.w}px`, height: `${fit.h}px` }}
      {...press}
    />
  )
}

/**
 * 큰 지도 — 3D 칸 위 덮개 가운데(머리 조각 띠 아래)에 도면을 크게 그린다. 도면을 눌렀다 떼면 그 자리 · 그 위의 것(mapHit)을 알리고,
 * 도면 밖 덮개를 누르면 닫힘을 청한다. 마우스를 올린 설비 · 통로는 테두리로 짚고 이름 · 갈 층 풍선을 단다. `find` 를 주면 도면 바로 위에
 * 「설비 찾기」 줄이 서고, 도면은 그 줄 몫만큼 낮은 자리에 맞춘다(목록은 도면 위에 겹쳐 떠 치는 동안 도면이 흔들리지 않는다 — UI-PRF-03).
 * `tour` 를 주면 순회 설비에 차례 번호를 찍는다.
 */
export function BigMap(
  props: MapProps & {
    /** 덮개 칸 크기와 위 · 아래에 비울 머리 조각 띠 · 발치 조작(px). */
    room: { w: number; h: number; top: number; bottom: number }
    onPick: (x: number, y: number, hit: MapHit) => void
    onClose: () => void
    /** 「설비 찾기」 줄 — 칸 자리 · 고른 설비로 가기 · 거른 목록으로 순회 시작 · 없음 읽기(MapFind 로 넘긴다). */
    find?:
      | {
          inputRef: RefObject<HTMLInputElement | null>
          onGo: (unit: UnitBox) => boolean
          onTour?: ((units: readonly UnitBox[]) => void) | undefined
          onSay?: ((text: string) => void) | undefined
        }
      | undefined
    /** 순회 차례 번호 — 같은 값이면 같은 배열을 준다(바뀔 때마다 다시 그림). */
    tour?: readonly TourMark[] | undefined
    /** 개선 카드 핀(켰을 때만 — 없으면 핀 층이 없다). 같은 값이면 같은 배열을 준다. */
    pins?: readonly MapPin[] | undefined
  },
) {
  const { scene, theme, drawRef, poseRef, room, onPick, onClose, find, tour } = props
  const pins = props.pins ?? NO_PINS
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const hoverRef = useRef<MapHit | null>(null)
  const marksRef = useRef<MapMarks>({ ids: null, active: null })
  const pinsRef = useRef<readonly MapPin[]>(pins)
  const finding = Boolean(find)
  const fit = useMemo(
    () => bigMapSize(scene.size, finding && room.h > 0 ? { ...room, h: Math.max(1, room.h - MAP_FIND_ROW_PX - MAP_FIND_GAP_PX) } : room),
    [scene.size, room, finding],
  )
  // 번호를 먼저 쥔 뒤 지도를 짓는다 — 처음 그림에도 번호가 든다.
  useLayoutEffect(() => {
    marksRef.current = { ...marksRef.current, tour }
    drawRef.current?.(poseRef.current)
  }, [tour, drawRef, poseRef])
  // 핀을 먼저 쥔 뒤 지도를 짓는다 — 처음 그림에도 핀이 든다.
  useLayoutEffect(() => {
    pinsRef.current = pins
    drawRef.current?.(poseRef.current)
  }, [pins, drawRef, poseRef])
  useMapCanvas(canvasRef, scene, theme, fit, true, drawRef, poseRef, hoverRef, marksRef, pinsRef)
  const onMarks = useCallback(
    (ids: ReadonlySet<string> | null, active: string | null) => {
      marksRef.current = { ...marksRef.current, ids, active }
      const canvas = canvasRef.current
      if (canvas) {
        canvas.dataset['active'] = active ?? ''
        canvas.dataset['marks'] = ids ? String(ids.size) : ''
      }
      drawRef.current?.(poseRef.current)
    },
    [drawRef, poseRef],
  )
  const [hover, setHover] = useState<Tag | null>(null)
  // 풍선 — 공용 풍선 부품의 그림 값 갈래: 지도에 처음 들 때만 앱 풍선 지연을 기다리고(지나가기만 하면 뜨지 않음), 그 안에서 옮기면 곧바로
  // 따라간다. 자리는 마우스 곁(아래 감싼 칸)이다.
  const tip = useTip('start', { kind: 'plot' })

  /** 지도 위 마우스 — 지도 밖이면 없음. */
  const mouseRef = useRef<MapPoint | null>(null)
  const hitAt = (event: MapPoint) => {
    mouseRef.current = { currentTarget: event.currentTarget, clientX: event.clientX, clientY: event.clientY }
    const { at, floor } = pointerAt(event, scene.size, fit)
    return { at, floor, hit: mapHit(floor.x, floor.y, scene, MAP_HIT_PAD_PX / fit.scale, pinsRef.current, (MAP_PIN_R_PX + MAP_HIT_PAD_PX) / fit.scale) }
  }

  const showHover = (hit: MapHit | null, at: { x: number; y: number }) => {
    const key = hitKey(hit)
    const canvas = canvasRef.current
    if (key !== hitKey(hoverRef.current)) {
      hoverRef.current = hit && hit.kind !== 'floor' ? hit : null
      if (canvas) canvas.dataset['hover'] = key
      drawRef.current?.(poseRef.current)
    }
    // 풍선은 마우스 곁 넓은 쪽에 서고 덮개 · 발치 밖으로 나가지 않는다(tagPlace).
    const left = (canvas?.offsetLeft ?? 0) + (canvas?.clientLeft ?? 0)
    const top = (canvas?.offsetTop ?? 0) + (canvas?.clientTop ?? 0)
    const mark = hit?.kind === 'unit' ? tour?.find((item) => item.id === hit.unit.id) : undefined
    const text = mapHitText(hit, mark ? SPACE3D_TEXT.tourMark(mark.n) : '', pinsRef.current)
    setHover(key ? { key, text, ...tagPlace({ x: left + at.x, y: top + at.y }, room) } : null)
  }

  // 지도가 새로 지어지거나(기준일을 넘긴 답 · 칸 크기) 순회 차례가 바뀌면 멈춘 마우스 아래를 다시 짚는다 — 그날 사라진 설비나 지난 테 · 차례 글을 쥐지
  // 않는다.
  const builtRef = useRef({ scene, fit, tour, pins })
  useLayoutEffect(() => {
    const built = builtRef.current
    if (built.scene === scene && built.fit === fit && built.tour === tour && built.pins === pins) return
    builtRef.current = { scene, fit, tour, pins }
    if (!mouseRef.current) return
    hoverRef.current = null
    if (canvasRef.current) canvasRef.current.dataset['hover'] = ''
    drawRef.current?.(poseRef.current)
    const { at, hit } = hitAt(mouseRef.current)
    showHover(hit, at)
  })

  const press = usePress((event) => {
    const { floor, hit } = hitAt(event)
    if (hit) onPick(floor.x, floor.y, hit)
  })

  return (
    // 덮개 누름은 칸의 둘러보기 · 마우스 잡기로 번지지 않는다 — 도면 밖 덮개를 누르면 닫는다.
    // oxlint-disable-next-line jsx-a11y/no-static-element-interactions -- 덮개 바깥 누름 닫기(키보드 대안은 「지도」 단추 · M · Esc)
    <div
      className="capa-space3d-map"
      data-testid="capa-space3d-map"
      style={{ paddingTop: `${Math.max(0, room.top)}px`, paddingBottom: `${Math.max(0, room.bottom)}px` }}
      onPointerDown={(event) => {
        event.stopPropagation()
        if (event.target === event.currentTarget && event.button === 0) onClose()
      }}
    >
      {find ? (
        <MapFind
          units={scene.units}
          width={Math.max(fit.w, Math.min(MAP_FIND_ROW_MIN_PX, room.w - MAP_FIND_SIDE_PX))}
          listMaxPx={Math.min(MAP_FIND_LIST_MAX_PX, Math.max(MAP_FIND_LIST_MIN_PX, fit.h))}
          inputRef={find.inputRef}
          onMarks={onMarks}
          onGo={find.onGo}
          onTour={find.onTour}
          onSay={find.onSay}
        />
      ) : null}
      <canvas
        ref={canvasRef}
        className="capa-space3d-map-plan"
        aria-label={props.label}
        data-tour={tour?.length ? tour.map((mark) => `${mark.n}:${mark.id}`).join(',') : undefined}
        data-tour-at={tour?.find((mark) => mark.current)?.n}
        data-pins={props.pins ? pins.map((pin) => pin.no).join(',') : undefined}
        style={{ width: `${fit.w}px`, height: `${fit.h}px` }}
        aria-describedby={tip.open && hover ? tip.id : undefined}
        onPointerEnter={tip.handlers.onPointerEnter}
        {...press}
        onPointerMove={(event) => {
          // 움직임도 들어옴으로 친다(걸린 지연은 밀리지 않음) — 마우스 아래 있던 데이터 창이 지도를 열며 걷히면 브라우저가 나감을 보내지 않아
          // React 가 들어옴을 버린다.
          tip.handlers.onPointerEnter(event)
          press.onPointerMove(event)
          const { at, hit } = hitAt(event)
          showHover(hit, at)
        }}
        onPointerLeave={(event) => {
          tip.handlers.onPointerLeave(event)
          mouseRef.current = null
          setHover(null)
          if (hoverRef.current) {
            hoverRef.current = null
            if (canvasRef.current) canvasRef.current.dataset['hover'] = ''
            drawRef.current?.(poseRef.current)
          }
        }}
      />
      {hover ? (
        <div
          className="capa-space3d-map-tagbox"
          style={{
            width: 'max-content',
            maxWidth: `${hover.maxW}px`,
            transform: `translate(${Math.round(hover.x)}px, ${Math.round(hover.y)}px)${hover.flip ? ' translateX(-100%)' : ''}${hover.up ? ' translateY(-100%)' : ''}`,
          }}
        >
          <TipBubble tip={tip} text={hover.text} className="capa-space3d-map-tag" />
        </div>
      ) : null}
    </div>
  )
}
