// Purpose: 3D 보기 작은 지도 — 칸 오른쪽 아래 캔버스 2D 에 도면 테두리 · 설비 · 기둥 · 통로 · 내 자리(바라보는 쪽 부채꼴)를 그리고, 누른 자리를 도면 m 로 알린다.
// 움직이지 않는 것(테두리 · 설비 · 기둥 · 통로)은 장면 · 테마마다 한 번 숨은 캔버스에 그려 두고, 자세가 바뀔 때는 그것을 옮겨 찍은 위에 내 자리만
// 그린다. 색은 설비 채움(층 보기 data)과 토큰 변수(그린 회차에 칸에서 읽음 — UI-ACC-01)만 쓴다.
import { useLayoutEffect, useMemo, useRef, type MutableRefObject } from 'react'
import type { FloorScene, Pose, ViewerTheme } from './types.ts'

/** 작은 지도의 가장 큰 폭 · 높이(CSS px). */
export const MINIMAP_MAX_W = 200
export const MINIMAP_MAX_H = 140
/** 내 자리 부채꼴 — 반지름(m) · 반각(라디안). */
const FAN_M = 4
const FAN_HALF_RAD = 0.5

/** 도면 크기(m)를 작은 지도 칸에 맞춘 배율과 크기(px). */
export function minimapSize(size: { w: number; h: number }): { scale: number; w: number; h: number } {
  const w = Math.max(1, size.w)
  const h = Math.max(1, size.h)
  const scale = Math.min(MINIMAP_MAX_W / w, MINIMAP_MAX_H / h)
  return { scale, w: Math.round(w * scale), h: Math.round(h * scale) }
}

/** 작은 지도 안 누른 자리(px)를 도면 m 로. */
export function minimapToFloor(px: number, py: number, scale: number): { x: number; y: number } {
  return { x: px / scale, y: py / scale }
}

type Colors = { surface: string; line: string; text: string; muted: string; accent: string }

function readColors(node: Element): Colors {
  const style = getComputedStyle(node)
  const read = (name: string) => style.getPropertyValue(name).trim()
  return {
    surface: read('--capa-surface'),
    line: read('--capa-border-strong'),
    text: read('--capa-text'),
    muted: read('--capa-text-muted'),
    accent: read('--capa-accent'),
  }
}

function context(canvas: HTMLCanvasElement | null): CanvasRenderingContext2D | null {
  try {
    return canvas?.getContext('2d') ?? null
  } catch {
    return null
  }
}

function paintStatic(ctx: CanvasRenderingContext2D, scene: FloorScene, scale: number, colors: Colors): void {
  const { w, h } = scene.size
  ctx.fillStyle = colors.surface
  ctx.fillRect(0, 0, w * scale, h * scale)
  for (const unit of scene.units) {
    ctx.fillStyle = unit.fill || colors.muted
    ctx.fillRect(unit.rect.x * scale, unit.rect.y * scale, Math.max(1, unit.rect.w * scale), Math.max(1, unit.rect.h * scale))
  }
  ctx.fillStyle = colors.muted
  for (const column of scene.columns) {
    ctx.fillRect(column.rect.x * scale, column.rect.y * scale, Math.max(1, column.rect.w * scale), Math.max(1, column.rect.h * scale))
  }
  for (const portal of scene.portals) {
    ctx.fillStyle = portal.locked ? colors.muted : colors.accent
    const { x, y, w: pw, h: ph } = portal.trigger
    ctx.fillRect(x * scale, y * scale, Math.max(2, pw * scale), Math.max(2, ph * scale))
  }
  ctx.strokeStyle = colors.line
  ctx.lineWidth = 1
  ctx.strokeRect(0.5, 0.5, w * scale - 1, h * scale - 1)
}

function paintMe(ctx: CanvasRenderingContext2D, pose: Pose, scale: number, colors: Colors): void {
  const x = pose.x * scale
  const y = pose.y * scale
  ctx.fillStyle = colors.accent
  ctx.globalAlpha = 0.28
  ctx.beginPath()
  ctx.moveTo(x, y)
  ctx.arc(x, y, FAN_M * scale, pose.yaw - FAN_HALF_RAD, pose.yaw + FAN_HALF_RAD)
  ctx.closePath()
  ctx.fill()
  ctx.globalAlpha = 1
  ctx.beginPath()
  ctx.arc(x, y, 3.5, 0, Math.PI * 2)
  ctx.fill()
  ctx.strokeStyle = colors.surface
  ctx.lineWidth = 1.5
  ctx.stroke()
}

export function Minimap(props: {
  scene: FloorScene
  theme: ViewerTheme
  label: string
  /** 그리는 함수를 받는 자리 — 부르는 쪽이 자세가 바뀐 프레임마다 부른다. */
  drawRef: MutableRefObject<((pose: Pose) => void) | null>
  onPick: (x: number, y: number) => void
}) {
  const { scene, theme, drawRef, onPick } = props
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const fit = useMemo(() => minimapSize(scene.size), [scene.size])

  useLayoutEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ratio = Math.min(2, window.devicePixelRatio || 1)
    canvas.width = Math.round(fit.w * ratio)
    canvas.height = Math.round(fit.h * ratio)
    const ctx = context(canvas)
    // 색은 그린 테마의 토큰 값이다 — 테마가 바뀌면 다시 읽어 다시 그린다(탐침이 그린 테마를 읽는다).
    canvas.dataset['theme'] = theme
    const colors = readColors(canvas)
    // 움직이지 않는 층 — 숨은 캔버스에 한 번.
    const still = document.createElement('canvas')
    still.width = canvas.width
    still.height = canvas.height
    const stillCtx = context(still)
    if (stillCtx) {
      stillCtx.setTransform(ratio, 0, 0, ratio, 0, 0)
      paintStatic(stillCtx, scene, fit.scale, colors)
    }
    const draw = (pose: Pose) => {
      if (!ctx) return
      ctx.setTransform(1, 0, 0, 1, 0, 0)
      ctx.clearRect(0, 0, canvas.width, canvas.height)
      if (stillCtx) ctx.drawImage(still, 0, 0)
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
      paintMe(ctx, pose, fit.scale, colors)
    }
    drawRef.current = draw
    return () => {
      if (drawRef.current === draw) drawRef.current = null
    }
  }, [scene, theme, fit, drawRef])

  return (
    <canvas
      ref={canvasRef}
      className="capa-space3d-minimap"
      data-testid="capa-space3d-minimap"
      aria-label={props.label}
      style={{ width: `${fit.w}px`, height: `${fit.h}px` }}
      onPointerDown={(event) => {
        event.stopPropagation()
        const rect = event.currentTarget.getBoundingClientRect()
        const at = minimapToFloor(event.clientX - rect.left, event.clientY - rect.top, fit.scale)
        onPick(at.x, at.y)
      }}
    />
  )
}
