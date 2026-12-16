// Purpose: 시험 — 걷기 화면 셈(walkView.ts): 이름판이 비친 상자가 실제 걷기 카메라의 투영과 같은가 · 둘 이상이면 칸에 다 든 면 · 크게 비친 면 차례 · 등 뒤와 이름판 없는 면은 null · 이름판과 표지 판을 아우른 상자와, 바로 · 비스듬히 다가서는 동안 데이터 창이 그 글을 비켜 선 자리를 지키는가.
import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { panelPlace, type PanelSide } from './DataPanel.tsx'
import { sidePlate, signPanel, signRatio } from './plates.ts'
import { placeWalkCamera } from './renderer.ts'
import type { Pose } from './types.ts'
import { plateOnScreen, walkFov, wordsOnScreen } from './walkView.ts'

const UNIT = { rect: { x: 10, y: 10, w: 6, h: 4 }, height: 2.6 }

describe('걷기 화면 — 이름판이 비친 상자', () => {
  it('걷기 카메라의 투영과 같다 — 폭 1600 · 1280 · 390 칸, 비스듬히 · 고개를 든 자세', () => {
    // 남쪽 면(y = 14, 글 오른쪽 = +x) 앞 1.15 m 에서 동쪽으로 비켜 선 자세.
    const pose: Pose = { x: 14.75, y: 15.15, yaw: -2.56, pitch: 0.18 }
    const plate = sidePlate(6, UNIT.height)
    if (!plate) throw new Error('이름판이 없다')
    for (const pane of [{ w: 1302, h: 778 }, { w: 982, h: 578 }, { w: 356, h: 622 }]) {
      const camera = new THREE.PerspectiveCamera(walkFov(pane.w / pane.h), pane.w / pane.h, 0.05, 300)
      placeWalkCamera(camera, pose)
      camera.updateProjectionMatrix()
      const spots = [-1, 1].flatMap((side) =>
        [-1, 1].map((rise) => {
          const at = new THREE.Vector3(13 + (side * plate.w) / 2, plate.y + (rise * plate.h) / 2, 14).project(camera)
          return { x: ((at.x + 1) / 2) * pane.w, y: ((1 - at.y) / 2) * pane.h }
        }),
      )
      const box = plateOnScreen(UNIT, pose, pane)
      expect(box?.x).toBeCloseTo(Math.min(...spots.map((spot) => spot.x)), 4)
      expect(box?.y).toBeCloseTo(Math.min(...spots.map((spot) => spot.y)), 4)
      expect((box?.x ?? 0) + (box?.w ?? 0)).toBeCloseTo(Math.max(...spots.map((spot) => spot.x)), 4)
      expect((box?.y ?? 0) + (box?.h ?? 0)).toBeCloseTo(Math.max(...spots.map((spot) => spot.y)), 4)
    }
  })

  it('두 면이 함께 보이면 칸에 다 든 쪽, 다음이 크게 비친 쪽이고, 칸 끝에 걸친 상자는 나간 몫까지 낸다', () => {
    const pane = { w: 1302, h: 778 }
    // 같은 자리의 남쪽 · 동쪽 면만 남긴 설비 — 폭 0.9 면에는 이름판이 없다.
    const south = (pose: Pose) => plateOnScreen({ ...UNIT, rect: { x: 10, y: 13.1, w: 6, h: 0.9 } }, pose, pane)
    const east = (pose: Pose) => plateOnScreen({ ...UNIT, rect: { x: 15.1, y: 10, w: 0.9, h: 4 } }, pose, pane)
    const area = (box: { w: number; h: number } | null) => (box ? box.w * box.h : 0)
    // 남동 모서리 밖 — 둘 다 칸에 들고 남쪽이 크다.
    const apart: Pose = { x: 17, y: 18, yaw: -2.1, pitch: 0 }
    expect(area(south(apart))).toBeGreaterThan(area(east(apart)))
    expect(area(east(apart))).toBeGreaterThan(0)
    expect(plateOnScreen(UNIT, apart, pane)).toEqual(south(apart))
    // 모서리 바로 밖 — 가까운 동쪽 것이 훨씬 크지만 칸 끝에 걸리고, 남쪽 것은 작아도 다 든다.
    const corner: Pose = { x: 17, y: 14.5, yaw: -2.8, pitch: 0 }
    expect(area(east(corner))).toBeGreaterThan(area(south(corner)) * 2)
    expect(plateOnScreen(UNIT, corner, pane)).toEqual(south(corner))
    const cut = plateOnScreen(UNIT, { x: 13, y: 15.2, yaw: -0.9, pitch: 0 }, pane)
    expect(cut?.x).toBeLessThan(0)
  })

  it('등 뒤 · 이름판이 없는 작은 면 · 너무 낮은 설비는 null 이다', () => {
    const pane = { w: 1302, h: 778 }
    expect(plateOnScreen(UNIT, { x: 13, y: 18, yaw: Math.PI / 2, pitch: 0 }, pane)).toBeNull()
    expect(plateOnScreen({ rect: { x: 10, y: 10, w: 0.9, h: 0.9 }, height: 2.4 }, { x: 10.4, y: 14, yaw: -Math.PI / 2, pitch: 0 }, pane)).toBeNull()
    expect(plateOnScreen({ ...UNIT, height: 0.4 }, { x: 13, y: 18, yaw: -Math.PI / 2, pitch: 0 }, pane)).toBeNull()
  })
})

describe('걷기 화면 — 옆면의 글(이름판 · 표지 판)이 비친 상자', () => {
  const told = { ...UNIT, marks: [], sign: { text: '−14%', strong: true } }
  const front = (far: number): Pose => ({ x: 13, y: 14 + far, yaw: -Math.PI / 2, pitch: 0 })
  const pane = { w: 1230, h: 640 }

  it('표지가 없으면 이름판 그대로이고, 있으면 표지 판 아래 끝까지 · 넓은 쪽 폭이다', () => {
    const plate = plateOnScreen(UNIT, front(3), pane)
    expect(wordsOnScreen({ ...UNIT, marks: ['stopped'], sign: null }, front(3), pane)).toEqual(plate)
    const words = wordsOnScreen(told, front(3), pane)
    const sign = signPanel(6, UNIT.height, signRatio(told))
    const name = sidePlate(6, UNIT.height)
    if (!words || !plate || !sign || !name) throw new Error('판이 없다')
    expect(words.y).toBeCloseTo(plate.y, 4)
    expect(words.x).toBeCloseTo(plate.x, 4)
    const perM = plate.h / name.h
    expect(words.y + words.h).toBeCloseTo(plate.y + plate.h + (name.y - name.h / 2 - (sign.y - sign.h / 2)) * perM, 3)
    // 폭 0.9 면에는 이름판이 없어도 표지 판이 선다.
    const thin = { ...told, rect: { x: 12.55, y: 10, w: 0.9, h: 0.9 } }
    const near: Pose = { x: 13, y: 12.4, yaw: -Math.PI / 2, pitch: 0 }
    expect(plateOnScreen(thin, near, pane)).toBeNull()
    expect(wordsOnScreen(thin, near, pane)).not.toBeNull()
  })

  it('정면으로 3 m 에서 0.4 m 까지 다가가는 동안 데이터 창이 글 가운데를 덮지도 크게 건너뛰지도 않는다', () => {
    const panel = { w: 260, h: 330 }
    for (const size of [pane, { w: 960, h: 560 }]) {
      let side: PanelSide | undefined
      const stood: number[] = []
      for (let far = 3; far >= 0.4; far -= 0.05) {
        const keep = wordsOnScreen(told, front(far), size)
        const at = panelPlace({ x: size.w / 2, y: 60, visible: true }, panel, size, { top: 62, keep, side })
        expect(at.side, `${size.w} ${far.toFixed(2)}`).toBe('right')
        expect(at.x).toBeGreaterThan(size.w / 2)
        side = at.side
        stood.push(at.x)
      }
      expect(Math.max(...stood.slice(1).map((x, i) => Math.abs(x - (stood[i] ?? x))))).toBeLessThan(60)
    }
  })

  it('비켜 선 자리에서 비스듬히 다가가는 동안 데이터 창은 많아야 한 번 다른 옆으로 옮기고, 설비 위로 되돌아가지 않는다', () => {
    const panel = { w: 190, h: 151 }
    const camera = new THREE.PerspectiveCamera()
    for (const size of [{ w: 1302, h: 678 }, { w: 982, h: 498 }]) {
      for (const way of [1, -1]) {
        let [side, at]: [PanelSide | undefined, number | undefined] = [undefined, undefined]
        const stood: number[] = []
        const yaw = -Math.PI / 2 - way * 0.99
        for (let walked = 0; walked <= 1.7; walked += 0.05) {
          const pose: Pose = { x: 13 + way * 1.75 + Math.cos(yaw) * walked, y: 15.15 + Math.sin(yaw) * walked, yaw, pitch: 0 }
          camera.fov = walkFov(size.w / size.h)
          camera.aspect = size.w / size.h
          placeWalkCamera(camera, pose)
          camera.updateProjectionMatrix()
          const top = new THREE.Vector3(13, UNIT.height, 12).project(camera)
          const point = { x: ((top.x + 1) / 2) * size.w, y: ((1 - top.y) / 2) * size.h, visible: true }
          const place = panelPlace(point, panel, size, { top: 58, keep: wordsOnScreen(told, pose, size), side, at })
          expect(place.side, `${size.w} ${way} ${walked.toFixed(2)}`).toBeDefined()
          ;[side, at] = [place.side, place.x]
          stood.push(place.x)
        }
        expect(stood.slice(1).filter((x, i) => Math.abs(x - (stood[i] ?? x)) > 120), `${size.w} ${way}`).toHaveLength(1)
      }
    }
  })
})
