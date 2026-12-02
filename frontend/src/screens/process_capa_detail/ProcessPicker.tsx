// Purpose: 조회 조건 패널의 「공정」 값 칸(하나 고름) 팝업 — 껍데기 조건 줄 단추에는 손잡이가 없어(바깥 틀 ConditionPanel), 이 화면이 보이는 동안만 그 단추(`sidebar_process_field`) 누름을 받아 이 화면의 팝업을 연다(가정 — 통합 때 껍데기 손잡이로).
// 고른 공정은 원본 값이고 글자만 표시명이다(지금 render_process_choice).
import { useEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Icon } from '../../ui/Icon.tsx'

export const PROCESS_FIELD = '[data-key="sidebar_process_field"]'

export function ProcessPicker(props: { options: [string, string][]; current: string | null; onPick: (process: string) => void }) {
  const [anchor, setAnchor] = useState<DOMRect | null>(null)
  const [query, setQuery] = useState('')
  const panel = useRef<HTMLDialogElement>(null)
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      const target = event.target as Element | null
      const field = target?.closest?.(PROCESS_FIELD)
      if (field) {
        event.preventDefault()
        setAnchor((before) => (before ? null : field.getBoundingClientRect()))
        setQuery('')
        return
      }
      if (panel.current && target && !panel.current.contains(target)) setAnchor(null)
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setAnchor(null)
    }
    document.addEventListener('click', onClick)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('click', onClick)
      document.removeEventListener('keydown', onKey)
      setAnchor(null)
    }
  }, [])

  useEffect(() => {
    if (anchor) input.current?.focus()
  }, [anchor])

  const shown = useMemo(() => {
    const word = query.trim().toLowerCase()
    return word ? props.options.filter(([value, label]) => `${label} ${value}`.toLowerCase().includes(word)) : props.options
  }, [props.options, query])

  if (!anchor) return null
  // 칸 아래 자리가 모자라면(사이드바 아래쪽 칸 — 제약 시뮬레이션) 칸 위로 펴서 판이 창 안에 머문다.
  const below = window.innerHeight - anchor.bottom - 12
  const place =
    below >= 260
      ? { top: anchor.bottom + 4, maxHeight: Math.min(420, below) }
      : { bottom: window.innerHeight - anchor.top + 4, maxHeight: Math.min(420, Math.max(160, anchor.top - 12)) }
  return createPortal(
    <dialog
      open
      className="pcd-picker"
      ref={panel}
      aria-label="공정"
      data-key="process_detail_process_picker"
      style={{ left: anchor.left, width: Math.max(anchor.width, 240), ...place }}
    >
      <div className="pcd-picker-search">
        <Icon name="search" />
        <input ref={input} value={query} placeholder="공정 찾기" aria-label="공정 찾기" onChange={(event) => setQuery(event.target.value)} />
      </div>
      <ul aria-label="공정">
        {shown.map(([value, label]) => (
          <li key={value}>
            <button
              type="button"
              aria-current={value === props.current || undefined}
              data-on={value === props.current || undefined}
              onClick={() => {
                setAnchor(null)
                if (value !== props.current) props.onPick(value)
              }}
            >
              {label}
            </button>
          </li>
        ))}
      </ul>
    </dialog>,
    document.body,
  )
}
