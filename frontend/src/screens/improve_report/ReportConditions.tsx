// Purpose: 개선 보고 사이드바 조회 조건(UI-LAY-02 — 조회 조건 패널 화면 칸) — 기간(빠른 칩 「오늘까지 30일」) · 층(답 floor_list 로 여럿 고름) · 분류(개선 화면 공용 분류 칸).
// 칸마다 셸 한 줄 부품(PageConditionRow)이고 층은 값 칸을 누르면 공용 팝업(여럿 고르기 초안 → 「적용」)이다. 값은 화면 값(메모리)이다.
import { useState } from 'react'
import { ImproveCatsField } from '../../improve/Conditions.tsx'
import { dayBounds, followRange } from '../../improve/query.ts'
import type { ImproveCategory, ImproveFloorRef } from '../../improve/types.ts'
import { PageConditionRow } from '../../shell/Sidebar.tsx'
import { SidebarPageCondition } from '../../shell/slots.tsx'
import { Button } from '../../ui/kit/Button.tsx'
import { Dialog } from '../../ui/kit/Dialog.tsx'
import { Pills } from '../../ui/kit/Pills.tsx'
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

/** 같은 범위인가(양 끝). */
export function sameRange(a: DayRange, b: DayRange): boolean {
  return a.start === b.start && a.end === b.end
}

/** 층 고르기 판 — 답 floor_list 차례에 고른 층(목록 밖이면 끝에 낱말 그대로)을 더한다. */
export function floorChoices(list: readonly ImproveFloorRef[], picked: readonly string[]): ImproveFloorRef[] {
  const known = new Set(list.map((item) => item.floor))
  return [...list, ...picked.filter((floor) => !known.has(floor)).map((floor) => ({ floor, label: floor }))]
}

/** 층 칸 값 글 — 모두면 「전체」, 하나면 그 이름, 여럿이면 「n개」. */
export function floorsText(picked: readonly string[], list: readonly ImproveFloorRef[]): string {
  if (!picked.length) return FIELD.allFloors
  if (picked.length > 1) return FIELD.count(picked.length)
  const only = picked[0] ?? ''
  return list.find((item) => item.floor === only)?.label ?? only
}

function ReportFloorsWindow(props: { picked: readonly string[]; list: readonly ImproveFloorRef[]; onApply: (floors: string[]) => void; onClose: () => void }) {
  const [draft, setDraft] = useState<readonly string[]>(props.picked)
  const choices = floorChoices(props.list, props.picked)
  const same = draft.length === props.picked.length && draft.every((floor) => props.picked.includes(floor))
  const apply = () => {
    props.onApply(choices.map((choice) => choice.floor).filter((floor) => draft.includes(floor)))
    props.onClose()
  }
  return (
    <Dialog
      open
      size="sm"
      kind="picker"
      title={FIELD.floors}
      icon="layers"
      onClose={props.onClose}
      name="improve_report_floors_window"
      testId="improve-report-floors-window"
      footer={<Button label={FIELD.apply} kind="primary" disabled={same} name="improve_report_floors_apply" onClick={apply} />}
    >
      <Pills
        label={FIELD.floors}
        name="improve_report_floors_pick"
        options={choices.map((choice) => ({ value: choice.floor, label: choice.label, name: choice.floor }))}
        selected={draft}
        onPress={(floor) => setDraft(draft.includes(floor) ? draft.filter((item) => item !== floor) : [...draft, floor])}
      />
    </Dialog>
  )
}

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
  const [floorsOpen, setFloorsOpen] = useState(false)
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
      <PageConditionRow
        slug="improve_report_floors"
        name={FIELD.floors}
        icon="layers"
        value={floorsText(filter.floors, props.floors)}
        stale={stale}
        onOpen={() => setFloorsOpen(true)}
      />
      <ImproveCatsField categories={[...props.categories]} value={filter.cats} onApply={(cats) => onChange({ ...filter, cats })} />
      {floorsOpen ? (
        <ReportFloorsWindow picked={filter.floors} list={props.floors} onApply={(floors) => onChange({ ...filter, floors })} onClose={() => setFloorsOpen(false)} />
      ) : null}
    </SidebarPageCondition>
  )
}
