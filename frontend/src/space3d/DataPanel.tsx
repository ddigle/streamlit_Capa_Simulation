// Purpose: 3D 보기 데이터 창 — 시선이 향한(걷기) · 누른(둘러보기) 설비 위에(걷기는 이름판 · 표지 판 옆에) 붙는 작은 카드(이름 · 범례 · 원천 표지 · 단계 · 테 · 덧표시 · 판정 줄 · 상태 줄 · 거리)와 그 자리 셈.
// 줄은 장면이 지은 차례 그대로(판정 · 필요 단축 줄 → 호기 정보 창 칸 · 지연 · 비가동 — 단계 칩과 같은 「단계」 줄만 거름)이고 합쳐 PANEL_ROWS 줄까지 보인 뒤 나머지는 접는다. 자리는 부르는 쪽이
// 그림 자리(project)를 따라 transform 으로 옮긴다 — 카드는 다시 그리지 않는다. 높이 상한(maxH)도 부르는 쪽이 잰 칸에서 주고, 넘치면 카드 안에서
// 굴린다.
import { useState, type Ref } from 'react'
import { unitRing } from './scene.ts'
import { SPACE3D_TEXT } from './texts.ts'
import type { Fact, Rect, ScreenPoint, UnitBox, UnitRing } from './types.ts'
import { unitName } from './unitFind.ts'
import type { UnitMark } from './unitPaint.ts'

/** 접기 전 보이는 상태 줄 수. */
export const PANEL_ROWS = 10
/** 카드와 칸 가장자리 사이 · 카드와 설비 윗면 자리 사이(px). */
export const PANEL_EDGE_PX = 8
export const PANEL_LIFT_PX = 12
/** 설비 윗면 자리 아래로 이름판이 드는 만큼(px) — 둘러보기로 데려온 설비를 내려 세울 때 발치 위에 남긴다. */
export const PANEL_PLATE_PX = 24

/** 거리 글 — 10 m 아래는 소수 한 자리, 그 위는 정수. */
export function distanceText(meters: number): string {
  const value = meters < 10 ? Math.round(meters * 10) / 10 : Math.round(meters)
  return SPACE3D_TEXT.distance(value)
}

/** 카드가 비켜 설 자리 — 칸 위 띠(머리 조각 아래 끝 + 틈, px)와 오른쪽 아래 상자(작은 지도) · 왼쪽 아래 상자(발치 조작)의 폭 · 높이(틈 포함, px), 덮지 않을 상자(보고 있는 설비의 이름판 · 표지 판 — 칸 왼쪽 위 기준 px)와 같은 설비에서 지금 서 있는 옆(side) · 그 왼쪽 끝(at, px). */
export type PanelReserve = { top?: number; corner?: { w: number; h: number } | null; foot?: { w: number; h: number } | null; keep?: Rect | null; side?: PanelSide | undefined; at?: number | undefined }
/** 이름판 · 표지 판을 비켜 선 옆. */
export type PanelSide = 'right' | 'left'
/** 처음 비켜 설 때는 오른쪽이고, 왼쪽이 이만큼(px) 넘게 덜 옮길 때만 왼쪽이다 — 정면에서는 두 쪽이 엇비슷해 설비마다 서는 옆이 갈린다. */
const PANEL_SIDE_PX = 40

function finiteOr(value: number, fallback: number): number {
  return Number.isFinite(value) ? value : fallback
}

/**
 * 카드 왼쪽 위 자리 — 설비 윗면 자리 위에 가운데 맞춰 띄우고, 칸 밖이면 가장자리 안으로 당긴다(화면 밖 · 카메라 뒤도 가장자리에 붙음).
 * 비켜 설 자리(reserve)가 있으면 카드를 그 밖에 둔다 — 위 띠는 띠 아래에 카드가 들어갈 만큼 칸이 높을 때만, 아래 두 상자는 겹칠 때 위 · 안쪽 옆
 * 자리 가운데 두 상자 모두와 겹치지 않고 가장 덜 옮기는 곳으로(그런 자리가 없으면 그대로 — 조작이 카드 위에 그려진다). 덮지 않을 상자(keep)와 겹치면 같은 높이로 그
 * 오른쪽(왼쪽이 훨씬 가까우면 왼쪽) 옆에 서고, 칸 · 두 상자에 걸려 옆에 설 수 없으면 그대로다. 한번 비켜 선 옆(side)은 설 수 있는 동안 바꾸지 않는다 —
 * 둘러볼 때 카드가 좌우로 건너뛰지 않게. 비켜 선 뒤 설비에 바싹 다가서 두 옆 모두 좁아지면 가운데로 돌아가지 않고 선 옆의 칸 끝에 붙는다. 선 자리(at)를 주면
 * 글에서 벗어나도 설비 위로 돌아가지 않고 거기 머문다 — 비스듬히 다가설 때 글이 지나간 쪽으로 다시 건너뛰지 않게. `edge` 는 당겨 붙였는가, `side` 는 이번에
 * 비켜 선 옆.
 */
export function panelPlace(
  point: ScreenPoint,
  panel: { w: number; h: number },
  box: { w: number; h: number },
  reserve: PanelReserve = {},
): { x: number; y: number; edge: boolean; side?: PanelSide | undefined } {
  const wantX = point.x - panel.w / 2
  const wantY = point.y - panel.h - PANEL_LIFT_PX
  const top = finiteOr(reserve.top ?? 0, 0)
  const minY = top > PANEL_EDGE_PX && top + panel.h + PANEL_EDGE_PX <= box.h ? top : PANEL_EDGE_PX
  const maxX = Math.max(PANEL_EDGE_PX, box.w - panel.w - PANEL_EDGE_PX)
  const maxY = Math.max(minY, box.h - panel.h - PANEL_EDGE_PX)
  let x = Math.min(maxX, Math.max(PANEL_EDGE_PX, finiteOr(wantX, PANEL_EDGE_PX)))
  let y = Math.min(maxY, Math.max(minY, finiteOr(wantY, minY)))
  const { corner, foot } = reserve
  // 아래 두 상자 — 왼 · 오른 · 위 끝과, 옆으로 비킬 때 카드 왼쪽이 설 자리(side).
  const blocks: { left: number; right: number; upper: number; side: number }[] = []
  if (corner && corner.w > 0 && corner.h > 0) blocks.push({ left: box.w - corner.w, right: Number.POSITIVE_INFINITY, upper: box.h - corner.h, side: box.w - corner.w - panel.w })
  if (foot && foot.w > 0 && foot.h > 0) blocks.push({ left: Number.NEGATIVE_INFINITY, right: foot.w, upper: box.h - foot.h, side: foot.w })
  const hits = (cx: number, cy: number) => blocks.some((b) => cx + panel.w > b.left && cx < b.right && cy + panel.h > b.upper)
  if (hits(x, y)) {
    let best = { x, y, cost: Number.POSITIVE_INFINITY }
    // 같은 거리면 위로 비키는 쪽이 먼저다(가로 자리를 바깥 고리로 돈다).
    for (const cx of [x, ...blocks.map((b) => b.side)]) {
      for (const cy of [y, ...blocks.map((b) => b.upper - panel.h)]) {
        if (cx < PANEL_EDGE_PX || cx > maxX || cy < minY || cy > maxY || hits(cx, cy)) continue
        const cost = Math.abs(cx - x) + Math.abs(cy - y)
        if (cost < best.cost) best = { x: cx, y: cy, cost }
      }
    }
    x = best.x
    y = best.y
  }
  const { keep } = reserve
  let side: PanelSide | undefined
  const over = (cx: number, gap: number) => Boolean(keep && cx < keep.x + keep.w + gap && cx + panel.w + gap > keep.x && y < keep.y + keep.h + gap && y + panel.h + gap > keep.y)
  const held = reserve.side && Number.isFinite(reserve.at) ? Math.min(maxX, Math.max(PANEL_EDGE_PX, reserve.at ?? 0)) : null
  // 비켜 선 뒤에는 틈만큼 더 벗어나야 제자리로 돌아간다(경계에서 오가지 않게).
  if (keep && (over(x, reserve.side ? PANEL_EDGE_PX : 0) || (held !== null && over(held, 0)))) {
    const from = x
    const [right, left] = [keep.x + keep.w + PANEL_EDGE_PX, keep.x - PANEL_EDGE_PX - panel.w]
    const fits = (at: number) => at >= PANEL_EDGE_PX && at <= maxX && !hits(at, y)
    const first = reserve.side ?? (Math.abs(left - from) + PANEL_SIDE_PX < Math.abs(right - from) ? 'left' : 'right')
    side = ([first, 'right', 'left'] as const).find((name) => fits(name === 'left' ? left : right))
    const end = reserve.side === 'left' ? PANEL_EDGE_PX : maxX
    if (side) x = side === 'left' ? left : right
    else if (reserve.side && fits(end)) [x, side] = [end, reserve.side]
  } else if (held !== null && !hits(held, y)) [x, side] = [held, reserve.side]
  return { x, y, edge: !point.visible || x !== wantX || y !== wantY, side }
}

/**
 * 카드가 설비를 덮지 않으려면 설비 윗면 자리가 와야 하는 높이(칸 위에서 px) — 카드가 위 띠 바로 아래에 섰을 때의 아래 끝 + 틈이다. 칸 가운데 줄에 선 설비의 이름판이
 * 발치 상자(가운데까지 올 때만) · 칸 아래 끝 밑으로 들지 않는 데서 멈춘다.
 */
export function panelClear(panelH: number, box: { w: number; h: number }, reserve: PanelReserve = {}): number {
  const { foot } = reserve
  const floor = foot && foot.w > box.w / 2 ? box.h - foot.h : box.h - PANEL_EDGE_PX
  // 1 은 화면 자리 셈의 반올림 몫 — 카드가 띠에 닿자마자 눌린 것으로 치지 않게.
  return Math.min(Math.max(reserve.top ?? 0, PANEL_EDGE_PX) + panelH + PANEL_LIFT_PX + 1, floor - PANEL_PLATE_PX)
}

/** 머리 단계 칩과 겹치는 상태 줄 이름(장면 facts 의 칸 이름). */
const STAGE_FACT = '단계'

/** 카드가 싣는 줄 — 판정 · 필요 단축 줄이 맨 앞이고(접혀도 늘 보임), 머리 단계 칩과 같은 값의 「단계」 줄은 거른다(같은 것을 두 번 세우지 않음, UI-TXT-07). */
export function panelFacts(unit: Pick<UnitBox, 'facts' | 'stage'> & Partial<Pick<UnitBox, 'lead'>>): readonly Fact[] {
  const stage = unit.stage.trim()
  const facts = stage ? unit.facts.filter((fact) => !(fact.name === STAGE_FACT && fact.value.trim() === stage)) : unit.facts
  return unit.lead?.length ? [...unit.lead, ...facts] : facts
}

/** 덧표시와 같은 뜻을 이미 말하는 단계 이름 — 그때는 칩을 거듭 세우지 않는다. */
const MARK_STAGE: Partial<Record<UnitMark, string>> = { stopped: '정지', storage: '보관 설비', offline: '운영 비가동' }

/**
 * 카드가 세우는 칩 — 테(반입 전 · 반출/이설 예정 — 둘 다 사실이면 둘 다, 반입 전 먼저)와 덧표시(도면 풍선과 같은 낱말 · 차례). 단계 칩 · 범례 글이 이미 말한
 * 뜻은 거듭 세우지 않는다(UI-TXT-07).
 */
export function panelMarks(unit: Pick<UnitBox, 'pre' | 'exitPlan' | 'stage'> & Partial<Pick<UnitBox, 'marks' | 'legend'>>): { kind: UnitRing | UnitMark; text: string }[] {
  const marks: { kind: UnitRing | UnitMark; text: string }[] = []
  const stage = unit.stage.trim()
  if (unit.pre) marks.push({ kind: 'pre', text: SPACE3D_TEXT.ring.pre })
  if (unit.exitPlan && stage !== SPACE3D_TEXT.ring.exit) marks.push({ kind: 'exit', text: SPACE3D_TEXT.ring.exit })
  for (const kind of unit.marks ?? []) {
    const text = SPACE3D_TEXT.mark[kind]
    if (stage !== MARK_STAGE[kind] && unit.legend?.trim() !== text) marks.push({ kind, text })
  }
  return marks
}

/** 설비를 말하는 낱말 — 범례 글(판정이 있으면 판정 이름) · 원천 표지 · 단계 · 테 이름 · 덧표시 차례. 빈 것 · 거듭된 것은 뺀다(큰 지도 풍선 · 화면 읽기 글). */
export function unitWords(unit: Pick<UnitBox, 'legend' | 'stage' | 'pre' | 'exitPlan'> & Partial<Pick<UnitBox, 'marks' | 'live'>>): string[] {
  const words = [unit.legend ?? '', unit.live?.mark ?? '', unit.stage, ...panelMarks(unit).map((mark) => mark.text)].map((word) => word.trim())
  return [...new Set(words)].filter(Boolean)
}

export function DataPanel(props: {
  unit: UnitBox
  distance: number | null
  /** 카드의 가장 큰 높이(px) — 칸을 못 쟀으면 주지 않는다. */
  maxH?: number | undefined
  /** 줄을 펴고 접은 뒤 — 부르는 쪽이 초점 둘 곳을 고른다. */
  onMore?: (() => void) | undefined
  ref?: Ref<HTMLDivElement> | undefined
}) {
  const { unit, ref } = props
  const [open, setOpen] = useState(false)
  const facts = panelFacts(unit)
  const rows = open ? facts : facts.slice(0, PANEL_ROWS)
  const rest = facts.length - PANEL_ROWS
  // 색 점 — 상자 색의 뜻인 범례 글 곁에 선다(범례 글이 없으면 단계 칩 앞). 판정 빗금이면 점에도 같은 쪽 빗금을 얹는다.
  const dot = <span className="capa-space3d-dot" data-hatch={unit.live?.hatch || undefined} style={{ backgroundColor: unit.fill, color: unit.ink }} aria-hidden="true" />
  return (
    // 카드 안 누름(줄 펼치기)이 칸의 둘러보기 · 마우스 잡기로 번지지 않게 한다.
    <div
      ref={ref}
      className="capa-space3d-panel"
      data-testid="capa-space3d-panel"
      data-unit={unit.id}
      data-ring={unitRing(unit) ?? undefined}
      style={props.maxH === undefined ? undefined : { maxHeight: `${props.maxH}px` }}
      onPointerDown={(event) => event.stopPropagation()}
    >
      <div className="capa-space3d-panel-head">
        <strong className="capa-space3d-panel-name">{unitName(unit)}</strong>
        {props.distance !== null ? <span className="capa-space3d-panel-distance">{distanceText(props.distance)}</span> : null}
      </div>
      <div className="capa-space3d-panel-tags">
        {unit.legend ? (
          <span className="capa-space3d-panel-legend">
            {dot}
            {unit.legend}
          </span>
        ) : unit.stage ? (
          dot
        ) : null}
        {unit.live?.mark ? <span className="capa-space3d-virtual">{unit.live.mark}</span> : null}
        {unit.stage ? <span className="capa-space3d-chip">{unit.stage}</span> : null}
        {panelMarks(unit).map(({ kind, text }) =>
          kind === 'pre' || kind === 'exit' ? (
            <span key={kind} className="capa-space3d-chip" data-ring={kind}>
              <span className="capa-space3d-ring" data-ring={kind} aria-hidden="true" />
              {text}
            </span>
          ) : (
            <span key={kind} className="capa-space3d-chip" data-mark={kind}>
              {text}
            </span>
          ),
        )}
      </div>
      {rows.length ? (
        <dl className="capa-space3d-facts">
          {rows.map((fact, index) => (
            <div key={`${fact.name}-${index}`} className="capa-space3d-fact">
              <dt>{fact.name}</dt>
              <dd>{fact.value}</dd>
            </div>
          ))}
        </dl>
      ) : null}
      {rest > 0 ? (
        <button
          type="button"
          className="capa-space3d-more"
          onClick={() => {
            setOpen(!open)
            props.onMore?.()
          }}
          aria-expanded={open}
        >
          {open ? SPACE3D_TEXT.less : SPACE3D_TEXT.more(rest)}
        </button>
      ) : null}
    </div>
  )
}
