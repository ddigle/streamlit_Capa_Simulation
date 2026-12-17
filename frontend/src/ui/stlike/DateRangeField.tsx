// Purpose: 날짜 칸과 기간 판 — 지금 앱 components/date_panel(값 칸 · 달 넘김 · 일 격자 · 빠른 선택 · 「적용」)과 같은 모습 · 같은 손짓.
// 값 칸을 누르면 판(<dialog> — 맨 위 층이라 사이드바 · 펼침에 잘리지 않는다)이 뜬다. 여닫기와 고르기는 브라우저 안에서 끝나고
// 「적용」 만 고른 값을 넘긴다. 범위는 시작 날 → 끝 날 두 번 누름(먼저 누른 날이 늦으면 둘을 바꿔 잇는다 — 같은 날 두 번은 그
// 하루), 한 날은 한 번 누름이다. 초안이 지금 값과 같거나 끝 날을 아직 고르지 않았으면 「적용」 은 잠긴다. 닫으면(✕ · Esc · 판
// 밖 누름) 초안은 버린다. 키보드: 격자는 한 칸만 Tab 자리 · ←→ 하루 · ↑↓ 한 주 · PageUp/PageDown 한 달 · Shift+PageUp/PageDown
// 한 해 · Home/End 그 달 첫날/끝날, 고른 자리에서 Enter 를 한 번 더 누르면 「적용」. 판정은 dateRange.ts(지금 판 핵심 구획).
// 범위 칸은 화면이 범위를 든 칩(chips)을 줄 수 있다 — 주면 오늘 기준 주 · 달 칩 자리에 그 칩들이 선다(「전체」 · 「비움」 은 그대로).
import { Fragment, useEffect, useId, useRef, useState } from 'react'
import { Help } from '../controls.tsx'
import {
  applyState,
  daySpan,
  dayIndex,
  dayText,
  enterApplies,
  isEmpty,
  monthCells,
  pickRange,
  pickSingle,
  quickDay,
  quickRange,
  shortDay,
  shownRange,
  stepDay,
  valueText,
  viewHasDays,
  viewLabel,
  viewOf,
  within,
  type DateMode,
  type DayDraft,
  type DayRange,
} from './dateRange.ts'
import './dateRange.css'

type Chip = {
  quick: string
  label: string
  length?: number
  aria?: string | undefined
  group?: string | undefined
  /** 화면이 준 칩의 범위(DateChip.range) · 열쇠. */
  given?: DayRange
  key?: string
}

/** 화면이 주는 빠른 선택 칩 — 범위를 들고 온다(날짜 셈은 화면 몫). range 가 {null, null} 이면 비움(「전체」 같은 뜻). */
export type DateChip = { label: string; range: DayRange; aria?: string; group?: string; name?: string }

/** 화면 칩을 주면 서지 않는 오늘 기준 칩(주 · 달). */
const DATED_QUICKS: ReadonlySet<string> = new Set(['ahead', 'back', 'month'])

// 지금 date_panel.html 의 빠른 선택 칩 — 범위 · 한 날 두 벌.
const RANGE_CHIPS: readonly Chip[] = [
  { quick: 'ahead', length: 4, label: '4주', aria: '오늘부터 4주', group: '오늘부터' },
  { quick: 'ahead', length: 12, label: '12주', aria: '오늘부터 12주' },
  { quick: 'ahead', length: 26, label: '26주', aria: '오늘부터 26주' },
  { quick: 'back', length: 4, label: '4주', aria: '오늘까지 4주', group: '오늘까지' },
  { quick: 'back', length: 12, label: '12주', aria: '오늘까지 12주' },
  { quick: 'month', label: '이번 달' },
  { quick: 'all', label: '전체' },
  { quick: 'clear', label: '비움' },
]
const SINGLE_CHIPS: readonly Chip[] = [
  { quick: 'today', label: '오늘' },
  { quick: 'yesterday', label: '어제' },
  { quick: 'month_first', label: '이번 달 1일' },
  { quick: 'next_month_first', label: '다음 달 1일' },
  { quick: 'clear', label: '비움' },
]
const WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'] as const
const STEPS: readonly { step: number; label: string; path: string }[] = [
  { step: -12, label: '이전 해', path: 'M11.5 6 5.5 12l6 6M18.5 6l-6 6 6 6' },
  { step: -1, label: '이전 달', path: 'M14.5 6 8.5 12l6 6' },
  { step: 1, label: '다음 달', path: 'm9.5 6 6 6-6 6' },
  { step: 12, label: '다음 해', path: 'm5.5 6 6 6-6 6M12.5 6l6 6-6 6' },
]
/** 비운 칸의 값 칸 글자(지금 date_panel.EMPTY_TEXT). */
export const EMPTY_DATE_TEXT = '비어 있음'

/** 화면이 준 칩의 범위 — 비움({null, null})은 늘 서고, 그 밖은 양 끝이 min · max 안이고 시작 ≤ 끝일 때만(아니면 잠금). */
function givenRange(range: DayRange, min: string, max: string): DayRange | null {
  if (range.start === null && range.end === null) return { start: null, end: null }
  const low = dayIndex(range.start)
  const high = dayIndex(range.end)
  if (low === null || high === null || low > high || !within(range.start, min, max) || !within(range.end, min, max)) return null
  return { start: range.start, end: range.end }
}

function CalendarMark(props: { className: string }) {
  return (
    <svg className={props.className} viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <rect x="4" y="5.5" width="16" height="14.5" rx="2" />
      <path d="M4 10h16M8.5 3.5v4M15.5 3.5v4" />
    </svg>
  )
}

export function DateRangeField(props: {
  label: string
  mode?: DateMode
  start: string | null
  end: string | null
  min: string
  max: string
  /** 빠른 선택의 「오늘」(서버 업무 오늘 — meta.today). */
  today: string
  onApply: (range: DayRange) => void
  disabled?: boolean
  /** 비울 수 있는 칸(「비움」 칩). */
  clearable?: boolean
  /** 양 끝을 준 칸(「전체」 칩). 지금 date_range_field 는 min · max 를 주면 참. */
  bounded?: boolean
  help?: string | null
  emptyText?: string
  name?: string
  testId?: string
  /** 주면 오늘 기준 주 · 달 칩(「오늘부터 4 · 12 · 26주」 · 「오늘까지 4 · 12주」 · 「이번 달」)을 이 칩들로 갈음한다.
   *  「전체」(bounded) · 「비움」(clearable) 칩은 지금처럼 그 인자가 정한다. 넘기지 않으면 지금 그대로. 범위 칸에서만 선다. */
  chips?: readonly DateChip[]
}) {
  const { label, min, max, today } = props
  const mode: DateMode = props.mode === 'single' ? 'single' : 'range'
  const applied: DayRange = { start: props.start, end: props.end }
  const emptyText = props.emptyText ?? EMPTY_DATE_TEXT
  const bounded = props.bounded ?? true
  const given = mode === 'range' ? props.chips : undefined
  const chips: Chip[] = [
    ...(given ?? []).map((chip) => ({
      quick: 'given',
      label: chip.label,
      aria: chip.aria,
      group: chip.group,
      given: chip.range,
      key: `given:${chip.name ?? chip.label}`,
    })),
    ...(mode === 'single' ? SINGLE_CHIPS : RANGE_CHIPS).filter(
      (chip) =>
        !(chip.quick === 'all' && !bounded) && !(chip.quick === 'clear' && !props.clearable) && !(given && DATED_QUICKS.has(chip.quick)),
    ),
  ]
  const dialog = useRef<HTMLDialogElement>(null)
  const grid = useRef<HTMLFieldSetElement>(null)
  const titleId = useId()

  const homeDay = (): string => {
    const now = dayIndex(today)
    if (applied.start) return applied.start
    if (now === null) return min
    return dayText(Math.min(Math.max(now, dayIndex(min) as number), dayIndex(max) as number))
  }
  const [draft, setDraft] = useState<DayDraft>({ start: applied.start, end: applied.end, anchor: null })
  const [focus, setFocus] = useState<string>(homeDay)
  const [view, setView] = useState<number>(() => viewOf(homeDay()) ?? 0)
  const [pointed, setPointed] = useState<string | null>(null)
  // 「적용」 뒤 서버가 새 값을 보내기 전까지 값 칸이 보일 값(지금 판 state.sent).
  const [sent, setSent] = useState<DayRange | null>(null)
  const signature = [mode, applied.start, applied.end, min, max].join('|')
  const [seen, setSeen] = useState(signature)
  if (seen !== signature) {
    setSeen(signature)
    setSent(null)
  }

  const shownField = sent ?? applied
  const fieldText = valueText(mode, shownField.start, shownField.end)
  const chipRange = (chip: Chip): DayRange | null => {
    if (chip.given) return givenRange(chip.given, min, max)
    return mode === 'single' ? quickDay(chip.quick, today, min, max) : quickRange(chip.quick, chip.length, today, min, max)
  }
  const status = applyState(draft, applied, min, max)

  const focusCell = (day: string) => {
    requestAnimationFrame(() => {
      const target = grid.current?.querySelector<HTMLButtonElement>(`[data-day="${day}"]`)
      if (target && !target.disabled) target.focus()
    })
  }
  const open = () => {
    const element = dialog.current
    if (props.disabled || !element || element.open) return
    const home = homeDay()
    setSent(null)
    setDraft({ start: applied.start, end: applied.end, anchor: null })
    setFocus(home)
    setView(viewOf(home) ?? view)
    setPointed(null)
    element.showModal?.()
    focusCell(home)
  }
  const close = () => dialog.current?.close()
  const apply = () => {
    if (applyState(draft, applied, min, max) !== 'ready') return
    const value = { start: draft.start, end: draft.end }
    setSent(value)
    close()
    props.onApply(value)
  }
  const pick = (day: string) => {
    setDraft(mode === 'single' ? pickSingle(day) : pickRange(draft, day))
    setFocus(day)
    setPointed(null)
  }
  const focusDay = (day: string) => {
    setFocus(day)
    const next = viewOf(day)
    if (next !== null && next !== view) setView(next)
    if (draft.anchor) setPointed(day)
    focusCell(day)
  }

  // 판 밖(뒤 막) 누름 — 초안을 버리고 닫는다. 누름은 <dialog> 자신이 받는다.
  useEffect(() => {
    const element = dialog.current
    if (!element) return undefined
    const outside = (event: MouseEvent) => {
      if (event.target === element) element.close()
    }
    element.addEventListener('click', outside)
    return () => element.removeEventListener('click', outside)
  }, [dialog])

  const shown = shownRange(draft, pointed)
  const low = dayIndex(shown.start)
  const high = dayIndex(shown.end)
  const hasBand = low !== null && high !== null
  const days = monthCells(view)
  let tabDay = viewOf(focus) === view && within(focus, min, max) ? focus : null
  if (!tabDay) tabDay = days.find((day) => day !== null && within(day, min, max)) ?? null
  const waiting = Boolean(draft.anchor)

  return (
    <div className="capa-date-root" lang="ko" data-mode={mode} data-state={status} data-key={props.name} data-testid={props.testId}>
      <div className="capa-date-labelrow">
        <span className={`capa-date-label${props.disabled ? ' is-locked' : ''}`}>{label}</span>
        {props.help ? <Help text={props.help} label={props.help} /> : null}
      </div>
      <button
        type="button"
        className={`capa-date-field${fieldText ? '' : ' is-empty'}`}
        aria-haspopup="dialog"
        aria-label={`${label} ${fieldText || emptyText}`}
        disabled={props.disabled}
        onClick={open}
      >
        <CalendarMark className="capa-date-field-icon" />
        <span className="capa-date-field-text">{fieldText || emptyText}</span>
        <svg className="capa-date-field-mark" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
          <path d="m8 9.5 4-4 4 4M8 14.5l4 4 4-4" />
        </svg>
      </button>
      <dialog
        ref={dialog}
        className="capa-date-dialog"
        aria-labelledby={titleId}
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            // 판만 닫는다 — 팝업 안 칸이어도 그 팝업까지 닫히지 않게 위로 보내지 않는다.
            event.preventDefault()
            event.stopPropagation()
            close()
            return
          }
          if (event.key === 'Tab') {
            // 판 안에서 돈다 — 맨 끝에서 판 밖으로 새지 않게.
            const stops = Array.from(dialog.current?.querySelectorAll<HTMLButtonElement>('button') ?? []).filter(
              (stop) => !stop.disabled && stop.tabIndex >= 0 && stop.offsetParent !== null,
            )
            const edge = event.shiftKey ? stops[0] : stops[stops.length - 1]
            if (edge && document.activeElement === edge) {
              event.preventDefault()
              ;(event.shiftKey ? stops[stops.length - 1] : stops[0])?.focus()
            }
          }
        }}
      >
        <div className="capa-date-sheet">
          <div className="capa-date-title">
            <CalendarMark className="capa-date-title-icon" />
            <span className="capa-date-title-text" id={titleId}>
              {label}
            </span>
            <button type="button" className="capa-date-close" aria-label="닫기" onClick={close}>
              <svg className="capa-date-step-mark" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
                <path d="m6.5 6.5 11 11M17.5 6.5l-11 11" />
              </svg>
            </button>
          </div>
          <div className="capa-date-head">
            {STEPS.slice(0, 2).map((item) => (
              <button
                key={item.step}
                type="button"
                className="capa-date-step"
                aria-label={item.label}
                disabled={!viewHasDays(view + item.step, min, max)}
                onClick={() => setView(view + item.step)}
              >
                <svg className="capa-date-step-mark" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
                  <path d={item.path} />
                </svg>
              </button>
            ))}
            <span className="capa-date-year" aria-live="polite">
              {viewLabel(view)}
            </span>
            {STEPS.slice(2).map((item) => (
              <button
                key={item.step}
                type="button"
                className="capa-date-step"
                aria-label={item.label}
                disabled={!viewHasDays(view + item.step, min, max)}
                onClick={() => setView(view + item.step)}
              >
                <svg className="capa-date-step-mark" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
                  <path d={item.path} />
                </svg>
              </button>
            ))}
          </div>
          <div className="capa-date-weekdays" aria-hidden="true">
            {WEEKDAYS.map((day) => (
              <span key={day}>{day}</span>
            ))}
          </div>
          <fieldset className="capa-date-days" ref={grid} onPointerLeave={() => draft.anchor && pointed && setPointed(null)}>
            <legend className="capa-sr-only">날</legend>
            {days.map((day, slot) => {
              const index = dayIndex(day)
              const openDay = day !== null && within(day, min, max)
              const inBand = hasBand && index !== null && index >= (low as number) && index <= (high as number)
              const classes = [
                'capa-date-day',
                day === null ? 'is-blank' : '',
                inBand ? 'is-band' : '',
                inBand && shown.preview ? 'is-preview' : '',
                hasBand && index === low ? 'is-start' : '',
                hasBand && index === high ? 'is-end' : '',
                day !== null && day === today ? 'is-now' : '',
              ]
                .filter(Boolean)
                .join(' ')
              return (
                <button
                  key={slot}
                  type="button"
                  className={classes}
                  data-day={day ?? ''}
                  disabled={!openDay}
                  tabIndex={day !== null && day === tabDay ? 0 : -1}
                  aria-label={day ? `${Number(day.slice(0, 4))}년 ${Number(day.slice(5, 7))}월 ${Number(day.slice(8, 10))}일` : undefined}
                  aria-pressed={day ? index === low || index === high : undefined}
                  onClick={() => day && openDay && pick(day)}
                  onPointerOver={() => {
                    if (draft.anchor && day && openDay && day !== pointed) setPointed(day)
                  }}
                  onFocus={() => {
                    if (!day || !openDay) return
                    setFocus(day)
                    if (draft.anchor && pointed !== day) setPointed(day)
                  }}
                  onKeyDown={(event) => {
                    if (!day) return
                    if (event.key === 'Enter' && !event.repeat && !event.nativeEvent.isComposing && enterApplies(draft, applied, { day }, min, max)) {
                      // 고른 자리에서 한 번 더 누른 Enter — 단추의 기본 누름(그 날에서 새 범위 시작)을 막고 적용한다.
                      event.preventDefault()
                      apply()
                      return
                    }
                    // Enter · Space 는 단추의 기본 누름(click)이 맡는다.
                    const next = stepDay(day, event.key, event.shiftKey, min, max)
                    if (next === null) return
                    event.preventDefault()
                    focusDay(next)
                  }}
                >
                  {day ? String(Number(day.slice(8, 10))) : ''}
                </button>
              )
            })}
          </fieldset>
          <fieldset className="capa-date-quick" data-mode={mode}>
            <legend className="capa-sr-only">빠른 선택</legend>
            {chips.map((chip) => {
              const range = chipRange(chip)
              const pressed = !waiting && !!range && range.start === draft.start && range.end === draft.end
              return (
                <Fragment key={chip.key ?? `${chip.quick}${chip.length ?? ''}`}>
                  {chip.group ? (
                    <span className="capa-date-quick-name" aria-hidden="true">
                      {chip.group}
                    </span>
                  ) : null}
                  <button
                    type="button"
                    className="capa-date-chip"
                    data-quick={chip.quick}
                    aria-label={chip.aria}
                    aria-pressed={pressed}
                    disabled={range === null}
                    onClick={() => {
                      if (!range) return
                      setDraft({ start: range.start, end: range.end, anchor: null })
                      if (range.start) {
                        setView(viewOf(range.start) ?? view)
                        setFocus(range.start)
                      }
                      setPointed(null)
                    }}
                    onKeyDown={(event) => {
                      if (event.key === 'Enter' && !event.repeat && !event.nativeEvent.isComposing && enterApplies(draft, applied, { range }, min, max)) {
                        event.preventDefault()
                        apply()
                      }
                    }}
                  >
                    {chip.label}
                  </button>
                </Fragment>
              )
            })}
          </fieldset>
          <div className="capa-date-foot">
            <div className="capa-date-draft" aria-live="polite">
              <span className="capa-date-draft-range">
                {waiting ? (
                  <>
                    {shortDay(draft.anchor)} → <span className="capa-date-draft-wait">끝 날</span>
                  </>
                ) : isEmpty(draft) ? (
                  emptyText
                ) : (
                  <>
                    {valueText(mode, draft.start, draft.end)}
                    {mode === 'range' ? <span className="capa-date-draft-count">{daySpan(draft.start, draft.end)}일</span> : null}
                  </>
                )}
              </span>
              <span className="capa-date-draft-now">{status === 'same' ? '' : `지금 ${valueText(mode, applied.start, applied.end) || emptyText}`}</span>
            </div>
            <button type="button" className="capa-date-apply" disabled={status !== 'ready'} onClick={apply}>
              적용
            </button>
          </div>
        </div>
      </dialog>
    </div>
  )
}
