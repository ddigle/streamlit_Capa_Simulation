// Purpose: HOME 덩이 꼴 — 서버 api/home_view.py 가 싣는 그대로(화면은 그리기만 한다 — 결정 4).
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
  title_line: number
  scrollbar: number
  panel_gap: number
  section_gap: number
  title_sheet_gap: number
  scroll_threshold: number
  /** LOB 판 머리 줄(그림 맨 윗줄 「구분 · 달」) 글 · 높이 · 글 크기 — 판을 내렸을 때 화면이 이 값으로 머리 줄을 위에 다시 세운다(D3-FIT 줄 1). 옛 응답은 없음. */
  head?: { label: string; height: number; font: number }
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

/** 팝업 「선택 공정 적용」 · 「라인 그룹」 — 고른 공정(선택지 차례)에 지금 포함 목록의 선택지 밖 공정을 그대로 붙인다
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
