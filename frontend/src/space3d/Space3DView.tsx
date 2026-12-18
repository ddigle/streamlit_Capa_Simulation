// Purpose: 3D 보기 화면 — 층 보기 data 로 장면을 짓고 그리는 쪽(renderer)을 늦게 불러 걷기 · 둘러보기 · 데이터 창 · 작은 지도 · 큰 지도 · 통로 옮김 · 기준일 넘기기를 한 칸에 세운다.
// 프레임 고리(requestAnimationFrame)는 이 칸이 쥔다: 키 → 걸음(stepPose) → 시선 돌림(lookBy) → 통로(portalAt) → 시선 설비(gazeTarget) →
// 강조 · 데이터 창 자리(project) → 그림(render). 바뀐 것이 없는 프레임은 그리지 않고, 문서가 숨거나 칸이 화면 밖이면 고리를 멈춘다.
// 걷기 키는 칸 자체에 초점이 있을 때만 받고(통로로 옮긴 새 칸 · 마우스로 바꾼 보는 법은 초점을 칸에 돌린다), 글자 키(M · F · N · P · [ · ] · 0)와 Esc 는
// 칸 안 어디에 초점이 있든 받는다(글을 치는 칸 · 날짜 판 빼고). 칸 밖 키는 듣지 않는다. 누르면 마우스를 잡아(포인터 잠금) 둘러보고, 잡지 못하면 끌기로 둘러본다. 통로 띠에 들면 덮개를 어둡게 덮은 뒤 한 번 옮김을 청하고(잠긴 통로는 알림 한 번), 띠를 벗어날 때까지 다시
// 청하지 않는다. 층마다 마지막에 선 자리는 이 모듈이 기억한다(새로고침이면 사라짐 — 브라우저 안 보기 상태, UI-PRF-04).
// 도면과 잇기 — 화면이 도면에서 고른 설비(seek)를 주면 칸이 처음 설 때 한 번 그 앞에 서고(둘러보기는 그 설비로 다가섬), 새 답 · 테마 · 화면 탭 왕복에는 다시
// 데려가지 않는다. 3D 를 끄는 화면은 lookedRef 로 보던 설비를 물어 도면에서 고른다.
// 큰 지도(「지도」 단추 · M · F)는 칸 위 덮개다 — 연 동안 걷기 키 · 마우스 잡기를 쉬고, 누르면 닫고 칸에 초점을 돌린다. 걷기는 그 앞(빈 바닥은 그 자리)에
// 서고 둘러보기는 보는 법 그대로 그곳을 본다(lookAtHit). F 는 덮개 안 「설비 찾기」 칸으로 간다 — 거기서 고른 설비도 도면에 누른 설비 · 순회와 같은
// 길(goToUnit)로 간다. 찾기 칸 Esc 는 친 글부터 걷고, 그다음 Esc 가 큰 지도를 닫는다(초점이 덮개 안에 있었으면 칸으로). 큰 지도를 연 동안 데이터 창 ·
// 조준 점은 걷는다. 큰 지도를 눌러 닫거나 순회 띠 「끝내기」 를 누른 뒤 곧바로 온 누름(두 번 누름의 둘째)은 밑에 있던 그림 · 작은 지도를 고르지도 마우스를 잡지도 않는다.
// 둘러보기에서는 왼쪽 끌기가 돌리기, 오른쪽 · Shift 끌기가 보는 곳 옮기기이고, 발치 「전체 보기」 · 0 이 처음 맞춤으로 되돌린다(fitView). 옮겨 가기는 그리는
// 쪽이 셈하고 이 칸의 프레임 고리가 회차마다 잇는다. 조작(머리 조각 · 지도 · 발치)은 데이터 창 위에 그리고, 데이터 창은 머리 조각 아래 · 작은 지도 · 발치
// 밖에 서며 머리 조각과 발치 사이 높이를 넘지 않는다(넘치면 창 안에서 굴림). 걷기에서는 보고 있는 설비의 이름판 · 표지 판 옆으로 비켜 선다(바싹 다가서 옆이 좁아지면 선 옆의 칸 끝에, 처음부터 설 폭이 없는 좁은 칸이면 그대로). 둘러보기로 데려온 설비는 데이터 창이 그 위에 다 들지 못하는 낮은 · 좁은 칸이면 모자란 만큼 그림을
// 내려 창 밑에 보이게 한다(보는 곳은 그 설비 그대로 — lowerOrbit).
// 발치는 마우스 누름을 초점으로 쥐지 않고 칸에 넘긴다(잠긴 단추 · 값 칸이 쥐면 걷기 키가 말없이 멎음 — 손가락 · 날짜 칸은 그대로).
// 순회 — 「설비 찾기」 로 거른 목록을 차례로 삼아 발치 띠(앞 · 다음 · 끝내기) · N · P · 큰 지도의 번호 설비 누름으로 하나씩 간다(tour.ts 셈).
// 층마다 이 모듈이 기억하고(새로고침이면 사라짐), 같은 층 새 답에서 빠진 설비는 차례에 남긴 채 건너뛴다. Esc 로는 끝나지 않는다.
// 기준일(발치 ‹ 날짜 › 오늘 · `[` `]`)은 화면이 쥔 값 하나다(onAsOf — 도면 페이더와 같은 칸). 날짜 글은 곧바로 따르고, 하루 넘김은 멈춘 뒤
// DAY_COMMIT_MS 에 마지막 날 한 번 · 날짜 판과 「오늘」 은 곧바로 보낸다. 장면은 그날 답이 오면 다시 걸고(앞 보기 없음) 자세 · 보는 법 · 큰 지도 ·
// 순회 차례는 그대로다. 층을 옮기거나 칸이 내려가기 전에는 보내지 않은 날을 먼저 보낸다.
// 화면 읽기 — 칸 안에 늘 서 있는 읽기 구역 한 곳(say)에, 걷기는 바라본 설비가 바뀌고 멈춘 뒤 한 번 · 둘러보기는 고르면 곧바로 이름 · 범례 ·
// 단계 · 테 이름 · 거리(걷기만)를, 순회를 옮기면 차례와 그 설비를(멈춘 뒤 거듭 읽지 않음), 새 답으로 기준일이 바뀌면 그 날을, 찾은 설비가 없게 되면 그
// 글을 쓴다.
// 개선 카드(improve 를 줄 때만 — 끄개 off · 숨긴 화면이면 화면이 주지 않음) — 머리 줄 「지도」 뒤 「개선 카드」 단추로 켜고 끄며(켬 · 범위는 화면 값), 가정 배치면 핀을 숨기고 단추가
// 까닭 풍선과 함께 잠긴다. 켜면 그리는 쪽에 핀을 얹고(setPins — 세계를 다시 짓지 않음), 발치 기준일 칸 오른쪽에 범위 칸(화면이 지음)이 선다. 작은 창(PinWindow)은 데이터 창 자리를
// 나눠 쓴다(핀이 잡히면 데이터 창을 접음) — 걷기는 조준 점 둘레의 가리지 않은 핀(aimPin · 가림은 motion.firstBlock), 둘러보기는 누른 핀(설비 고르기보다 먼저), 큰 지도는
// 누른 핀(지도를 연 채)이다. Esc 는 큰 지도 → 누른 작은 창 → 둘러보기 데이터 창 차례이고, 걷기 조준 창은 Esc 차례 밖(조준을 떼거나 닫기)이다. 작은 지도에는 핀을 싣지 않는다.
// 시험 · 탐침 갈고리: 바깥 칸 data-pins(켜서 얹은 핀 수) · data-pin-lock(가정 잠김) · 작은 창 data-pin(카드 번호), 바깥 칸 data-floor · data-mode · data-gaze · data-pose · data-orbit · data-glide · data-drag · data-ready · data-portals · data-rings ·
// data-units · data-paints(면 색의 뜻마다 설비 수 · 흐린 수) · data-unit-marks(덧표시마다 설비 수) · data-signs(표지 글이 선 설비 수) · data-live(설비 상태 · 효율 차이의 종류) ·
// data-info · data-map · data-asof(보이는 날) · data-asof-wait(고른 날의 답을 기다림) · data-tour(「2/5」) · data-tour-id(지금 차례 설비), 읽기 구역
// capa-space3d-said, 그 칸에 보내는 `capa-space3d-command` 사건(pose · walk · mode · pick · pin — 핀 번호로 작은 창 · tour — ids 빈 배열이면 끝냄 · look · fit · pan), 찾기 칸 · 목록
// data-testid(capa-space3d-find · capa-space3d-find-list), 큰 지도 도면 data-active(짚은 설비) · data-marks(테두리 친 후보 수) · data-tour(「1:id,2:id」) ·
// data-tour-at(지금 차례) · data-tour-dots(찍은 번호) · data-pins(얹은 핀 번호).
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from 'react'
import { STATE_WORDS } from '../improve/cardText.ts'
import type { ImproveCategory, ImprovePin } from '../improve/types.ts'
import type { EditorData } from '../space/bridge.ts'
import { readLegend, readLiveHead } from '../space/live.ts'
import { Button } from '../ui/kit/Button.tsx'
import { Segmented, StButton } from '../ui/stlike/stlike.tsx'
import { Help } from '../ui/Tip.tsx'
import { DataPanel, distanceText, panelClear, PANEL_EDGE_PX, panelPlace, unitWords, type PanelReserve, type PanelSide } from './DataPanel.tsx'
import { DayStep } from './DayStep.tsx'
import { floorDays, nextDay } from './day.ts'
import { EYE_M, FADE_MS, ORBIT_GLIDE_MS, PIN_HEAD_PX } from './dims.ts'
import { frontOfUnit, mapPickPose, nearestFree, type MapHit } from './mapPick.ts'
import { BigMap, Minimap, PRESS_SLOP_PX, type MapPin } from './Minimap.tsx'
import { MOVE_CODES, firstBlock, gazeTarget, isFree, keysToInput, lookBy, portalAt, stepPose, type MoveInput } from './motion.ts'
import { LegendRow } from './LegendRow.tsx'
import { aimPin, occluded, PIN_AIM_EXIT_PX, pickPin, scenePins, type ScreenPin } from './pins.ts'
import { PinWindow } from './PinWindow.tsx'
import { arrivalPose, buildScene, editorFrame, sameFloor, unitRing } from './scene.ts'
import { SPACE3D_CODES, SPACE3D_TEXT } from './texts.ts'
import { makeTour, presentIds, tourMarks, tourStep, tourView, type Tour } from './tour.ts'
import { TourBar } from './TourBar.tsx'
import { markTally, paintTally } from './unitPaint.ts'
import {
  Space3DUnavailable,
  type FloorRef,
  type OrbitPose,
  type Pose,
  type Portal,
  type UnitBox,
  type Vec2,
  type Viewer,
  type ViewerPin,
  type ViewerTheme,
  type ViewMode,
} from './types.ts'
import { unitName } from './unitFind.ts'
import { wordsOnScreen } from './walkView.ts'
import './space3d.css'

/** 탐침 · 시험이 바깥 칸에 보내는 명령 사건 이름. */
export const SPACE3D_COMMAND = 'capa-space3d-command'
/** 걷기 명령의 한 걸음(초). */
const STEP_S = 1 / 60
/** 걷기 명령 한 번의 가장 많은 걸음(100초). */
const MAX_STEPS = 6000
/** 옮김을 받은 뒤 새 층이 서지 않으면 덮개를 걷는 시간(ms) — 답이 늦는 동안 옛 층이 다시 보이지 않게 넉넉히 둔다. */
const TRAVEL_WAIT_MS = 8000
/** 걷기에서 바라본 설비를 읽기 전에 멈춰 있는 시간(ms) — 걷는 동안 지나치는 설비를 잇달아 읽지 않게. */
export const SAY_SETTLE_MS = 700
/** 오른쪽 밀기를 뗀 뒤 브라우저 오른쪽 누름 메뉴를 막고 있는 시간(ms) — 메뉴가 누를 때가 아니라 뗀 뒤 그 자리에 오는 브라우저가 있다. */
const MENU_GUARD_MS = 300
/** 큰 지도를 눌러 닫은 뒤 · 「끝내기」 를 누른 뒤 두 번 누름의 둘째로 치는 시간(ms). */
const DOUBLE_PRESS_MS = 500
/** 칸 폭이 이보다 좁으면 작은 지도를 걷는다(「지도」 단추는 남음) — UI-ACC-02 문턱 640 · 900 · 1024 · 1400 가운데 가장 좁은 것. */
export const MINIMAP_NARROW_PX = 640
/** 하루 넘김(‹ › · `[` `]`)을 멈춘 뒤 그 날을 보내기까지(ms) — 도면 페이더 KEY_COMMIT_MS(editor.js)와 같은 값이다. */
export const DAY_COMMIT_MS = 400

// 층마다 마지막에 선 자리 · 마지막 보는 법(층을 옮겨 칸이 다시 서도 이어진다).
const lastPoses = new Map<string, Pose>()
// 층마다 건 순회 — 선 자리와 같은 기준(층을 옮기거나 3D 를 껐다 켜도 남고 새로고침이면 사라짐).
const tours = new Map<string, Tour>()
let lastMode: ViewMode = 'walk'
// 통로로 옮김을 청할 때 칸이 쥐고 있던 초점 · 마우스 잡기 — 떠나온 층(from)이 아닌 층으로 TRAVEL_WAIT_MS 안에 선 새 칸이 한 번
// 이어받는다(칸이 새로 서면 초점이 body 로 떨어져 키 걷기가 말없이 멈추므로).
let carried: { from: string; lock: boolean; at: number } | null = null

/** 기억한 자리 · 순회 · 보는 법을 잊는다(시험이 갈래마다 처음부터 서게). */
export function forgetSpace3DPoses(): void {
  lastPoses.clear()
  tours.clear()
  lastMode = 'walk'
  carried = null
}

const fixed2 = (values: readonly number[]): string => values.map((value) => value.toFixed(2)).join(',')

/** 탐침 자세 글 — 「x,y,yaw,pitch」 소수 둘째. */
export function poseText(pose: Pose): string {
  return fixed2([pose.x, pose.y, pose.yaw, pose.pitch])
}

/** 탐침 둘러보기 자리 글 — 「x,y,az,el,dist」 소수 둘째. */
export function orbitText(pose: OrbitPose): string {
  return fixed2([pose.x, pose.y, pose.az, pose.el, pose.dist])
}

/** 둘러보기 보는 곳을 옮겨 가는 시간 — 움직임 줄이기 설정이면 0(곧바로). */
function glideMs(): number {
  const reduced = typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
  return reduced ? 0 : ORBIT_GLIDE_MS
}

function finite(value: unknown, fallback: number): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fallback
}

function unit(value: unknown): number {
  return Math.max(-1, Math.min(1, finite(value, 0)))
}

/** 글자를 받는 칸인가 — 글 칸 · 고르기 상자(글자로 고름). 라디오 · 켜기 · 단추는 아니다. */
function takesLetters(target: EventTarget): boolean {
  return target instanceof HTMLElement && target.matches("input:not([type='radio'], [type='checkbox'], [type='button'], [type='range']), textarea, select, [contenteditable='true']")
}

export type Space3DViewProps = {
  data: EditorData
  floors: readonly FloorRef[]
  theme: ViewerTheme
  /** 통로로 떠나온 층 — 있으면 이 층의 그 통로 앞에 선다(없으면 이 층에서 마지막에 선 자리 · 처음 자리). */
  arrivalFrom: string | null
  /** 통로로 옮김을 청한다 — 거짓을 돌려주면(층 사용 초안 등으로 옮기지 않음) 덮개를 곧바로 걷는다. */
  onTravel: (targetParam: string, fromLabel: string) => boolean | void
  onNotice: (kind: 'info' | 'warning' | 'error', code: string, text: string) => void
  /** 3D 를 그릴 수 없다(WebGL 없음 · 문맥 잃음 · 불러오기 실패) — 화면은 3D 를 끄고 도면으로 돌아간다. */
  onUnavailable: (text: string) => void
  /** 기준일을 바꿔 다시 묻는다(도면 페이더와 같은 칸) — 없으면 기준일 칸 · `[` `]` 가 없다. */
  onAsOf?: (day: string) => void
  /** 이미 물어 놓고 답을 기다리는 날(도면 페이더로 고른 뒤 답이 오기 전에 3D 를 켬) — 칸이 설 때 그 날을 넘긴 날로 쥔다. */
  asked?: string | null
  /** 도면에서 고른 채 3D 를 켠 설비 — 칸이 처음 설 때 한 번 그 설비로 데려간다(통로로 온 층 arrivalFrom 이 있으면 그쪽이 이긴다). */
  seek?: string | null
  /** 3D 를 끄는 화면이 「보던 설비」 를 묻는 함수를 받는 자리(칸이 서 있는 동안만 채운다). */
  lookedRef?: { current: (() => string | null) | null }
  /** 머리 조각 맨 앞에 비칠 것(「배치 편집」 켜기 — 섬 보기 첫 줄 lead 와 같은 자리). */
  lead?: ReactNode
  /** 개선 카드 — 주면 머리 줄 「지도」 뒤에 「개선 카드」 단추가 선다(끄개 off · 숨긴 화면이면 주지 않는다). */
  improve?: Space3DImprove | undefined
}

/** 3D 개선 카드 — 화면이 쥔 켬 · 가정 잠김 · 받은 핀 · 범위 칸과 그 손잡이. */
export type Space3DImprove = {
  on: boolean
  /** 가정 배치 잠김 까닭(핀 답 locked.why · 켜기 전은 층 보기 가정 표지) — 있으면 핀을 숨기고 단추를 까닭 풍선과 함께 잠근다. 켠 채 잠기면 끄기만 받고
   *  까닭은 단추 풍선(title)에 남는다. */
  locked: string | null
  /** 받은 핀(칸 자리 — 편집기 칸 · 원점 왼쪽 아래). 켜지 않았거나 잠겼으면 그리지 않는다. */
  pins: readonly ImprovePin[]
  categories: readonly ImproveCategory[]
  /** 발치 기준일 칸 오른쪽의 범위 칸(화면이 짓는다) — 켰고 잠기지 않았고 기준일 칸이 설 때만 선다. */
  rangeField?: ReactNode
  onToggle: (on: boolean) => void
  /** 작은 창 「자세히」 — 보기 전용 카드 창을 연다. */
  onDetail: (pin: ImprovePin) => void
}

/** 작은 창 — 연 핀과 연 길(aim = 걷기 조준 · Esc 차례 밖, pick = 둘러보기 · 큰 지도 누름). */
type PinOpen = { no: number; via: 'aim' | 'pick' }
const NO_IMPROVE_PINS: readonly ImprovePin[] = []

type Gaze = { id: string; distance: number }

/** 읽기 구역의 글 — next 가 있으면 구역을 비운 회차이고 다음 틱에 그 글을 쓴다(같은 글은 비웠다 써야 다시 읽힌다). */
type Said = { text: string; next: string | null }

/** 칸 크기와 머리 조각 아래 끝(px) — 못 잰 동안(0)은 넓은 칸으로 본다. */
type Room = { w: number; h: number; top: number; bottom: number }

export default function Space3DView(props: Space3DViewProps) {
  const { data, floors, theme } = props
  // 장면은 data 가 바뀔 때마다 한 번 — 같은 epoch 로 색 기준 · 기준일만 바뀐 답도 새 색을 받는다. 설비 색은 테마까지 풀어 싣는다.
  const scene = useMemo(() => buildScene({ data, floors, theme }), [data, floors, theme])
  // 기준일을 고정하는 색 기준(필요 단축 · 설비 상태 · 효율 차이)에서만 발치에 범례 줄이 선다.
  const pinned = typeof data['asOfPinned'] === 'string' && data['asOfPinned'] !== ''
  const legend = useMemo(() => readLegend(data['legend']), [data])
  const liveHead = useMemo(() => readLiveHead(data['live']), [data])
  // 테가 선 설비 수 「반입 전,반출/이설 예정」(탐침 갈고리).
  const ringCount = useMemo(() => {
    const rings = scene.units.map(unitRing)
    return (['pre', 'exit'] as const).map((kind) => rings.filter((ring) => ring === kind).length).join(',')
  }, [scene])
  // 기준일 — 서버가 답한 날(asOf)과, 넘길 길이 있을 때의 오늘 · 범위 · 고정(없으면 기준일 칸이 서지 않는다).
  const canMoveDay = props.onAsOf !== undefined
  const days = useMemo(() => (canMoveDay ? floorDays(data) : null), [canMoveDay, data])
  const asOf = typeof data['asOf'] === 'string' ? data['asOf'] : (days?.today ?? '')
  const [want, setWant] = useState<string | null>(() => (props.asked && props.asked !== asOf ? props.asked : null))
  const [mode, setMode] = useState<ViewMode>(lastMode)
  const [gaze, setGaze] = useState<Gaze | null>(null)
  const [picked, setPicked] = useState<string | null>(null)
  const [fading, setFading] = useState(false)
  const [ready, setReady] = useState(false)
  const [mapOpen, setMapOpen] = useState(false)
  const [room, setRoom] = useState<Room>({ w: 0, h: 0, top: 0, bottom: 0 })
  const [tour, setTourState] = useState<Tour | null>(() => tours.get(scene.floorLabel) ?? null)
  const [said, setSaid] = useState<Said>({ text: '', next: null })
  const [pinOpen, setPinOpenState] = useState<PinOpen | null>(null)

  const boxRef = useRef<HTMLDivElement>(null)
  const stageRef = useRef<HTMLDivElement>(null)
  const hostRef = useRef<HTMLDivElement>(null)
  const panelRef = useRef<HTMLDivElement>(null)
  const headRef = useRef<HTMLDivElement>(null)
  const footRef = useRef<HTMLDivElement>(null)
  const minimapRef = useRef<HTMLCanvasElement | null>(null)
  const pinWinRef = useRef<HTMLElement>(null)
  // 작은 창의 정본(그리기 회차 밖 — 프레임 고리 · 누름이 읽음) · 그리는 쪽에 얹은 핀.
  const pinOpenRef = useRef<PinOpen | null>(null)
  const viewerPinsRef = useRef<readonly ViewerPin[]>([])
  // 걷기 조준 셈 — 그린 회차마다(paint) 부른다. 닫기로 접은 조준 핀은 조준이 그 핀을 떠날 때까지 다시 열지 않는다.
  const aimRef = useRef<(() => void) | null>(null)
  const aimDismissRef = useRef<number | null>(null)
  const mapOpenRef = useRef(false)
  const viewerRef = useRef<Viewer | null>(null)
  const sceneRef = useRef(scene)
  const poseRef = useRef<Pose>(scene.spawn)
  const floorRef = useRef<string | null>(null)
  const modeRef = useRef<ViewMode>(mode)
  // 순회의 정본 — 같은 회차에 새로 세우고 곧바로 옮겨도 앞 순회를 읽지 않게(상태 tour 는 그리기용).
  const tourRef = useRef<Tour | null>(tour)
  const shownRef = useRef<string | null>(null)
  // 그리는 쪽에 마지막으로 건 강조(undefined = 아직 걸지 않음 — 장면 · 그리는 쪽이 새로 서면 다시 건다).
  const highlightRef = useRef<string | null | undefined>(undefined)
  // 데이터 창이 그 설비의 이름판 · 표지 판을 비켜 선 옆과 그 왼쪽 끝(px) — 같은 설비를 보는 동안 지킨다. 왼쪽 끝은 창이 떠 있는 동안만이다.
  const asideRef = useRef<{ id: string; side: PanelSide | undefined; at: number | undefined }>({ id: '', side: undefined, at: undefined })
  const keysRef = useRef(new Set<string>())
  const lookRef = useRef({ dx: 0, dy: 0 })
  const insideRef = useRef<string | null>(null)
  const travelRef = useRef(false)
  const dirtyRef = useRef(true)
  const lockedRef = useRef(false)
  // 칸 끌기 — pan 은 누를 때 한 번 정한다(둘러보기의 오른쪽 · Shift+왼쪽 끌기 = 보는 곳 옮기기). echo 는 큰 지도 · 「끝내기」 를 두 번 누른 둘째 누름 —
  // 설비를 고르지도 마우스를 잡지도 않는다.
  const dragRef = useRef<{ id: number; x: number; y: number; moved: number; pan: boolean; echo: boolean } | null>(null)
  // 오른쪽 밀기가 건 메뉴 막기 듣개를 걷는 함수.
  const menuGuardRef = useRef<(() => void) | null>(null)
  const drawMapRef = useRef<((pose: Pose) => void) | null>(null)
  const drawBigRef = useRef<((pose: Pose) => void) | null>(null)
  const timersRef = useRef<number[]>([])
  // 칸 안을 마우스로 누른 뒤 아직 키를 치지 않았다 — 보는 법 두 칸을 마우스로 바꾸면 초점을 칸으로 돌려 곧바로 걷게 한다(키로 고른
  // 것은 그 자리에 둔다).
  const pointerPickRef = useRef(false)
  // 발치를 누른 것이 손가락이 아니다.
  const footMouseRef = useRef(false)
  const findInputRef = useRef<HTMLInputElement>(null)
  // 큰 지도가 서면 찾기 칸에 초점을 둔다(F 로 연 때 한 번).
  const findAskRef = useRef(false)
  // 찾기 칸으로 보낸 F — 다시 누르거나 초점이 칸을 떠날 때까지, 이어지는 되풀이는 그 누름의 것이다.
  const findKeyRef = useRef(false)
  // 칸 안에서 초점을 쥔 조각 — 그리는 회차에 걷힌 조각도 남는다(React 는 그 회차의 초점 잃음을 알리지 않음).
  const focusedRef = useRef<Element | null>(null)
  // 큰 지도 · 순회 띠가 누름으로 걷힌 때(performance.now 시계).
  const clearedRef = useRef(Number.NEGATIVE_INFINITY)
  // 둘러보기로 막 데려온 설비 — 데이터 창이 서면 한 번, 창에 덮이지 않게 그림을 내린다.
  const broughtRef = useRef<string | null>(null)
  // 마지막에 읽은 설비 · 멈춤을 재는 읽기 시계.
  const saidIdRef = useRef<string | null>(null)
  const saidDayRef = useRef(asOf)
  const settleRef = useRef(0)
  // 도면에서 데려온 설비 — sought 는 이 층에서 찾은 설비(없으면 null), bring 은 둘러보기가 그리는 쪽을 기다리는 몫, rest 는 칸이 처음 선 자세(그대로면 아직
  // 움직이지 않은 것이다).
  const soughtRef = useRef<string | null>(null)
  const bringRef = useRef<string | null>(null)
  const restRef = useRef<Pose | null>(null)
  const propsRef = useRef(props)
  // 넘긴 날(정본 — want 는 그리기용 사본) · 보내고 답을 기다리는 날 · 하루 넘김을 모으는 시계. 시계와 내려갈 때 정리는 처음 회차의 함수를 쥐므로
  // 서버가 답한 날 · 범위는 dayRef 로 읽는다.
  const dayRef = useRef({ asOf, days })
  const wantRef = useRef<string | null>(want)
  const sentRef = useRef<string | null>(want)
  const dayTimerRef = useRef<number | null>(null)
  const dayDataRef = useRef(data)
  useLayoutEffect(() => {
    propsRef.current = props
    dayRef.current = { asOf, days }
  })

  // 작은 창 열고 닫기 — 정본(ref)과 그리기 값을 함께 고친다.
  const setPinOpen = useCallback((next: PinOpen | null) => {
    const held = pinOpenRef.current
    if (held === next || (held && next && held.no === next.no && held.via === next.via)) return
    pinOpenRef.current = next
    setPinOpenState(next)
    dirtyRef.current = true
  }, [])

  // 작은 창 닫기(닫기 단추 · Esc) — 조준 창이면 조준이 그 핀을 떠날 때까지 다시 열지 않는다.
  const closePin = useCallback(() => {
    const held = pinOpenRef.current
    if (held?.via === 'aim') aimDismissRef.current = held.no
    setPinOpen(null)
  }, [setPinOpen])
  // 설비 · 자리로 가는 길(찾기 · 순회 · 큰 지도 · 명령 pick)은 누른 작은 창을 닫는다 — 같은 설비를 다시 골라도 데이터 창이 선다. 걷기 조준 창은 조준이 맡는다.
  const dropPickedPin = useCallback(() => {
    if (pinOpenRef.current?.via === 'pick') setPinOpen(null)
  }, [setPinOpen])

  // 개선 카드 핀 — 켰고 잠기지 않았을 때만 칸 자리를 장면 점으로 뒤집어(도면 밖 핀은 뺌) 분류 색 · 글자 · 읽기 이름을 싣는다.
  const improve = props.improve
  const pinsShown = Boolean(improve?.on && improve.locked === null)
  const improvePins = pinsShown ? (improve?.pins ?? NO_IMPROVE_PINS) : NO_IMPROVE_PINS
  const categories = improve?.categories
  const pinFrame = useMemo(() => editorFrame(data), [data])
  const viewerPins = useMemo<MapPin[]>(() => {
    const byNo = new Map(improvePins.map((pin) => [pin.no, pin]))
    return scenePins(improvePins, pinFrame).flatMap((spot) => {
      const pin = byNo.get(spot.no)
      if (!pin) return []
      const cat = pin.cat === null ? undefined : categories?.find((item) => item.id === pin.cat)
      const label = SPACE3D_TEXT.pinLabel(pin.no, pin.title, STATE_WORDS[pin.state], cat?.name ?? null)
      return [{ ...spot, state: pin.state, color: cat?.color ?? '', letter: cat?.letter ?? '', label }]
    })
  }, [improvePins, pinFrame, categories])

  // 화면 읽기 글 한 줄을 쓴다 — 지금 글과 같으면 비운 뒤 다음 틱에 다시 쓴다.
  const say = useCallback((text: string) => setSaid((held) => (held.text === text ? { text: '', next: text } : { text, next: null })), [])
  useEffect(() => {
    const next = said.next
    if (next === null) return
    const id = window.setTimeout(() => setSaid({ text: next, next: null }), 0)
    return () => window.clearTimeout(id)
  }, [said])

  // 보이는 설비를 읽을 시계를 다시 건다 — 자세 · 보이는 설비가 바뀔 때와 큰 지도를 닫을 때마다 부른다. 걷기는 멈춘 뒤 멈춘 자리의 거리로,
  // 둘러보기는 일부러 고른 것이라 곧바로 읽는다. 큰 지도를 연 동안 · 층을 옮기는 동안은 쉬고, 설비를 잃은 채 멈추면 읽은 설비를 잊는다.
  const waitToSay = useCallback(() => {
    window.clearTimeout(settleRef.current)
    const turn = window.setTimeout(
      () => {
        if (settleRef.current !== turn || mapOpenRef.current || travelRef.current) return
        const hit = modeRef.current === 'walk' ? gazeTarget(poseRef.current, sceneRef.current) : null
        const id = modeRef.current === 'walk' ? (hit?.id ?? null) : shownRef.current
        if (id === saidIdRef.current) return
        saidIdRef.current = id
        const item = id === null ? undefined : sceneRef.current.units.find((held) => held.id === id)
        if (!item) return
        say(SPACE3D_TEXT.said(unitName(item), unitWords(item), hit ? distanceText(hit.distance) : null))
      },
      modeRef.current === 'walk' ? SAY_SETTLE_MS : 0,
    )
    settleRef.current = turn
  }, [say])

  const writeMarks = useCallback(() => {
    const box = boxRef.current
    if (!box) return
    box.dataset['pose'] = poseText(poseRef.current)
    box.dataset['gaze'] = shownRef.current ?? ''
    const viewer = viewerRef.current
    if (!viewer) return
    box.dataset['info'] = `${viewer.info.drawCalls},${viewer.info.triangles}`
    box.dataset['orbit'] = orbitText(viewer.orbitPose())
    box.dataset['glide'] = viewer.gliding ? '1' : ''
  }, [])

  // 데이터 창을 설비 윗면 자리에 붙인다(칸 밖 · 카메라 뒤면 가장자리 안으로).
  const placePanel = useCallback(() => {
    const panel = panelRef.current
    const stage = stageRef.current
    const viewer = viewerRef.current
    const id = shownRef.current
    if (!panel || !stage || !id) {
      asideRef.current.at = undefined
      return
    }
    const point = viewer?.project(id) ?? null
    if (!point) {
      panel.style.visibility = 'hidden'
      return
    }
    panel.style.visibility = ''
    // 머리 조각 아래 · 작은 지도 · 발치 밖에 선다(조작이 카드 위에 그려지지만 카드가 그 밑에 숨지 않게).
    const head = headRef.current
    const foot = footRef.current
    const map = minimapRef.current
    const reserve: PanelReserve = {
      top: head ? head.offsetTop + head.offsetHeight + PANEL_EDGE_PX : 0,
      corner:
        map && map.offsetWidth > 0
          ? { w: stage.clientWidth - map.offsetLeft + PANEL_EDGE_PX, h: stage.clientHeight - map.offsetTop + PANEL_EDGE_PX }
          : null,
      foot:
        foot && foot.offsetHeight > 0
          ? { w: foot.offsetLeft + foot.offsetWidth + PANEL_EDGE_PX, h: stage.clientHeight - foot.offsetTop + PANEL_EDGE_PX }
          : null,
    }
    const pane = { w: stage.clientWidth, h: stage.clientHeight }
    if (broughtRef.current === id) {
      broughtRef.current = null
      viewer?.lowerOrbit(id, panelClear(panel.offsetHeight, pane, reserve))
    }
    // 걷기에서는 보고 있는 설비의 이름판 · 표지 판도 덮지 않는다.
    const seen = modeRef.current === 'walk' ? sceneRef.current.units.find((item) => item.id === id) : undefined
    if (seen) {
      reserve.keep = wordsOnScreen(seen, poseRef.current, pane)
      if (asideRef.current.id === id) Object.assign(reserve, { side: asideRef.current.side, at: asideRef.current.at })
    }
    const place = panelPlace(point, { w: panel.offsetWidth, h: panel.offsetHeight }, pane, reserve)
    asideRef.current = { id, side: place.side, at: place.x }
    panel.style.transform = `translate(${Math.round(place.x)}px, ${Math.round(place.y)}px)`
    panel.dataset['edge'] = place.edge ? '1' : ''
  }, [])

  // 작은 창을 핀 머리 위에 붙인다(데이터 창과 같은 셈 — 칸 밖 · 카메라 뒤면 가장자리 안으로). 큰 지도를 연 동안 · 핀 자리가 없으면 칸 오른쪽 위 머리 조각 아래.
  const placePin = useCallback(() => {
    const win = pinWinRef.current
    const stage = stageRef.current
    const held = pinOpenRef.current
    if (!win || !stage || !held) return
    const pane = { w: stage.clientWidth, h: stage.clientHeight }
    const head = headRef.current
    const top = head ? head.offsetTop + head.offsetHeight + PANEL_EDGE_PX : PANEL_EDGE_PX
    const screen = mapOpenRef.current ? undefined : viewerRef.current?.pinScreens().find((item) => item.no === held.no)
    if (!screen) {
      win.style.transform = `translate(${Math.round(Math.max(PANEL_EDGE_PX, pane.w - win.offsetWidth - PANEL_EDGE_PX))}px, ${Math.round(top)}px)`
      return
    }
    const foot = footRef.current
    const map = minimapRef.current
    const reserve: PanelReserve = {
      top,
      corner: map && map.offsetWidth > 0 ? { w: stage.clientWidth - map.offsetLeft + PANEL_EDGE_PX, h: stage.clientHeight - map.offsetTop + PANEL_EDGE_PX } : null,
      foot: foot && foot.offsetHeight > 0 ? { w: foot.offsetLeft + foot.offsetWidth + PANEL_EDGE_PX, h: stage.clientHeight - foot.offsetTop + PANEL_EDGE_PX } : null,
      // 위 띠에 눌려 창이 내려와도 제 핀 머리는 덮지 않는다(옆으로 비킴).
      keep: { x: screen.sx - PIN_HEAD_PX / 2, y: screen.sy - PIN_HEAD_PX / 2, w: PIN_HEAD_PX, h: PIN_HEAD_PX },
    }
    const place = panelPlace({ x: screen.sx, y: screen.sy - PIN_HEAD_PX / 2, visible: !screen.hidden }, { w: win.offsetWidth, h: win.offsetHeight }, pane, reserve)
    win.style.transform = `translate(${Math.round(place.x)}px, ${Math.round(place.y)}px)`
  }, [])

  // 한 프레임 그림 — 바뀐 것이 없으면 건너뛴다(force 면 그린다).
  const paint = useCallback(
    (force = false) => {
      if (!force && !dirtyRef.current) return
      dirtyRef.current = false
      const viewer = viewerRef.current
      if (viewer) {
        viewer.setPose(poseRef.current)
        if (highlightRef.current !== shownRef.current) {
          viewer.setHighlight(shownRef.current)
          highlightRef.current = shownRef.current
        }
        viewer.render()
        if (boxRef.current) boxRef.current.dataset['ready'] = '1'
      }
      aimRef.current?.()
      placePanel()
      placePin()
      drawMapRef.current?.(poseRef.current)
      drawBigRef.current?.(poseRef.current)
      writeMarks()
    },
    [placePanel, placePin, writeMarks],
  )

  const placePose = useCallback(
    (pose: Pose) => {
      poseRef.current = pose
      lastPoses.set(sceneRef.current.floorLabel, pose)
      dirtyRef.current = true
      waitToSay()
    },
    [waitToSay],
  )

  // 걷기에서 시선이 향한 설비 — 바뀐 때만 다시 그린다(거리는 데이터 창 글의 자릿수로).
  const updateGaze = useCallback(() => {
    if (modeRef.current !== 'walk') return
    const hit = gazeTarget(poseRef.current, sceneRef.current)
    setGaze((held) => {
      if (!hit) return held === null ? held : null
      const distance = hit.distance < 10 ? Math.round(hit.distance * 10) / 10 : Math.round(hit.distance)
      return held && held.id === hit.id && held.distance === distance ? held : { id: hit.id, distance }
    })
  }, [])

  const later = useCallback((ms: number, run: () => void) => {
    const id = window.setTimeout(() => {
      timersRef.current = timersRef.current.filter((held) => held !== id)
      run()
    }, ms)
    timersRef.current.push(id)
  }, [])

  const setWanted = useCallback((day: string | null) => {
    wantRef.current = day
    setWant(day)
  }, [])

  // 고른 날을 보낸다 — 이미 쥔 날(보낸 날 · 서버가 답한 날)과 같으면 보내지 않는다.
  const commitDay = useCallback(
    (day: string) => {
      if (dayTimerRef.current !== null) window.clearTimeout(dayTimerRef.current)
      dayTimerRef.current = null
      setWanted(day)
      const answered = dayRef.current.asOf
      if (day !== (sentRef.current ?? answered)) {
        sentRef.current = day
        propsRef.current.onAsOf?.(day)
      } else if (day === answered) setWanted(null)
    },
    [setWanted],
  )

  // 모으는 중인 날을 기다리지 않고 보낸다(층을 옮기기 · 칸이 내려가기 전).
  const flushDay = useCallback(() => {
    if (dayTimerRef.current !== null && wantRef.current !== null) commitDay(wantRef.current)
  }, [commitDay])

  // 하루 넘김 — 날짜 글은 곧바로 따르고, 멈춘 뒤 마지막 날 한 번만 보낸다(UI-PRF-02).
  const nudgeDay = useCallback(
    (delta: 1 | -1) => {
      const { asOf: answered, days: range } = dayRef.current
      if (!range || range.pinned !== null) return
      setWanted(nextDay(wantRef.current ?? answered, delta, range))
      if (dayTimerRef.current !== null) window.clearTimeout(dayTimerRef.current)
      dayTimerRef.current = window.setTimeout(flushDay, DAY_COMMIT_MS)
    },
    [flushDay, setWanted],
  )

  // 새 답 — 보낸 날 표지를 비우고, 모으는 중이 아니면 서버가 답한 날을 보인다(범위 끝 맞춤 · 오늘 고정도 그대로 따름). 화면이 숨었다 돌아온
  // 것(같은 data)은 새 답이 아니다.
  useEffect(() => {
    if (dayDataRef.current === data) return
    dayDataRef.current = data
    sentRef.current = null
    // oxlint-disable-next-line react/set-state-in-effect -- 답이 온 때 한 번, 넘긴 날을 서버의 날로 바꾼다
    if (dayTimerRef.current === null) setWanted(null)
  }, [data, setWanted])

  // 장면의 기준일이 바뀐 때 그 날을 한 번 읽는다 — 누르는 동안 앞서 가는 날짜 글 · 처음 선 날은 읽지 않는다.
  useEffect(() => {
    if (saidDayRef.current === asOf) return
    saidDayRef.current = asOf
    // oxlint-disable-next-line react/set-state-in-effect -- 답이 온 때 한 번, 읽기 구역에 그 날을 쓴다
    if (asOf) say(SPACE3D_TEXT.saidDay(asOf))
  }, [asOf, say])

  // 통로 옮김 — 보내지 않은 기준일을 먼저 보내고(닿은 층이 그 날로 선다), 덮개를 덮고 FADE_MS 뒤 한 번 청한다. 옮기지 않았다고 답하면(거짓)
  // 곧바로, 아니면 새 층이 서지 않은 채 TRAVEL_WAIT_MS 가 지나면 덮개를 걷는다(새 층이 서면 이 칸은 내려가고 새 칸이 선다).
  const travel = useCallback(
    (portal: Portal) => {
      if (travelRef.current) return
      travelRef.current = true
      keysRef.current.clear()
      const wasLocked = lockedRef.current
      if (document.pointerLockElement) document.exitPointerLock?.()
      flushDay()
      setFading(true)
      const from = sceneRef.current.floorLabel
      later(FADE_MS, () => {
        const focused = Boolean(boxRef.current?.contains(document.activeElement))
        const taken = propsRef.current.onTravel(portal.targetParam, from)
        carried = taken !== false && focused ? { from, lock: wasLocked, at: performance.now() } : null
        later(taken === false ? 0 : TRAVEL_WAIT_MS, () => {
          carried = null
          travelRef.current = false
          setFading(false)
        })
      })
    },
    [flushDay, later],
  )

  // 통로 띠 — 새로 든 띠만 본다(띠를 벗어날 때까지 다시 내지 않음). 잠긴 통로는 알림 한 번.
  const checkPortal = useCallback(() => {
    const portal = portalAt(poseRef.current, sceneRef.current.portals)
    const inside = portal?.markId ?? null
    if (inside === insideRef.current) return
    insideRef.current = inside
    if (!portal) return
    if (portal.locked) propsRef.current.onNotice('info', SPACE3D_CODES.portal, SPACE3D_TEXT.portalLocked(portal.target, portal.locked))
    else travel(portal)
  }, [travel])

  // 자리를 곧바로 옮긴다(명령 · 작은 지도) — 띠 안에 내려놓아도 옮기지 않는다(띠를 벗어났다 다시 들 때 옮김).
  const jump = useCallback(
    (pose: Pose) => {
      placePose(pose)
      insideRef.current = portalAt(pose, sceneRef.current.portals)?.markId ?? null
      updateGaze()
      paint(true)
    },
    [paint, placePose, updateGaze],
  )

  const advance = useCallback(
    (dt: number) => {
      const look = lookRef.current
      if (travelRef.current || modeRef.current !== 'walk') {
        look.dx = 0
        look.dy = 0
        return
      }
      let pose = poseRef.current
      let moved = false
      const input = keysToInput(keysRef.current)
      if (dt > 0 && (input.forward || input.strafe || input.turn)) {
        pose = stepPose(pose, input, dt, sceneRef.current)
        moved = true
      }
      if (look.dx || look.dy) {
        pose = lookBy(pose, look.dx, look.dy)
        look.dx = 0
        look.dy = 0
        moved = true
      }
      if (!moved) return
      placePose(pose)
      checkPortal()
      updateGaze()
    },
    [checkPortal, placePose, updateGaze],
  )

  const changeMode = useCallback(
    (next: ViewMode) => {
      lastMode = next
      modeRef.current = next
      setMode(next)
      setPicked(null)
      setPinOpen(null)
      keysRef.current.clear()
      if (next === 'orbit' && document.pointerLockElement) document.exitPointerLock?.()
      viewerRef.current?.setMode(next)
      dirtyRef.current = true
      updateGaze()
    },
    [setPinOpen, updateGaze],
  )

  const setTour = useCallback((next: Tour | null) => {
    const floor = sceneRef.current.floorLabel
    tourRef.current = next
    if (next) tours.set(floor, next)
    else tours.delete(floor)
    setTourState(next)
  }, [])

  // 장면이 바뀜 — 층이 바뀌었으면(처음 섬 포함) 자리를 고른다: 떠나온 층의 통로 앞 → 도면에서 고른 설비 앞 → 이 층 마지막 자리 → 처음 자리.
  // 같은 층의 새 답(기준일 · 색 기준)이면 선 자리를 지킨다. 막힌 자리면 가장 가까운 빈 자리로 비켜 서고(바라보는 쪽 그대로), 가까이 빈 곳이 없을
  // 때만 처음 자리다.
  useLayoutEffect(() => {
    const changed = floorRef.current !== scene.floorLabel
    floorRef.current = scene.floorLabel
    sceneRef.current = scene
    let pose = poseRef.current
    if (changed) {
      const from = propsRef.current.arrivalFrom
      pose = from ? arrivalPose(scene, from) : (lastPoses.get(scene.floorLabel) ?? scene.spawn)
    }
    if (!isFree(pose.x, pose.y, scene)) {
      const near = nearestFree(pose.x, pose.y, scene)
      pose = near ? { ...pose, x: near.x, y: near.y } : scene.spawn
    }
    if (changed) {
      // 도면에서 고른 설비 — 기억한 자리에서 이미 보고 있으면 그 자리 그대로, 아니면 그 앞에 선다(설 곳이 없으면 자리를 두고 걷기에서 알린다).
      // 순회에 든 설비면 차례도 그 설비로 맞춘다(큰 지도 누름과 같다). 둘러보기의 그림은 그리는 쪽이 선 뒤 데려간다(아래 bring).
      const seek = propsRef.current.arrivalFrom ? null : propsRef.current.seek
      const sought = seek ? scene.units.find((item) => item.id === seek) : undefined
      soughtRef.current = sought?.id ?? null
      bringRef.current = sought && modeRef.current === 'orbit' ? sought.id : null
      if (sought) {
        const held = tourRef.current
        const at = held ? held.ids.indexOf(sought.id) : -1
        if (held && at >= 0 && at !== held.at) setTour({ ...held, at })
        if (gazeTarget(pose, scene)?.id !== sought.id) {
          const front = frontOfUnit(sought, pose, scene)
          if (front) pose = front
          else if (modeRef.current === 'walk') propsRef.current.onNotice('info', SPACE3D_CODES.stand, SPACE3D_TEXT.noStand(unitName(sought)))
        }
      }
      restRef.current = pose
    }
    placePose(pose)
    // 처음 자리에서 띠를 쥔다 — 기억한 자리가 띠 안이어도 벗어났다 다시 들 때까지 옮기지 않는다.
    insideRef.current = portalAt(pose, scene.portals)?.markId ?? null
    // 통로로 닿은 도착은 읽지 않는다 — 그 자리에서 곧바로 보이는 설비는 읽은 것으로 친다.
    if (changed && propsRef.current.arrivalFrom) saidIdRef.current = gazeTarget(pose, scene)?.id ?? null
    viewerRef.current?.setScene(scene)
    highlightRef.current = undefined
    updateGaze()
    paint(true)
    // 통로로 닿은 층 — 떠나온 칸이 쥐던 초점을 이어받아 곧바로 걷는다(그 사이 다른 곳을 눌렀으면 빼앗지 않는다). 마우스를 잡고 있었으면
    // 다시 잡아 본다(스크립트로 푼 잡기만 몸짓 없이 다시 잡힌다 — 안 되면 칸을 누를 때 잡는다).
    const hand = carried
    if (changed && hand && !sameFloor(hand.from, scene.floorLabel)) {
      carried = null
      if (performance.now() - hand.at > TRAVEL_WAIT_MS) return
      const box = boxRef.current
      const idle = !document.activeElement || document.activeElement === document.body
      if (box && idle) {
        box.focus({ preventScroll: true })
        const stage = stageRef.current
        if (hand.lock && modeRef.current === 'walk' && stage && typeof stage.requestPointerLock === 'function') {
          try {
            const asked: unknown = stage.requestPointerLock()
            if (asked instanceof Promise) asked.catch(() => undefined)
          } catch {
            // 잡지 못하면 칸을 누를 때 잡는다.
          }
        }
      }
    }
  }, [scene, paint, placePose, setTour, updateGaze])

  // 그리는 쪽 — 처음 설 때 늦게 불러(three 는 따로 조각) 새 캔버스에 세운다. 내려갈 때(숨김 · 다시 세움 포함) 모두 풀고 캔버스를 걷는다.
  useEffect(() => {
    const host = hostRef.current
    const stage = stageRef.current
    const box = boxRef.current
    if (!host || !stage) return
    let live = true
    let viewer: Viewer | null = null
    const canvas = document.createElement('canvas')
    canvas.className = 'capa-space3d-canvas'
    host.appendChild(canvas)
    const lost = (event: Event) => {
      event.preventDefault()
      if (live) propsRef.current.onUnavailable(SPACE3D_TEXT.contextLost)
    }
    canvas.addEventListener('webglcontextlost', lost)
    import('./renderer.ts').then(
      (module) => {
        if (!live) return
        let made: Viewer
        try {
          made = module.createViewer(canvas, { theme: propsRef.current.theme })
        } catch (error) {
          if (!(error instanceof Space3DUnavailable)) console.error('Space3D', error)
          propsRef.current.onUnavailable(error instanceof Space3DUnavailable ? SPACE3D_TEXT.unavailable : SPACE3D_TEXT.loadFailed)
          return
        }
        viewer = made
        viewerRef.current = made
        made.resize(Math.max(1, stage.clientWidth), Math.max(1, stage.clientHeight))
        made.setScene(sceneRef.current)
        made.setPins(viewerPinsRef.current)
        made.setMode(modeRef.current)
        highlightRef.current = undefined
        paint(true)
        setReady(true)
      },
      (error: unknown) => {
        console.error('Space3D', error)
        if (live) propsRef.current.onUnavailable(SPACE3D_TEXT.loadFailed)
      },
    )
    return () => {
      live = false
      canvas.removeEventListener('webglcontextlost', lost)
      if (viewerRef.current === viewer) viewerRef.current = null
      viewer?.dispose()
      canvas.remove()
      if (box) delete box.dataset['ready']
    }
  }, [paint])

  useEffect(() => {
    viewerRef.current?.setTheme(theme)
    dirtyRef.current = true
  }, [theme])

  // 핀을 그리는 쪽에 얹는다(세계는 다시 짓지 않음). 연 작은 창의 핀이 빠지면(끔 · 잠김 · 범위 · 기준일) 창을 닫는다.
  useLayoutEffect(() => {
    viewerPinsRef.current = viewerPins
    viewerRef.current?.setPins(viewerPins)
    dirtyRef.current = true
    const held = pinOpenRef.current
    if (held && !viewerPins.some((pin) => pin.no === held.no)) setPinOpen(null)
  }, [viewerPins, setPinOpen])

  // 걷기 조준 — 조준 점(칸 가운데) 둘레의 가리지 않은 가장 가까운 핀이면 작은 창(나갈 때는 더 넓은 반경). 누른 창(pick)은 덮지 않는다.
  useLayoutEffect(() => {
    aimRef.current = () => {
      const held = pinOpenRef.current
      if (modeRef.current !== 'walk' || held?.via === 'pick') return
      if (mapOpenRef.current || travelRef.current) {
        if (held) setPinOpen(null)
        return
      }
      const viewer = viewerRef.current
      const stage = stageRef.current
      const pins = viewerPinsRef.current
      if (!viewer || !stage) return
      let next: number | null = null
      if (pins.length) {
        const pose = poseRef.current
        const eye = { x: pose.x, y: EYE_M, z: pose.y }
        const byNo = new Map(pins.map((pin) => [pin.no, pin]))
        const center = { x: stage.clientWidth / 2, y: stage.clientHeight / 2 }
        // 가림 줄(firstBlock)은 조준 점 둘레(나가는 반경) 안의 핀만 쏜다 — 그 밖은 aimPin 이 어차피 고르지 않는다.
        const screens = viewer.pinScreens().map((item): ScreenPin => {
          const pin = byNo.get(item.no)
          if (!pin || item.hidden || Math.hypot(item.sx - center.x, item.sy - center.y) > PIN_AIM_EXIT_PX) return item
          const top = { x: pin.base.x, y: pin.top, z: pin.base.y }
          const distance = Math.hypot(top.x - eye.x, top.y - eye.y, top.z - eye.z)
          return occluded(distance, firstBlock(eye, top, sceneRef.current)) ? { ...item, hidden: true } : item
        })
        next = aimPin(held?.no ?? aimDismissRef.current, screens, center)
      }
      if (next !== aimDismissRef.current) aimDismissRef.current = null
      if (next !== null && next === aimDismissRef.current) next = null
      if (next !== (held?.no ?? null)) setPinOpen(next === null ? null : { no: next, via: 'aim' })
    }
    return () => {
      aimRef.current = null
    }
  }, [setPinOpen])

  // 칸 크기 · 머리 조각 아래 끝 · 발치 위 끝을 잰다 — 좁은 칸의 작은 지도 걷기 · 큰 지도 크기가 따르고 데이터 창 자리를 다시 셈한다(같은 값이면 그대로).
  const roomRef = useRef<Room>({ w: 0, h: 0, top: 0, bottom: 0 })
  const measure = useCallback(() => {
    const stage = stageRef.current
    if (!stage) return
    const head = headRef.current
    const foot = footRef.current
    const next: Room = {
      w: stage.clientWidth,
      h: stage.clientHeight,
      top: head ? head.offsetTop + head.offsetHeight : 0,
      bottom: foot && foot.offsetHeight > 0 ? stage.clientHeight - foot.offsetTop : 0,
    }
    const held = roomRef.current
    if (held.w === next.w && held.h === next.h && held.top === next.top && held.bottom === next.bottom) return
    roomRef.current = next
    dirtyRef.current = true
    setRoom(next)
  }, [])

  // 큰 지도를 열고 닫으면 범례 자리가 바뀌어 발치 높이가 달라진다 — 그리기 전에 다시 재야 지도가 옛 크기로 섰다가 커지지 않는다.
  useLayoutEffect(() => {
    measure()
    // oxlint-disable-next-line react/exhaustive-effect-dependencies -- mapOpen 은 발치 높이가 달라졌다는 표지다.
  }, [measure, mapOpen])

  // 칸 크기 → 그리는 쪽 크기 · 잰 칸(머리 조각이 줄을 바꾸거나 발치 줄이 서고 걷혀 높이가 바뀌어도 다시 잰다).
  useEffect(() => {
    const stage = stageRef.current
    if (!stage || typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(() => {
      viewerRef.current?.resize(Math.max(1, stage.clientWidth), Math.max(1, stage.clientHeight))
      dirtyRef.current = true
      measure()
    })
    observer.observe(stage)
    if (headRef.current) observer.observe(headRef.current)
    if (footRef.current) observer.observe(footRef.current)
    return () => observer.disconnect()
  }, [measure])

  const narrow = room.w > 0 && room.w < MINIMAP_NARROW_PX
  // 데이터 창의 가장 큰 높이 — 머리 조각 아래 끝 ~ 발치 위 끝에서 위아래 틈을 뺀 값(못 잰 칸이면 묶지 않음).
  const panelRoom = room.h - room.top - room.bottom - PANEL_EDGE_PX * 2
  const panelMaxH = room.h > 0 && panelRoom > 0 ? panelRoom : undefined

  // 큰 지도 열기 · 닫기 — 옮기는 동안은 열지 않는다. 열면 누른 걷기 키를 놓고 마우스 잡기를 풀어 지도를 누를 수 있게 한다.
  const showMap = useCallback(
    (open: boolean) => {
      if (open === mapOpenRef.current || (open && travelRef.current)) {
        findAskRef.current = false
        return
      }
      mapOpenRef.current = open
      keysRef.current.clear()
      if (open) {
        if (document.pointerLockElement) document.exitPointerLock?.()
        measure()
      } else if (document.activeElement?.closest('.capa-space3d-map')) {
        // 덮개와 함께 걷힐 칸(찾기 칸)이 쥔 초점은 3D 칸으로 — body 로 떨어지면 키가 멎는다.
        boxRef.current?.focus({ preventScroll: true })
      }
      setMapOpen(open)
      dirtyRef.current = true
    },
    [measure],
  )

  // 찾기 칸에 초점 — 설비가 없는 층은 잠긴 칸 대신 까닭 풍선을 다는 감싼 칸이 받는다.
  const focusFind = useCallback(() => {
    const lock = boxRef.current?.querySelector<HTMLElement>('.capa-space3d-find-lock')
    const target = lock ?? findInputRef.current
    target?.focus({ preventScroll: true })
  }, [])

  useLayoutEffect(() => {
    if (!mapOpen || !findAskRef.current) return
    findAskRef.current = false
    focusFind()
  }, [mapOpen, focusFind])

  // 그린 회차마다 — 새 답이 초점을 쥔 조각을 걷으면(「없음」 표지 · 설비가 없어져 잠기거나 다시 생겨 풀리는 찾기 칸) 브라우저는 초점을 body 로
  // 떨어뜨려 칸의 키가 멎는다. 찾기 칸은 새로 선 찾기 칸으로, 그 밖은 칸으로 돌린다.
  useLayoutEffect(() => {
    const held = focusedRef.current
    if (!held || held.isConnected || (document.activeElement ?? document.body) !== document.body) return
    if (held.matches('.capa-space3d-find-input, .capa-space3d-find-lock')) focusFind()
    else boxRef.current?.focus({ preventScroll: true })
  })

  // 날짜 판이 닫히면(적용 · ✕ · 판 밖 · Esc — 닫힘 사건은 올라오지 않아 잡기 단계에서 듣는다) 브라우저가 날짜 칸에 돌린 초점을, 판을 마우스로 다뤘으면 칸으로 옮긴다.
  useEffect(() => {
    const foot = footRef.current
    if (!foot) return
    const onClose = () => {
      if (pointerPickRef.current) boxRef.current?.focus({ preventScroll: true })
    }
    foot.addEventListener('close', onClose, true)
    return () => foot.removeEventListener('close', onClose, true)
  }, [])

  // 프레임 고리 — 문서가 숨거나 칸이 화면 밖이면 멈춘다(관찰자가 없거나 알리지 않으면 보이는 것으로 친다).
  useEffect(() => {
    const box = boxRef.current
    let frame = 0
    let last = 0
    let shown = !document.hidden
    let inView = true
    const tick = (now: number) => {
      frame = 0
      const dt = last ? Math.min(0.1, Math.max(0, (now - last) / 1000)) : 0
      last = now
      advance(dt)
      if (viewerRef.current?.step(now)) dirtyRef.current = true
      paint()
      schedule()
    }
    const schedule = () => {
      if (!frame && shown && inView) frame = requestAnimationFrame(tick)
    }
    const stop = () => {
      if (frame) cancelAnimationFrame(frame)
      frame = 0
      last = 0
    }
    const onVisible = () => {
      shown = !document.hidden
      if (shown) schedule()
      else {
        stop()
        keysRef.current.clear()
      }
    }
    document.addEventListener('visibilitychange', onVisible)
    let observer: IntersectionObserver | null = null
    if (box && typeof IntersectionObserver !== 'undefined') {
      observer = new IntersectionObserver((entries) => {
        const entry = entries[entries.length - 1]
        if (!entry) return
        inView = entry.isIntersecting
        if (inView) schedule()
        else stop()
      })
      observer.observe(box)
    }
    schedule()
    return () => {
      stop()
      document.removeEventListener('visibilitychange', onVisible)
      observer?.disconnect()
    }
  }, [advance, paint])

  // 걸어 둔 시계는 내려갈 때 모두 걷는다(덮은 뒤 옮김 청하기 포함). 화면이 숨을 때(다른 화면 탭 — 상태는 지킨 채 effect 만 걷힘)도
  // 같아서, 덮개 도중 숨었다 돌아오면 덮인 채 걷기가 막히지 않게 옮김 중 표지와 덮개도 함께 걷는다(띠는 벗어났다 다시 들 때 청한다).
  // 모으는 중인 기준일은 버리지 않고 먼저 보낸다(도면 페이더 · 다른 층이 그 날로 선다).
  useEffect(
    () => () => {
      flushDay()
      for (const id of timersRef.current) window.clearTimeout(id)
      timersRef.current = []
      window.clearTimeout(settleRef.current)
      settleRef.current = 0
      menuGuardRef.current?.()
      menuGuardRef.current = null
      if (travelRef.current) {
        travelRef.current = false
        setFading(false)
      }
    },
    [flushDay],
  )

  // 포인터 잠금 — 잡힌 동안 마우스 움직임이 시선이 된다. 풀리면 누른 키를 놓는다.
  useEffect(() => {
    const onMove = (event: MouseEvent) => {
      if (!lockedRef.current) return
      lookRef.current.dx += event.movementX || 0
      lookRef.current.dy += event.movementY || 0
    }
    const onLock = () => {
      const locked = Boolean(stageRef.current) && document.pointerLockElement === stageRef.current
      if (lockedRef.current && !locked) keysRef.current.clear()
      lockedRef.current = locked
      if (boxRef.current) boxRef.current.dataset['locked'] = locked ? '1' : ''
    }
    document.addEventListener('mousemove', onMove)
    document.addEventListener('pointerlockchange', onLock)
    return () => {
      document.removeEventListener('mousemove', onMove)
      document.removeEventListener('pointerlockchange', onLock)
      if (lockedRef.current) document.exitPointerLock?.()
    }
  }, [])

  // 둘러보기 휠 — 가깝게 · 멀게(걷기에서는 페이지가 그대로 구른다). 데이터 창 위의 휠은 창의 것이다(긴 창을 굴림).
  useEffect(() => {
    const stage = stageRef.current
    if (!stage) return
    const onWheel = (event: WheelEvent) => {
      if ((event.target as Element).closest('.capa-space3d-panel')) return
      if (modeRef.current !== 'orbit') return
      event.preventDefault()
      if (event.deltaY) viewerRef.current?.orbit(0, 0, -Math.sign(event.deltaY))
      dirtyRef.current = true
    }
    stage.addEventListener('wheel', onWheel, { passive: false })
    return () => stage.removeEventListener('wheel', onWheel)
  }, [])

  // 둘러보기에서 한 곳(지도 누름 · 찾은 설비 · 순회 설비)으로 가기 — 보는 법 · 방향각 · 고개는 그대로 두고 보는 곳을 설비 · 통로
  // 가운데(바닥은 누른 자리)로 옮겨 간다. 설비면 둘레가 보일 만큼 다가서고 데이터 창을 세운다(그 밖은 닫음). 내 자리 표지는 걷기로 바꾸면 설 자리로
  // 옮긴다(설 곳이 없으면 그대로).
  const lookAtHit = useCallback(
    (hit: MapHit, at: Vec2): void => {
      const rect = hit.kind === 'unit' ? hit.unit.rect : null
      const to = rect ? { x: rect.x + rect.w / 2, y: rect.y + rect.h / 2 } : hit.kind === 'portal' ? hit.portal.center : at
      viewerRef.current?.glideOrbit({ kind: 'look', x: to.x, y: to.y, ...(rect ? { close: true } : {}) }, glideMs())
      dropPickedPin()
      setPicked(hit.kind === 'unit' ? hit.unit.id : null)
      broughtRef.current = hit.kind === 'unit' ? hit.unit.id : null
      dirtyRef.current = true
      const pose = mapPickPose(hit, at, poseRef.current, sceneRef.current)
      if (pose) jump(pose)
    },
    [dropPickedPin, jump],
  )

  // 도면에서 고른 설비를 둘러보기로 데려가기 — 그리는 쪽이 선 뒤 한 번, 층 전체에서 그 설비로 다가선다. 그 사이 걷기로 바꿨으면 이미 그 앞에 서 있다.
  useEffect(() => {
    const id = bringRef.current
    if (!ready || id === null) return
    bringRef.current = null
    const target = modeRef.current === 'orbit' ? sceneRef.current.units.find((item) => item.id === id) : undefined
    if (target) lookAtHit({ kind: 'unit', unit: target }, { x: target.rect.x + target.rect.w / 2, y: target.rect.y + target.rect.h / 2 })
  }, [ready, lookAtHit])

  // 「보던 설비」 — 3D 를 끄는 화면이 묻는다. 데이터 창이 말하는 설비(걷기는 바라본 것 · 둘러보기는 고른 것)이고, 도면에서 데려온 자리에서 아직 움직이지
  // 않았으면 데려온 설비다(설 곳이 없었거나 그 앞에서 다른 설비가 먼저 눈에 든 때에도). 그림이 서기 전에는 본 것이 없어 데려온 설비만 있다.
  // 장면에서 빠진 설비는 돌려주지 않는다 — 데려온 설비가 새 답(날 넘김 등)에서 빠졌으면 선 자리 그대로여도 데이터 창이 말하는 설비다.
  const { lookedRef } = props
  useLayoutEffect(() => {
    if (!lookedRef) return
    const looked = (): string | null => {
      const drawn = viewerRef.current !== null
      const still = !drawn || bringRef.current !== null || (modeRef.current === 'walk' && poseRef.current === restRef.current)
      const here = (id: string | null) => id !== null && sceneRef.current.units.some((item) => item.id === id)
      if (still && here(soughtRef.current)) return soughtRef.current
      return drawn && here(shownRef.current) ? shownRef.current : null
    }
    lookedRef.current = looked
    return () => {
      if (lookedRef.current === looked) lookedRef.current = null
    }
  }, [lookedRef])

  // 걷기에서 그 자리에 서기 — 큰 지도를 닫고 칸에 초점을 돌려 곧바로 키로 걷는다(focus 가 거짓이면 키로 누른 발치 단추에 초점을 둔다).
  const standAt = useCallback(
    (pose: Pose, focus = true) => {
      jump(pose)
      showMap(false)
      if (focus) boxRef.current?.focus({ preventScroll: true })
    },
    [jump, showMap],
  )

  // 설비로 가기 — 찾기 칸에서 고른 설비 · 도면에서 누른 설비 · 순회가 모두 이 길로 간다. 둘러보기는 보는 법 그대로 그 설비를 보고, 걷기는 그 앞에
  // 선다 — 설 곳이 없으면 옮기지 않고(지도 · 친 글 그대로) 알림 한 번.
  const goToUnit = useCallback(
    (target: UnitBox, focus = true): boolean => {
      if (travelRef.current) return false
      dropPickedPin()
      if (modeRef.current === 'orbit') {
        lookAtHit({ kind: 'unit', unit: target }, { x: target.rect.x + target.rect.w / 2, y: target.rect.y + target.rect.h / 2 })
        showMap(false)
        if (focus) boxRef.current?.focus({ preventScroll: true })
        return true
      }
      const pose = frontOfUnit(target, poseRef.current, sceneRef.current)
      if (!pose) {
        propsRef.current.onNotice('info', SPACE3D_CODES.stand, SPACE3D_TEXT.noStand(unitName(target)))
        return false
      }
      standAt(pose, focus)
      return true
    },
    [dropPickedPin, lookAtHit, showMap, standAt],
  )

  // 순회의 그 차례로 — 차례를 맞춘 뒤 그 설비로 간다. 설 자리가 없으면 차례만 옮긴다(알림은 goToUnit). 초점은 칸으로 돌려(머리 조각에서 N · P 를
  // 눌러도 — 간 설비 앞에서 곧바로 걷게) 발치 단추를 키로 누른 때만 그 단추에 둔다. 옮길 때마다 차례와 설비를 읽고, 간 설비는 읽은 것으로 적어 멈춘 뒤 거듭 읽지 않는다.
  const goStop = useCallback(
    (index: number) => {
      const held = tourRef.current
      if (travelRef.current || !held) return
      const target = sceneRef.current.units.find((item) => item.id === held.ids[index])
      if (!target) return
      const focus = pointerPickRef.current || !footRef.current?.contains(document.activeElement)
      setTour({ ...held, at: index })
      if (goToUnit(target, focus)) saidIdRef.current = target.id
      else if (focus) boxRef.current?.focus({ preventScroll: true })
      say(SPACE3D_TEXT.saidTour(index + 1, held.ids.length, unitName(target), unitWords(target)))
    },
    [goToUnit, say, setTour],
  )

  const stepTour = useCallback(
    (dir: 1 | -1) => {
      const held = tourRef.current
      const next = held ? tourStep(held, presentIds(sceneRef.current.units), dir) : null
      if (next !== null) goStop(next)
    },
    [goStop],
  )

  // 받은 설비 차례 그대로 새 순회를 세우고 첫 설비로 간다(이미 있던 순회는 바뀐다).
  const startTour = useCallback(
    (units: readonly UnitBox[]) => {
      const next = makeTour(units)
      if (travelRef.current || !next) return
      setTour(next)
      goStop(0)
    },
    [goStop, setTour],
  )

  // 끝내면 띠가 걷힌다 — 누른 단추가 사라지므로 초점은 늘 칸으로 돌리고, 누름이면 그때를 적어 두 번 누름의 둘째가 띠 밑 그림에 닿지 않게 한다.
  const endTour = useCallback(() => {
    setTour(null)
    if (pointerPickRef.current) clearedRef.current = performance.now()
    boxRef.current?.focus({ preventScroll: true })
  }, [setTour])

  // 전체 보기 — 둘러보기를 처음 맞춤(층 가운데 · 층 전체)으로 돌린다. 큰 지도가 열려 있으면 닫는다(단추 · 0 이 같은 길).
  const fitView = useCallback(() => {
    if (modeRef.current !== 'orbit' || travelRef.current) return
    showMap(false)
    viewerRef.current?.glideOrbit({ kind: 'fit' }, glideMs())
    dirtyRef.current = true
  }, [showMap])

  // 탐침 · 시험 명령.
  useEffect(() => {
    const box = boxRef.current
    if (!box) return
    const onCommand = (event: Event) => {
      const raw = event instanceof CustomEvent ? (event.detail as unknown) : null
      if (!raw || typeof raw !== 'object') return
      const detail = raw as Record<string, unknown>
      const now = poseRef.current
      if (detail['act'] === 'pose') {
        jump({
          x: finite(detail['x'], now.x),
          y: finite(detail['y'], now.y),
          yaw: finite(detail['yaw'], now.yaw),
          pitch: finite(detail['pitch'], now.pitch),
        })
      } else if (detail['act'] === 'walk') {
        const input: MoveInput = {
          forward: unit(detail['forward']),
          strafe: unit(detail['strafe']),
          turn: unit(detail['turn']),
          run: detail['run'] === true,
        }
        const steps = Math.min(MAX_STEPS, Math.max(1, Math.round(finite(detail['ms'], 0) / (1000 * STEP_S))))
        for (let step = 0; step < steps && !travelRef.current; step += 1) {
          placePose(stepPose(poseRef.current, input, STEP_S, sceneRef.current))
          checkPortal()
        }
        updateGaze()
        paint(true)
      } else if (detail['act'] === 'mode' && (detail['mode'] === 'walk' || detail['mode'] === 'orbit')) {
        changeMode(detail['mode'])
      } else if (detail['act'] === 'pick') {
        const id = typeof detail['id'] === 'string' ? detail['id'] : ''
        if (modeRef.current !== 'orbit') changeMode('orbit')
        dropPickedPin()
        setPicked(sceneRef.current.units.some((item) => item.id === id) ? id : null)
      } else if (detail['act'] === 'pin') {
        const no = detail['no']
        setPinOpen(typeof no === 'number' && viewerPinsRef.current.some((pin) => pin.no === no) ? { no, via: 'pick' } : null)
      } else if (detail['act'] === 'tour' && Array.isArray(detail['ids'])) {
        const ids: unknown[] = detail['ids']
        if (ids.length) startTour(ids.flatMap((id) => sceneRef.current.units.find((item) => item.id === id) ?? []))
        else endTour()
      } else if (detail['act'] === 'fit') {
        fitView()
      } else if (modeRef.current === 'orbit' && viewerRef.current) {
        const viewer = viewerRef.current
        if (detail['act'] === 'look') {
          const held = viewer.orbitPose()
          viewer.glideOrbit({ kind: 'look', x: finite(detail['x'], held.x), y: finite(detail['y'], held.y), close: detail['close'] === true }, glideMs())
        } else if (detail['act'] === 'pan') viewer.pan(finite(detail['dx'], 0), finite(detail['dy'], 0))
        dirtyRef.current = true
      }
    }
    box.addEventListener(SPACE3D_COMMAND, onCommand)
    return () => box.removeEventListener(SPACE3D_COMMAND, onCommand)
  }, [changeMode, checkPortal, dropPickedPin, endTour, fitView, jump, paint, placePose, setPinOpen, startTour, updateGaze])

  const shownId = mode === 'walk' ? (gaze?.id ?? null) : picked
  const shownUnit = useMemo(() => (shownId ? (scene.units.find((item) => item.id === shownId) ?? null) : null), [scene, shownId])
  // 보이는 설비가 새로 잡혀도(걷다 바라봄 등) 누른 작은 창을 닫고 그 설비 데이터 창에 자리를 넘긴다 — 고르는 길은 dropPickedPin 도 부른다.
  // 걷기 조준 창은 조준이 맡는다(조준이 떠나면 닫힘).
  const shownKey = shownUnit?.id ?? null
  const shownBeforeRef = useRef(shownKey)
  useLayoutEffect(() => {
    const before = shownBeforeRef.current
    shownBeforeRef.current = shownKey
    if (shownKey !== null && shownKey !== before && pinOpenRef.current?.via === 'pick') setPinOpen(null)
  }, [shownKey, setPinOpen])
  useLayoutEffect(() => {
    shownRef.current = shownUnit?.id ?? null
    dirtyRef.current = true
    paint()
    waitToSay()
  }, [shownUnit, paint, waitToSay])

  // 큰 지도가 닫힌 회차 — 다시 선 데이터 창 · 작은 창을 그리기 전에 제자리에 놓고(왼쪽 위에 한 프레임 비치지 않게), 쉬던 읽기 시계를 다시 건다.
  // 누름으로 닫혔으면 그때를 적는다 — 같은 자리를 두 번 누르면 둘째 누름이 지도 밑에 있던 그림 · 작은 지도에 닿는다.
  useLayoutEffect(() => {
    if (mapOpen) return
    if (pointerPickRef.current) clearedRef.current = performance.now()
    placePanel()
    placePin()
    waitToSay()
  }, [mapOpen, placePanel, placePin, waitToSay])

  // 데이터 창 크기가 바뀌면(「n줄 더 보기」 로 펴고 접음 · 높이 상한이 바뀜) 곧바로 다시 놓는다 — 자리는 잰 크기로 셈하고, 선 채로는 다시 그릴
  // 까닭이 없어 편 창이 칸 아래로 잘린 채 남기 때문이다.
  const openPin = useMemo(() => (pinOpen ? (improvePins.find((pin) => pin.no === pinOpen.no) ?? null) : null), [improvePins, pinOpen])
  const openCategory = openPin?.cat ? (categories?.find((item) => item.id === openPin.cat) ?? null) : null
  const panelUnit = mapOpen || openPin ? null : shownUnit
  // 작은 창이 서면 그리기 전에 제자리에 놓고, 크기가 바뀌면(대표 사진이 듦) 다시 놓는다(큰 지도를 여닫으면 그린 회차가 놓는다).
  const openNo = openPin?.no ?? null
  useLayoutEffect(() => {
    if (openNo !== null) placePin()
  }, [openNo, placePin])
  useEffect(() => {
    const win = pinWinRef.current
    if (openNo === null || !win || typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(() => placePin())
    observer.observe(win)
    return () => observer.disconnect()
  }, [openNo, placePin])
  const panelId = panelUnit?.id ?? null
  useEffect(() => {
    const panel = panelRef.current
    if (panelId === null || !panel || typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(() => placePanel())
    observer.observe(panel)
    return () => observer.disconnect()
  }, [panelId, placePanel])

  const doublePress = useCallback(() => performance.now() - clearedRef.current < DOUBLE_PRESS_MS, [])

  // 작은 지도 누름 — 빈 자리면 거기로 옮긴다. 둘러보기에서는 무엇을 눌렀든 보는 곳이 그 자리로 옮겨 가고(설비는 고르지 않음) 데이터 창을 닫는다.
  const onMapPick = useCallback(
    (x: number, y: number) => {
      if (travelRef.current || doublePress()) return
      if (modeRef.current === 'orbit') {
        viewerRef.current?.glideOrbit({ kind: 'look', x, y }, glideMs())
        setPicked(null)
        dirtyRef.current = true
      }
      if (isFree(x, y, sceneRef.current)) jump({ ...poseRef.current, x, y })
    },
    [doublePress, jump],
  )

  // 큰 지도 누름 — 핀은 지도를 연 채 작은 창을 열고, 설비는 goToUnit(순회에 든 설비면 그 차례로 — goStop)으로, 통로 · 빈 바닥은 둘러보기면 그곳을 보고(lookAtHit) 걷기면 그 자리(통로는 그
  // 앞)에 선다. 지도를 닫고 칸에 초점을 돌린다. 걷기에서 설 곳이 없으면 지도를 연 채 둔다.
  const onBigPick = useCallback(
    (x: number, y: number, hit: MapHit) => {
      if (travelRef.current) return
      if (hit.kind === 'pin') {
        setPinOpen({ no: hit.no, via: 'pick' })
        return
      }
      if (hit.kind === 'unit') {
        const at = tourRef.current?.ids.indexOf(hit.unit.id) ?? -1
        if (at >= 0) goStop(at)
        else goToUnit(hit.unit)
        return
      }
      if (modeRef.current === 'orbit') {
        lookAtHit(hit, { x, y })
        showMap(false)
        boxRef.current?.focus({ preventScroll: true })
        return
      }
      const pose = mapPickPose(hit, { x, y }, poseRef.current, sceneRef.current)
      if (pose) standAt(pose)
    },
    [goStop, goToUnit, lookAtHit, setPinOpen, showMap, standAt],
  )

  const mapFind = useMemo(() => ({ inputRef: findInputRef, onGo: goToUnit, onTour: startTour, onSay: say }), [goToUnit, say, startTour])
  const present = useMemo(() => presentIds(scene.units), [scene])
  const view = useMemo(() => (tour ? tourView(tour, present) : null), [tour, present])
  const marks = useMemo(() => (tour ? tourMarks(tour, present) : undefined), [tour, present])

  const onKeyDown = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    const target = event.target as Element
    // 찾기 칸으로 보낸 F 를 누르고 있는 동안의 되풀이는 그 칸의 글이 되지 않는다.
    if (event.code === 'KeyF' && findKeyRef.current) {
      if (event.repeat) {
        event.preventDefault()
        return
      }
      findKeyRef.current = false
    }
    // 칸 안에서 연 창(날짜 판)의 키는 그 창이 맡는다.
    if (target.closest('dialog')) return
    // Esc 는 칸 안 어디에 초점이 있든 큰 지도 → 누른 핀 작은 창 → 둘러보기 데이터 창 차례로 하나씩 닫는다(걷기 조준 작은 창은 차례 밖 — 조준을 떼거나 닫기.
    // 고정한 풍선의 Esc 는 풍선이, 친 글이 있는 찾기 칸의 Esc 는 그 칸이 먼저 받아 멈춘다). 닫히며 사라지는 창 안 단추(「n줄 더 보기」 · 「자세히」)에 있던 초점은
    // 칸으로 돌려 다음 키를 이어 받는다(머리 조각 · 발치의 초점은 그대로).
    if (event.key === 'Escape') {
      if (mapOpenRef.current) {
        event.stopPropagation()
        showMap(false)
      } else if (pinOpenRef.current?.via === 'pick') closePin()
      else if (modeRef.current === 'orbit' && picked !== null) setPicked(null)
      else return
      event.preventDefault()
      if (!headRef.current?.contains(target) && !footRef.current?.contains(target)) boxRef.current?.focus({ preventScroll: true })
      return
    }
    // 글자 키는 칸 안(머리 조각의 보는 법 · 「지도」 · ⓘ, 발치 단추 포함) 어디에 초점이 있든 받는다(글쇠 자리로 읽음 — 한글 입력기 · 자판 배열과
    // 상관없음). 글을 치거나 글자로 고르는 칸(설비 찾기 · 화면이 머리에 끼운 조각)에서는 받지 않는다.
    const near = !takesLetters(target)
    // M — 큰 지도를 열고 닫는다.
    if (event.code === 'KeyM' && near) {
      if (event.ctrlKey || event.metaKey || event.altKey) return
      event.preventDefault()
      if (!event.repeat) showMap(!mapOpenRef.current)
      return
    }
    // F — 큰 지도를 열고 「설비 찾기」 칸으로(열려 있으면 찾기 칸으로).
    if (event.code === 'KeyF' && near) {
      if (event.ctrlKey || event.metaKey || event.altKey) return
      event.preventDefault()
      if (event.repeat) return
      findKeyRef.current = true
      if (mapOpenRef.current) focusFind()
      else {
        findAskRef.current = true
        showMap(true)
      }
      return
    }
    // N · P — 순회 다음 · 앞 설비로(순회가 없거나 끝이면 아무 일 없음).
    if ((event.code === 'KeyN' || event.code === 'KeyP') && near) {
      if (event.ctrlKey || event.metaKey || event.altKey) return
      event.preventDefault()
      if (!event.repeat) stepTour(event.code === 'KeyN' ? 1 : -1)
      return
    }
    // [ · ] — 기준일 하루 전 · 뒤. 달리는 중(Shift)에도 하루이고, 누르고 있으면 날짜 글만 이어 간다.
    if ((event.code === 'BracketLeft' || event.code === 'BracketRight') && near) {
      if (event.ctrlKey || event.metaKey || event.altKey) return
      if (!days || days.pinned !== null || travelRef.current) return
      event.preventDefault()
      nudgeDay(event.code === 'BracketLeft' ? -1 : 1)
      return
    }
    // 0 — 둘러보기 전체 보기(Ctrl+0 은 브라우저 배율이라 받지 않는다).
    if ((event.code === 'Digit0' || event.code === 'Numpad0') && near && modeRef.current === 'orbit') {
      if (event.ctrlKey || event.metaKey || event.altKey) return
      event.preventDefault()
      if (!event.repeat) fitView()
      return
    }
    // 걷기 키는 칸 자체에 초점이 있을 때만 받는다.
    if (target !== event.currentTarget) return
    if (mapOpenRef.current || modeRef.current !== 'walk' || travelRef.current) return
    if (event.ctrlKey || event.metaKey || event.altKey || !MOVE_CODES.has(event.code)) return
    event.preventDefault()
    keysRef.current.add(event.code)
  }

  // 마우스로 누른 것(보는 법 두 칸 · 발치 기준일 칸)은 초점을 칸으로 돌려 곧바로 걷기 · `[` `]` 를 받는다(키로 누른 것은 그 자리에 둔다).
  const backToPane = () => {
    if (pointerPickRef.current) boxRef.current?.focus({ preventScroll: true })
  }
  // 고정된 동안은 서버가 답한 날(오늘)을 보인다 — 모으던 날은 화면이 쥔다.
  const wanted = days?.pinned ? null : want
  const shownDay = wanted ?? asOf
  const waitingDay = wanted !== null && wanted !== asOf

  // 오른쪽 밀기를 잡으면 문서 어디에서 떼든 그 누름이 여는 브라우저 메뉴를 한 번 막는다(다시 잡으면 앞 것을 걷고 새로 건다).
  const guardMenu = () => {
    menuGuardRef.current?.()
    const block = (event: Event) => event.preventDefault()
    window.addEventListener('contextmenu', block, { capture: true, once: true })
    menuGuardRef.current = () => window.removeEventListener('contextmenu', block, { capture: true })
  }

  // 끌기를 놓는다(뗌 · 취소) — 밀기 표지를 걷고, 메뉴 막기 듣개는 뗀 뒤에 오는 메뉴를 받도록 조금 뒤에 걷는다.
  const dropDrag = () => {
    const held = dragRef.current
    dragRef.current = null
    if (boxRef.current) delete boxRef.current.dataset['drag']
    if (held?.pan && menuGuardRef.current) later(MENU_GUARD_MS, menuGuardRef.current)
    return held
  }

  const onPointerDown = (event: ReactPointerEvent<HTMLDivElement>) => {
    const pan = modeRef.current === 'orbit' && (event.button === 2 || (event.button === 0 && event.shiftKey))
    if (event.button !== 0 && !pan) return
    boxRef.current?.focus({ preventScroll: true })
    const echo = doublePress()
    dragRef.current = { id: event.pointerId, x: event.clientX, y: event.clientY, moved: 0, pan, echo }
    if (pan && boxRef.current) boxRef.current.dataset['drag'] = 'pan'
    if (event.button === 2) guardMenu()
    const stage = event.currentTarget
    if (modeRef.current === 'walk' && !travelRef.current && !echo && typeof stage.requestPointerLock === 'function') {
      try {
        // 잡지 못하는 창(권한 · 틀 안)은 끌기로 둘러본다 — 거절은 조용히 둔다.
        const asked: unknown = stage.requestPointerLock()
        if (asked instanceof Promise) asked.catch(() => undefined)
      } catch {
        // 위와 같다.
      }
    }
    try {
      stage.setPointerCapture(event.pointerId)
    } catch {
      // 누름을 잡지 못해도 끌기는 칸 안에서 이어진다.
    }
  }

  const onPointerMove = (event: ReactPointerEvent<HTMLDivElement>) => {
    const held = dragRef.current
    if (!held || held.id !== event.pointerId || lockedRef.current) return
    const dx = event.clientX - held.x
    const dy = event.clientY - held.y
    held.x = event.clientX
    held.y = event.clientY
    held.moved += Math.abs(dx) + Math.abs(dy)
    if (modeRef.current === 'walk') {
      lookRef.current.dx += dx
      lookRef.current.dy += dy
    } else {
      if (held.pan) viewerRef.current?.pan(dx, dy)
      else viewerRef.current?.orbit(dx, dy, 0)
      dirtyRef.current = true
    }
  }

  const onPointerUp = (event: ReactPointerEvent<HTMLDivElement>) => {
    const held = dropDrag()
    if (!held || held.id !== event.pointerId || held.pan || held.echo) return
    if (modeRef.current !== 'orbit' || held.moved >= PRESS_SLOP_PX) return
    // 핀이 설비보다 먼저다(핀 머리는 둘러보기에서 늘 위에 그린다) — 핀을 누르면 작은 창, 그 밖은 설비 고르기(작은 창은 닫음).
    const viewer = viewerRef.current
    const rect = stageRef.current?.getBoundingClientRect()
    const no = viewer && rect && viewerPinsRef.current.length ? pickPin(viewer.pinScreens(), { x: event.clientX - rect.left, y: event.clientY - rect.top }) : null
    if (no !== null) {
      setPicked(null)
      setPinOpen({ no, via: 'pick' })
      return
    }
    setPinOpen(null)
    setPicked(viewer?.pickAt(event.clientX, event.clientY) ?? null)
  }

  return (
    // 키를 받는 그림 칸 하나(role application) — 초점이 있을 때만 걷는다(UI-INP-02). 마우스 대안은 보는 법 두 칸 · 「지도」 · 「전체 보기」 · 작은 지도 · 끌기다.
    // oxlint-disable-next-line jsx-a11y/no-noninteractive-element-interactions -- 그림 칸 자체가 키 · 누름을 받는 응용 칸이다
    <div
      ref={boxRef}
      className="capa-space3d"
      data-testid="capa-space3d"
      data-floor={scene.floorLabel}
      data-mode={mode}
      data-portals={scene.portals.length}
      data-rings={ringCount}
      data-units={scene.units.length}
      data-paints={paintTally(scene)}
      data-unit-marks={markTally(scene)}
      data-signs={scene.units.filter(({ sign }) => sign).length}
      data-live={liveHead?.kind}
      data-asof={shownDay}
      data-asof-wait={waitingDay ? '1' : undefined}
      data-map={mapOpen ? '1' : undefined}
      data-tour={view ? `${view.n}/${view.m}` : undefined}
      data-tour-id={view?.id}
      data-pins={pinsShown ? viewerPins.length : undefined}
      data-pin-lock={improve?.locked ? '1' : undefined}
      // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- 키를 받으려면 칸 자체가 Tab 차례에 든다
      tabIndex={0}
      role="application"
      aria-label={`${SPACE3D_TEXT.paneLabel} · ${scene.floorLabel}`}
      onKeyDown={onKeyDown}
      onPointerDownCapture={() => {
        pointerPickRef.current = true
      }}
      // 안쪽이 키를 받아 일하기 전에 적는다(날짜 판의 「고른 자리에서 Enter」 는 그 키 안에서 적용된다). 누르고 있는 키의 되풀이는 새 누름이 아니고, 고르지 않고 날짜 판을 닫는 Esc 는
      // 판을 다룬 길(마우스 · 키)을 바꾸지 않는다.
      onKeyDownCapture={(event) => {
        if (event.repeat || (event.key === 'Escape' && (event.target as Element).closest('dialog'))) return
        pointerPickRef.current = false
      }}
      onKeyUp={(event) => keysRef.current.delete(event.code)}
      onFocus={(event) => {
        focusedRef.current = event.target
      }}
      onBlur={(event) => {
        if (event.currentTarget.contains(event.relatedTarget as Node | null)) return
        keysRef.current.clear()
        focusedRef.current = null
        findKeyRef.current = false
      }}
    >
      <div
        ref={stageRef}
        className="capa-space3d-stage"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={dropDrag}
        onContextMenu={(event) => {
          if (modeRef.current === 'orbit') event.preventDefault()
        }}
      >
        <div ref={hostRef} className="capa-space3d-host" />
        {mode === 'walk' && !mapOpen ? <span className="capa-space3d-aim" aria-hidden="true" /> : null}
        {panelUnit ? (
          <DataPanel
            key={panelUnit.id}
            unit={panelUnit}
            distance={mode === 'walk' ? (gaze?.distance ?? null) : null}
            maxH={panelMaxH}
            onMore={() => {
              // 마우스로 누른 것은 초점을 칸으로 돌려 곧바로 걷기 키 · Esc 를 받고, 키로 누른 것은 단추에 둔다(「지도」 단추와 같은 길).
              if (pointerPickRef.current) boxRef.current?.focus({ preventScroll: true })
            }}
            ref={panelRef}
          />
        ) : null}
        {openPin ? (
          <PinWindow
            key={openPin.no}
            pin={openPin}
            category={openCategory}
            via={pinOpen?.via ?? 'pick'}
            ref={pinWinRef}
            onDetail={() => {
              const pin = openPin
              closePin()
              boxRef.current?.focus({ preventScroll: true })
              improve?.onDetail(pin)
            }}
            onClose={() => {
              closePin()
              // 마우스로 누른 것은 초점을 칸으로 돌리고, 키로 누른 것도 사라진 단추 대신 칸이 받는다.
              boxRef.current?.focus({ preventScroll: true })
            }}
          />
        ) : null}
      </div>
      {/* 보는 법 두 칸은 이미 고른 칸을 다시 눌러도(값이 그대로라 onChange 가 없음) 초점을 칸으로 돌린다 — 라디오가 쥐면 걷기 키가 멎고 ↑ ↓ 가 보는 법을 바꾼다. */}
      {/* oxlint-disable-next-line jsx-a11y/no-static-element-interactions, jsx-a11y/click-events-have-key-events -- 누름을 받는 조작이 아니라 안의 두 칸이 초점을 쥐지 않게만 한다(키로 고른 것은 그대로) */}
      <div
        ref={headRef}
        className="capa-space3d-head st-widgets"
        onClick={(event) => {
          if ((event.target as Element).closest('.stl-segmented')) backToPane()
        }}
      >
        {props.lead ? <span className="capa-space3d-lead">{props.lead}</span> : null}
        <span className="capa-space3d-floor">{scene.floorLabel}</span>
        <Segmented
          label={SPACE3D_TEXT.modeLabel}
          labelHidden
          compact
          options={[SPACE3D_TEXT.walk, SPACE3D_TEXT.orbit]}
          value={mode === 'walk' ? SPACE3D_TEXT.walk : SPACE3D_TEXT.orbit}
          onChange={(label) => changeMode(label === SPACE3D_TEXT.walk ? 'walk' : 'orbit')}
          name="space3d-mode"
        />
        <Button
          look="map3d"
          label={SPACE3D_TEXT.map}
          icon="map"
          testId="capa-space3d-map-toggle"
          pressed={mapOpen}
          shortcut="M"
          onClick={() => {
            showMap(!mapOpenRef.current)
            // 마우스로 누른 것은 초점을 칸으로 돌려 곧바로 M · Esc · 걷기 키를 받는다(키로 누른 것은 단추에 둔다).
            if (pointerPickRef.current) boxRef.current?.focus({ preventScroll: true })
          }}
        />
        {improve ? (
          <Button
            look="map3d"
            label={SPACE3D_TEXT.improve}
            icon="push_pin"
            testId="capa-space3d-improve-toggle"
            name="space3d_improve"
            pressed={improve.on}
            disabled={improve.locked !== null && !improve.on}
            why={improve.locked}
            help={improve.locked}
            onClick={() => {
              improve.onToggle(!improve.on)
              if (pointerPickRef.current) boxRef.current?.focus({ preventScroll: true })
            }}
          />
        ) : null}
        <Help text={days && days.pinned === null ? `${SPACE3D_TEXT.help}\n\n${SPACE3D_TEXT.helpDay}` : SPACE3D_TEXT.help} />
      </div>
      {mapOpen ? (
        <BigMap
          scene={scene}
          theme={theme}
          label={SPACE3D_TEXT.map}
          drawRef={drawBigRef}
          poseRef={poseRef}
          room={room}
          onPick={onBigPick}
          onClose={() => showMap(false)}
          find={mapFind}
          tour={marks}
          pins={pinsShown ? viewerPins : undefined}
        />
      ) : narrow ? null : (
        <Minimap scene={scene} theme={theme} label={SPACE3D_TEXT.minimap} drawRef={drawMapRef} poseRef={poseRef} mapRef={minimapRef} onPick={onMapPick} />
      )}
      {/* 마우스 누름은 발치 어디서든 초점을 쥐지 않고 칸에 넘긴다 — 잠긴 단추 · 값 칸 · 글이 쥐면 걷기 키가 말없이 멎는다. 손가락 누름은 초점으로 풍선을 열고, 날짜 칸은 제 판이 초점을
          받으므로 그대로 둔다. */}
      {/* oxlint-disable-next-line jsx-a11y/no-static-element-interactions -- 누름을 받는 조작이 아니라 안의 단추 · 글이 초점을 쥐지 않게만 한다 */}
      <div
        ref={footRef}
        className="capa-space3d-foot st-widgets"
        data-testid="capa-space3d-foot"
        onPointerDown={(event) => {
          footMouseRef.current = event.pointerType !== 'touch'
        }}
        onMouseDown={(event) => {
          if (!footMouseRef.current || (event.target as Element).closest('.capa-date-root')) return
          event.preventDefault()
          boxRef.current?.focus({ preventScroll: true })
        }}
      >
        {pinned ? <LegendRow entries={legend} live={liveHead} /> : null}
        {view ? <TourBar view={view} onStep={stepTour} onEnd={endTour} /> : null}
        <div className="capa-space3d-foot-row">
          {days ? (
            <DayStep
              days={days}
              shown={shownDay}
              waiting={waitingDay}
              narrow={narrow}
              onMove={(delta) => {
                nudgeDay(delta)
                backToPane()
              }}
              onPick={(day) => {
                commitDay(day)
                backToPane()
              }}
              onToday={() => {
                commitDay(days.today)
                backToPane()
              }}
            />
          ) : null}
          {days && pinsShown && improve?.rangeField ? <span className="capa-space3d-pin-range">{improve.rangeField}</span> : null}
          {mode === 'orbit' ? (
            <StButton
              testId="capa-space3d-fit"
              help={SPACE3D_TEXT.fitHelp}
              onClick={() => {
                fitView()
                // 마우스로 누른 것은 초점을 칸으로 돌리고, 키로 누른 것은 단추에 둔다(「지도」 단추와 같은 길).
                if (pointerPickRef.current) boxRef.current?.focus({ preventScroll: true })
              }}
            >
              {SPACE3D_TEXT.fit}
            </StButton>
          ) : null}
        </div>
      </div>
      <output className="capa-sr-only" aria-live="polite" aria-atomic="true" data-testid="capa-space3d-said">
        {said.text}
      </output>
      <div className="capa-space3d-fade" data-on={fading || !ready ? '1' : undefined} aria-hidden="true" />
    </div>
  )
}
