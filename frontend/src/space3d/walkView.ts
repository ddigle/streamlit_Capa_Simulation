// Purpose: 걷기 화면의 순수 셈 — 세로 화각과, 그 자세에서 설비 옆면의 이름판(설 자리 시험) · 이름판과 표지 판을 아우른 글(데이터 창이 비켜 설 자리)이 칸의 어디에 비치는지. three 를 들이지 않는다.
import { EYE_M, WALK_FOV_DEG, WALK_HFOV_MAX_DEG } from './dims.ts'
import { lookDirection, rightOf, type Vec3 } from './motion.ts'
import { sidePlate, signPanel, signRatio, unitFaces, unitTopM, type SidePlate } from './plates.ts'
import type { Pose, Rect, UnitBox } from './types.ts'

/** 눈앞 이보다 가까운 점은 비치지 않는 것으로 본다(m). */
const NEAR_M = 0.05

/** 걷기 세로 화각 — 가로가 넓은 칸에서 가장자리가 늘어나지 않게 가로 화각을 WALK_HFOV_MAX_DEG 로 묶는다. */
export function walkFov(aspect: number): number {
  if (!(aspect > 0)) return WALK_FOV_DEG
  const byWidth = (2 * Math.atan(Math.tan((WALK_HFOV_MAX_DEG * Math.PI) / 360) / aspect) * 180) / Math.PI
  return Math.min(WALK_FOV_DEG, byWidth)
}

/**
 * 그 자세에서 보이는 쪽 옆면의 이름판이 비친 상자(칸 왼쪽 위 기준 px) — 둘 이상이면 칸에 다 든 것이 먼저고, 그다음 칸 안에 크게 비친 것. 칸 안에 비치는 이름판이 없으면
 * null. 칸 끝에 걸친 상자는 밖으로 나간 몫까지 그대로 낸다. 다른 설비에 가렸는지는 보지 않는다.
 */
export function plateOnScreen(unit: Pick<UnitBox, 'rect' | 'height'>, pose: Pose, pane: { w: number; h: number }): Rect | null {
  return onScreen(unit, pose, pane, sidePlate)
}

/** 옆면의 글이 비친 상자 — 이름판과 그 아래 표지 판(상태 · 효율 차이 · 단축 일수 · 덧표시)을 아우른다. 고르는 차례 · null 은 plateOnScreen 과 같다. */
export function wordsOnScreen(unit: Pick<UnitBox, 'rect' | 'height' | 'marks' | 'sign'>, pose: Pose, pane: { w: number; h: number }): Rect | null {
  const ratio = signRatio(unit)
  return onScreen(unit, pose, pane, (len, height) => {
    const name = sidePlate(len, height)
    const sign = ratio > 0 ? signPanel(len, height, ratio) : null
    if (!name || !sign) return name ?? sign
    const [top, foot] = [name.y + name.h / 2, sign.y - sign.h / 2]
    return { w: Math.max(name.w, sign.w), h: top - foot, y: (top + foot) / 2 }
  })
}

function onScreen(unit: Pick<UnitBox, 'rect' | 'height'>, pose: Pose, pane: { w: number; h: number }, plateOf: (len: number, height: number) => SidePlate | null): Rect | null {
  const ahead = lookDirection(pose)
  const right = rightOf(pose.yaw)
  const tilt = Math.sin(pose.pitch)
  const up: Vec3 = { x: -Math.cos(pose.yaw) * tilt, y: Math.cos(pose.pitch), z: -Math.sin(pose.yaw) * tilt }
  const perM = pane.h / 2 / Math.tan((walkFov(pane.w / pane.h) * Math.PI) / 360)
  const topM = unitTopM(unit)
  let best: { box: Rect; rank: number } | null = null
  for (const face of unitFaces(unit.rect)) {
    const plate = plateOf(face.len, topM)
    if (!plate || (pose.x - face.c.x) * face.n.x + (pose.y - face.c.y) * face.n.y <= 0) continue
    const spots: { x: number; y: number }[] = []
    for (const [side, rise] of [[-1, -1], [1, -1], [1, 1], [-1, 1]] as const) {
      const off = (side * plate.w) / 2
      const to: Vec3 = { x: face.c.x - face.n.y * off - pose.x, y: plate.y + (rise * plate.h) / 2 - EYE_M, z: face.c.y + face.n.x * off - pose.y }
      const deep = to.x * ahead.x + to.y * ahead.y + to.z * ahead.z
      if (deep < NEAR_M) break
      spots.push({ x: pane.w / 2 + ((to.x * right.x + to.z * right.y) / deep) * perM, y: pane.h / 2 - ((to.x * up.x + to.y * up.y + to.z * up.z) / deep) * perM })
    }
    if (spots.length < 4) continue
    const [xs, ys] = [spots.map((spot) => spot.x), spots.map((spot) => spot.y)]
    const [x, y] = [Math.min(...xs), Math.min(...ys)]
    const box: Rect = { x, y, w: Math.max(...xs) - x, h: Math.max(...ys) - y }
    const shown = Math.max(0, Math.min(x + box.w, pane.w) - Math.max(x, 0)) * Math.max(0, Math.min(y + box.h, pane.h) - Math.max(y, 0))
    const whole = x >= 0 && y >= 0 && x + box.w <= pane.w && y + box.h <= pane.h
    const rank = shown + (whole ? pane.w * pane.h : 0)
    if (shown > 0 && rank > (best?.rank ?? 0)) best = { box, rank }
  }
  return best?.box ?? null
}
