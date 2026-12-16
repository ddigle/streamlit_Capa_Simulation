// Purpose: 설비 사이가 좁아 정면에서 물러설 수 없을 때, 그 통로에서 비켜 서서 설비 이름판을 비스듬히 보는 자세를 고른다.
// 자리는 이름판이 붙는 옆면마다 면 앞을 STAND_ASIDE_M 간격으로 훑고, 저마다 겉면에서 막힘없이 물러설 수 있는 끝이다. 작은 설비는 면 끝을
// STAND_PAST_M 까지 지나쳐 보되 면 앞에서 물러선 만큼만 물러선다 — 이웃 설비의 모서리 너머에 서면 그 설비가 화면 반을 가린다.
// 점수는 넷을 더한다: 이름판을 바로 보는가(면과 이루는 각) · 이름판이 가장 좁은 칸에도 다 드는가 · 글이 읽힐 만큼 넓게 보이는가 · 그 면의 세로
// 모서리가 화면에 드는가. 점수가 같으면 지금 자리에서 가까운 쪽이라, 선 자리에서 같은 설비를 다시 골라도 자리가 바뀌지 않는다.
// 칸 크기는 받지 않는다 — 폭 390 화면에 맞춘 자리가 넓은 화면에서도 읽히고, 창을 바꿔도 같은 설비는 같은 자리다.
import { BODY_RADIUS_M, EYE_M, PLATE_ASIDE, PLATE_FALL, PLATE_RISE, PLATE_WIDE, STAND_ASIDE_M, STAND_PAST_M, STAND_VIEW_M, WALK_HFOV_MAX_DEG } from './dims.ts'
import { forwardOf, gazeTarget, isFree, rightOf, seesPoint, wrapYaw, type Vec3, type World } from './motion.ts'
import { sidePlate, unitFaces, unitTopM, type SidePlate } from './plates.ts'
import type { FloorScene, Pose, Rect, UnitBox, Vec2 } from './types.ts'

type StandScene = Pick<FloorScene, 'units' | 'portals' | 'walls' | 'columns' | 'obstacles' | 'size'>

/** 겉면에서 물러서 보는 간격(m). */
const BACK_STEP_M = 0.05
/** 세로 모서리가 넓은 칸에 든다고 보는 끝 — 걷기 가로 화각의 끝 조금 안쪽. */
const EDGE_ASIDE = Math.tan((WALK_HFOV_MAX_DEG * Math.PI) / 360) * 0.92

type Face = ReturnType<typeof unitFaces>[number]
/** 한 자리에서 본 이름판 — points 는 가려지지 않아야 하는 점. */
type Stand = { pose: Pose; score: number; points: readonly Vec3[] }

const covers = (rect: Rect, at: Vec2) => at.x >= rect.x && at.x <= rect.x + rect.w && at.y >= rect.y && at.y <= rect.y + rect.h

/** 그 자리에서 옆면 이름판 가운데를 보는 자세와 점수 — 고개는 이름판이 PLATE_RISE · PLATE_FALL 안에 들 만큼만 들고 숙인다. 이름판을 옆으로만 스치면 null. */
function standView(at: Vec2, face: Face, topM: number): Stand | null {
  const plate = sidePlate(face.len, topM)
  if (!plate) return null
  const along: Vec2 = { x: -face.n.y, y: face.n.x }
  const yaw = wrapYaw(Math.atan2(face.c.y - at.y, face.c.x - at.x))
  const [ahead, side] = [forwardOf(yaw), rightOf(yaw)]
  // 면 가운데에서 along 쪽으로 off 만큼 간 점의 깊이와 화면 가로 자리(눈길 앞 1 m 에서의 m).
  const spot = (off: number) => {
    const to = { x: face.c.x + along.x * off - at.x, y: face.c.y + along.y * off - at.y }
    const deep = to.x * ahead.x + to.y * ahead.y
    return { deep, aside: (to.x * side.x + to.y * side.y) / deep }
  }
  const ends = [spot(-plate.w / 2), spot(plate.w / 2)] as const
  if (ends.some((end) => end.deep < BODY_RADIUS_M / 2)) return null
  const rise = Math.max(...ends.map((end) => Math.atan2(plate.y + plate.h / 2 - EYE_M, end.deep)))
  const fall = Math.min(...ends.map((end) => Math.atan2(plate.y - plate.h / 2 - EYE_M, end.deep)))
  const pitch = Math.min(Math.max(0, rise - Math.atan(PLATE_RISE)), fall + Math.atan(PLATE_FALL))
  const facing = ((at.x - face.c.x) * face.n.x + (at.y - face.c.y) * face.n.y) / Math.hypot(at.x - face.c.x, at.y - face.c.y)
  const fits = Math.max(...ends.map((end) => Math.abs(end.aside))) <= PLATE_ASIDE
  const wide = Math.min(1, Math.abs(ends[0].aside - ends[1].aside) / PLATE_WIDE)
  const edge = Math.min(...[spot(-face.len / 2), spot(face.len / 2)].filter((end) => end.deep > 0).map((end) => Math.abs(end.aside)))
  const score = facing + (fits ? 1 : 0) + wide + (edge <= PLATE_ASIDE ? 0.5 : edge <= EDGE_ASIDE ? 0.25 : 0)
  return { pose: { x: at.x, y: at.y, yaw, pitch }, score: Math.round(score * 1000) / 1000, points: platePoints(face, plate) }
}

/** 이름판이 읽히려면 가려지지 않아야 하는 점 — 아래 변의 가운데 · 두 끝(가리는 것은 모두 바닥에서 서 있어 아래 변이 보이면 그 위도 보인다). */
function platePoints(face: Face, plate: SidePlate): Vec3[] {
  return [0, -plate.w / 2, plate.w / 2].map((off) => ({ x: face.c.x - face.n.y * off, y: plate.y - plate.h / 2, z: face.c.y + face.n.x * off }))
}

/** 그 자리 쪽을 향한 면의 이름판이 하나라도 가려지지 않고 보이는가 — 그쪽 면에 이름판이 없으면 가릴 것도 없다(참). */
export function seesPlate(unit: UnitBox, at: Vec2, scene: StandScene): boolean {
  const topM = unitTopM(unit)
  const shown = unitFaces(unit.rect).flatMap((face) => {
    const plate = (at.x - face.c.x) * face.n.x + (at.y - face.c.y) * face.n.y > 0 ? sidePlate(face.len, topM) : null
    return plate ? [platePoints(face, plate)] : []
  })
  return !shown.length || shown.some((points) => points.every((point) => seesPoint(at, point, unit, scene)))
}

/** 좁은 통로에서 그 설비의 이름판이 읽히는 자세 — 이름판이 가려지지 않고 시선(gazeTarget)이 그 설비에 닿는 자리 가운데 점수가 가장 높은 것. 옆면에 이름판이 없거나 그런 자리가 없으면 null. */
export function aisleStand(unit: UnitBox, from: Vec2, scene: StandScene): Pose | null {
  const { rect } = unit
  const reach = STAND_VIEW_M + BODY_RADIUS_M
  const near = (item: Rect) => item.x <= rect.x + rect.w + reach && item.x + item.w >= rect.x - reach && item.y <= rect.y + rect.h + reach && item.y + item.h >= rect.y - reach
  const world: World = { size: scene.size, obstacles: scene.obstacles.filter(near) }
  const topM = unitTopM(unit)
  const stands: (Stand & { far: number })[] = []
  for (const face of unitFaces(rect)) {
    const place = (off: number, distance: number): Vec2 => ({ x: face.c.x - face.n.y * off + face.n.x * distance, y: face.c.y + face.n.x * off + face.n.y * distance })
    // 그 줄에서 겉면부터 막힘없이 물러선 끝(limit 까지) — 통로 띠 안에는 서지 않는다.
    const back = (off: number, limit: number): number | null => {
      let found: number | null = null
      for (let k = 0; BODY_RADIUS_M + k * BACK_STEP_M <= limit + 1e-9; k += 1) {
        const distance = BODY_RADIUS_M + k * BACK_STEP_M
        const at = place(off, distance)
        if (!isFree(at.x, at.y, world)) break
        if (!scene.portals.some((portal) => covers(portal.trigger, at))) found = distance
      }
      return found
    }
    let depth = 0
    for (let step = 0; step * STAND_ASIDE_M <= face.len / 2 + STAND_PAST_M; step += 1) {
      const aside = step * STAND_ASIDE_M
      const inFront = aside <= face.len / 2
      for (const off of step === 0 ? [0] : [-aside, aside]) {
        const distance = back(off, inFront ? STAND_VIEW_M : depth)
        if (distance === null) continue
        if (inFront) depth = Math.max(depth, distance)
        const stand = standView(place(off, distance), face, topM)
        if (stand) stands.push({ ...stand, far: Math.round(Math.hypot(stand.pose.x - from.x, stand.pose.y - from.y) * 1000) })
      }
    }
  }
  stands.sort((a, b) => b.score - a.score || a.far - b.far)
  return stands.find((stand) => gazeTarget(stand.pose, scene)?.id === unit.id && stand.points.every((point) => seesPoint(stand.pose, point, unit, scene)))?.pose ?? null
}
