// Purpose: HOME 덩이 꼴 — 서버 api/home_view.py 가 싣는 그대로(화면은 그리기만 한다 — 결정 4).
import type { HomeToggleKey } from '../../state/home.ts'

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

export type ViewCard = {
  items: string[]
  label: string
  icon: string
  chips: ChipField | null
  line_class: LineClass | null
  toggles: { items: ToggleItem[]; basis: { label: string; options: string[]; value: string } }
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
