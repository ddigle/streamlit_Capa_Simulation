// Purpose: 설비 마스터 두 칸 틀 — 지금 side_panel.split_frame(MASTER_SIDE)의 꼴.
// 테두리 하나의 편집기 영역 안 왼쪽 표 · 오른쪽 칸. 오른쪽
// 칸 맨 앞에 칸막이(끌어 폭 바꾸기 · ← → · 칸 머리 접기 단추 — 폭 · 접힘은 이 브라우저 저장소에 기억), 그 뒤 「호기 상세 · 새
// 호기 · 저장 전 변경 · 저장 이력」 고르기, 그 뒤 본문(창 높이 안에서 스크롤 · 붙어 있음). 처음 폭은 옛 7:3 의 오른쪽(30% −
// 28px)이고 360px · 40% 와 760px · 60% 사이로 잡는다(지금 SIDE_MIN · SIDE_MAX).
import { useCallback, useRef, useState, useSyncExternalStore, type ReactNode } from 'react'
import { Segmented } from '../../ui/stlike/stlike.tsx'
import type { SideName } from './masterTypes.ts'

const STORE = 'capa-equipment-side-react-v1'
const MIN_PX = 360
const MIN_SHARE = 0.4
const MAX_PX = 760
const MAX_SHARE = 0.6

type Held = { width: number | null; folded: boolean }

function readHeld(): Held {
  try {
    const raw = window.localStorage.getItem(STORE)
    const value = raw ? (JSON.parse(raw) as Partial<Held>) : {}
    return { width: typeof value.width === 'number' ? value.width : null, folded: value.folded === true }
  } catch {
    return { width: null, folded: false }
  }
}

function writeHeld(held: Held): void {
  try {
    window.localStorage.setItem(STORE, JSON.stringify(held))
  } catch {
    // 막힌 저장소 — 이 문서 동안만 남는다.
  }
}

/** 두 칸이 쌓이는 좁은 창(master.css @media (max-width: 640px) — 지금 side_panel SIDE_STACK_MAX_PX, 개편 master-stack-width (가)) — 접힘은
 *  넓은 창에서만(지금 side_panel 좁은 창은 펼친 꼴). */
export const STACK_MEDIA = '(max-width: 640px)'

function useStacked(): boolean {
  const subscribe = useCallback((listener: () => void) => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return () => {}
    const list = window.matchMedia(STACK_MEDIA)
    list.addEventListener('change', listener)
    return () => list.removeEventListener('change', listener)
  }, [])
  return useSyncExternalStore(
    subscribe,
    () => typeof window !== 'undefined' && typeof window.matchMedia === 'function' && window.matchMedia(STACK_MEDIA).matches,
    () => false,
  )
}

export function clampSide(width: number, frame: number): number {
  const low = Math.min(MIN_PX, frame * MIN_SHARE)
  const high = Math.min(MAX_PX, frame * MAX_SHARE)
  return Math.round(Math.min(Math.max(width, low), Math.max(low, high)))
}

export function MasterFrame(props: {
  left: ReactNode
  sides: readonly SideName[]
  side: SideName
  onSide: (side: SideName) => void
  folded: boolean
  onFold: (folded: boolean) => void
  children: ReactNode
}) {
  const frame = useRef<HTMLDivElement>(null)
  const [width, setWidthState] = useState<number | null>(() => readHeld().width)
  const widthRef = useRef(width)
  const setWidth = (value: number | null) => {
    widthRef.current = value
    setWidthState(value)
  }
  const box = () => frame.current?.getBoundingClientRect().width ?? 1200
  const current = () => widthRef.current ?? box() * 0.3 - 28

  const startDrag = (event: React.PointerEvent<HTMLButtonElement>) => {
    const rect = frame.current?.getBoundingClientRect()
    if (!rect) return
    event.currentTarget.setPointerCapture(event.pointerId)
    const onMove = (moveEvent: PointerEvent) => setWidth(clampSide(rect.right - moveEvent.clientX, rect.width))
    const onUp = () => {
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('pointerup', onUp)
      writeHeld({ width: widthRef.current, folded: props.folded })
    }
    window.addEventListener('pointermove', onMove)
    window.addEventListener('pointerup', onUp)
  }
  const style = width !== null ? { ['--eqm-side-w' as string]: `${width}px` } : undefined
  // 넓은 창에서 접어 둔 채(기억한 값) 좁은 창으로 오면 펼친 꼴로 그린다 — 좁은 창에는 펴기 단추가 없어 막히지 않게(지금 side_panel).
  const stacked = useStacked()
  const folded = props.folded && !stacked
  return (
    <div className="eqm-frame" ref={frame} data-key="equipment_master_frame" data-folded={folded || undefined} style={style}>
      <div className="eqm-left" data-key="equipment_master_left">
        {props.left}
      </div>
      <div className="eqm-right" data-key="equipment_master_right">
        <div className="eqm-splitter" data-key="equipment_master_side_splitter">
          <button
            type="button"
            className="eqm-grip"
            aria-label="칸막이 — 끌거나 ← → 로 폭 바꾸기"
            onPointerDown={startDrag}
            onKeyDown={(event) => {
              const step = event.key === 'ArrowLeft' ? 24 : event.key === 'ArrowRight' ? -24 : 0
              if (!step) return
              event.preventDefault()
              const next = clampSide(current() + step, box())
              setWidth(next)
              writeHeld({ width: next, folded: props.folded })
            }}
          />
        </div>
        <div className="eqm-side-top">
          {!folded ? (
            <Segmented label="오른쪽 칸" labelHidden options={props.sides} value={props.side} onChange={props.onSide} name="equipment_master_side_v1" compact />
          ) : null}
          {/* 지금 side_panel splitter.js — 편 동안 「›」 접기 단추(28×28), 접힌 동안 영역 오른쪽 위에 뜬 「<지금 칸 이름>」 펴기 단추(ess-rail). */}
          <button
            type="button"
            className={folded ? 'eqm-fold eqm-rail' : 'eqm-fold'}
            title={folded ? '오른쪽 칸 펼치기' : '오른쪽 칸 접기'}
            aria-label={folded ? `오른쪽 칸 펼치기 — ${props.side}` : '오른쪽 칸 접기'}
            aria-expanded={!folded}
            onClick={() => {
              props.onFold(!props.folded)
              writeHeld({ width: widthRef.current, folded: !props.folded })
            }}
          >
            {folded ? <span className="eqm-rail-label">{props.side}</span> : '›'}
          </button>
        </div>
        {!folded ? (
          // 글자 언어 — 호기 상세 · 새 호기 · 저장 전 변경은 지금 표 부품 오른쪽 칸(grid.js emg-side — 뿌리 lang="ko"), 저장 이력은 Streamlit
          // 위젯(문서 언어 en)이다.
          <div className="eqm-side-body" lang={props.side === '저장 이력' ? undefined : 'ko'} data-key="equipment_master_side_body">
            {props.children}
          </div>
        ) : null}
      </div>
    </div>
  )
}

export function initialFold(): boolean {
  return readHeld().folded
}
