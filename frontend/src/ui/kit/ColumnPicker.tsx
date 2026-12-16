// Purpose: 공용 칸 보이기 · 숨기기(규격 K2 · K3 도구 막대) — 여는 단추(숨긴 수 표지)와 그 판(「모두 고르기」 · 색인 줄 · 칸마다 체크, 첫 고정 칸은 켜진 채 잠김) 한 벌. 읽기 표 · Space 층 표 · 편집 표 막대 · 편집 표 「열 n개 숨김」 이 함께 쓴다.
// 판은 창에 고정해 단추 오른쪽 끝 아래(자리가 없으면 위)에 서고, 열면 초점이 판 자체에, 판 끝 Tab 은 판 안에서 돈다. Esc 는 판만 닫고 초점을 단추로
// 돌린다 — 둘레 전체 화면 · 팝업으로 번지지 않는다. 무엇을 숨겼나(기억 자리)는 부르는 쪽이 쥔다.
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent, type RefObject } from 'react'
import { usePopoverDismiss } from '../modal.ts'
import { Tipped } from '../Tip.tsx'
import { Button, type LegacyButtonLook } from './Button.tsx'
import './columnPicker.css'

/** 칸 판에서 첫 고정 칸 줄을 잠근 까닭(grid-23). 편집 그리드 판은 서버 글 표 hideColsLocked 로 같은 글. */
export const FIRST_PINNED_LOCKED = '첫 고정 칸은 줄을 읽는 기준이라 숨기지 않습니다'
/** 지금 st.dataframe 막대 맨 앞 「Show/hide columns」 · 그 판 맨 위 「Select all」 · 색인 줄(Streamlit 「(index)」 — 그대로 둔다). */
export const COLUMN_TEXT = { open: '칸 보이기 · 숨기기', all: '모두 고르기', index: '(index)' } as const
/** 칸 판과 막대 단추 사이 — 지금 판(BaseWeb 팝오버) 잰 틈(아래로 5.1 · 위로 4.8px). */
const PICK_GAP_PX = 5

/** 칸 판 자리 — 창에 고정해(펼침 · 창 · 굴림 상자에 잘리지 않게) 단추 오른쪽 끝에 맞춰 아래에 두고, 아래에 판 높이만큼 자리가
 *  없고 위가 더 넓으면 단추 위로 뒤집는다(지금 판 — 표가 창 아래 끝 가까우면 위로 선다). 굴림 · 창 크기가 바뀌면 다시 잰다.
 *  단추 · 판 ref 를 이 훅이 쥐고 돌려준다. 열 때 자리를 잡은 뒤 판 자체(tabIndex -1)에 초점을 둔다
 *  — 지금 st.dataframe · st.data_editor 칸 보이기 · 숨기기 판(두 앱 장면 pop-build · d7 R2)과 겉이 같은 편집 표 「열 n개 숨김」 판(맞댈 지금 판 없음 —
 *  보드 MB-KEYS 가). 판에서 Tab · Shift+Tab 은 팝오버 손잡이 cycle 이 받는다. */
function usePickMenu(picking: boolean): { pickToggle: RefObject<HTMLButtonElement | null>; pickMenu: RefObject<HTMLFieldSetElement | null> } {
  const pickToggle = useRef<HTMLButtonElement>(null)
  const pickMenu = useRef<HTMLFieldSetElement>(null)
  useLayoutEffect(() => {
    if (!picking) return
    const place = () => {
      const menu = pickMenu.current
      const toggle = pickToggle.current
      if (!menu || !toggle) return
      const anchor = toggle.getBoundingClientRect()
      const box = menu.getBoundingClientRect()
      const below = window.innerHeight - anchor.bottom - PICK_GAP_PX
      const above = anchor.top - PICK_GAP_PX
      const up = box.height > below && above > below
      menu.style.top = `${up ? anchor.top - PICK_GAP_PX - box.height : anchor.bottom + PICK_GAP_PX}px`
      menu.style.left = `${Math.max(0, anchor.right - box.width)}px`
      menu.toggleAttribute('data-up', up)
    }
    place()
    window.addEventListener('scroll', place, true)
    window.addEventListener('resize', place)
    return () => {
      window.removeEventListener('scroll', place, true)
      window.removeEventListener('resize', place)
    }
  }, [picking])
  useEffect(() => {
    if (picking) pickMenu.current?.focus({ preventScroll: true })
  }, [picking])
  return { pickToggle, pickMenu }
}

/** 칸 판 한 줄 — 지금 판처럼 체크 상자(고르면 주 색 바탕에 흰 표지, 일부만 고른 「모두 고르기」 는 가로줄)와 글. 실제 입력은 보이지
 *  않게 두고 키보드 · 읽기 도구가 쓴다. */
function PickRow(props: {
  css: string
  label: string
  checked: boolean
  mixed?: boolean
  onChange: (checked: boolean) => void
  onKeyDown: (event: ReactKeyboardEvent) => void
  /** 켜진 채 잠근 줄(첫 고정 칸 — grid-23)의 까닭 글. 주면 체크가 꺼지지 않고 까닭 풍선이 선다(title 없이 공용 풍선). */
  locked?: string | undefined
}) {
  const mixed = Boolean(props.mixed)
  if (props.locked) {
    return (
      <Tipped text={props.locked} className={`${props.css}-lock`} focusable dataKey="capa-table-pick-lock">
        <PickRowBody {...props} checked locked={undefined} disabled />
      </Tipped>
    )
  }
  return <PickRowBody {...props} mixed={mixed} />
}

function PickRowBody(props: {
  css: string
  label: string
  checked: boolean
  mixed?: boolean | undefined
  onChange: (checked: boolean) => void
  onKeyDown: (event: ReactKeyboardEvent) => void
  locked?: string | undefined
  disabled?: boolean
}) {
  const mixed = Boolean(props.mixed)
  return (
    <label className={`${props.css}-row`} data-locked={props.disabled || undefined}>
      <input
        type="checkbox"
        className={`${props.css}-input`}
        disabled={props.disabled}
        checked={props.checked}
        ref={(box) => {
          if (box) box.indeterminate = mixed
        }}
        onChange={(event) => props.onChange(event.target.checked)}
        onKeyDown={props.onKeyDown}
      />
      <span className={`${props.css}-box`} data-on={props.checked || mixed || undefined} aria-hidden="true">
        {mixed ? (
          <svg viewBox="0 0 8 8">
            <line x1="0.9" y1="4" x2="7.1" y2="4" />
          </svg>
        ) : props.checked ? (
          <svg viewBox="0 0 8 8">
            <polyline points="0.9 4.5 3.1 6.5 7.1 1.6" />
          </svg>
        ) : null}
      </span>
      <span className={`${props.css}-text`}>{props.label}</span>
    </label>
  )
}

export type ColumnItem = { key: string; label: string; shown: boolean; /** 켜진 채 잠근 까닭(첫 고정 칸). */ locked?: string | undefined }

export type ColumnChoice = {
  items: readonly ColumnItem[]
  /** 한 칸을 켜고 끔. */
  onItem: (key: string, shown: boolean) => void
  /** 「모두 고르기」 — 끄면 잠근 칸만 남는다(색인 줄이 있으면 함께). */
  onAll: (shown: boolean) => void
  /** 색인 칸 줄 — 없으면 판에 줄이 없다. */
  index?: { shown: boolean; onChange: (shown: boolean) => void } | undefined
}

/** 여는 단추 겉 — kit: 규격 겉, tool · bar: 표 막대 그림 단추(옛 겉), pick: 작업 줄 글 단추 「열 n개 숨김」(옛 겉). */
export type ColumnPickerLook = 'kit' | Extract<LegacyButtonLook, 'tool' | 'bar' | 'pick'>

export function ColumnPicker(props: ColumnChoice & {
  look?: ColumnPickerLook | undefined
  /** 이름(data-key) 앞머리 — 단추 `<앞머리>` · 판 `<앞머리>_menu`. */
  name?: string | undefined
  /** 단추 글 — 작업 줄 글 단추만(막대 그림 단추는 이름이 풍선). */
  text?: string | undefined
  /** 판 이름 · 막대 단추 이름. */
  label?: string | undefined
  allLabel?: string | undefined
  className?: string | undefined
  /** 판이 열리고 닫힘 — 막대가 열린 동안 표에서 벗어나도 남게. */
  onOpenChange?: ((open: boolean) => void) | undefined
}) {
  const { look = 'kit', items, index, onOpenChange } = props
  const label = props.label ?? COLUMN_TEXT.open
  const css = look === 'kit' ? 'kit-pick' : 'capa-table-pick'
  const [picking, setPickingState] = useState(false)
  const setPicking = useCallback(
    (on: boolean) => {
      setPickingState(on)
      onOpenChange?.(on)
    },
    [onOpenChange],
  )
  const box = useRef<HTMLSpanElement>(null)
  const { pickToggle, pickMenu } = usePickMenu(picking)
  const close = useCallback(() => setPicking(false), [setPicking])
  // 판 끝 Tab 은 돌고(cycle — 지금 st.dataframe 칸 보이기 · 숨기기 판), 판은 늘 하나만 연다.
  usePopoverDismiss(picking, close, box, pickToggle, 'cycle')
  // 편집 표 칸 누름은 pointerdown 을 막아(EditGrid onPointerDown) 브라우저가 mousedown 을 내지 않는다 — 바깥 누름을 pointerdown 으로도 듣는다.
  useEffect(() => {
    if (!picking) return
    const onDown = (event: PointerEvent) => {
      if (box.current && event.target instanceof Node && !box.current.contains(event.target)) close()
    }
    document.addEventListener('pointerdown', onDown, true)
    return () => document.removeEventListener('pointerdown', onDown, true)
  }, [picking, close])
  // 판 안 · 칸 단추의 Esc 는 판만 닫는다 — 기본 동작을 막고 멈춰 전체 화면(대화 상자 cancel) · 둘레 팝업 · 편집 표 키로 번지지 않는다(찾기 칸 Esc 와 같은 길).
  const pickEscape = (event: ReactKeyboardEvent) => {
    if (event.key !== 'Escape' || !picking) return
    event.preventDefault()
    event.stopPropagation()
    setPicking(false)
    pickToggle.current?.focus()
  }
  const hiddenCount = items.filter((item) => !item.shown).length
  const loose = items.filter((item) => !item.locked).length
  const allOn = hiddenCount === 0 && (!index || index.shown)
  const noneOn = hiddenCount === loose && (!index || !index.shown)
  const toggle = {
    buttonRef: pickToggle,
    count: hiddenCount,
    expanded: picking,
    name: props.name,
    onClick: () => setPicking(!picking),
    onKeyDown: pickEscape,
  }
  return (
    <span className={props.className ? `${css} ${props.className}` : css} ref={box}>
      {look === 'pick' ? (
        <Button look="pick" label={props.text ?? label} icon="visibility_off" help={label} {...toggle} />
      ) : look === 'kit' ? (
        <Button label={label} icon="visibility" iconOnly kind="tertiary" {...toggle} />
      ) : (
        <Button look={look} label={label} icon="visibility" iconOnly {...toggle} />
      )}
      {picking ? (
        // 판 자체는 열 때 초점이 서는 자리(tabIndex -1 — 지금 st.dataframe 칸 판)라 그 Esc 도 판만 닫는다(칸 줄 Esc 는 줄이 받음).
        // oxlint-disable-next-line jsx-a11y/no-noninteractive-element-interactions
        <fieldset
          ref={pickMenu}
          className={`${css}-menu`}
          tabIndex={-1}
          aria-label={label}
          data-key={props.name ? `${props.name}_menu` : undefined}
          onKeyDown={(event) => event.target === event.currentTarget && pickEscape(event)}
        >
          <div className={`${css}-list`}>
            <PickRow css={css} label={props.allLabel ?? COLUMN_TEXT.all} checked={allOn} mixed={!allOn && !noneOn} onChange={props.onAll} onKeyDown={pickEscape} />
            <hr className={`${css}-rule`} />
            {index ? <PickRow css={css} label={COLUMN_TEXT.index} checked={index.shown} onChange={index.onChange} onKeyDown={pickEscape} /> : null}
            {items.map((item) => (
              <PickRow key={item.key} css={css} label={item.label} checked={item.shown} locked={item.locked} onChange={(shown) => props.onItem(item.key, shown)} onKeyDown={pickEscape} />
            ))}
          </div>
        </fieldset>
      ) : null}
    </span>
  )
}
