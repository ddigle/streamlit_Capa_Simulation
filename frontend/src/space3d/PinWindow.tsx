// Purpose: 3D 개선 카드 작은 창 — 걷기에서 조준한 · 둘러보기 · 큰 지도에서 누른 핀의 제목 · 상태 · 분류 · 그때 이름 · 날짜 · 전/후 대표 사진과 「자세히」(보기 전용 카드 창)를 데이터 창 자리에 띄운다.
// 자리는 부르는 쪽이 transform 으로 옮긴다(데이터 창과 같은 셈 — panelPlace). 창 안 누름은 칸의 둘러보기 · 마우스 잡기로 번지지 않는다. 대표 사진은 사진 동시
// 상한(loadPhoto) 안에서 받고, 창이 내려가거나 핀이 바뀌면 객체 주소를 놓는다. 상태는 모양(빈 · 찬 동그라미)과 글로, 분류는 색 점과 글자 · 이름으로 함께 싣는다(UI-ACC-03).
import { useEffect, useState, type CSSProperties, type Ref } from 'react'
import { loadPhoto } from '../improve/api.ts'
import { CARD_TEXT, STATE_WORDS } from '../improve/cardText.ts'
import type { ImproveCategory, ImprovePin } from '../improve/types.ts'
import { Button } from '../ui/kit/Button.tsx'
import { SPACE3D_TEXT } from './texts.ts'
import '../improve/catColors.css'
import '../improve/cardWindow.css'

/** 서버 사진 주소(API_PREFIX 를 뺀 꼴) → 객체 주소. 주소가 바뀌거나 내려가면 놓는다(못 받으면 빈 칸). */
function useCover(path: string | null): string | null {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => {
    if (!path) return
    const control = new AbortController()
    let made: string | null = null
    void loadPhoto(path, control.signal).then((got) => {
      if (control.signal.aborted) {
        if (got) URL.revokeObjectURL(got)
        return
      }
      made = got
      setUrl(got)
    })
    return () => {
      control.abort()
      if (made) URL.revokeObjectURL(made)
      setUrl(null)
    }
  }, [path])
  return url
}

function Cover(props: { path: string | null; label: string; side: 'before' | 'after' }) {
  const url = useCover(props.path)
  if (!props.path) return null
  return (
    <figure className="capa-space3d-pin-photo" data-side={props.side}>
      {url ? <img src={url} alt={`${props.label} ${CARD_TEXT.photo}`} /> : <span className="capa-space3d-pin-photo-wait" aria-hidden="true" />}
      <figcaption>{props.label}</figcaption>
    </figure>
  )
}

export function PinWindow(props: {
  pin: ImprovePin
  category: ImproveCategory | null
  /** 어디서 열었나 — aim(걷기 조준) · pick(누름). 탐침 data-via. */
  via: 'aim' | 'pick'
  onDetail: () => void
  onClose: () => void
  style?: CSSProperties | undefined
  ref?: Ref<HTMLElement> | undefined
}) {
  const { pin, category, ref } = props
  const dates = pin.after ? `${pin.before} → ${pin.after}` : `${pin.before} ~`
  return (
    // 창 안 누름(「자세히」 · 닫기)이 칸의 둘러보기 · 마우스 잡기로 번지지 않게 한다.
    <section
      ref={ref}
      className="capa-space3d-pin"
      data-testid="capa-space3d-pin"
      data-pin={pin.no}
      data-via={props.via}
      aria-label={SPACE3D_TEXT.pinWindow}
      style={props.style}
      onPointerDown={(event) => event.stopPropagation()}
    >
      <div className="capa-space3d-pin-head">
        <strong className="capa-space3d-pin-title">{pin.title}</strong>
        <Button label={SPACE3D_TEXT.pinClose} icon="close" iconOnly kind="tertiary" size="sm" name="space3d_pin_close" onClick={props.onClose} />
      </div>
      <div className="capa-space3d-pin-marks">
        <span className="imp-state" data-state={pin.state}>
          <span className="imp-state-shape" aria-hidden="true" />
          {STATE_WORDS[pin.state]}
        </span>
        <span className="imp-cat" data-cat={pin.cat ?? 'none'}>
          <span className="imp-cat-dot" data-cat-color={category?.color} aria-hidden="true" />
          {category ? (
            <>
              <span className="imp-cat-letter">{category.letter}</span>
              <span>{category.name}</span>
            </>
          ) : (
            <span>{CARD_TEXT.noCat}</span>
          )}
        </span>
      </div>
      <dl className="capa-space3d-pin-facts">
        {pin.place ? (
          <div>
            <dt>{CARD_TEXT.place}</dt>
            <dd>{pin.place}</dd>
          </div>
        ) : null}
        <div>
          <dt>{SPACE3D_TEXT.pinDates}</dt>
          <dd>{dates}</dd>
        </div>
      </dl>
      {pin.cover.before || pin.cover.after ? (
        <div className="capa-space3d-pin-photos">
          <Cover path={pin.cover.before} label={SPACE3D_TEXT.pinBefore} side="before" />
          <Cover path={pin.cover.after} label={SPACE3D_TEXT.pinAfter} side="after" />
        </div>
      ) : null}
      <div className="capa-space3d-pin-foot">
        <Button label={SPACE3D_TEXT.pinDetail} kind="secondary" size="sm" name="space3d_pin_detail" testId="capa-space3d-pin-detail" onClick={props.onDetail} />
      </div>
    </section>
  )
}
