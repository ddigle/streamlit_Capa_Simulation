// Purpose: 조회 조건 패널의 「공정」 값 칸(하나 고름) 팝업 — 지금 render_process_choice 가 여는 st.dialog(공용 공정 판의 single 갈래)와 같은 꼴.
// 껍데기 조건 줄 단추에는 손잡이가 없어(바깥 틀 ConditionPanel), 이 화면이 보이는 동안만 그 단추(`sidebar_process_field`) 누름을 받아
// 팝업을 연다(가정 — 통합 때 껍데기 손잡이로). 판은 산출 결과와 같은 공용 판(calculation_result/ProcessPicker — 모달 · 초점 · 가림막
// 누름은 ui/modal)이고 하나 고름이다: 머리 「N개 공정」 + 찾기, 「전체」 · 「적용」 줄 없음, 다른 타일을 누르면 곧바로 그 공정으로 바꾸고
// 닫힌다 · 지금 공정을 다시 누르면 아무것도 보내지 않는다(닫기는 × · Esc · 가림막). 고른 공정은 원본 값이고 글자만 표시명이다.
// 제약 시뮬레이션과 가용설비 「Static 대비 일정」 탭도 이 부품을 쓴다.
import { useEffect, useState } from 'react'
import { ProcessPicker as ProcessBoard, type PickerTexts } from '../calculation_result/ProcessPicker.tsx'

export const PROCESS_FIELD = '[data-key="sidebar_process_field"]'

/** 지금 process_field — FIELD_LABEL · FIELD_ICON 과 판 글(process_field.html · .js 의 single 갈래 countLabel 「N개 공정」). */
export const SINGLE_PICKER_TEXTS: PickerTexts = {
  title: '공정',
  icon: 'filter_alt',
  search: '찾기',
  search_label: '공정 찾기',
  all: '전체',
  apply: '적용',
  none: '찾는 공정이 없습니다',
  count: '{total}개 공정',
}

/** `whole` 은 공정이 아닌 선택지(「Static 대비 일정」 의 「전체 합계」) — 판 맨 앞 타일이고 공정 수에는 세지 않는다. */
export function ProcessPicker(props: {
  options: [string, string][]
  current: string | null
  onPick: (process: string) => void
  whole?: string | null
}) {
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      const field = (event.target as Element | null)?.closest?.(PROCESS_FIELD)
      if (!field) return
      event.preventDefault()
      setOpen(true)
    }
    document.addEventListener('click', onClick)
    return () => {
      document.removeEventListener('click', onClick)
      setOpen(false)
    }
  }, [])

  if (!open) return null
  const tiles: [string, string][] = props.whole ? [[props.whole, props.whole], ...props.options] : props.options
  const texts = props.whole
    ? { ...SINGLE_PICKER_TEXTS, count: SINGLE_PICKER_TEXTS.count.replace('{total}', String(props.options.length)) }
    : SINGLE_PICKER_TEXTS
  return (
    <ProcessBoard
      mode="single"
      texts={texts}
      options={tiles.map(([value]) => value)}
      labels={tiles.map(([, label]) => label)}
      selected={props.current === null ? [] : [props.current]}
      onApply={(chosen) => {
        const process = chosen[0]
        if (process !== undefined && process !== props.current) props.onPick(process)
      }}
      onClose={() => setOpen(false)}
    />
  )
}
