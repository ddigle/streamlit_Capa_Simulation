// Purpose: HOME 덩이 꼴 — 서버 api/home_view.py 가 싣는 그대로(화면은 그리기만 한다 — 결정 4).
import type { ReactNode } from 'react'
import type { ChartPoint, FigurePayload } from '../../charts/index.ts'
import type { HomeToggleKey, TableView } from '../../state/home.ts'

export const SCREEN = 'home'

export type PageField = {
  slug: 'process_filter' | 'key_process'
  name: string
  status: { text: string } | null
  value: string
  icon: string
  key: string
  disabled: boolean
  help: string | null
  page: true
}

export type Chip = {
  key: string
  text: string
  help: string
  target: [string, string] | null
  painted: boolean
  disabled: boolean
  dashed: boolean
}

export type ChipField = { name: string; status: string | null; outside: boolean; painted: string | null; items: Chip[] }

export type LineItem = { group: string; members: string[]; painted: boolean; disabled: boolean; help: string | null }

export type LineClass = {
  name: string
  columns: number | null
  items: LineItem[]
  stopped: boolean
  options: string[]
  applied: string[]
}

export type ToggleItem = {
  key: HomeToggleKey
  param: string
  label: string
  value: boolean
  disabled: boolean
  help: string | null
}

/** 두 표 제목 줄의 「값 · 차이 · % 차이」(api/home_view.table_views — 개편 views-11). `locked` 면 「차이 · % 차이」 를 잠그고
 *  `help` 가 까닭(지금 GAP 잠김 풍선 글), `stopped` 는 비교 계획을 읽다 멈춘 회차(멈춘 마크 위 단추 줄). */
export type TableViewsBlock = {
  options: { value: TableView; label: string }[]
  lob: TableView
  plan: TableView
  locked: boolean
  help: string | null
  stopped: boolean
}

/** 계획 세부수량 거르기 두 줄(api/home_view.plan_filters — 개편 views-12). 잠김이면 `help` 가 까닭. */
export type FilterItem = { key: 'changed' | 'over'; label: string; value: boolean; disabled: boolean; help: string | null }
export type PlanFiltersBlock = { changed: FilterItem; over: FilterItem & { unit: string; k: number } }

/** B/N Top 5 세운 막대 하나의 키보드 자리(월 그림 왼쪽 위 기준 px) · 이동 정보(customdata 꼬리와 같은 일곱 칸 — api/home_view top5.keys). */
export type Top5Key = { label: string; left: number; top: number; width: number; height: number; link: unknown[] }

export type ViewCard = {
  items: string[]
  label: string
  icon: string
  chips: ChipField | null
  line_class: LineClass | null
  toggles: { items: ToggleItem[]; filters?: PlanFiltersBlock | undefined; basis: { label: string; options: string[]; value: string } }
}

export type BoardLayout = {
  label_width: number
  month_width: number
  title_band: number
  /** 구획 제목 띠의 위 · 아래 안쪽 여백(px — 띠 = 위 + 제목 글줄 + 아래, 보드 답 home-frame 라). 옛 응답은 없음(띠는 구획 사이 · 제목→시트 그대로). */
  band_pad?: [number, number]
  title_line: number
  scrollbar: number
  panel_gap: number
  section_gap: number
  title_sheet_gap: number
  scroll_threshold: number
  /** LOB 판 머리 줄(그림 맨 윗줄 「구분 · 달」) 글 · 높이 · 글 크기 — 판을 내렸을 때 화면이 이 값으로 머리 줄을 위에 다시 세운다(D3-FIT 줄 1). 옛 응답은 없음. */
  head?: { label: string; height: number; font: number }
}

/** 월 그림 올림 귀 — 짓개가 낸 처리기를 HomeBoard 가 그 월 그림(PlotlyFigure onHover · onUnhover)에 넘긴다(겹층 따라 보기). 받은 그림과 다른 덩이를
 *  그린 자리(접은 꼴 짝 — FoldDraw)는 올린 그림 덩이를 둘째 칸으로 함께 넘긴다(점 y 를 그 그림 높이로 읽게). */
export type FigureHover = { onHover: (points: ChartPoint[], figure?: FigurePayload) => void; onUnhover: () => void }

/** 접기 감싸개가 같은 그림 자리에 다른 그림 덩이를 그린다 — 이름 · 누름 · 올림 귀는 받은 그림 그대로(상세 B/N 접은 꼴 10줄 짝). */
export type FoldDraw = (figure: FigurePayload) => ReactNode

/** 「Capa LOB 현황」 판의 화면 자리(HOME 차트 개선 — 갈래 짓개 slotsL0a · slotsL1 · slotsL3 을 slots.mergeSlots 로 이음). 그림 자리
 *  (…Label · …Months)는 있으면 그 그림과 한 감싸개(capa-home-fig)에 든다 — 없으면 판 DOM 은 자리 없는 판과 같다. */
export type BoardSlots = {
  /** 제목 줄 판정 범례 — 있으면 StatusLegend 대신(제목 줄 바로 아래 자식이어야 한다). */
  legend?: ReactNode
  lobLabel?: ReactNode
  lobMonths?: ReactNode
  planMonths?: ReactNode
  keyLabel?: ReactNode
  keyMonths?: ReactNode
  bnLabel?: ReactNode
  bnMonths?: ReactNode
  /** 월 칸 전체 높이 겹층 — capa-home-month-canvas 안 맨 끝. */
  canvas?: ReactNode
  /** 판을 내렸을 때 다시 세우는 달 머리 줄(StuckHead)의 달 칸 strip 안 맨 끝 — 가로 자리는 월 칸을 따라간다. */
  head?: ReactNode
  /** 손잡이 줄(capa-home-scrollbar) 오른쪽 끝. */
  scrollEnd?: ReactNode
  /** 손잡이 줄 끝 자리가 차지하는 폭(px) — 손잡이 길은 그만큼 오른쪽을 비운다(짓개 여럿이면 더함). */
  scrollEndWidth?: number
  /** 주요공정 월 그림 올림 · 떠남 귀(하나만). */
  keyHover?: FigureHover
  /** 상세 B/N 월 그림 올림 · 떠남 귀(하나만). */
  bnHover?: FigureHover
  /** 상세 B/N 접기 — 라벨 · 월 그림을 감싸고, foot 짝을 두 칸 끝에 하나씩 둔다(두 칸 짝 유지). */
  bnFold?: {
    labels: (figure: ReactNode, draw?: FoldDraw) => ReactNode
    months: (figure: ReactNode, draw?: FoldDraw) => ReactNode
    foot?: [ReactNode, ReactNode] | undefined
  }
}

/** 칸 판정 — 서버가 데이터로 정한 값(thresholds.status). 과거 실적 · 연 합계 · 빈 칸은 null. */
export type MarkVerdict = 'secure' | 'warning' | 'shortage'
/** 칸 한 줄(cols 차례) — 달 칸 번호 · 원 공정 이름 · 판정 · 확보율 글(「96%」) · 그림 왼쪽 위 기준 px 상자 · 공정 Capa 상세 이동 정보
 *  일곱 칸(top5.keys 의 link 와 같음 — 이동이 없는 칸은 null). top5 · bn 줄은 끝에 순위가 하나 더 붙는다. */
export type MarkRow = [
  m: number,
  process: string | null,
  verdict: MarkVerdict | null,
  rate: string | null,
  x: number,
  y: number,
  w: number,
  h: number,
  link: unknown[] | null,
  rank?: number,
]
export type MarkBox = { x: number; y: number; w: number; h: number }
/** 서버 새 덩이 home/marks 꼴(api/home_marks.Marks) — 그림마다 칸(lob · top5 · key · bn — 자리는 그 그림 왼쪽 위 기준 px) · 이번 달(축에
 *  없으면 null) · 라벨 칸 「생산계획 LOB」 행 자리(라벨 그림 기준). 줄은 overlay/marks.ts 의 markCells 로 읽는다. */
export type HomeMarks = {
  cols: string[]
  lob: MarkRow[]
  top5: MarkRow[]
  key: MarkRow[]
  bn: MarkRow[]
  now: { m: number; label: string } | null
  lob_label: MarkBox | null
}

export type Sections = {
  lob: string
  plan_detail: string
  key_process: string
  bottleneck: string
  bottleneck_mark: { caption: string; help: string } | null
}

export type Presets = { title: string; applied: string | null; items: { name: string; preview: string }[] }

export type ErrorBlock = { code: string; message: string; mark: string | null; next: string | null; line: string | null }

export type PickerItem = {
  process: string
  label: string
  group: 'shortfall' | 'sufficient' | 'unavailable'
  rate: string | null
  mark: string | null
  tip_on: string
  tip_off: string
}

export type ProcessFilter = {
  title: string
  help: string
  apply_help: string
  options: string[]
  applied: string[]
  included: string[]
  sections: { group: PickerItem['group']; title: string }[]
  no_shortfall: string | null
  items: PickerItem[]
  group_buttons: { group: string; members: string[]; disabled: boolean; help: string | null }[]
  labels: Record<string, string>
}

/** 공정 필터 「적용」 · 「전체」 · 「라인 그룹」 — 고른 공정(선택지 차례)에 지금 포함 목록의 선택지 밖 공정을 그대로 붙인다
 *  (services/process_selection.apply_dialog_selection 과 같은 규칙 — 보이지 않는 공정은 건드리지 않는다). */
export function applyDialogSelection(
  chosen: Iterable<string>,
  options: readonly string[],
  current: readonly string[],
): string[] {
  const picked = new Set(chosen)
  const known = new Set(options)
  const hidden = [...new Set(current)].filter((process) => !known.has(process))
  return [...options.filter((process) => picked.has(process)), ...hidden]
}
