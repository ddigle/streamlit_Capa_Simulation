// Purpose: 개선 화면 사이드바 조건 칸 둘 — 「분류」(여럿 고르기 판 → 「적용」)와 「상태」(셋 가운데 하나 — 고르면 곧 적용).
// 두 칸 모두 껍데기 화면 칸 한 줄(PageConditionRow)이고, 판은 공용 팝업 · 칩 고르기 · 고르기 묶음이다. 화면은 SidebarPageCondition 안에 둔다.
import { useState } from 'react'
import { PageConditionRow } from '../shell/Sidebar.tsx'
import { Button } from '../ui/kit/Button.tsx'
import { Dialog } from '../ui/kit/Dialog.tsx'
import { Pills, type PillOption } from '../ui/kit/Pills.tsx'
import { Segmented } from '../ui/kit/Segmented.tsx'
import { NO_CATEGORY } from './query.ts'
import type { ImproveCategory, ImproveState } from './types.ts'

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
} as const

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
