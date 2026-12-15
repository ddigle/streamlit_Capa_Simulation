// Purpose: 읽기 표 부품 — 머리 고정 · 머리 눌러 정렬 · 표 도구 막대(지금 st.dataframe 막대와 같은 차례 — CSV 내려받기 · 찾기 · 전체 화면, 표에 올리면 오른쪽 위에 선다).
// 찾기는 줄을 거르지 않고 맞는 칸을 밝히며 건수(「1 result」)와 위아래 이동을 준다
// (지금 표 도구 막대 찾기 — glide). 찾기 · 정렬 · 표 안 스크롤은 화면 값 칸에 두어 탭을 다녀와도 남는다.
// CSV 는 서버가 지은 줄을 지금 정렬 차례로 잇는다(`csv` — 서버 창구 /tables/csv 가 그 화면 값 창구를 같은 머리로 다시 불러 원본
// 프레임을 잡는다, 등급도 서버가 본다). 빈 표(줄 0)는 전체 화면만, 팝오버 · 창 안 표는 전체 화면이 없다(지금 Streamlit 과 같다).
// 줄이 많으면(VIRTUAL_FROM 넘음) 보이는 줄만 그린다 — 다 그리면 탭 바꿈이 느려진다(spike 3-6). 높이 상한 표는 자기 칸 스크롤로,
// 내용 높이 표는 창에 든 표 띠로 줄을 고른다(바깥 그릇이 굴러도 끝 줄까지 그린다).
// 칸 설정 없는 칸(auto)은 지금 glide 처럼 그려진 표 글꼴로 머리 · 표본 줄(첫 아홉 + 끝 — 튀는 값 뺌) 칸 글 폭을 재어 폭을 잡는다(웹글꼴이 실린 뒤 다시 잰다).
import { QueryClientContext, type QueryClient } from '@tanstack/react-query'
import { useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type HTMLAttributes, type KeyboardEvent as ReactKeyboardEvent, type PointerEvent as ReactPointerEvent, type Ref, type RefObject } from 'react'
import { ApiError, getJson } from '../api/client.ts'
import type { Cell, TableBlock, TableCsv } from '../api/types.ts'
import { alertsStore, currentPage } from '../state/alerts.ts'
import { noteLeft, returnTo } from '../state/returnFocus.ts'
import { readScreenValue, useScreenValue, writeScreenValue } from '../state/screenValues.ts'
import { csvField } from '../text/excelCsv.ts'
import { FindBox } from './FindBox.tsx'
import { HScrollbar, SCROLLBAR_PX } from './HScrollbar.tsx'
import { Icon } from './Icon.tsx'
import { pageHeadCover, revealBand, usePageHead } from './pageHead.ts'
import { Markdown } from './Markdown.tsx'
import { closeInPlace, openInPlace, usePopoverDismiss } from './modal.ts'
import { TipBubble, Tipped, useTip } from './Tip.tsx'
import { barFill, columnShares, fitColumnPx, glideAutoPx, glideSampleRows, headFloorPx, INDEX_COLUMN, indexCells, nextSort, rowWindow, searchHits, SQUEEZE_PX, stepHit, visibleOrder, type Sort } from './table.ts'

export const VIRTUAL_FROM = 200
const ROW_PX = 31 // 지금 Streamlit 표 줄 높이(샘플 관측 약 31px — static_capa 표 높이 시험)
const HEADER_PX = 32 // 지금 glide 머리 줄(칸 선 포함 — 두 앱 그림 잰 값)
// Streamlit 칸 폭 기준(small 75 · medium 200 · large 400px) — 남는 표 폭은 칸마다 같은 몫으로 더한다(glide grow — columnShares).
const WIDTH_PX = { small: 75, medium: 200, large: 400 } as const
/** 칸 기준 폭 — 잰 자동 폭이 있으면 그것, 다음은 수 폭(px), 없으면 Streamlit 칸 갈래 폭. */
const columnPx = (column: TableBlock['columns'][number], measured?: number): number =>
  measured ?? column.px ?? WIDTH_PX[column.width ?? 'small']
let measureContext: CanvasRenderingContext2D | null | undefined

/** 그려진 표 글꼴을 건 재기 캔버스 — 쓸 수 없으면(시험 판 등) null. */
function tableContext(element: HTMLTableElement): CanvasRenderingContext2D | null {
  if (measureContext === undefined) {
    try {
      measureContext = document.createElement('canvas').getContext('2d')
    } catch {
      measureContext = null
    }
  }
  if (!measureContext) return null
  const style = getComputedStyle(element)
  measureContext.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`
  return measureContext
}
/** 그려진 표 글꼴로 자동 칸(auto) 폭을 잰다 — 잴 수 없으면 빈 값(서버 어림 px 를 쓴다). */
function measureAutoWidths(table: TableBlock, element: HTMLTableElement): Record<number, number> {
  if (!table.columns.some((column) => column.auto)) return {}
  const context = tableContext(element)
  if (!context) return {}
  const out: Record<number, number> = {}
  table.columns.forEach((column, index) => {
    if (!column.auto) return
    const cells = glideSampleRows(table.rows).map((row) => context.measureText(row[index]?.text ?? '').width)
    out[index] = glideAutoPx(context.measureText(column.label).width, cells)
  })
  return out
}
/** 칸마다 머리 글이 다 드는 폭(글 + 안 여백) — 줄이는 칸(fitColumn)을 준 표가 나머지 칸 폭의 바닥으로 쓴다. 잴 수 없으면 빈 값. */
function measureHeadWidths(table: TableBlock, element: HTMLTableElement): number[] {
  const context = tableContext(element)
  return context ? table.columns.map((column) => glideAutoPx(context.measureText(column.label).width, [])) : []
}
/** 색인 칸 폭 — glide 자동 폭(머리 글 없음 · 칸 글 표본)과 같은 길로 잰다. 잴 수 없으면 최소 폭. */
function measureIndexWidth(cells: readonly Cell[], element: HTMLTableElement | null): number {
  const context = element ? tableContext(element) : null
  if (!context) return glideAutoPx(0, [])
  return glideAutoPx(0, glideSampleRows(cells).map((cell) => context.measureText(cell.text).width))
}
const SEARCH_LABEL = '찾기'
const CSV_LABEL = 'CSV 내려받기'
const FULL_LABEL = '전체 화면'
// 머리 줄 페이지 붙임을 켜지 않은 표 — 굴림 거리를 재지 않는다(pageHead 를 켠 표만).
const NO_BOX = { current: null }
const FULL_EXIT_LABEL = '전체 화면 닫기'
/** 지금 st.dataframe 막대 맨 앞 「Show/hide columns」 · 그 판 맨 위 「Select all」. */
const COLUMNS_LABEL = '칸 보이기 · 숨기기'
/** 칸 판에서 첫 고정 칸 줄을 잠근 까닭(grid-23 — 제안 · 검수 전). 편집 그리드 판은 서버 글 표 hideColsLocked 로 같은 글. */
export const FIRST_PINNED_LOCKED = '첫 고정 칸은 줄을 읽는 기준이라 숨기지 않습니다'
const ALL_COLUMNS_LABEL = '모두 고르기'
/** 지금 칸 판의 색인 줄 글(Streamlit 「(index)」 — 그대로 둔다). 지금 앱 표는 모두 색인을 감춘 채(hide_index) 서서 처음은 꺼져 있다. */
const INDEX_LABEL = '(index)'
/** 칸 판과 막대 단추 사이 — 지금 판(BaseWeb 팝오버) 잰 틈(아래로 5.1 · 위로 4.8px). */
const PICK_GAP_PX = 5
/** 칸 머리 풍선(칸 설정 help) — 지금 glide 머리 풍선은 아이콘 없이 머리 칸에 마우스를 올리면 서고(같은 잣대로 잰 값 0.67초 — 새 풍선은
 *  나타남 0.12초가 더해져 지연을 그만큼 앞당긴다) 그 칸 위 가운데 4.8px 위에 선다. 꼴은 Streamlit 풍선 글 상자(공용 풍선 .capa-tip 과
 *  같은 바탕 · 둘레 · 그림자 · 글)이되 글 줄 높이가 1rem(잰 값 14px — 상자 높이 24.5)이다. */
const HEAD_TIP_DELAY_MS = 530
const HEAD_TIP_GAP_PX = 4.8
const HEAD_TIP_EDGE_PX = 8

/** 막대 단추 — 지금 막대 단추처럼 마우스를 올리면(공용 풍선 지연 — 잰 값 1.03 ~ 1.09초) 단추 위 가운데 10px 에 이름 풍선이 선다.
 *  손으로 그린 막대(Space 층 목록)도 같은 단추를 쓴다. */
export function ToolButton({
  ref,
  label,
  icon,
  dataKey,
  expanded,
  onClick,
  onKeyDown,
  count,
}: {
  ref?: Ref<HTMLButtonElement>
  label: string
  icon: string
  dataKey?: string
  expanded?: boolean
  onClick: () => void
  onKeyDown?: (event: ReactKeyboardEvent<HTMLButtonElement>) => void
  /** 단추에 붙이는 값 표지(눈 단추 — 숨긴 칸 수, grid-21). 0 · 없으면 표지 없음. */
  count?: number
}) {
  const tip = useTip('center')
  const { onPointerEnter, onPointerLeave, onFocus, onBlur, onKeyDown: tipKeyDown } = tip.handlers
  return (
    <>
      <button
        ref={ref}
        type="button"
        className="capa-tool"
        aria-label={label}
        aria-expanded={expanded}
        data-key={dataKey}
        onPointerEnter={onPointerEnter}
        onPointerLeave={onPointerLeave}
        onFocus={onFocus}
        onBlur={onBlur}
        onClick={() => {
          tip.hide()
          onClick()
        }}
        onKeyDown={(event) => {
          tipKeyDown(event)
          onKeyDown?.(event)
        }}
      >
        <Icon name={icon} />
        {count ? (
          <span className="capa-tool-count" data-testid="capa-tool-count">
            {count}
          </span>
        ) : null}
      </button>
      <TipBubble tip={tip} text={label} />
    </>
  )
}

/** 칸 판 자리 — 창에 고정해(펼침 · 창 · 굴림 상자에 잘리지 않게) 단추 오른쪽 끝에 맞춰 아래에 두고, 아래에 판 높이만큼 자리가
 *  없고 위가 더 넓으면 단추 위로 뒤집는다(지금 판 — 표가 창 아래 끝 가까우면 위로 선다). 굴림 · 창 크기가 바뀌면 다시 잰다.
 *  단추 · 판 ref 를 이 훅이 쥐고 돌려준다. 손으로 그린 막대(Space 층 목록)도 같은 자리 셈을 쓴다(판 꼴 .capa-table-pick-menu 는 창에
 *  고정이라 자리를 주지 않으면 창 왼쪽 위). `focusPanel` 이면 열 때 자리를 잡은 뒤 판 자체(tabIndex -1)에 초점을 둔다 — 지금
 *  st.dataframe · st.data_editor 칸 보이기 · 숨기기 판(읽기 표 · Space 층 표 · 편집 표 막대 — 두 앱 장면 pop-build · d7 R2)과 겉이 같은 편집 표
 *  「열 n개 숨김」 판(맞댈 지금 판 없음 — 보드 MB-KEYS 가). 판에서 Tab · Shift+Tab 은 팝오버 손잡이 cycle 이 받는다. */
export function usePickMenu(
  picking: boolean,
  focusPanel = false,
): { pickToggle: RefObject<HTMLButtonElement | null>; pickMenu: RefObject<HTMLFieldSetElement | null> } {
  const pickToggle = useRef<HTMLButtonElement>(null)
  const pickMenu = useRef<HTMLFieldSetElement>(null)
  useLayoutEffect(() => {
    if (!picking) return
    const place = () => {
      const menu = pickMenu.current
      const toggle = pickToggle.current
      if (!menu || !toggle) return
      const anchor = toggle.getBoundingClientRect()
      const box = menu.getBoundingClientRect()
      const below = window.innerHeight - anchor.bottom - PICK_GAP_PX
      const above = anchor.top - PICK_GAP_PX
      const up = box.height > below && above > below
      menu.style.top = `${up ? anchor.top - PICK_GAP_PX - box.height : anchor.bottom + PICK_GAP_PX}px`
      menu.style.left = `${Math.max(0, anchor.right - box.width)}px`
      menu.toggleAttribute('data-up', up)
    }
    place()
    window.addEventListener('scroll', place, true)
    window.addEventListener('resize', place)
    return () => {
      window.removeEventListener('scroll', place, true)
      window.removeEventListener('resize', place)
    }
  }, [picking])
  useEffect(() => {
    if (picking && focusPanel) pickMenu.current?.focus({ preventScroll: true })
  }, [picking, focusPanel])
  return { pickToggle, pickMenu }
}

/** 칸 판 한 줄 — 지금 판처럼 체크 상자(고르면 주 색 바탕에 흰 표지, 일부만 고른 「모두 고르기」 는 가로줄)와 글. 실제 입력은 보이지
 *  않게 두고 키보드 · 읽기 도구가 쓴다. 손으로 그린 막대(Space 층 목록)도 같은 줄을 쓴다. */
export function PickRow(props: {
  label: string
  checked: boolean
  mixed?: boolean
  onChange: (checked: boolean) => void
  onKeyDown: (event: ReactKeyboardEvent) => void
  /** 켜진 채 잠근 줄(첫 고정 칸 — grid-23)의 까닭 글. 주면 체크가 꺼지지 않고 까닭 풍선이 선다(title 없이 공용 풍선). */
  locked?: string | undefined
}) {
  const mixed = Boolean(props.mixed)
  if (props.locked) {
    return (
      <Tipped text={props.locked} className="capa-table-pick-lock" focusable dataKey="capa-table-pick-lock">
        <PickRowBody {...props} checked locked={undefined} disabled />
      </Tipped>
    )
  }
  return <PickRowBody {...props} mixed={mixed} />
}

function PickRowBody(props: {
  label: string
  checked: boolean
  mixed?: boolean | undefined
  onChange: (checked: boolean) => void
  onKeyDown: (event: ReactKeyboardEvent) => void
  locked?: string | undefined
  disabled?: boolean
}) {
  const mixed = Boolean(props.mixed)
  return (
    <label className="capa-table-pick-row" data-locked={props.disabled || undefined}>
      <input
        type="checkbox"
        className="capa-table-pick-input"
        disabled={props.disabled}
        checked={props.checked}
        ref={(box) => {
          if (box) box.indeterminate = mixed
        }}
        onChange={(event) => props.onChange(event.target.checked)}
        onKeyDown={props.onKeyDown}
      />
      <span className="capa-table-pick-box" data-on={props.checked || mixed || undefined} aria-hidden="true">
        {mixed ? (
          <svg viewBox="0 0 8 8">
            <line x1="0.9" y1="4" x2="7.1" y2="4" />
          </svg>
        ) : props.checked ? (
          <svg viewBox="0 0 8 8">
            <polyline points="0.9 4.5 3.1 6.5 7.1 1.6" />
          </svg>
        ) : null}
      </span>
      <span className="capa-table-pick-text">{props.label}</span>
    </label>
  )
}

export type { TableCsv }

/** 화면 값 덩이 이름 → 표 자리(`/blocks/<이름>` — `/` 는 `~1`). */
export function blockPointer(key: string): string {
  return `/blocks/${key.replace(/~/g, '~0').replace(/\//g, '~1')}`
}

type CsvLines = { name: string; head: string; rows: string[] }

/** Streamlit 내려받기 파일 이름 — `<UTC YYYY-MM-DDTHH-MM>_export.csv`(누른 때). */
export function exportName(now: Date = new Date()): string {
  return `${now.toISOString().slice(0, 16).replace(':', '-')}_export.csv`
}

/** 서버가 칸마다 지은 CSV 칸 글(`csv_cells` — 수식 꼴 막기 · 싸기까지 마친 글)을 보이는 칸 · 지금 정렬 차례로 이어 파일 글로(머리 앞
 *  BOM). 색인을 켠 표는 앞 칸이 색인이다(머리 빈칸 · 기본 색인 줄 차례 — 보일 글이라 여기서 막고 싼다, text/excelCsv). 화면 값을 POST 로 받는 표(Qual 계산기 결과)처럼 표 CSV 창구가 다시 부를 수
 *  없는 표의 내려받기다 — 글은 서버가, 차례 · 칸 고르기는 화면이 맡는 B21 과 같은 몫. */
export function cellsCsv(cells: NonNullable<TableBlock['csv_cells']>, order: readonly number[], shown: readonly number[], index: readonly Cell[] | null): string {
  const lead = (texts: readonly string[], row: number | null) =>
    [...(index ? [row === null ? '' : csvField(index[row]?.text ?? String(row))] : []), ...shown.map((column) => texts[column] ?? '')].join(',')
  return `\uFEFF${lead(cells.head, null)}\n${order.map((row) => `${lead(cells.rows[row] ?? [], row)}\n`).join('')}`
}

function saveText(text: string, name: string): void {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8;' }))
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.style.display = 'none'
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/** 그 표 자리를 든 화면 값 질의(응답 안에 이 `csv` 칸이 있는 것) — 표가 바뀌어 내려받지 못했을 때 다시 받는다. */
function holds(node: unknown, target: object, seen = new Set<object>()): boolean {
  if (node === target) return true
  if (node === null || typeof node !== 'object' || seen.has(node)) return false
  seen.add(node)
  return Object.values(node as Record<string, unknown>).some((value) => holds(value, target, seen))
}

/** 서버가 지은 CSV 줄을 지금 정렬 차례로 이어 파일로 내려받는다(지금 내려받기는 화면 정렬을 따른다). 화면이 든 표의 지문을 함께
 *  보내 그 사이 표가 바뀌었으면 서버가 409 `table_moved` 로 거절한다 — 알림(FL-03)을 띄우고 그 표를 낸 화면 값을 다시 받는다(지금
 *  내려받기는 화면이 든 프레임 그대로라 옛 정렬 차례를 새 줄에 입히지 않는다). 그 밖의 거절 · 실패는 조용히 접는다 — 단추는 등급
 *  안에서만 선다. */
async function saveCsv(
  csv: TableCsv,
  order: readonly number[],
  table: TableBlock,
  client?: QueryClient,
  hide: readonly string[] = [],
  withIndex = false,
): Promise<void> {
  const shown = table.rows.length
  const params = new URLSearchParams({ src: csv.src, ptr: csv.ptr, ...(csv.sum ? { sum: csv.sum } : {}) })
  // 막대에서 숨긴 칸은 내려받기에도 없다(지금 내려받기는 보이는 칸만 — Streamlit columns 가 숨긴 칸을 거른 차례).
  for (const column of hide) params.append('hide', column)
  // 막대 「(index)」 를 켠 표는 색인 칸이 앞에 선다(지금 내려받기 — 머리 빈칸 · 색인 값).
  if (withIndex) params.set('index', '1')
  let lines: CsvLines
  try {
    lines = await getJson<CsvLines>(`/tables/csv?${params.toString()}`)
  } catch (error) {
    if (error instanceof ApiError && error.status === 409 && error.code === 'table_moved') {
      const text = error.detail ?? ''
      alertsStore
        .getState()
        .ingest([{ id: `csv-moved-${Date.now()}`, code: 'FL-03', kind: 'event', level: 'check', short: text, full: text }], currentPage())
      // 그 표 덩이(또는 그 CSV 자리)를 든 화면 값 질의만 다시 받는다.
      void client?.invalidateQueries({ predicate: (query) => holds(query.state.data, table) || holds(query.state.data, csv) })
    }
    return
  }
  const picked = lines.rows.length === shown ? order.map((index) => lines.rows[index] ?? '') : lines.rows
  saveText(lines.head + picked.join(''), lines.name)
}

/** 줄 링크 속성 — 누름 · Enter(그 줄 자체에서만 — 줄 안 다른 조작은 가로채지 않음) · Tab 닿음 · 표지(data-link — 손 모양 · 초점 테는
 *  styles/screens.css). 갈 곳이 없으면 빈 속성(지금 꼴). 열 때 그 화면 · 줄 열쇠(`data-return-key` — 표 이름:원래 줄 차례)와 갈 곳
 *  (`data-return-to` — 표 덩이 links 의 공정 · 달, 없으면 줄 이름)을 적어 두어 갈 곳의 「← 그 화면」 으로 돌아오면 이 줄에 초점이 돌아온다 —
 *  그 사이 표가 새 답으로 바뀌어 이 차례에 다른 줄이 서면 그 줄에는 주지 않는다(state/returnFocus — 개편 views-23 · F38). */
function rowLinkProps(
  open: (() => void) | null,
  label: string | undefined,
  screen: string,
  key: string,
  to: string | undefined,
): HTMLAttributes<HTMLTableRowElement> & { 'data-link'?: string; 'data-return-key'?: string; 'data-return-to'?: string | undefined } {
  if (!open) return {}
  const leave = () => {
    noteLeft(screen, key, to ?? null)
    open()
  }
  return {
    'data-link': '',
    'data-return-key': key,
    'data-return-to': to,
    tabIndex: 0,
    'aria-label': label,
    onClick: () => leave(),
    onKeyDown: (event: ReactKeyboardEvent<HTMLTableRowElement>) => {
      if (event.key !== 'Enter' || event.target !== event.currentTarget) return
      event.preventDefault()
      leave()
    },
  }
}

/** 내용 높이 표의 그릴 줄 띠 — 창 위끝이 표 몸(머리 아래) 안으로 내려간 거리(줄 높이 단위로 접음)와 창 높이. 실제로 구르는 바깥
 *  그릇이 몇 겹이든 보이는 줄은 창 안에 있으므로, 어느 그릇이 굴러도(창의 잡기 단계 scroll) · 창 · 표 크기가 바뀌어도 다시 잰다.
 *  숨은 탭(넓이 0)은 재지 않는다. 같은 줄이면 값이 그대로라 다시 그리지 않는다. */
function usePageRows(scroller: RefObject<HTMLDivElement | null>, on: boolean, headPx: number, rowPx: number): { top: number; view: number } {
  const [top, setTop] = useState(0)
  const [view, setView] = useState(() => (typeof window === 'undefined' ? 0 : window.innerHeight))
  useLayoutEffect(() => {
    const element = scroller.current
    if (!on || !element) return
    const read = () => {
      const box = element.getBoundingClientRect()
      if (box.width === 0 && box.height === 0) return
      setTop(Math.floor(Math.max(0, -(box.top + headPx)) / rowPx) * rowPx)
      setView(window.innerHeight)
    }
    read()
    window.addEventListener('scroll', read, { capture: true, passive: true })
    window.addEventListener('resize', read)
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(read)
    observer?.observe(element)
    return () => {
      window.removeEventListener('scroll', read, { capture: true })
      window.removeEventListener('resize', read)
      observer?.disconnect()
    }
  }, [scroller, on, headPx, rowPx])
  return { top: on ? top : 0, view }
}

/** 찾기 상자가 그릇 위끝에서 차지하는 높이(붙는 자리 top + 상자 높이) — 상자가 없으면 0. */
function findCover(rail: HTMLElement | null): number {
  const box = rail?.firstElementChild
  if (!(box instanceof HTMLElement)) return 0
  return (Number.parseFloat(getComputedStyle(box).top) || 0) + box.offsetHeight
}

export function DataTable(props: {
  screen: string
  name: string
  table: TableBlock
  /** 서버가 짓는 CSV(정렬 차례를 따름) — 주지 않으면 표 덩이가 들고 온 자리(`table.csv` — getJson 이 바꾼 것), null 이면
   *  내려받기 단추가 없다(등급 밖 · 지금 막대에 없는 표). */
  csv?: TableCsv | null
  label?: string
  /** 전체 화면 단추 — 팝오버 · 창 안 표는 false(지금 Streamlit 이 그 자리에서 끈다). */
  fullscreen?: boolean
  /** 줄 높이(px) — 지금 칸 설정 row_height 를 준 표(Qual 계산기 결과 30px). 없으면 지금 기본 31px. */
  rowPx?: number
  /** 줄 · 칸 표지(data-* — 원래 줄 차례로 묻는다, 정렬해도 그 줄을 따른다) — 지금 Styler 로 칠한 표의 칠 갈래(화면 CSS 가 그린다). */
  rowMarks?: (row: number) => Record<string, string | undefined>
  cellMarks?: (row: number, column: number) => Record<string, string | undefined>
  /** 줄 링크(개편 views-23) — 원래 줄 차례로 그 줄을 열 일을 돌려준다(갈 곳이 없는 줄은 null). 주면 줄을 누르거나 줄에 초점을 두고
   *  Enter 로 연다(손 모양 · 초점 테 · Tab 이 닿음, 갈 곳 하나라 메뉴 없이 곧바로 — views-24). 주지 않은 표는 지금 꼴(누름 · Enter
   *  무반응). `rowLinkLabel` 은 줄 이름(읽기 도구). */
  rowLink?: (row: number) => (() => void) | null
  rowLinkLabel?: (row: number) => string
  /**
   * 페이지째 구르는 보는 화면의 내용 높이 표 — 머리 줄이 화면 칸 굴림에 맞춰 탭 줄 밑에 붙는다(ui/pageHead · UI-DAT-13 가칭 · 보드 답 D3-FIT
   * 줄 3). 높이 상한 표 · 전체 화면은 지금처럼 제 그릇 안에서 붙는다(켜도 쓰지 않음).
   */
  pageHead?: boolean
  /**
   * pageHead 와 함께 — 가로로 넘치면 표 위에 손수 가로 손잡이(붙박이 줄 — 세로 휠은 페이지로, 표 바닥 기본 막대는 숨김)를 세우고 머리 줄은
   * 그 밑에 붙는다(가용설비 Summary 표 — 보드 답 MA-FIT 줄 9). 켜지 않은 표(Static Capa 두 표 · 원천 품질)는 넘쳐도 손잡이 없이 머리 줄만
   * (MA-FIT 줄 2 맞음 꼴 그대로).
   */
  pageBar?: boolean
  /**
   * 가로로 넘치면 이 칸(이름)만 바닥(Streamlit 칸 갈래 폭 — `floor`)까지 줄여 표 칸 폭에 맞춘다 — 다른 칸 기준 폭은 그대로(머리 글이 잘리는
   * 칸만 머리 글 폭까지 올림 — table.ts headFloorPx), 줄인 칸 글은 그 칸에서만 잘리고 바닥까지 줄여도 넘치면 지금처럼 표 안에서 가로로 민다
   * (보드 답 NB-FIT-STATIC 다 — Static Capa 두 표의 「공정」).
   * 주지 않은 표는 지금 그대로.
   */
  fitColumn?: { name: string; floor: keyof typeof WIDTH_PX }
}) {
  const { screen, name, table } = props
  // 줄 링크 속성(원래 줄 차례로) — 돌아올 자리 열쇠 · 갈 곳(표 덩이 links, 없으면 줄 이름 — state/returnFocus).
  const rowLinkRow = (rowIndex: number) => {
    const label = props.rowLinkLabel?.(rowIndex)
    const link = table.links?.[rowIndex]
    return rowLinkProps(props.rowLink?.(rowIndex) ?? null, label, screen, `${name}:${rowIndex}`, link ? returnTo(link) : label)
  }
  const rowPx = props.rowPx ?? ROW_PX
  // 머리 줄 높이 — 줄 높이를 준 표는 그 높이(머리 = 줄 — views-02), 기본 표는 지금 glide 머리 32.
  const headPx = props.rowPx ?? HEADER_PX
  // 표가 바뀌어 내려받지 못했을 때 그 화면 값을 다시 받는다(질의 칸 밖 — 시험 판에서는 없음).
  const queryClient = useContext(QueryClientContext)
  const carried = table.csv
  const given = props.csv !== undefined ? props.csv : carried && typeof carried === 'object' ? carried : null
  // 화면이 CSV 자리를 따로 준 표(설비 저장 이력 · 설비 시나리오 두 표)도 그 표가 실은 지문을 함께 보낸다.
  const csv = given && !given.sum && typeof table.csv_sum === 'string' ? { ...given, sum: table.csv_sum } : given
  const fullscreenOn = props.fullscreen !== false
  const [full, setFull] = useState(false)
  const dialog = useRef<HTMLDialogElement>(null)
  const [viewport, setViewport] = useState(0)
  const [query, setQuery] = useScreenValue(screen, `${name}.query`, '')
  const [sort, setSort] = useScreenValue<Sort>(screen, `${name}.sort`, null)
  // 막대 「칸 보이기 · 숨기기」 로 숨긴 칸(이름) — 처음은 덩이가 숨긴 칸(지금 column_config None — 판에 꺼진 채 선다).
  const [hiddenNames, setHiddenNames] = useScreenValue<string[]>(
    screen,
    `${name}.hidden`,
    table.columns.filter((column) => column.hidden).map((column) => column.name),
  )
  const off = useMemo(() => new Set(table.columns.flatMap((column, index) => (hiddenNames.includes(column.name) ? [index] : []))), [table.columns, hiddenNames])
  // 막대 「(index)」 — 켜면 표 앞에 색인 칸(머리 빈칸 · 오른쪽 맞춤 · 반 흐린 글)이 서고 내려받기에도 앞 칸으로 실린다.
  const [indexShown, setIndexShown] = useScreenValue<boolean>(screen, `${name}.index`, false)
  const indexValues = useMemo(() => indexCells(table.rows.length, table.frame_index), [table.rows.length, table.frame_index])
  // 첫 고정 칸(덩이가 pinned 를 단 칸 가운데 첫 칸) — 판에서 켜진 채 잠긴다(grid-23). 없으면 -1(판 그대로).
  const firstPinned = table.columns.findIndex((column) => column.pinned)
  const allShown = off.size === 0 && indexShown
  const noneShown = off.size === table.columns.length - (firstPinned >= 0 ? 1 : 0) && !indexShown
  const [picking, setPicking] = useState(false)
  const pickBox = useRef<HTMLSpanElement>(null)
  // 열면 초점이 판 자체에 서고, 판 끝 Tab 은 돈다(지금 st.dataframe 칸 보이기 · 숨기기 판 — 두 앱 장면 pop-build).
  const { pickToggle, pickMenu } = usePickMenu(picking, true)
  const closePick = useMemo(() => () => setPicking(false), [])
  usePopoverDismiss(picking, closePick, pickBox, pickToggle, 'cycle')
  // 판 안 · 칸 단추의 Esc 는 판만 닫는다 — 기본 동작을 막아 전체 화면(대화 상자 cancel)으로 번지지 않는다(찾기 칸 Esc 와 같은 길).
  const pickEscape = (event: ReactKeyboardEvent) => {
    if (event.key !== 'Escape' || !picking) return
    event.preventDefault()
    setPicking(false)
    pickToggle.current?.focus()
  }
  // 칸 머리 풍선 — 지금 glide 처럼 머리 칸(아이콘 없음)에 마우스를 올리면 0.6초 뒤 그 칸 위 가운데에 선다. 떠나면 곧바로 걷힌다.
  const [headTip, setHeadTip] = useState<{ text: string; anchor: HTMLElement } | null>(null)
  const headTimer = useRef<number | null>(null)
  const headBubble = useRef<HTMLSpanElement>(null)
  const clearHeadTimer = () => {
    if (headTimer.current !== null) window.clearTimeout(headTimer.current)
    headTimer.current = null
  }
  const enterHead = (event: ReactPointerEvent<HTMLElement>, text: string) => {
    if (event.pointerType === 'touch') return
    clearHeadTimer()
    const anchor = event.currentTarget
    headTimer.current = window.setTimeout(() => setHeadTip({ text, anchor }), HEAD_TIP_DELAY_MS)
  }
  const leaveHead = () => {
    clearHeadTimer()
    setHeadTip(null)
  }
  useEffect(() => {
    const timer = headTimer
    return () => {
      if (timer.current !== null) window.clearTimeout(timer.current)
    }
  }, [headTimer])
  useLayoutEffect(() => {
    const bubble = headBubble.current
    if (!headTip || !bubble) return
    const a = headTip.anchor.getBoundingClientRect()
    const b = bubble.getBoundingClientRect()
    const left = Math.max(HEAD_TIP_EDGE_PX, Math.min(a.left + a.width / 2 - b.width / 2, window.innerWidth - b.width - HEAD_TIP_EDGE_PX))
    const above = a.top - HEAD_TIP_GAP_PX - b.height
    const top = above >= HEAD_TIP_EDGE_PX ? above : a.bottom + HEAD_TIP_GAP_PX
    bubble.style.top = `${top}px`
    bubble.style.left = `${left}px`
    bubble.setAttribute('data-placed', '')
  }, [headTip])
  const [searching, setSearching] = useState(query !== '')
  const scroller = useRef<HTMLDivElement>(null)
  const findRail = useRef<HTMLDivElement>(null)
  const tableRef = useRef<HTMLTableElement>(null)
  const [measured, setMeasured] = useState<Record<number, number>>({})
  const fitted = Boolean(props.fitColumn)
  const [headWidths, setHeadWidths] = useState<number[]>([])
  const [indexWidth, setIndexWidth] = useState(() => glideAutoPx(0, []))
  const [boxWidth, setBoxWidth] = useState(0)
  const [scrollTop, setScrollTop] = useState(() => readScreenValue(screen, `${name}.scroll`, 0))
  const order = useMemo(() => visibleOrder(table.rows, sort, indexValues), [table.rows, sort, indexValues])
  // 숨긴 칸은 찾지 않는다(보이는 칸만 밝힌다).
  const searchRows = useMemo(
    () => (off.size ? table.rows.map((row) => row.map((cell, index) => (off.has(index) ? { ...cell, text: '' } : cell))) : table.rows),
    [table.rows, off],
  )
  const hits = useMemo(() => searchHits(searchRows, order, query), [searchRows, order, query])
  const [hit, setHit] = useState(-1)
  const current = hits[hit] ?? hits[0]
  const virtual = order.length > VIRTUAL_FROM
  const maxHeight = table.height === 'content' ? undefined : table.height
  // 내용 높이 표(높이 상한 없음 · 전체 화면 밖)는 자기 칸이 세로로 구르지 않는다 — 구르는 것은 바깥 그릇(본문 · 오른쪽 칸 · 팝업)이라
  // 자기 scrollTop 은 늘 0 이다. 그 표는 창(viewport)에 든 표 몸 띠로 그릴 줄을 고른다(pageRows).
  const ownScroll = maxHeight !== undefined || full
  const pageRows = usePageRows(scroller, virtual && !ownScroll, headPx, rowPx)
  const pageHead = Boolean(props.pageHead) && !ownScroll
  usePageHead(pageHead ? scroller : NO_BOX, ':scope > table > thead', [pageHead])
  // 손잡이를 켠 페이지째 구르는 표(pageBar)가 가로로 넘치는가 — 넘치면 표 위 손잡이(붙박이 줄)를 세운다(표 바닥 기본 막대는 숨김).
  const barOn = pageHead && Boolean(props.pageBar)
  const [wide, setWide] = useState(false)
  useLayoutEffect(() => {
    const element = scroller.current
    if (!barOn || !element) return
    const measure = () => setWide(element.scrollWidth > element.clientWidth + 1)
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    if (tableRef.current) observer.observe(tableRef.current)
    return () => observer.disconnect()
  }, [barOn])
  const pageBar = barOn && wide
  // 전체 화면이면 보이는 높이가 창 높이다 — 잰 표 칸 높이로 그릴 줄 창을 잡는다.
  const slice = !virtual
    ? { start: 0, end: order.length }
    : ownScroll
      ? rowWindow(order.length, scrollTop, (full && viewport ? viewport : (maxHeight ?? 560)) - headPx, rowPx)
      : rowWindow(order.length, pageRows.top, pageRows.view, rowPx)
  const empty = table.rows.length === 0

  // 보일 때마다(처음 · <Activity> 로 다시 보일 때) 적어 둔 표 안 스크롤로 되돌린다.
  useLayoutEffect(() => {
    const element = scroller.current
    if (!element) return
    const held = readScreenValue(screen, `${name}.scroll`, 0)
    if (element.scrollTop !== held) element.scrollTop = held
  }, [screen, name])

  // 자동 칸 폭 — 그린 뒤 표 글꼴로 재고, 웹글꼴이 늦게 실리면 실린 뒤 한 번 더 잰다.
  useLayoutEffect(() => {
    const element = tableRef.current
    if (!element) return
    let live = true
    const apply = () => {
      if (!live || !tableRef.current) return
      const next = measureAutoWidths(table, tableRef.current)
      setMeasured((held) => (JSON.stringify(held) === JSON.stringify(next) ? held : next))
      if (fitted) {
        const heads = measureHeadWidths(table, tableRef.current)
        setHeadWidths((held) => (JSON.stringify(held) === JSON.stringify(heads) ? held : heads))
      }
      if (indexShown) setIndexWidth(measureIndexWidth(indexValues, tableRef.current))
    }
    apply()
    document.fonts?.ready.then(apply, () => undefined)
    return () => {
      live = false
    }
  }, [table, indexValues, indexShown, fitted])

  // 표 칸 폭(세로 막대를 뺀 안 폭) — 남는 폭을 칸마다 같은 몫으로 나누는 데 쓴다. 숨은 탭(0)에서 다시 보이면 다시 잰다.
  useLayoutEffect(() => {
    const element = scroller.current
    if (!element) return
    const read = () => {
      setBoxWidth(element.clientWidth)
      setViewport(element.clientHeight)
    }
    read()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(read)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  // 높이 상한 표가 상한보다 SQUEEZE_PX 이하로만 길면(줄 수가 상한에 걸친 꼴 — 막대만 서고 굴릴 것이 없다) 상한을 그만큼 늘린다
  // (헛 막대 — UI-PRF-03). 상한 · 줄 수 · 표 칸 폭이 바뀌면 다시 잰다.
  const [grow, setGrow] = useState({ key: '', px: 0 })
  const growKey = `${maxHeight}:${order.length}:${headPx}:${rowPx}:${boxWidth}`
  const growPx = grow.key === growKey ? grow.px : 0
  useLayoutEffect(() => {
    const element = scroller.current
    if (!element || maxHeight === undefined || full || virtual) return
    // 세로 막대가 칸을 좁혀서만 선 가로 막대(가로 넘침이 세로 막대 폭 안)는 상한을 늘려 세로 막대가 걷히면 함께 걷히므로 넘침에서 뺀다 —
    // 빼면 칸 폭에 맞춘 표(fitColumn · 헛 가로 막대)가 칸 폭이 바뀔 때마다 늘림을 놓았다 다시 받는 것을 되풀이하지 않고(두 막대가
    // 번갈아 섬), 늘린 상한에서 멈춘다. 막대 몫은 바깥 폭 − 안 폭 − 테두리(재지 못하면 0 — 지금 셈 그대로).
    const style = getComputedStyle(element)
    const edge = (a: string, b: string) => (Number.parseFloat(a) || 0) + (Number.parseFloat(b) || 0)
    const barX = Math.max(0, element.offsetWidth - element.clientWidth - edge(style.borderLeftWidth, style.borderRightWidth))
    const barY = Math.max(0, element.offsetHeight - element.clientHeight - edge(style.borderTopWidth, style.borderBottomWidth))
    const induced = barX > 0 && barY > 0 && element.scrollWidth <= element.clientWidth + barX
    const over = element.scrollHeight - element.clientHeight - (induced ? barY : 0)
    if (over > 0 && growPx + over <= SQUEEZE_PX) setGrow({ key: growKey, px: growPx + over })
  }, [maxHeight, full, virtual, growKey, growPx])

  // 전체 화면 — 표를 싼 <dialog> 를 showModal()(top layer — 머리 띠 · 사이드바에 묻히지 않고 바깥은 inert, 편집 그리드와 같은 길).
  // 표는 제자리 그대로라 찾기 · 정렬 · 스크롤이 남는다. Esc(cancel) · 닫힘은 같은 길로 접는다.
  // 초점은 열면 팝업 칸(dialog), 닫으면 「전체 화면」 단추로 돌린다(shell-17 fullscreen-trap (나) — 결정 9 의 「문서로 빠짐」 에서 벗어남).
  const fullBefore = useRef(full)
  const fullToggle = useRef<HTMLButtonElement>(null)
  useLayoutEffect(() => {
    const node = dialog.current
    if (!node || fullBefore.current === full) return
    fullBefore.current = full
    if (full && !node.open && typeof node.showModal === 'function') {
      try {
        openInPlace(node)
      } catch {
        // 흉내 환경 — 열지 못하면 제자리 그대로.
      }
    } else if (!full) closeInPlace(node, fullToggle.current)
  }, [full])
  // 전체 화면 동안 바깥 쪽 스크롤을 멈춘다(지금 Streamlit 전체 화면 — body overflow hidden).
  useEffect(() => {
    if (!full) return
    const before = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = before
    }
  }, [full])

  // 찾은 칸으로 옮긴다 — 표 안 세로 위치만(줄 높이 고정) 맞춰 그 줄이 보이게 한다.
  const go = (step: 1 | -1) => {
    // 아직 옮기지 않았으면 첫 찾은 칸이 지금 칸이다(밝혀 보인다) — 거기서 한 칸 옮긴다.
    const next = stepHit(hit < 0 && hits.length ? 0 : hit, hits.length, step)
    setHit(next)
    const target = hits[next]
    const element = scroller.current
    if (!target || !element) return
    const top = target.position * rowPx
    // 내용 높이 표는 바깥 그릇들을 굴려 그 줄을 보인다(자기 칸은 세로로 구르지 않는다). 찾기 상자는 그릇 위끝에 붙어 있으므로 그 몫을 비운다.
    // 머리 줄이 페이지 위에 붙는 표(pageHead)는 붙은 머리(+ 손잡이 몫)와 찾기 상자 가운데 큰 몫을 비운다 — 위에서 온 줄이 머리 밑에 숨지 않게.
    if (!ownScroll) {
      const cover = findCover(findRail.current)
      revealBand(element, headPx + top, rowPx, pageHead ? Math.max(cover, pageHeadCover(element)) : cover)
      return
    }
    const room = element.clientHeight - headPx
    if (top < element.scrollTop) element.scrollTop = top
    else if (top + rowPx > element.scrollTop + room) element.scrollTop = top + rowPx - room
  }

  // 표 최소 폭 = Streamlit 칸 기준 폭의 합 — 좁은 창에서는 표 안에서 가로로 민다(지금 표와 같다).
  // 숨긴 칸은 폭 셈에서 빠진다.
  // 색인 칸(켠 동안)은 맨 앞에 잰 폭 그대로 서고, 붙박이 칸처럼 남는 폭을 받지 않는다(glide 색인 · 붙박이 칸은 늘지 않는다 — 지금 잰
  // 색인 폭 약 45px · Qual 「호기」 80px).
  const shownIndex = table.columns.flatMap((_, index) => (off.has(index) ? [] : [index]))
  const indexPx = indexShown ? indexWidth : 0
  // 줄이는 칸(fitColumn)을 준 표는 넘칠 때 그 칸 기준 폭만 바닥까지 줄인다 — 아래 셈(헛 막대 · 같은 몫 나눔)은 줄인 기준 폭으로 그대로 간다.
  // 나머지 칸은 먼저 머리 글이 다 드는 폭까지 올려 그 몫도 줄이는 칸이 내준다(headFloorPx).
  const fitAt = props.fitColumn ? table.columns.findIndex((column) => column.name === props.fitColumn?.name) : -1
  const fitFloor = props.fitColumn ? WIDTH_PX[props.fitColumn.floor] : 0
  const givenPx = table.columns.map((item, index) => (off.has(index) ? 0 : columnPx(item, measured[index])))
  const basePx = fitColumnPx(headFloorPx(givenPx, headWidths, boxWidth, fitAt, fitFloor, indexPx), boxWidth, fitAt, fitFloor, indexPx)
  const baseWidth = basePx.reduce((sum, width) => sum + width, 0) + indexPx
  // 막대만 서는 가로 넘침(칸 기준 폭 합이 표 칸 안 폭보다 SQUEEZE_PX 이하로 넓음 — 오른쪽 칸 300px 에 75px 칸 넷이면 테두리 몫 2px)은
  // 표를 칸 안 폭에 맞춰 칸마다 같은 비로 조금 줄인다(헛 막대 — UI-PRF-03). 더 넓으면 그대로 가로로 민다.
  const minWidth = boxWidth > 0 && baseWidth > boxWidth && baseWidth - boxWidth <= SQUEEZE_PX ? boxWidth : baseWidth
  const allShares = columnShares(
    [...(indexShown ? [indexPx] : []), ...shownIndex.map((index) => basePx[index] ?? 0)],
    boxWidth,
    [...(indexShown ? [false] : []), ...shownIndex.map((index) => !table.columns[index]?.pinned)],
  )
  const lead = indexShown ? 1 : 0
  const indexShare = indexShown ? (allShares[0] ?? 0) : 0
  // 색인 칸은 붙박이다(지금 glide — 표 안에서 가로로 밀어도 색인 칸이 왼쪽에 남음, 두 앱 390 장면). 붙박이 값 칸은 그 뒤에 선다.
  const pinnedLeft = (pinned: boolean | undefined): CSSProperties | undefined => (pinned && indexShown ? { left: indexShare } : undefined)
  const shares = table.columns.map((_, index) => (off.has(index) ? 0 : (allShares[shownIndex.indexOf(index) + lead] ?? 0)))
  const barIndex = table.bar ? table.columns.findIndex((column) => column.name === table.bar?.column) : -1
  // 막대 칸 글 자리 — glide range-cell 처럼 칸에서 가장 긴 글 폭을 모든 줄이 같이 비워 막대 길이가 줄마다 같다.
  const barMeasure = useMemo(
    () => (barIndex < 0 ? '' : table.rows.reduce((long, row) => ((row[barIndex]?.text ?? '').length > long.length ? (row[barIndex]?.text ?? '') : long), '')),
    [table.rows, barIndex],
  )
  // 전체 화면에서는 높이 상한 없이 창을 채운다(CSS).
  const style: CSSProperties = maxHeight && !full ? { maxHeight: maxHeight + growPx } : {}

  const body = (
    <div
      className="capa-table"
      data-key={`${screen}_${name}`}
      data-testid={`table-${name}`}
      data-full={full || undefined}
      // 줄 높이를 준 표(rowPx)는 머리 줄도 그 높이(views-02 — 표 머리 = 줄, screens.css [data-row-px]). 기본 31px 표 머리 32 는 그대로.
      data-row-px={props.rowPx ? true : undefined}
      style={props.rowPx ? ({ '--capa-table-row': `${props.rowPx}px` } as CSSProperties) : undefined}
    >
      <div className="capa-table-tools" data-open={searching || full || picking || undefined}>
        {/* 지금 st.dataframe 막대 차례 — 칸 보이기 · 숨기기 · 내려받기 · 찾기 · 전체 화면. 빈 표는 전체 화면만. */}
        {!empty && table.columns.length ? (
          <span className="capa-table-pick" ref={pickBox}>
            <ToolButton
              ref={pickToggle}
              label={COLUMNS_LABEL}
              icon="visibility"
              count={off.size}
              expanded={picking}
              dataKey={`${screen}_${name}_columns`}
              onClick={() => setPicking((on) => !on)}
              onKeyDown={pickEscape}
            />
            {picking ? (
              // 판 자체는 열 때 초점이 서는 자리(tabIndex -1 — 지금 st.dataframe 칸 판)라 그 Esc 도 판만 닫는다(칸 줄 Esc 는 줄이 받음) — 둘레
              // 판 · 전체 화면으로 번지지 않는다.
              // oxlint-disable-next-line jsx-a11y/no-noninteractive-element-interactions
              <fieldset
                ref={pickMenu}
                className="capa-table-pick-menu"
                tabIndex={-1}
                aria-label={COLUMNS_LABEL}
                data-key={`${screen}_${name}_columns_menu`}
                onKeyDown={(event) => event.target === event.currentTarget && pickEscape(event)}
              >
                <div className="capa-table-pick-list">
                  <PickRow
                    label={ALL_COLUMNS_LABEL}
                    checked={allShown}
                    mixed={!allShown && !noneShown}
                    onChange={(checked) => {
                      // 첫 고정 칸은 「모두 고르기」 를 꺼도 남는다(grid-23).
                      setHiddenNames(checked ? [] : table.columns.filter((_column, index) => index !== firstPinned).map((column) => column.name))
                      setIndexShown(checked)
                    }}
                    onKeyDown={pickEscape}
                  />
                  <hr className="capa-table-pick-rule" />
                  <PickRow label={INDEX_LABEL} checked={indexShown} onChange={setIndexShown} onKeyDown={pickEscape} />
                  {table.columns.map((column, index) => (
                    <PickRow
                      key={column.name}
                      label={column.label}
                      checked={!off.has(index)}
                      locked={index === firstPinned ? FIRST_PINNED_LOCKED : undefined}
                      onChange={(checked) => setHiddenNames(checked ? hiddenNames.filter((item) => item !== column.name) : [...hiddenNames, column.name])}
                      onKeyDown={pickEscape}
                    />
                  ))}
                </div>
              </fieldset>
            ) : null}
          </span>
        ) : null}
        {!empty && csv ? (
          <ToolButton
            label={CSV_LABEL}
            icon="download"
            dataKey={`${screen}_${name}_csv`}
            onClick={() => void saveCsv(csv, order, table, queryClient, hiddenNames, indexShown)}
          />
        ) : !empty && table.csv_cells ? (
          <ToolButton
            label={CSV_LABEL}
            icon="download"
            dataKey={`${screen}_${name}_csv`}
            onClick={() => table.csv_cells && saveText(cellsCsv(table.csv_cells, order, shownIndex, indexShown ? indexValues : null), exportName())}
          />
        ) : null}
        {empty ? null : (
          <ToolButton
            label={SEARCH_LABEL}
            icon="search"
            onClick={() => {
              // 지금 glide 찾기 단추는 상자를 여닫는다(닫으면 찾은 글도 걷힘).
              if (searching) setQuery('')
              setSearching(!searching)
            }}
          />
        )}
        {fullscreenOn ? (
          <ToolButton
            ref={fullToggle}
            label={full ? FULL_EXIT_LABEL : FULL_LABEL}
            icon={full ? 'fullscreen_exit' : 'fullscreen'}
            dataKey={`${screen}_${name}_full`}
            onClick={() => setFull((on) => !on)}
          />
        ) : null}
      </div>
      {searching ? (
        // 찾기 상자 자리 — 표 칸 전체를 덮는 누름 없는 띠. 내용 높이 표(data-stick)는 바깥 그릇이 표를 굴려도 상자가 보이는 표 띠 위끝에
        // 붙어 남는다(찾기 이동 뒤에도 결과 수 · ↑↓ · 닫기가 보이고, 글을 더 쳐도 입력 칸을 보이려고 그릇이 되굴지 않는다 — screens.css).
        <div className="capa-find-rail" ref={findRail} data-stick={ownScroll ? undefined : ''}>
          <FindBox
            query={query}
            count={query.trim() ? hits.length : null}
            dataKey={`${screen}_${name}_find`}
            onQuery={(text) => {
              setQuery(text)
              setHit(-1)
            }}
            onStep={go}
            onClose={() => {
              setQuery('')
              setSearching(false)
            }}
            onKeyDown={(event) => {
              if (event.key === 'Escape') {
                // 찾기만 닫는다 — 기본 동작을 막아 전체 화면(대화 상자 cancel)으로 번지지 않는다.
                event.preventDefault()
                event.stopPropagation()
                setQuery('')
                setSearching(false)
              } else if (event.key === 'Enter') {
                event.preventDefault()
                go(event.shiftKey ? -1 : 1)
              }
            }}
          />
        </div>
      ) : null}
      {pageBar ? <HScrollbar target={scroller} className="capa-pagehead-bar" dataKey={`${name}_page_scrollbar`} passVertical /> : null}
      <div
        className={pageHead ? (pageBar ? 'capa-table-scroll capa-pagehead-box capa-hscroll-target' : 'capa-table-scroll capa-pagehead-box') : 'capa-table-scroll'}
        ref={scroller}
        style={pageBar ? ({ ...style, ['--capa-pagehead-inset' as string]: `${SCROLLBAR_PX}px` } as CSSProperties) : style}
        onScroll={(event) => {
          const top = event.currentTarget.scrollTop
          writeScreenValue(screen, `${name}.scroll`, top)
          if (virtual) setScrollTop(top)
        }}
      >
        <table ref={tableRef} aria-label={props.label} style={{ minWidth }}>
          <colgroup>
            {indexShown ? <col style={{ width: `${indexShare.toFixed(3)}%` }} /> : null}
            {table.columns.map((column, index) => off.has(index) ? null : (
              <col
                key={column.name}
                style={{ width: `${(shares[index] ?? 0).toFixed(3)}%` }}
              />
            ))}
          </colgroup>
          <thead className={pageHead ? 'capa-pagehead-row' : undefined}>
            <tr>
              {indexShown ? (
                <th
                  scope="col"
                  data-index=""
                  data-pinned=""
                  data-align="right"
                  aria-label={INDEX_LABEL}
                  aria-sort={sort?.column === INDEX_COLUMN ? (sort.dir === 'asc' ? 'ascending' : 'descending') : 'none'}
                >
                  <button type="button" className="capa-th" onClick={() => setSort(nextSort(sort, INDEX_COLUMN))}>
                    <span />
                    {sort?.column === INDEX_COLUMN ? <Icon name={sort.dir === 'asc' ? 'arrow_upward' : 'arrow_downward'} /> : null}
                  </button>
                </th>
              ) : null}
              {table.columns.map((column, index) => {
                if (off.has(index)) return null
                const active = sort?.column === index ? sort.dir : undefined
                return (
                  <th
                    key={column.name}
                    scope="col"
                    data-align={column.align}
                    data-pinned={column.pinned || undefined}
                    style={pinnedLeft(column.pinned)}
                    data-help={column.help || undefined}
                    aria-sort={active === 'asc' ? 'ascending' : active === 'desc' ? 'descending' : 'none'}
                    onPointerEnter={column.help ? (event) => enterHead(event, column.help ?? '') : undefined}
                    onPointerLeave={column.help ? leaveHead : undefined}
                  >
                    <button
                      type="button"
                      className="capa-th"
                      aria-describedby={column.help ? `${screen}_${name}_help_${index}` : undefined}
                      onClick={() => {
                        leaveHead()
                        setSort(nextSort(sort, index))
                      }}
                    >
                      <span>{column.label}</span>
                      {active ? <Icon name={active === 'asc' ? 'arrow_upward' : 'arrow_downward'} /> : null}
                    </button>
                  </th>
                )
              })}
            </tr>
          </thead>
          <tbody>
            {virtual && slice.start > 0 ? (
              <tr aria-hidden="true" style={{ height: slice.start * rowPx }} />
            ) : null}
            {order.slice(slice.start, slice.end).map((rowIndex, offset) => {
              const row = table.rows[rowIndex] ?? []
              const position = slice.start + offset
              return (
                <tr key={rowIndex} {...props.rowMarks?.(rowIndex)} {...rowLinkRow(rowIndex)}>
                  {indexShown ? (
                    <td data-index="" data-pinned="" data-align="right">
                      {indexValues[rowIndex]?.text ?? String(rowIndex)}
                    </td>
                  ) : null}
                  {row.map((cell, index) => {
                    if (off.has(index)) return null
                    const column = table.columns[index]
                    const found = hits.some((item) => item.position === position && item.column === index)
                    const mark = {
                      ...props.cellMarks?.(rowIndex, index),
                      ...(found ? { 'data-match': true, 'data-current': (current?.position === position && current.column === index) || undefined } : {}),
                    }
                    if (index === barIndex && table.bar) {
                      const fill = barFill(cell.value, table.bar.min, table.bar.max)
                      const band = table.bar.bands?.[rowIndex]
                      // 판정 세 구간 띠(부족 · 경고 · 확보 — 옅은 판정색) · 확보 기준 표지(개편 views-32). 경계는 서버가 줄마다 실은 그
                      // 달 판정 경계 — 화면은 자리만 놓는다.
                      const warnAt = band ? barFill(band[0], table.bar.min, table.bar.max) * 100 : null
                      const secureAt = band ? barFill(band[1], table.bar.min, table.bar.max) * 100 : null
                      return (
                        <td key={column?.name ?? index} className="capa-bar-cell" data-tone={table.bar.tone} {...mark}>
                          <span className="capa-bar-line">
                            <span className="capa-bar" aria-hidden="true" data-banded={band ? '' : undefined}>
                              {warnAt !== null && secureAt !== null ? (
                                <>
                                  <span className="capa-bar-band" data-band="shortage" style={{ left: 0, width: `${warnAt.toFixed(2)}%` }} />
                                  <span className="capa-bar-band" data-band="warning" style={{ left: `${warnAt.toFixed(2)}%`, width: `${Math.max(0, secureAt - warnAt).toFixed(2)}%` }} />
                                  <span className="capa-bar-band" data-band="secure" style={{ left: `${secureAt.toFixed(2)}%`, right: 0 }} />
                                </>
                              ) : null}
                              <span className="capa-bar-fill" style={{ width: `${(fill * 100).toFixed(2)}%` }} />
                              {secureAt !== null ? <span className="capa-bar-mark" style={{ left: `${secureAt.toFixed(2)}%` }} /> : null}
                            </span>
                            <span className="capa-bar-text" data-measure={barMeasure}>
                              {cell.text}
                            </span>
                          </span>
                        </td>
                      )
                    }
                    return (
                      <td key={column?.name ?? index} data-align={column?.align} data-pinned={column?.pinned || undefined} style={pinnedLeft(column?.pinned)} {...mark}>
                        {cell.text}
                      </td>
                    )
                  })}
                </tr>
              )
            })}
            {virtual && slice.end < order.length ? (
              <tr aria-hidden="true" style={{ height: (order.length - slice.end) * rowPx }} />
            ) : null}
          </tbody>
        </table>
      </div>
      {/* 칸 머리 풍선 글 — 읽기 도구가 머리 단추 설명으로 읽는다(보이는 풍선은 마우스를 올린 동안만). */}
      {table.columns.map((column, index) =>
        column.help ? (
          <span key={column.name} id={`${screen}_${name}_help_${index}`} hidden>
            {column.help}
          </span>
        ) : null,
      )}
      {headTip ? (
        <span ref={headBubble} className="capa-tip capa-table-head-tip" role="tooltip" data-key={`${screen}_${name}_head_tip`}>
          <Markdown text={headTip.text} />
        </span>
      ) : null}
    </div>
  )
  if (!fullscreenOn) return body
  return (
    <dialog
      ref={dialog}
      className="capa-table-dialog"
      aria-label={full ? `${props.label || name} ${FULL_LABEL}` : undefined}
      // close · cancel 은 React 나무를 따라 바깥 팝업으로 번진다 — 표 전체 화면을 닫은 일이 그 표를 품은 팝업까지 닫지 않게 여기서 멈춘다.
      onCancel={(event) => {
        event.stopPropagation()
        event.preventDefault()
        setFull(false)
      }}
      onClose={(event) => {
        event.stopPropagation()
        if (full) setFull(false)
      }}
    >
      {body}
    </dialog>
  )
}
