// Purpose: 카드 목록 사이드바 조회 조건(UI-LAY-02 — 조회 조건 패널 화면 칸) — 기간(오늘까지 기본 날 수 · 전체 칩) · 층 · 분류 · 상태 · 찾기, 관리자에게만 「숨긴 카드」.
// 칸마다 셸 한 줄 부품(PageConditionRow)을 쓴다 — 층은 값 칸을 누르면 공용 팝업(여럿 고르기 초안 → 「적용」), 찾기는 줄 안 글 칸(Enter 로 적용). 값은 화면 값(메모리)이다.
import { useState } from 'react'
import type { CardsFilter } from '../../improve/query.ts'
import { dayBounds, followRange } from '../../improve/query.ts'
import { ImproveCatsField, ImproveStateField } from '../../improve/Conditions.tsx'
import type { ImproveCategory } from '../../improve/types.ts'
import { PageConditionRow } from '../../shell/Sidebar.tsx'
import { SidebarPageCondition } from '../../shell/slots.tsx'
import { Button } from '../../ui/kit/Button.tsx'
import { Dialog } from '../../ui/kit/Dialog.tsx'
import { Pills } from '../../ui/kit/Pills.tsx'
import { Toggle } from '../../ui/kit/Toggle.tsx'
import { TextInput } from '../../ui/controls.tsx'
import { DateRangeField } from '../../ui/stlike/DateRangeField.tsx'
import type { DayRange } from '../../ui/stlike/dateRange.ts'
import { QUERY_MAX, sameRange } from './filter.ts'
import { floorChoices, floorsText } from './table.ts'
import { FIELD } from './texts.ts'

export type CardsConditionsProps = {
  filter: CardsFilter
  onChange: (filter: CardsFilter) => void
  /** 서버 업무 오늘(meta.today) — 기간 칸 끝 · 칩. */
  today: string
  categories: readonly ImproveCategory[]
  /** 본 답들의 층(낱말 → 이름). */
  floors: ReadonlyMap<string, string>
  /** 관리자 몫(숨긴 카드) — 서버 can.manage. */
  manage: boolean
  stale?: boolean | undefined
}

function FloorsWindow(props: { picked: readonly string[]; floors: ReadonlyMap<string, string>; onApply: (floors: string[]) => void; onClose: () => void }) {
  const [draft, setDraft] = useState<readonly string[]>(props.picked)
  const choices = floorChoices(props.floors, props.picked)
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
      name="improve_floors_window"
      testId="improve-floors-window"
      footer={<Button label={FIELD.apply} kind="primary" disabled={same} name="improve_floors_apply" onClick={apply} />}
    >
      <Pills
        label={FIELD.floors}
        name="improve_floors_pick"
        options={choices.map((choice) => ({ value: choice.floor, label: choice.label, name: choice.floor }))}
        selected={draft}
        onPress={(floor) => setDraft(draft.includes(floor) ? draft.filter((item) => item !== floor) : [...draft, floor])}
      />
    </Dialog>
  )
}

/** 찾기 칸 — 사이드바 줄 안 글 칸 하나(80자). Enter 로 적용하고(글 칸을 감싼 양식의 보내기), 다 지우면 곧바로 푼다. */
function WordsField(props: { words: string; onApply: (words: string) => void; stale: boolean }) {
  const [draft, setDraft] = useState(props.words)
  const [seen, setSeen] = useState(props.words)
  if (props.words !== seen) {
    setSeen(props.words)
    setDraft(props.words)
  }
  const apply = (text: string) => {
    const next = text.trim()
    if (next !== props.words) props.onApply(next)
  }
  return (
    <PageConditionRow
      slug="improve_q"
      name={FIELD.q}
      stale={props.stale}
      field={
        <form
          className="imc-find"
          onSubmit={(event) => {
            event.preventDefault()
            apply(draft)
          }}
        >
          <TextInput
            label={FIELD.q}
            value={draft}
            maxLength={QUERY_MAX}
            dataKey="improve_words_input"
            onChange={(text) => {
              setDraft(text)
              if (text === '') apply('')
            }}
          />
        </form>
      }
    />
  )
}

export function CardsConditions(props: CardsConditionsProps) {
  const { filter, onChange, today } = props
  const stale = props.stale ?? false
  const [floorsOpen, setFloorsOpen] = useState(false)
  const recent = followRange(today)
  const bounds = dayBounds(today)
  const shown: DayRange = filter.all ? { start: null, end: null } : (filter.range ?? recent)
  const applyRange = (range: DayRange) => {
    if (range.start === null || range.end === null) onChange({ ...filter, all: true, range: null })
    else onChange({ ...filter, all: false, range: sameRange(range, recent) ? null : range })
  }
  return (
    <SidebarPageCondition>
      <PageConditionRow
        slug="improve_range"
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
            emptyText={FIELD.all}
            chips={[
              { label: FIELD.chipRecent, group: FIELD.chipRecentGroup, aria: FIELD.chipRecentAria, range: recent, name: 'recent' },
              { label: FIELD.chipAll, range: { start: null, end: null }, name: 'all' },
            ]}
            onApply={applyRange}
            name="improve_range_field"
          />
        }
      />
      <PageConditionRow
        slug="improve_floors"
        name={FIELD.floors}
        icon="layers"
        value={floorsText(filter.floors, props.floors, FIELD.allFloors, FIELD.count)}
        stale={stale}
        onOpen={() => setFloorsOpen(true)}
      />
      <ImproveCatsField categories={[...props.categories]} value={filter.cats} onApply={(cats) => onChange({ ...filter, cats })} />
      <ImproveStateField value={filter.state} onApply={(state) => onChange({ ...filter, state })} />
      <WordsField words={filter.q} stale={stale} onApply={(q) => onChange({ ...filter, q })} />
      {props.manage ? (
        <PageConditionRow
          slug="improve_hidden"
          name={FIELD.hidden}
          field={<Toggle label={FIELD.hidden} checked={filter.hidden} name="improve_hidden_toggle" onChange={(hidden) => onChange({ ...filter, hidden })} />}
        />
      ) : null}
      {floorsOpen ? (
        <FloorsWindow picked={filter.floors} floors={props.floors} onApply={(floors) => onChange({ ...filter, floors })} onClose={() => setFloorsOpen(false)} />
      ) : null}
    </SidebarPageCondition>
  )
}
