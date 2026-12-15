// Purpose: 달 범위 값 칸 — 이름 줄 + 값 칸 「26.11 → 27.12」(날짜 칸 DateRangeField 와 같은 꼴)을 누르면 조회기간과 같은 달 고르기 판이 팝업으로 뜬다.
// 시작 · 끝 달은 늘 한 벌로 고른다 — 고르는 동안은 초안이고 「적용」 만 두 달을 함께 넘긴다(바뀐 범위일 때만 · 시작 ≤ 끝은 판이 지킨다).
// 값 저장(화면 값 · 세션 값)은 부르는 쪽 몫이다. 고를 달이 없거나 잠근 칸은 누를 수 없고 까닭은 풍선으로 보인다(UI-INP-07).
// 키보드: 값 칸 Enter → 판 안 방향키로 달을 옮겨 Enter 두 번이 시작 · 끝, 고른 자리에서 한 번 더 Enter 가 「적용」(UI-INP-03).
import { useState, type ReactNode } from 'react'
import { Help } from '../controls.tsx'
import { Tipped } from '../Tip.tsx'
import './dateRange.css'
import { fromNumber, rangeText, toNumber, type MonthRange } from './monthRange.ts'
import { MonthRangePicker } from './MonthRangePicker.tsx'
import { Dialog } from '../kit/Dialog.tsx'

/** 고를 달이 없는 칸의 값 글(빈 결과 — UI-TXT-04). */
export const NO_MONTH_TEXT = '고를 달 없음'

export function MonthRangeField(props: {
  label: string
  /** 지금 범위(YYYYMM) — 없으면 「고를 달 없음」. 거꾸로 오면 바꿔 읽는다. */
  start: number | null
  end: number | null
  /** 고를 수 있는 달(YYYYMM, 오름차순) — 중간이 비어도 된다. */
  options: readonly number[]
  /** 서버 업무 오늘(meta.today, YYYY-MM-DD) — 빠른 선택 「이번 달부터」 · 이번 달 고리. */
  today: string | null | undefined
  onApply: (start: number, end: number) => void
  disabled?: boolean | undefined
  /** 잠근 까닭(잠긴 동안만 풍선). */
  lockedHelp?: string | null | undefined
  help?: string | null | undefined
  /** 이름 줄 끝 — 「기본값으로」 ↺ 같은 작은 단추 하나. */
  mark?: ReactNode
  name?: string | undefined
}) {
  const [open, setOpen] = useState(false)
  // 「적용」 뒤 서버가 새 값을 보내기 전까지 값 칸이 보일 범위(날짜 칸과 같다).
  const [sent, setSent] = useState<MonthRange | null>(null)
  const signature = [props.start, props.end, ...props.options].join('|')
  const [seen, setSeen] = useState(signature)
  if (seen !== signature) {
    setSeen(signature)
    setSent(null)
  }
  const options = props.options.map(fromNumber)
  const first = options[0]
  const last = options.at(-1)
  const applied: MonthRange | null =
    props.start === null || props.end === null
      ? null
      : { start: fromNumber(Math.min(props.start, props.end)), end: fromNumber(Math.max(props.start, props.end)) }
  const shown = sent ?? applied
  const empty = shown === null || first === undefined || last === undefined
  const locked = Boolean(props.disabled) || empty
  const text = empty ? NO_MONTH_TEXT : rangeText(shown)
  const cell = (
    <button
      type="button"
      className={`capa-date-field${empty ? ' is-empty' : ''}`}
      aria-haspopup="dialog"
      aria-label={`${props.label} ${text}`}
      disabled={locked}
      onClick={() => setOpen(true)}
    >
      <svg className="capa-date-field-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
        <rect x="4" y="5.5" width="16" height="14.5" rx="2" />
        <path d="M4 10h16M8.5 3.5v4M15.5 3.5v4" />
      </svg>
      <span className="capa-date-field-text">{text}</span>
      <svg className="capa-date-field-mark" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
        <path d="m8 9.5 4-4 4 4M8 14.5l4 4 4-4" />
      </svg>
    </button>
  )
  return (
    <div className="capa-date-root" lang="ko" data-key={props.name}>
      <div className="capa-date-labelrow">
        <span className={`capa-date-label${locked ? ' is-locked' : ''}`}>{props.label}</span>
        {props.help ? <Help text={props.help} label={props.help} /> : null}
        {props.mark}
      </div>
      {locked && props.lockedHelp ? (
        <Tipped text={props.lockedHelp} className="capa-month-locked" stretch focusable>
          {cell}
        </Tipped>
      ) : (
        cell
      )}
      {open && !locked ? (
        <Dialog look="stl" size="sm" title={props.label} icon="date_range" open onClose={() => setOpen(false)} name={props.name ? `${props.name}_dialog` : undefined}>
          <MonthRangePicker
            applied={shown}
            minMonth={first}
            maxMonth={last}
            thisMonth={props.today?.slice(0, 7) ?? ''}
            options={options}
            onApply={(range) => {
              setSent(range)
              setOpen(false)
              props.onApply(toNumber(range.start), toNumber(range.end))
            }}
          />
        </Dialog>
      ) : null}
    </div>
  )
}
