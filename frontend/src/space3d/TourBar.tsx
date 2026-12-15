// Purpose: 3D 칸 왼쪽 아래 순회 띠 — 앞 · n/m · 지금 차례 설비명 · 없음 표지 · 다음 · 끝내기.
// 세 단추에는 풍선을 늘 준다(켜짐은 키 안내, 잠김은 까닭) — 풍선 유무로 단추를 감싼 칸이 바뀌면 잠기는 순간 단추가 새로 서며 초점을 잃는다.
// 칸이 좁으면 설비명만 말줄임으로 줄고, 전체 이름은 그 풍선이 말한다.
// 마우스 누름은 띠 어디서든 초점을 쥐지 않고 칸에 넘긴다(onMousePress) — 잠긴 단추 · 글이 쥐면 걷기 키가 말없이 멎는다. 손가락 누름은 초점으로 풍선을
// 열므로 그대로 둔다.
import { useRef } from 'react'
import { StButton } from '../ui/stlike/stlike.tsx'
import { Tipped } from '../ui/Tip.tsx'
import { SPACE3D_TEXT } from './texts.ts'
import type { TourView } from './tour.ts'

export function TourBar(props: { view: TourView; onStep: (dir: 1 | -1) => void; onEnd: () => void; onMousePress: () => void }) {
  const { view, onStep, onEnd, onMousePress } = props
  const mouseRef = useRef(false)
  const name = view.gone ? SPACE3D_TEXT.tourGone(view.name) : view.name
  return (
    // oxlint-disable-next-line jsx-a11y/no-noninteractive-element-interactions -- 누름 하나를 받는 조작이 아니라 안의 단추 · 글이 초점을 쥐지 않게만 한다
    <div
      className="capa-space3d-tour"
      data-testid="capa-space3d-tour"
      // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 조작 묶음 하나(fieldset 은 글 칸 묶음 꼴이라 쓰지 않음)
      role="group"
      aria-label={SPACE3D_TEXT.tour}
      onPointerDown={(event) => {
        mouseRef.current = event.pointerType !== 'touch'
      }}
      onMouseDown={(event) => {
        if (!mouseRef.current) return
        event.preventDefault()
        onMousePress()
      }}
    >
      <StButton
        testId="capa-space3d-tour-prev"
        disabled={!view.canPrev}
        help={view.canPrev ? SPACE3D_TEXT.tourPrevHelp : SPACE3D_TEXT.tourFirst}
        onClick={() => onStep(-1)}
      >
        {SPACE3D_TEXT.tourPrev}
      </StButton>
      <span className="capa-space3d-tour-at">
        <span className="capa-space3d-tour-count">{SPACE3D_TEXT.tourCount(view.n, view.m)}</span>
        <Tipped className="capa-space3d-tour-name" focusable text={name}>
          <span data-gone={view.gone ? '' : undefined}>{name}</span>
        </Tipped>
        {view.missing.length ? (
          <Tipped className="capa-space3d-tour-missing" focusable text={SPACE3D_TEXT.tourMissingHelp(view.missing)}>
            {SPACE3D_TEXT.tourMissing(view.missing.length)}
          </Tipped>
        ) : null}
      </span>
      <StButton
        testId="capa-space3d-tour-next"
        disabled={!view.canNext}
        help={view.canNext ? SPACE3D_TEXT.tourNextHelp : SPACE3D_TEXT.tourLast}
        onClick={() => onStep(1)}
      >
        {SPACE3D_TEXT.tourNext}
      </StButton>
      <StButton testId="capa-space3d-tour-end" help={SPACE3D_TEXT.tourEndHelp} onClick={onEnd}>
        {SPACE3D_TEXT.tourEnd}
      </StButton>
    </div>
  )
}
