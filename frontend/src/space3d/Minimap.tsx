// Purpose: 3D 보기 지도 두 벌 — 칸 오른쪽 아래 작은 지도와 「지도」 로 여는 큰 지도를 같은 캔버스 2D 그림(도면 바닥 · 설비와 그 테(반입 전 흐린 채움 · 점선, 반출/이설 예정 두 겹) · 기둥 · 통로 · 내 자리와 바라보는 쪽)으로 그리고, 누른 자리를 도면 m 로 알린다.
// 움직이지 않는 것은 장면 · 테마 · 크기마다 한 번 숨은 캔버스에 그려 두고, 자세가 바뀔 때는 그것을 옮겨 찍은 위에 내 자리만 그린다(새로 서면
// 곧바로 한 번 그림). 도면은 그림 버퍼를, 버퍼는 캔버스 내용 칸(테두리 안 — content-box 라 style 크기와 같음)을 꽉 채운다 — 누른 자리는
// 잰 내용 칸에 대한 몫으로 m 를 셈하므로(mapToFloor) 그린 자리 · 짚는 자리가 늘 같다. 큰 지도는 화면에서 이름이 들 만큼 큰 설비에만 이름을, 통로마다 「→ 층」 을 적고(UI-ACC-04 — 덮을 바에는 숨김),
// 마우스를 올린 설비 · 통로를 테두리로 짚어 이름 · 범례 · 단계 · 테 이름 · 갈 층을 풍선으로 보인다(지도에 처음 들 때만 앱 풍선 지연 뒤 — 그 안에서 옮기면 곧바로
// 따라감, UI-NAV-04). 색은 설비 채움 · 글자(층 보기 data)와 토큰 변수(그린 회차에 칸에서 읽음 — UI-ACC-01)만 쓴다.
import { useLayoutEffect, useMemo, useRef, useState, type MutableRefObject, type PointerEvent as ReactPointerEvent } from 'react'
import { TipBubble, useTip } from '../ui/Tip.tsx'
import { unitWords } from './DataPanel.tsx'
import { PORTAL_DEPTH_M } from './dims.ts'
import { mapHit, type MapHit } from './mapPick.ts'
import { unitRing } from './scene.ts'
import { SPACE3D_TEXT } from './texts.ts'
import type { FloorScene, Portal, Pose, UnitRing, ViewerTheme } from './types.ts'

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
/** 큰 지도 풍선의 가장 큰 폭 · 칸 가장자리와 두는 틈 · 마우스 아래에 세 줄이 들 높이(px). */
export const TAG_MAX_PX = 260
const TAG_EDGE_PX = 8
export const TAG_ROOM_PX = 64
/** 반입 전 설비의 흐린 채움 — 바탕에 이만큼만 섞어 이름(테마 글자색)이 어느 채움 위에서도 대비 4.5 이상이다(임의 값). */
export const MAP_PRE_ALPHA = 0.3
/** 설비 상자의 짧은 변이 이보다 작으면(px) 테를 그리지 않는다(덮을 바에는 숨김 — UI-ACC-04). */
export const MAP_RING_MIN_PX = 4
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

/** 큰 지도 풍선 글 — 설비는 이름 · 범례 · 단계 · 테 이름, 통로는 갈 층(잠긴 통로는 까닭과 함께). 바닥은 없음. */
export function mapHitText(hit: MapHit | null): string {
  if (!hit || hit.kind === 'floor') return ''
  if (hit.kind === 'unit') return SPACE3D_TEXT.unitTag(hit.unit.label || hit.unit.id, unitWords(hit.unit))
  return hit.portal.locked ? SPACE3D_TEXT.portalLocked(hit.portal.target, hit.portal.locked) : SPACE3D_TEXT.portalSign(hit.portal.target)
}

function hitKey(hit: MapHit | null): string {
  if (!hit || hit.kind === 'floor') return ''
  return hit.kind === 'unit' ? hit.unit.id : hit.portal.markId
}

type Look = {
  surface: string
  line: string
  text: string
  muted: string
  accent: string
  ringPre: string
  ringExit: string
  ringExitOutline: string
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
    ringPre: read('--capa-space-ring-pre-arrival'),
    ringExit: read('--capa-space-ring-exit'),
    ringExitOutline: read('--capa-space-ring-exit-outline'),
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
    ctx.globalAlpha = style.alpha
    ctx.fillStyle = unit.fill || look.muted
    ctx.fillRect(x, y, boxW, boxH)
    ctx.globalAlpha = 1
    for (const stroke of style.strokes) {
      ctx.strokeStyle = tones[stroke.tone]
      ctx.lineWidth = stroke.width
      ctx.setLineDash([...stroke.dash])
      ctx.strokeRect(x, y, boxW, boxH)
    }
    if (style.strokes.length > 0) ctx.setLineDash([])
  }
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

/** 큰 지도 설비 이름 — 이름이 들 만큼 큰 설비만(설비 글자 색, 채움이 흐린 반입 전은 테마 글자색). 움직이지 않는 층에 한 번 그린다. */
function paintNames(ctx: CanvasRenderingContext2D, scene: FloorScene, scale: number, look: Look): void {
  ctx.font = `${MAP_LABEL_PX}px ${look.font || 'sans-serif'}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  for (const unit of scene.units) {
    const name = unit.label || unit.id
    const boxW = unit.rect.w * scale
    const boxH = unit.rect.h * scale
    if (boxH < MAP_LABEL_PX + 4 || ctx.measureText(name).width + 6 > boxW) continue
    ctx.fillStyle = unit.pre ? look.text : unit.ink || look.text
    ctx.fillText(name, (unit.rect.x + unit.rect.w / 2) * scale, (unit.rect.y + unit.rect.h / 2) * scale)
  }
}

/**
 * 큰 지도 통로 표 — 통로마다 3D 안내판과 같은 글(열린 통로 「→ 층」, 잠긴 통로 「층 · 까닭」 — 색만으로 가르지 않음, UI-ACC-03)을 바탕 ·
 * 테두리 · 글로. 내 자리 점 · 부채꼴 위에 그려 통로 앞에 서도 가리지 않는다.
 */
function paintTags(ctx: CanvasRenderingContext2D, scene: FloorScene, scale: number, look: Look): void {
  const width = scene.size.w * scale
  const height = scene.size.h * scale
  ctx.font = `${MAP_LABEL_PX}px ${look.font || 'sans-serif'}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  for (const portal of scene.portals) {
    const text = mapHitText({ kind: 'portal', portal })
    const tone = portal.locked ? look.muted : look.accent
    const at = portalLabelAt(portal, scale)
    const tagW = ctx.measureText(text).width + 8
    const tagH = MAP_LABEL_PX + 6
    const left = Math.min(Math.max(1, at.x - tagW / 2), Math.max(1, width - tagW - 1))
    const top = Math.min(Math.max(1, at.y - tagH / 2), Math.max(1, height - tagH - 1))
    ctx.fillStyle = look.surface
    ctx.fillRect(left, top, tagW, tagH)
    ctx.strokeStyle = tone
    ctx.lineWidth = 1
    ctx.strokeRect(left + 0.5, top + 0.5, tagW - 1, tagH - 1)
    ctx.fillStyle = tone
    ctx.fillText(text, left + tagW / 2, top + tagH / 2)
  }
}

/** 마우스를 올린 설비 · 통로 테두리(강조색 — 누를 수 있는 것). */
function paintHover(ctx: CanvasRenderingContext2D, hit: MapHit | null, scale: number, look: Look): void {
  if (!hit || hit.kind === 'floor') return
  const rect = hit.kind === 'unit' ? hit.unit.rect : hit.portal.trigger
  ctx.strokeStyle = look.accent
  ctx.lineWidth = 2
  ctx.strokeRect(rect.x * scale - 1, rect.y * scale - 1, Math.max(2, rect.w * scale) + 2, Math.max(2, rect.h * scale) + 2)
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
    if (stillCtx) {
      stillCtx.setTransform(stretch.x, 0, 0, stretch.y, 0, 0)
      paintStatic(stillCtx, scene, fit.scale, look, big)
      if (big) paintNames(stillCtx, scene, fit.scale, look)
    }
    const draw = (pose: Pose) => {
      if (!ctx) return
      ctx.setTransform(1, 0, 0, 1, 0, 0)
      ctx.clearRect(0, 0, canvas.width, canvas.height)
      if (stillCtx) ctx.drawImage(still, 0, 0)
      ctx.setTransform(stretch.x, 0, 0, stretch.y, 0, 0)
      if (hoverRef) paintHover(ctx, hoverRef.current, fit.scale, look)
      paintMe(ctx, pose, fit.scale, look, big ? 6 : 3.5)
      if (big) paintTags(ctx, scene, fit.scale, look)
    }
    drawRef.current = draw
    draw(poseRef.current)
    return () => {
      if (drawRef.current === draw) drawRef.current = null
    }
  }, [canvasRef, scene, theme, fit, big, drawRef, poseRef, hoverRef])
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
  useMapCanvas(canvasRef, scene, theme, fit, false, drawRef, poseRef, null)
  useLayoutEffect(() => {
    if (!mapRef) return
    const canvas = canvasRef.current
    mapRef.current = canvas
    return () => {
      if (mapRef.current === canvas) mapRef.current = null
    }
  }, [mapRef])

  return (
    <canvas
      ref={canvasRef}
      className="capa-space3d-minimap"
      data-testid="capa-space3d-minimap"
      aria-label={props.label}
      style={{ width: `${fit.w}px`, height: `${fit.h}px` }}
      onPointerDown={(event) => {
        event.stopPropagation()
        const { floor } = pointerAt(event, scene.size, fit)
        onPick(floor.x, floor.y)
      }}
    />
  )
}

/**
 * 큰 지도 — 3D 칸 위 덮개 가운데(머리 조각 띠 아래)에 도면을 크게 그린다. 도면을 누르면 그 자리 · 그 위의 것(mapHit)을 알리고, 도면
 * 밖 덮개를 누르면 닫힘을 청한다. 마우스를 올린 설비 · 통로는 테두리로 짚고 이름 · 갈 층 풍선을 단다.
 */
export function BigMap(
  props: MapProps & {
    /** 덮개 칸 크기와 위 · 아래에 비울 머리 조각 띠 · 발치 조작(px). */
    room: { w: number; h: number; top: number; bottom: number }
    onPick: (x: number, y: number, hit: MapHit) => void
    onClose: () => void
  },
) {
  const { scene, theme, drawRef, poseRef, room, onPick, onClose } = props
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const hoverRef = useRef<MapHit | null>(null)
  const fit = useMemo(() => bigMapSize(scene.size, room), [scene.size, room])
  useMapCanvas(canvasRef, scene, theme, fit, true, drawRef, poseRef, hoverRef)
  const [hover, setHover] = useState<Tag | null>(null)
  // 풍선 — 공용 풍선 부품의 그림 값 갈래: 지도에 처음 들 때만 앱 풍선 지연을 기다리고(지나가기만 하면 뜨지 않음), 그 안에서 옮기면 곧바로
  // 따라간다. 자리는 마우스 곁(아래 감싼 칸)이다.
  const tip = useTip('start', { kind: 'plot' })

  /** 지도 위 마우스 — 지도 밖이면 없음. */
  const mouseRef = useRef<MapPoint | null>(null)
  const hitAt = (event: MapPoint) => {
    mouseRef.current = { currentTarget: event.currentTarget, clientX: event.clientX, clientY: event.clientY }
    const { at, floor } = pointerAt(event, scene.size, fit)
    return { at, floor, hit: mapHit(floor.x, floor.y, scene, MAP_HIT_PAD_PX / fit.scale) }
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
    setHover(key ? { key, text: mapHitText(hit), ...tagPlace({ x: left + at.x, y: top + at.y }, room) } : null)
  }

  // 지도가 새로 지어지면(기준일을 넘긴 답 · 칸 크기) 멈춘 마우스 아래를 다시 짚는다 — 그날 사라진 설비나 지난 테 글을 쥐지 않는다.
  const builtRef = useRef({ scene, fit })
  useLayoutEffect(() => {
    if (builtRef.current.scene === scene && builtRef.current.fit === fit) return
    builtRef.current = { scene, fit }
    if (!mouseRef.current) return
    hoverRef.current = null
    if (canvasRef.current) canvasRef.current.dataset['hover'] = ''
    drawRef.current?.(poseRef.current)
    const { at, hit } = hitAt(mouseRef.current)
    showHover(hit, at)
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
      <canvas
        ref={canvasRef}
        className="capa-space3d-map-plan"
        aria-label={props.label}
        style={{ width: `${fit.w}px`, height: `${fit.h}px` }}
        aria-describedby={tip.open && hover ? tip.id : undefined}
        onPointerEnter={tip.handlers.onPointerEnter}
        onPointerMove={(event) => {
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
        onPointerDown={(event) => {
          event.stopPropagation()
          if (event.button !== 0) return
          const { floor, hit } = hitAt(event)
          if (hit) onPick(floor.x, floor.y, hit)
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
