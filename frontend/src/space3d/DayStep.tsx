// Purpose: 3D 칸 발치의 기준일 칸 — 전날 · 날짜 칸(공용 날짜 판) · 다음 날 · 오늘로 기준일을 넘기고, 필요 단축이면 「오늘 고정」 값 칸 하나로 잠긴다.
// 키는 여기서 받지 않는다(`[` `]` 는 3D 칸이 받음). 단추는 잠겨도 초점 · 풍선을 잃지 않는 공용 소프트 잠금이라 help 를 늘 준다. 좁은 칸은 「오늘」
// 단추를 걷는다 — 날짜 판의 빠른 선택 「오늘」 이 같은 일이다(UI-ACC-02).
import { useRef } from 'react'
import { DateRangeField } from '../ui/stlike/DateRangeField.tsx'
import { StButton } from '../ui/stlike/stlike.tsx'
import { Tipped } from '../ui/Tip.tsx'
import type { FloorDays } from './day.ts'
import { SPACE3D_TEXT } from './texts.ts'

/** 하루 넘김 단추의 얼굴 — 꺾쇠는 보이는 글자, 이름은 화면 읽기 글이다. */
function StepFace(props: { mark: string; name: string }) {
  return (
    <>
      <span aria-hidden="true">{props.mark}</span>
      <span className="capa-sr-only">{props.name}</span>
    </>
  )
}

export function DayStep(props: {
  days: FloorDays
  /** 보이는 날 — 넘긴 날이 있으면 그 날, 아니면 서버가 답한 날. */
  shown: string
  /** 고른 날의 답을 기다리는 중. */
  waiting: boolean
  narrow: boolean
  onMove: (delta: 1 | -1) => void
  onPick: (day: string) => void
  onToday: () => void
}) {
  const { days, shown } = props
  const groupRef = useRef<HTMLSpanElement>(null)
  if (days.pinned !== null) {
    return (
      <Tipped text={days.pinned} focusable className="capa-space3d-day is-pinned">
        <span data-testid="capa-space3d-day-pinned">{SPACE3D_TEXT.pinned(shown)}</span>
      </Tipped>
    )
  }
  const first = shown <= days.min
  const last = shown >= days.max
  const now = shown === days.today
  return (
    <span
      ref={groupRef}
      className="capa-space3d-day"
      // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 줄 안에 서는 단추 · 날짜 칸 묶음(안의 날짜 판이 제 fieldset 을 갖는다)
      role="group"
      aria-label={SPACE3D_TEXT.day}
      aria-busy={props.waiting || undefined}
      data-testid="capa-space3d-day"
    >
      <span className="capa-space3d-day-step">
        <StButton testId="capa-space3d-day-prev" help={first ? SPACE3D_TEXT.dayFirst : SPACE3D_TEXT.dayPrevHelp} disabled={first} onClick={() => props.onMove(-1)}>
          <StepFace mark="‹" name={SPACE3D_TEXT.dayPrev} />
        </StButton>
      </span>
      <DateRangeField
        mode="single"
        label={SPACE3D_TEXT.day}
        start={shown}
        end={shown}
        min={days.min}
        max={days.max}
        today={days.today}
        onApply={(range) => {
          if (range.start) props.onPick(range.start)
        }}
        testId="capa-space3d-day-field"
      />
      <span className="capa-space3d-day-step">
        <StButton testId="capa-space3d-day-next" help={last ? SPACE3D_TEXT.dayLast : SPACE3D_TEXT.dayNextHelp} disabled={last} onClick={() => props.onMove(1)}>
          <StepFace mark="›" name={SPACE3D_TEXT.dayNext} />
        </StButton>
      </span>
      {props.narrow ? null : (
        <StButton
          testId="capa-space3d-day-today"
          help={now ? SPACE3D_TEXT.isToday : SPACE3D_TEXT.todayHelp}
          disabled={now}
          onClick={() => {
            // 누르면 이 단추가 잠긴다 — 초점을 먼저 날짜 칸으로 옮긴다(도면 페이더 「오늘」 과 같음). 마우스로 누른 것은 3D 칸이 이어 제게로 돌린다.
            groupRef.current?.querySelector<HTMLElement>('.capa-date-field')?.focus()
            props.onToday()
          }}
        >
          {SPACE3D_TEXT.today}
        </StButton>
      )}
    </span>
  )
}
