// Purpose: 개선 화면 사이드바 조건 칸 넷 — 「분류」(여럿 고르기 판 → 「적용」), 「상태」(셋 가운데 하나 — 고르면 곧 적용), 개선 지도 「층」(FAB · 층 하나 — 고르면 곧 옮김),
// 카드 목록 · 개선 보고 「층」(여럿 고르기 판 → 「적용」). 네 칸 모두 껍데기 화면 칸 한 줄(PageConditionRow)이고, 판은 공용 팝업 · 칩 고르기 · 고르기 묶음이다.
// 화면은 SidebarPageCondition 안에 둔다.
import { useState } from 'react'
import { PageConditionRow } from '../shell/Sidebar.tsx'
import { Button } from '../ui/kit/Button.tsx'
import { Dialog } from '../ui/kit/Dialog.tsx'
import { Pills, type PillOption } from '../ui/kit/Pills.tsx'
import { Segmented } from '../ui/kit/Segmented.tsx'
import { NO_CATEGORY } from './query.ts'
import type { ImproveCategory, ImproveFloorRef, ImproveState } from './types.ts'
import './catColors.css'

/** 칸 글 — 화면 글 한 곳(두 화면이 같은 칸을 쓴다). */
export const CONDITION_TEXT = {
  cats: '분류',
  state: '상태',
  all: '전체',
  none: '분류 없음',
  retired: '숨긴 분류',
  many: '{n}개',
  apply: '적용',
  doing: '진행 중',
  done: '완료',
  floor: '층',
  fab: 'FAB',
} as const

/** 「층」 고르기 판의 FAB 칩 값(층 낱말과 겹치지 않는 낱말). */
const FAB_PICK = 'fab'

type StateWord = 'all' | ImproveState

function catValue(cat: number | null): string {
  return cat === null ? NO_CATEGORY : String(cat)
}

/** 분류 칸 값 글 — 모두면 「전체」, 하나면 그 이름, 여럿이면 「n개」. */
export function catsText(value: readonly (number | null)[], categories: readonly ImproveCategory[]): string {
  if (!value.length) return CONDITION_TEXT.all
  if (value.length > 1) return CONDITION_TEXT.many.replace('{n}', String(value.length))
  const [only] = value
  if (only === null || only === undefined) return CONDITION_TEXT.none
  return categories.find((item) => item.id === only)?.name ?? String(only)
}

/** 여럿 고르는 층 칸 값 글 — 모두면 「전체」, 하나면 판의 이름(없으면 낱말), 여럿이면 「n개」. */
export function floorsText(picked: readonly string[], choices: readonly ImproveFloorRef[]): string {
  if (!picked.length) return CONDITION_TEXT.all
  if (picked.length > 1) return CONDITION_TEXT.many.replace('{n}', String(picked.length))
  const only = picked[0] ?? ''
  return choices.find((item) => item.floor === only)?.label ?? only
}

/** 층 고르기 판 — 받은 차례에 고른 층(판 밖이면 끝에 낱말 그대로)을 더한다. */
export function floorsWithPicked(choices: readonly ImproveFloorRef[], picked: readonly string[]): ImproveFloorRef[] {
  const known = new Set(choices.map((item) => item.floor))
  return [...choices, ...picked.filter((floor) => !known.has(floor)).map((floor) => ({ floor, label: floor }))]
}

/** 상태 칸 값 글. */
export function stateText(value: ImproveState | null): string {
  return value === null ? CONDITION_TEXT.all : CONDITION_TEXT[value]
}

/** 고르기 판의 칩 차례(분류 차례 → 「분류 없음」)로 다듬은 값. */
function ordered(picked: ReadonlySet<string>, categories: readonly ImproveCategory[]): (number | null)[] {
  const out: (number | null)[] = categories.filter((item) => picked.has(String(item.id))).map((item) => item.id)
  if (picked.has(NO_CATEGORY)) out.push(null)
  return out
}

export function ImproveCatsField(props: {
  /** 숨김(retired) 분류도 받는다 — 고르기 판에는 숨김 표지(점선 테)와 함께 선다. */
  categories: ImproveCategory[]
  /** [] = 모두. */
  value: (number | null)[]
  onApply: (value: (number | null)[]) => void
  disabled?: boolean
  why?: string | null
}) {
  const { categories, value } = props
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState<ReadonlySet<string>>(() => new Set(value.map(catValue)))
  const sorted = [...categories].sort((a, b) => a.order - b.order)
  const options: PillOption[] = [
    ...sorted.map((item) => ({
        value: String(item.id),
        label: `${item.letter} ${item.name}`,
        mark: <span className="imp-cat-dot" data-cat-color={item.color} />,
        dashed: item.retired || undefined,
        help: item.retired ? CONDITION_TEXT.retired : undefined,
        name: `improve_cat_${item.id}`,
      })),
    { value: NO_CATEGORY, label: CONDITION_TEXT.none, name: `improve_cat_${NO_CATEGORY}` },
  ]
  const next = ordered(draft, sorted)
  const same = next.length === value.length && next.every((cat) => value.includes(cat))
  const apply = () => {
    setOpen(false)
    if (!same) props.onApply(next)
  }
  return (
    <>
      <PageConditionRow
        slug="improve_cats"
        name={CONDITION_TEXT.cats}
        value={catsText(value, categories)}
        icon="category"
        disabled={props.disabled ?? false}
        why={props.why ?? null}
        onOpen={() => {
          setDraft(new Set(value.map(catValue)))
          setOpen(true)
        }}
      />
      <Dialog
        open={open}
        size="sm"
        kind="picker"
        icon="category"
        title={CONDITION_TEXT.cats}
        name="improve_cats_picker"
        onClose={() => setOpen(false)}
        footer={<Button label={CONDITION_TEXT.apply} kind="primary" name="improve_cats_apply" onClick={apply} />}
      >
        <Pills
          label={CONDITION_TEXT.cats}
          name="improve_cats_pills"
          options={options}
          selected={[...draft]}
          onPress={(picked) =>
            setDraft((before) => {
              const after = new Set(before)
              if (after.has(picked)) after.delete(picked)
              else after.add(picked)
              return after
            })
          }
        />
      </Dialog>
    </>
  )
}

export function ImproveStateField(props: {
  value: ImproveState | null
  onApply: (value: ImproveState | null) => void
  disabled?: boolean
  why?: string | null
}) {
  const [open, setOpen] = useState(false)
  const word: StateWord = props.value ?? 'all'
  return (
    <>
      <PageConditionRow
        slug="improve_state"
        name={CONDITION_TEXT.state}
        value={stateText(props.value)}
        icon="flag"
        disabled={props.disabled ?? false}
        why={props.why ?? null}
        onOpen={() => setOpen(true)}
      />
      <Dialog
        open={open}
        size="sm"
        kind="picker"
        icon="flag"
        title={CONDITION_TEXT.state}
        name="improve_state_picker"
        onClose={() => setOpen(false)}
      >
        <Segmented<StateWord>
          label={CONDITION_TEXT.state}
          name="improve_state_pick"
          value={word}
          options={[
            { value: 'all', label: CONDITION_TEXT.all },
            { value: 'doing', label: CONDITION_TEXT.doing },
            { value: 'done', label: CONDITION_TEXT.done },
          ]}
          onChange={(picked) => {
            setOpen(false)
            const next = picked === 'all' ? null : picked
            if (next !== props.value) props.onApply(next)
          }}
        />
      </Dialog>
    </>
  )
}

/** 개선 지도 「층」 — 값 칸은 지금 보는 곳(FAB · 층 이름), 판은 FAB 와 서버가 준 층 칩(R16 이 받는 낱말 전부). 칩을 누르면 판을 닫고 곧 옮긴다. */
export function ImproveFloorField(props: {
  floors: readonly ImproveFloorRef[]
  /** null = FAB. */
  value: string | null
  onPick: (floor: string | null) => void
  disabled?: boolean
}) {
  const [open, setOpen] = useState(false)
  const { value } = props
  const text = value === null ? CONDITION_TEXT.fab : (props.floors.find((item) => item.floor === value)?.label ?? value.replace('-', ' '))
  const options: PillOption[] = [
    { value: FAB_PICK, label: CONDITION_TEXT.fab, name: 'improve_floor_fab' },
    ...props.floors.map((item) => ({ value: item.floor, label: item.label, name: `improve_floor_${item.floor}` })),
  ]
  return (
    <>
      <PageConditionRow
        slug="improve_floor"
        name={CONDITION_TEXT.floor}
        value={text}
        icon="layers"
        disabled={props.disabled ?? false}
        onOpen={() => setOpen(true)}
      />
      <Dialog open={open} size="sm" kind="picker" icon="layers" title={CONDITION_TEXT.floor} name="improve_floor_picker" onClose={() => setOpen(false)}>
        <Pills
          label={CONDITION_TEXT.floor}
          name="improve_floor_pills"
          options={options}
          selected={[value ?? FAB_PICK]}
          onPress={(picked) => {
            setOpen(false)
            const next = picked === FAB_PICK ? null : picked
            if (next !== value) props.onPick(next)
          }}
        />
      </Dialog>
    </>
  )
}

function FloorsWindow(props: { prefix: string; picked: readonly string[]; choices: readonly ImproveFloorRef[]; onApply: (floors: string[]) => void; onClose: () => void }) {
  const [draft, setDraft] = useState<readonly string[]>(props.picked)
  const { prefix } = props
  const same = draft.length === props.picked.length && draft.every((floor) => props.picked.includes(floor))
  const apply = () => {
    props.onApply(props.choices.map((choice) => choice.floor).filter((floor) => draft.includes(floor)))
    props.onClose()
  }
  return (
    <Dialog
      open
      size="sm"
      kind="picker"
      title={CONDITION_TEXT.floor}
      icon="layers"
      onClose={props.onClose}
      name={`${prefix}_floors_window`}
      testId={`${prefix.replaceAll('_', '-')}-floors-window`}
      footer={<Button label={CONDITION_TEXT.apply} kind="primary" disabled={same} name={`${prefix}_floors_apply`} onClick={apply} />}
    >
      <Pills
        label={CONDITION_TEXT.floor}
        name={`${prefix}_floors_pick`}
        options={props.choices.map((choice) => ({ value: choice.floor, label: choice.label, name: choice.floor }))}
        selected={draft}
        onPress={(floor) => setDraft(draft.includes(floor) ? draft.filter((item) => item !== floor) : [...draft, floor])}
      />
    </Dialog>
  )
}

/** 카드 목록 · 개선 보고 「층」 — 값 칸을 누르면 여럿 고르기 판(초안 → 「적용」, 고른 차례가 아니라 판 차례로 돌려준다). prefix 는 화면 접두로 칸 slug · 판 ·
 *  단추 이름이 이것을 쓴다(「improve」 → improve_floors · improve_floors_window · improve-floors-window). choices 는 판 차례 그대로 선다. */
export function ImproveFloorsField(props: {
  prefix: string
  choices: readonly ImproveFloorRef[]
  value: readonly string[]
  onApply: (floors: string[]) => void
  stale?: boolean | undefined
}) {
  const [open, setOpen] = useState(false)
  const choices = floorsWithPicked(props.choices, props.value)
  return (
    <>
      <PageConditionRow
        slug={`${props.prefix}_floors`}
        name={CONDITION_TEXT.floor}
        icon="layers"
        value={floorsText(props.value, choices)}
        stale={props.stale ?? false}
        onOpen={() => setOpen(true)}
      />
      {open ? <FloorsWindow prefix={props.prefix} picked={props.value} choices={choices} onApply={props.onApply} onClose={() => setOpen(false)} /> : null}
    </>
  )
}
