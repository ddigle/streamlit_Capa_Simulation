// Purpose: 3D 보기 데이터 창 — 시선이 향한(걷기) · 누른(둘러보기) 설비 위에 붙는 작은 카드(이름 · 범례 · 단계 · 상태 줄 · 거리)와 그 자리 셈.
// 줄은 장면이 지은 차례 그대로(호기 정보 창 칸 · 지연 · 비가동 — 단계 칩과 같은 「단계」 줄만 거름)이고 PANEL_ROWS 줄까지 보인 뒤 나머지는 접는다. 자리는 부르는 쪽이
// 그림 자리(project)를 따라 transform 으로 옮긴다 — 카드는 다시 그리지 않는다.
import { useState, type Ref } from 'react'
import { SPACE3D_TEXT } from './texts.ts'
import type { Fact, ScreenPoint, UnitBox } from './types.ts'

/** 접기 전 보이는 상태 줄 수. */
export const PANEL_ROWS = 10
/** 카드와 칸 가장자리 사이 · 카드와 설비 윗면 자리 사이(px). */
export const PANEL_EDGE_PX = 8
export const PANEL_LIFT_PX = 12

/** 거리 글 — 10 m 아래는 소수 한 자리, 그 위는 정수. */
export function distanceText(meters: number): string {
  const value = meters < 10 ? Math.round(meters * 10) / 10 : Math.round(meters)
  return SPACE3D_TEXT.distance(value)
}

/** 카드가 비켜 설 자리 — 칸 위 띠(머리 조각 아래 끝 + 틈, px)와 오른쪽 아래 상자(작은 지도 + 틈의 폭 · 높이, px). */
export type PanelReserve = { top?: number; corner?: { w: number; h: number } | null }

function finiteOr(value: number, fallback: number): number {
  return Number.isFinite(value) ? value : fallback
}

/**
 * 카드 왼쪽 위 자리 — 설비 윗면 자리 위에 가운데 맞춰 띄우고, 칸 밖이면 가장자리 안으로 당긴다(화면 밖 · 카메라 뒤도 가장자리에 붙음).
 * 비켜 설 자리(reserve)가 있으면 카드를 그 밖에 둔다 — 위 띠는 띠 아래에 카드가 들어갈 만큼 칸이 높을 때만, 오른쪽 아래 상자는 겹칠 때
 * 위 또는 왼쪽 가운데 덜 옮기는 쪽으로(어느 쪽도 칸 안에 들지 않으면 그대로 — 조작이 카드 위에 그려진다). `edge` 는 당겨 붙였는가.
 */
export function panelPlace(
  point: ScreenPoint,
  panel: { w: number; h: number },
  box: { w: number; h: number },
  reserve: PanelReserve = {},
): { x: number; y: number; edge: boolean } {
  const wantX = point.x - panel.w / 2
  const wantY = point.y - panel.h - PANEL_LIFT_PX
  const top = finiteOr(reserve.top ?? 0, 0)
  const minY = top > PANEL_EDGE_PX && top + panel.h + PANEL_EDGE_PX <= box.h ? top : PANEL_EDGE_PX
  const maxX = Math.max(PANEL_EDGE_PX, box.w - panel.w - PANEL_EDGE_PX)
  const maxY = Math.max(minY, box.h - panel.h - PANEL_EDGE_PX)
  let x = Math.min(maxX, Math.max(PANEL_EDGE_PX, finiteOr(wantX, PANEL_EDGE_PX)))
  let y = Math.min(maxY, Math.max(minY, finiteOr(wantY, minY)))
  const corner = reserve.corner
  if (corner && corner.w > 0 && corner.h > 0) {
    const left = box.w - corner.w
    const upper = box.h - corner.h
    if (x + panel.w > left && y + panel.h > upper) {
      const upY = upper - panel.h
      const leftX = left - panel.w
      const up = upY >= minY ? y - upY : Number.POSITIVE_INFINITY
      const aside = leftX >= PANEL_EDGE_PX ? x - leftX : Number.POSITIVE_INFINITY
      if (up <= aside && Number.isFinite(up)) y = upY
      else if (Number.isFinite(aside)) x = leftX
    }
  }
  return { x, y, edge: !point.visible || x !== wantX || y !== wantY }
}

/** 머리 단계 칩과 겹치는 상태 줄 이름(장면 facts 의 칸 이름). */
const STAGE_FACT = '단계'

/** 카드가 싣는 상태 줄 — 머리 단계 칩과 같은 값의 「단계」 줄은 거른다(같은 것을 두 번 세우지 않음, UI-TXT-07). */
export function panelFacts(unit: Pick<UnitBox, 'facts' | 'stage'>): readonly Fact[] {
  const stage = unit.stage.trim()
  if (!stage) return unit.facts
  return unit.facts.filter((fact) => !(fact.name === STAGE_FACT && fact.value.trim() === stage))
}

export function DataPanel(props: { unit: UnitBox; distance: number | null; ref?: Ref<HTMLDivElement> | undefined }) {
  const { unit, ref } = props
  const [open, setOpen] = useState(false)
  const facts = panelFacts(unit)
  const rows = open ? facts : facts.slice(0, PANEL_ROWS)
  const rest = facts.length - PANEL_ROWS
  return (
    // 카드 안 누름(줄 펼치기)이 칸의 둘러보기 · 마우스 잡기로 번지지 않게 한다.
    <div
      ref={ref}
      className="capa-space3d-panel"
      data-testid="capa-space3d-panel"
      data-unit={unit.id}
      onPointerDown={(event) => event.stopPropagation()}
    >
      <div className="capa-space3d-panel-head">
        <strong className="capa-space3d-panel-name">{unit.label || unit.id}</strong>
        {props.distance !== null ? <span className="capa-space3d-panel-distance">{distanceText(props.distance)}</span> : null}
      </div>
      <div className="capa-space3d-panel-tags">
        {unit.legend ? <span className="capa-space3d-panel-legend">{unit.legend}</span> : null}
        {unit.stage ? (
          <span className="capa-space3d-chip">
            <span className="capa-space3d-dot" style={{ background: unit.fill }} aria-hidden="true" />
            {unit.stage}
          </span>
        ) : null}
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
        <button type="button" className="capa-space3d-more" onClick={() => setOpen(!open)} aria-expanded={open}>
          {open ? SPACE3D_TEXT.less : SPACE3D_TEXT.more(rest)}
        </button>
      ) : null}
    </div>
  )
}
