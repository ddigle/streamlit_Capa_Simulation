// Purpose: 사이드바 조회 조건 「공정」 칸(껍데기가 그린 단추)을 누르면 뜨는 공정 고르기 팝업 — 여러 개 따라감 화면(공용 공정 값에 보내고 지움)과 하나 고름 화면이 공용 판(ui/kit/ProcessPicker)을 같은 길로 연다.
// 칸 누름은 이 화면이 보일 때만 받는다(숨은 화면은 <Activity> 가 effect 를 걷는다). 여러 개 따라감의 「적용」 은 이 화면에 없는 공용 값을 남기고 이 화면 공정을 모두
// 켜면 이 화면 몫은 전체이며(shared_process.apply_from_screen), 「전체」 는 모든 화면의 공정 거름을 지운다(shared_process.clear — 머리 칩 판의 「모든 화면에서
// 해제」 와 같다). 하나 고름은 고른 공정을 부르는 쪽이 받는다 — 공용 값에 보낼지는 화면 몫이다.
import { useCallback, useEffect, useState } from 'react'
import { sharedProcessStore, useSharedProcess } from '../state/sharedProcess.ts'
import { ProcessPicker, processOptions } from '../ui/kit/ProcessPicker.tsx'
import { PROCESS_FIELD } from './HeaderChips.tsx'

/** 「공정」 칸을 누른 동안 — 열림과 닫기. */
function useProcessField(): [boolean, () => void] {
  const [open, setOpen] = useState(false)
  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (!(event.target as Element | null)?.closest?.(PROCESS_FIELD)) return
      event.preventDefault()
      setOpen(true)
    }
    document.addEventListener('click', onClick)
    return () => {
      document.removeEventListener('click', onClick)
      setOpen(false)
    }
  }, [])
  return [open, useCallback(() => setOpen(false), [])]
}

/** 「공정」 칸 줄이 싣는 고르기 재료 — 선택지(원본) · 보이는 글자 · 이 화면에 걸린 공정. 잠긴 줄은 판을 열지 않는다. */
export type ProcessFieldRow = { options?: readonly string[]; texts?: readonly string[]; selected?: readonly string[]; disabled?: boolean }

/** 여러 개 따라감 화면의 판. `screen` 은 공용 값의 출처 이름, `whole` 은 판이 일부만 보이는 화면의 전체 공정(표준 목표 — 카드가 고른 공정만 보임). */
export function SharedProcessPicker(props: { row: ProcessFieldRow | null | undefined; screen: string; whole?: readonly string[] | undefined }) {
  const [open, close] = useProcessField()
  const held = useSharedProcess((state) => state.values.length > 0)
  const { row, whole } = props
  if (!open || !row || row.disabled) return null
  const options = row.options ?? []
  const items = processOptions(options, row.texts)
  // 원본 이름만 쓰는 화면(Space)은 글자를 싣지 않는다 — 머리 칩이 쥔 다른 화면의 표시명을 원본으로 덮지 않게.
  const labels = items.some((item) => item.label !== item.value) ? Object.fromEntries(items.map((item) => [item.value, item.label])) : undefined
  return (
    <ProcessPicker
      options={items}
      selected={row.selected ?? []}
      clear={{ kind: 'outer', ready: held, run: () => sharedProcessStore.getState().clear() }}
      wholeIsAll={whole === undefined || whole.every((value) => options.includes(value))}
      onApply={(chosen) => sharedProcessStore.getState().applyFromScreen(chosen, options, props.screen, labels, whole)}
      onClose={close}
    />
  )
}

/** 하나 고름 화면의 판 — `whole` 은 공정이 아닌 선택지(「전체 합계」)로 맨 앞 타일이고 공정 수에는 세지 않는다. */
export function SingleProcessPicker(props: { options: readonly [string, string][]; current: string | null; onPick: (process: string) => void; whole?: string | null }) {
  const [open, close] = useProcessField()
  if (!open) return null
  const items = props.options.map(([value, label]) => ({ value, label }))
  return (
    <ProcessPicker
      mode="single"
      options={props.whole ? [{ value: props.whole, label: props.whole, whole: true }, ...items] : items}
      selected={props.current === null ? [] : [props.current]}
      onApply={([process]) => {
        if (process !== undefined) props.onPick(process)
      }}
      onClose={close}
    />
  )
}
