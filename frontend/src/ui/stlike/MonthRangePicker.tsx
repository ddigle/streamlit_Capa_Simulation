// Purpose: 달 고르기 판(조회기간 팝업 · 조건 칸의 달 값 칸) — 연도 넘김 · 열두 달 격자 · 빠른 선택 · 「적용」(지금 month_range.js 와 같은 모습 · 같은 손짓).
// 고르는 동안은 초안이라 밖으로 나가지 않고, 「적용」 만 고른 범위를 넘긴다. 초안이 지금 기간과 같거나
// 끝 달을 아직 고르지 않았으면 「적용」 이 잠긴다(설명 글 대신 단추 상태와 「지금 …」 줄이 말한다).
import { useMemo, useRef, useState } from 'react'
import {
  applyState,
  monthIndex,
  monthText,
  pickMonth,
  pickedMonths,
  quickRange,
  shortMonth,
  shownRange,
  snapRange,
  stepOpen,
  within,
  yearHasMonths,
  yearOf,
  type MonthDraft,
  type MonthRange,
} from './monthRange.ts'
import './monthRange.css'

type Quick = { kind: 'this' | 'last' | 'all'; length: number | null; label: string; aria?: string }

const QUICK: readonly Quick[] = [
  { kind: 'this', length: 6, label: '6개월', aria: '이번 달부터 6개월' },
  { kind: 'this', length: 12, label: '12개월', aria: '이번 달부터 12개월' },
  { kind: 'this', length: 24, label: '24개월', aria: '이번 달부터 24개월' },
  { kind: 'last', length: 6, label: '지난달부터 6개월' },
  { kind: 'all', length: null, label: '전체' },
]

export function MonthRangePicker(props: {
  applied: MonthRange
  minMonth: string
  maxMonth: string
  thisMonth: string
  /** 고를 수 있는 달(오름차순) — 중간에 빠진 달이 있는 칸만 준다. 빠진 달은 잠기고, 빠른 선택의 끝은 안쪽의 가까운 달로 당긴다. */
  options?: readonly string[] | undefined
  onApply: (range: MonthRange) => void
}) {
  const { applied, minMonth, maxMonth, thisMonth, options } = props
  const isOpen = (month: string) => within(month, minMonth, maxMonth) && (options === undefined || options.includes(month))
  const [draft, setDraft] = useState<MonthDraft>({ start: applied.start, end: applied.end, anchor: null })
  const [view, setView] = useState<number>(yearOf(applied.start) ?? yearOf(minMonth) ?? 2026)
  const [focus, setFocus] = useState<string>(applied.start)
  const [pointed, setPointed] = useState<string | null>(null)
  const grid = useRef<HTMLFieldSetElement>(null)

  const shown = shownRange(draft, pointed)
  const low = monthIndex(shown.start) ?? 0
  const high = monthIndex(shown.end) ?? 0
  const status = applyState(draft, applied, minMonth, maxMonth)
  const months = useMemo(() => Array.from({ length: 12 }, (_, index) => monthText(view * 12 + index)), [view])
  let tabMonth = yearOf(focus) === view && isOpen(focus) ? focus : null
  if (!tabMonth) tabMonth = months.find(isOpen) ?? null

  const apply = () => {
    if (applyState(draft, applied, minMonth, maxMonth) === 'ready') props.onApply({ start: draft.start, end: draft.end })
  }
  const pick = (month: string) => {
    setDraft(pickMonth(draft, month))
    setFocus(month)
    setPointed(null)
  }
  const focusMonth = (month: string) => {
    setFocus(month)
    const year = yearOf(month)
    if (year !== null && year !== view) setView(year)
    if (draft.anchor) setPointed(month)
    requestAnimationFrame(() => {
      grid.current?.querySelector<HTMLButtonElement>(`[data-month-text="${month}"]`)?.focus()
    })
  }
  const enterApplies = (target: { month?: string; range?: MonthRange | null }) => {
    if (status !== 'ready') return false
    if (target.month) return target.month === draft.start || target.month === draft.end
    return Boolean(target.range) && target.range?.start === draft.start && target.range.end === draft.end
  }

  return (
    <div className="capa-month-root" lang="ko" data-state={status} data-testid="month-range">
      <div className="capa-month-head">
        <button
          type="button"
          className="capa-month-step"
          aria-label="이전 해"
          disabled={!yearHasMonths(view - 1, minMonth, maxMonth)}
          onClick={() => setView(view - 1)}
        >
          <svg className="capa-month-step-mark" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
            <path d="M14.5 6 8.5 12l6 6" />
          </svg>
        </button>
        <span className="capa-month-year" aria-live="polite">
          {view}년
        </span>
        <button
          type="button"
          className="capa-month-step"
          aria-label="다음 해"
          disabled={!yearHasMonths(view + 1, minMonth, maxMonth)}
          onClick={() => setView(view + 1)}
        >
          <svg className="capa-month-step-mark" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
            <path d="m9.5 6 6 6-6 6" />
          </svg>
        </button>
      </div>
      <fieldset className="capa-month-grid" ref={grid} onPointerLeave={() => draft.anchor && setPointed(null)}>
        <legend className="capa-sr-only">달</legend>
        {months.map((month, index) => {
          const at = monthIndex(month) ?? 0
          const open = isOpen(month)
          const classes = [
            'capa-month-cell',
            at >= low && at <= high ? 'is-band' : '',
            shown.preview && at >= low && at <= high ? 'is-preview' : '',
            at === low ? 'is-start' : '',
            at === high ? 'is-end' : '',
            month === thisMonth ? 'is-now' : '',
          ]
            .filter(Boolean)
            .join(' ')
          return (
            <button
              key={month}
              type="button"
              className={classes}
              data-month-text={month}
              disabled={!open}
              tabIndex={month === tabMonth ? 0 : -1}
              aria-label={`${view}년 ${index + 1}월`}
              aria-pressed={at === low || at === high}
              onClick={() => pick(month)}
              onPointerOver={() => {
                if (draft.anchor && open && month !== pointed) setPointed(month)
              }}
              onFocus={() => {
                setFocus(month)
                if (draft.anchor && pointed !== month) setPointed(month)
              }}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.repeat && !event.nativeEvent.isComposing && enterApplies({ month })) {
                  event.preventDefault()
                  apply()
                  return
                }
                const next = stepOpen(month, event.key, minMonth, maxMonth, options)
                if (next === null) return
                event.preventDefault()
                focusMonth(next)
              }}
            >
              {index + 1}월
            </button>
          )
        })}
      </fieldset>
      <fieldset className="capa-month-quick">
        <legend className="capa-sr-only">빠른 선택</legend>
        <span className="capa-month-quick-name" aria-hidden="true">
          이번 달부터
        </span>
        {QUICK.map((quick) => {
          const whole = quickRange(quick.kind, quick.length, thisMonth, minMonth, maxMonth)
          const range = whole && snapRange(whole, options)
          const pressed = !draft.anchor && !!range && range.start === draft.start && range.end === draft.end
          return (
            <button
              key={quick.label}
              type="button"
              className="capa-month-chip"
              aria-label={quick.aria}
              aria-pressed={pressed}
              disabled={range === null}
              onClick={() => {
                if (!range) return
                setDraft({ start: range.start, end: range.end, anchor: null })
                setView(yearOf(range.start) ?? view)
                setFocus(range.start)
                setPointed(null)
              }}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.repeat && enterApplies({ range })) {
                  event.preventDefault()
                  apply()
                }
              }}
            >
              {quick.label}
            </button>
          )
        })}
      </fieldset>
      <div className="capa-month-foot">
        <div className="capa-month-draft" aria-live="polite">
          <span className="capa-month-draft-range">
            {draft.anchor ? (
              <>
                {shortMonth(draft.anchor)} → <span className="capa-month-draft-wait">끝 달</span>
              </>
            ) : (
              <>
                {shortMonth(draft.start)} → {shortMonth(draft.end)}
                <span className="capa-month-draft-count">{pickedMonths(draft, options)}개월</span>
              </>
            )}
          </span>
          <span className="capa-month-draft-now">
            {status === 'same' ? '' : `지금 ${shortMonth(applied.start)} → ${shortMonth(applied.end)}`}
          </span>
        </div>
        <button type="button" className="capa-month-apply" disabled={status !== 'ready'} onClick={apply}>
          적용
        </button>
      </div>
    </div>
  )
}
