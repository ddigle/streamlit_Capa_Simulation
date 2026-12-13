// Purpose: HOME 상세 B/N 키보드 한 칸 — 월 그림 위에 Tab 이 닿는 자리 하나(role=grid · aria-activedescendant)를 두고 화살표(↑↓ 순위 · ←→ 달)로 칸을 옮기며 그 공정을 따라 보고,
// Enter · Space 로 그 칸 공정 Capa 상세를 열며(칸 누름과 같은 이동), Esc 로 따라 보기를 걷는다. 780칸에 단추를 얹지 않는다 — Tab 차례가 무너진다.
// 마우스는 그림이 받는다(자리 판 pointer-events 없음). 초점 칸에는 Top 5 단추와 같은 초점 테.
import { useId, useRef, useState, type KeyboardEvent } from 'react'
import type { FigurePayload } from '../../charts/index.ts'
import { writeScreenValue } from '../../state/screenValues.ts'
import { BN_FOLLOW, cellOfPoint } from './follow.ts'
import type { MarkCell } from './overlay/marks.ts'
import { shownCells } from './BottleneckFollow.tsx'
import { SCREEN, type MarkVerdict } from './types.ts'

const VERDICT_WORD: Record<MarkVerdict, string> = { secure: '확보', warning: '경고', shortage: '부족' }

/** 칸 이름 — 「26.12 · 1위 · 공정 표시명 · 확보율 96% · 부족」. 표시명은 그림 표적 풍선 글(서버 customdata 둘째 칸), 없으면 원 공정 이름. */
export function cellName(cell: MarkCell, monthLabels: readonly string[], names: ReadonlyMap<string, string>): string {
  const month = monthLabels[cell.m] ?? ''
  const name = names.get(`${cell.m}:${cell.rank ?? 0}`) ?? cell.process ?? ''
  return [month, `${cell.rank ?? ''}위`, name, cell.rate ? `확보율 ${cell.rate}` : '', cell.verdict ? VERDICT_WORD[cell.verdict] : '']
    .filter(Boolean)
    .join(' · ')
}

/** 화살표 한 번 — 같은 달 위 · 아래 순위, 앞 · 뒤 달(같은 순위가 없으면 그 달의 가장 가까운 순위). 갈 칸이 없으면 그 자리. */
export function step(cells: readonly MarkCell[], at: number, key: string): number {
  const here = cells[at]
  if (!here) return at
  const rank = here.rank ?? 0
  const pick = (pool: MarkCell[]) => (pool.length ? cells.indexOf(pool[0]!) : at)
  if (key === 'ArrowDown' || key === 'ArrowUp') {
    const down = key === 'ArrowDown'
    const pool = cells
      .filter((cell) => cell.m === here.m && (down ? (cell.rank ?? 0) > rank : (cell.rank ?? 0) < rank))
      .sort((a, b) => (down ? (a.rank ?? 0) - (b.rank ?? 0) : (b.rank ?? 0) - (a.rank ?? 0)))
    return pick(pool)
  }
  if (key === 'ArrowRight' || key === 'ArrowLeft') {
    const right = key === 'ArrowRight'
    const months = [...new Set(cells.map((cell) => cell.m))].sort((a, b) => a - b)
    const next = right ? months.find((m) => m > here.m) : [...months].reverse().find((m) => m < here.m)
    if (next === undefined) return at
    const pool = cells.filter((cell) => cell.m === next).sort((a, b) => Math.abs((a.rank ?? 0) - rank) - Math.abs((b.rank ?? 0) - rank) || (a.rank ?? 0) - (b.rank ?? 0))
    return pick(pool)
  }
  return at
}

/** 처음 닿는 칸 — 지금 월 칸에 보이는 첫 달(가로 굴린 자리)의 가장 위 순위. */
function firstCell(cells: readonly MarkCell[], firstVisibleMonth: number): number {
  const order = [...cells].sort((a, b) => a.m - b.m || (a.rank ?? 0) - (b.rank ?? 0))
  const found = order.find((cell) => cell.m >= firstVisibleMonth) ?? order[0]
  return found ? cells.indexOf(found) : -1
}

export function BottleneckKeys(props: {
  cells: readonly MarkCell[]
  monthLabels: readonly string[]
  monthWidth: number
  label: string
  names: ReadonlyMap<string, string>
  limit?: number | undefined
  onOpen: (cell: MarkCell) => void
}) {
  const id = useId()
  const box = useRef<HTMLDivElement>(null)
  const cells = shownCells(props.cells, props.limit)
  const [active, setActive] = useState<MarkCell | null>(null)
  const at = active ? cells.findIndex((cell) => cell.m === active.m && cell.rank === active.rank) : -1
  const cell = at >= 0 ? cells[at] : undefined
  const cellId = `${id}-cell`
  const follow = (next: MarkCell | undefined) => writeScreenValue(SCREEN, BN_FOLLOW, next?.process ?? null)
  const moveTo = (index: number) => {
    const next = cells[index]
    if (!next) return
    setActive(next)
    follow(next)
    // 옮긴 칸이 월 칸 밖이면 가로로(그리고 판을) 굴려 보이게 한다 — 그린 뒤에.
    requestAnimationFrame(() => document.getElementById(cellId)?.scrollIntoView?.({ block: 'nearest', inline: 'nearest' }))
  }
  const onFocus = () => {
    if (cell) {
      follow(cell)
      return
    }
    const scroller = box.current?.closest('.capa-home-month-scroll')
    const visible = scroller ? Math.ceil(scroller.scrollLeft / props.monthWidth - 0.01) : 0
    const index = firstCell(cells, visible)
    if (index >= 0) {
      setActive(cells[index]!)
      follow(cells[index])
    }
  }
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (!cell) return
    if (event.key.startsWith('Arrow')) {
      event.preventDefault()
      moveTo(step(cells, at, event.key))
    } else if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      props.onOpen(cell)
    } else if (event.key === 'Escape') {
      event.preventDefault()
      follow(undefined)
    }
  }
  if (!cells.length) return null
  // ARIA grid 꼴(div + role)에 지금 칸 하나만 그린다(EditGrid 와 같은 가상 꼴) — 지금 칸이 aria-activedescendant 로 읽히고, 몇째 순위 · 달인지는
  // aria-rowindex · colindex 가 말한다.
  return (
    <div
      ref={box}
      className="capa-home-bn-keys"
      data-key="home_bn_keys"
      role="grid"
      tabIndex={0}
      aria-label={`${props.label} 칸`}
      aria-rowcount={Math.max(...cells.map((item) => item.rank ?? 0))}
      aria-colcount={props.monthLabels.length}
      aria-activedescendant={cell ? cellId : undefined}
      onFocus={onFocus}
      onBlur={() => follow(undefined)}
      onKeyDown={onKeyDown}
    >
      {cell ? (
        // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
        <div role="row" aria-rowindex={cell.rank ?? 1}>
          <div
            id={cellId}
            // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
            role="gridcell"
            aria-colindex={cell.m + 1}
            aria-label={cellName(cell, props.monthLabels, props.names)}
            className="capa-home-bn-key"
            style={{ left: cell.x, top: cell.y, width: cell.w, height: cell.h }}
          />
        </div>
      ) : null}
    </div>
  )
}

const ENTITIES: Record<string, string> = { '&amp;': '&', '&lt;': '<', '&gt;': '>', '&quot;': '"', '&#x27;': "'", '&#39;': "'" }

/** 그림 표적 풍선 글(서버 customdata — 달 글 · 표시명 차례)에서 칸(`m:순위`) → 공정 표시명. 지금 화면 풍선과 같은 이름을 읽기 도구에도 준다(화면은 표시명). */
export function hitNames(figure: FigurePayload | undefined, cells: readonly MarkCell[], monthLabels: readonly string[]): Map<string, string> {
  const names = new Map<string, string>()
  const height = figure?.layout.height
  const hit = figure?.data.find((trace) => trace.type === 'bar' && trace.hoverinfo !== 'skip')
  if (!hit || height === undefined) return names
  const customs = Array.isArray(hit.customdata) ? (hit.customdata as unknown[]) : []
  const ys = Array.isArray(hit.y) ? (hit.y as unknown[]) : []
  customs.forEach((custom, index) => {
    if (!Array.isArray(custom)) return
    const at = cellOfPoint([{ curveNumber: 0, pointNumber: index, x: null, y: ys[index], customdata: custom }], cells, monthLabels, height)
    const cell = at === null ? undefined : cells[at]
    if (cell && typeof custom[1] === 'string') names.set(`${cell.m}:${cell.rank ?? 0}`, custom[1].replace(/&(amp|lt|gt|quot|#x27|#39);/g, (entity) => ENTITIES[entity] ?? entity))
  })
  return names
}
