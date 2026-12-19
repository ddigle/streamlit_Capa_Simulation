// Purpose: 개선 보고 사이드바 조회 조건(UI-LAY-02 — 조회 조건 패널 화면 칸) — 기간(빠른 칩 「오늘까지 30일」) · 층(답 floor_list 로 여럿 고름) · 분류(개선 화면 공용 분류 칸).
// 칸마다 셸 한 줄 부품(PageConditionRow)이고 층은 카드 목록과 같은 공용 층 칸(답 floor_list 차례)이다. 값은 화면 값(메모리)이다.
import { ImproveCatsField, ImproveFloorsField } from '../../improve/Conditions.tsx'
import { dayBounds, followRange, sameRange } from '../../improve/query.ts'
import type { ImproveCategory, ImproveFloorRef } from '../../improve/types.ts'
import { PageConditionRow } from '../../shell/Sidebar.tsx'
import { SidebarPageCondition } from '../../shell/slots.tsx'
import { DateRangeField } from '../../ui/stlike/DateRangeField.tsx'
import type { DayRange } from '../../ui/stlike/dateRange.ts'
import { FIELD } from './texts.ts'

export type ReportFilter = {
  /** null = 질의에 범위를 싣지 않음 = 서버 기본(오늘까지 기본 날 수). */
  range: DayRange | null
  floors: string[]
  cats: (number | null)[]
}

export const FIRST_FILTER: ReportFilter = { range: null, floors: [], cats: [] }

export function ReportConditions(props: {
  filter: ReportFilter
  onChange: (filter: ReportFilter) => void
  /** 서버 업무 오늘(meta.today) — 기간 칸 끝 · 칩. */
  today: string
  categories: readonly ImproveCategory[]
  floors: readonly ImproveFloorRef[]
  stale?: boolean | undefined
}) {
  const { filter, onChange, today } = props
  const stale = props.stale ?? false
  const recent = followRange(today)
  const bounds = dayBounds(today)
  const shown = filter.range ?? recent
  const applyRange = (range: DayRange) => {
    if (range.start === null || range.end === null) return
    onChange({ ...filter, range: sameRange(range, recent) ? null : range })
  }
  return (
    <SidebarPageCondition>
      <PageConditionRow
        slug="improve_report_range"
        name={FIELD.range}
        stale={stale}
        field={
          <DateRangeField
            label={FIELD.range}
            start={shown.start}
            end={shown.end}
            min={bounds.min}
            max={bounds.max}
            today={today}
            bounded={false}
            clearable={false}
            chips={[{ label: FIELD.chipRecent, group: FIELD.chipRecentGroup, aria: FIELD.chipRecentAria, range: recent, name: 'recent' }]}
            onApply={applyRange}
            name="improve_report_range_field"
          />
        }
      />
      <ImproveFloorsField prefix="improve_report" choices={props.floors} value={filter.floors} stale={stale} onApply={(floors) => onChange({ ...filter, floors })} />
      <ImproveCatsField categories={[...props.categories]} value={filter.cats} onApply={(cats) => onChange({ ...filter, cats })} />
    </SidebarPageCondition>
  )
}
