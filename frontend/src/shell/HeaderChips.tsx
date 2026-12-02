// Purpose: 머리 툴바 칩 둘(지금 alert_center 의 공정 칩 · 변경 칩 — 2026-11-09 보드 C1 (라) · 2026-11-03 보드 D5 (가)).
// - 공용 공정 칩: 공용 공정 값이 있을 때만 툴바 맨 왼쪽 — 깔때기 · 「공정」 · 수 · 「Mold 외 2개」 · 이 화면이 따라가는데 없는 공정이
//   있으면 주황 「n개 이 화면 없음」. 이 화면에 걸리면 강조색, 아니면 흐린 테두리(풍선 「이 화면엔 안 걸림」). 누르면 판 — 공정마다
//   ✓ / – 「이 화면에 없음」, 「공정 고르기」(이 화면에 사이드바 공정 칸이 있을 때만), 「모든 화면에서 해제」.
// - 변경 칩: 이 탭에 바꾼 것이 있을 때만 Guide 왼쪽 — 「● 변경 n · 맨 위 한 줄」. 누르면 묶음별 줄 판(「그 화면으로」 는 그 화면 안 탭까지).
// 판은 브라우저 안에서만 열고 닫는다. 판에는 설명 글을 두지 않는다(alarm-02 · alarm-11).
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { chipOf, type ChangeItem } from '../state/changes.ts'
import { fill } from './PageTabs.tsx'

export const FUNNEL_PATH =
  'M11 20q-.425 0-.713-.288T10 19v-6L4.2 5.6q-.375-.5-.113-1.05T5 4h14q.65 0 .913.55t-.113 1.05L14 13v6q0 .425-.288.713T13 20zm1-7.7L16.95 6H7.05z'

/** 사이드바 「공정」 값 칸(껍데기 조건 패널 · 화면이 그린 칸) — 판 「공정 고르기」 가 눌러 그 화면의 판을 연다. */
export const PROCESS_FIELD = '[data-key="sidebar_process_field"]'

export function Funnel(props: { className: string }) {
  return (
    <svg className={props.className} viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d={FUNNEL_PATH} />
    </svg>
  )
}

/** 칩 아래 판 — 바깥 누름 · Esc · × 로 닫는다. */
function Panel(props: { open: boolean; label: string; onClose: () => void; className: string; children: ReactNode }) {
  const panel = useRef<HTMLDialogElement>(null)
  const { open, onClose } = props
  useEffect(() => {
    if (!open) return
    const onDown = (event: PointerEvent) => {
      const target = event.target as Node | null
      const host = panel.current?.parentElement
      if (target && host && !host.contains(target)) onClose()
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('pointerdown', onDown)
    document.addEventListener('keydown', onKey)
    panel.current?.focus()
    return () => {
      document.removeEventListener('pointerdown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open, onClose])
  if (!open) return null
  return (
    <dialog open ref={panel} className={`capa-chip-panel ${props.className}`} aria-label={props.label} tabIndex={-1}>
      {props.children}
    </dialog>
  )
}

export type ProcessChipRow = { value: string; label: string; absent: boolean }

export type ProcessChipView = {
  count: number
  top: string
  origin: string
  on: boolean
  follows: boolean
  absent: number
  rows: ProcessChipRow[]
}

/** 칩 꼴(지금 processChipOf) — 줄 차례는 이 화면 선택지 차례로 걸린 공정 먼저(`ordered`), 첫 이름은 그 차례로. */
export function processChipOf(props: {
  ordered: readonly string[]
  labelOf: (value: string) => string
  origin: string
  on: boolean
  follows: boolean
  missing: readonly string[]
  rest: string
}): ProcessChipView | null {
  if (!props.ordered.length) return null
  const gone = new Set(props.follows ? props.missing : [])
  const rows = props.ordered.map((value) => ({ value, label: props.labelOf(value), absent: gone.has(value) }))
  const first = rows[0]?.label ?? ''
  const top = rows.length > 1 ? fill(props.rest, { first, n: rows.length - 1 }) : first
  return {
    count: rows.length,
    top,
    origin: props.origin,
    on: props.on,
    follows: props.follows,
    absent: rows.filter((row) => row.absent).length,
    rows,
  }
}

export function processChipTitle(chip: ProcessChipView, texts: Record<string, string>): string {
  const names = fill(texts.process_names ?? '', { names: chip.rows.map((row) => row.label).join(' · ') })
  const parts = [chip.origin ? `${names} — ${fill(texts.process_from ?? '', { origin: chip.origin })}` : names]
  if (chip.absent) parts.push(fill(texts.process_absent ?? '', { n: chip.absent }))
  if (!chip.on) parts.push(texts.process_off ?? '')
  return parts.join(' · ')
}

export function ProcessChip(props: { chip: ProcessChipView | null; texts: Record<string, string>; onClear: () => void }) {
  const [open, setOpen] = useState(false)
  const [canPick, setCanPick] = useState(false)
  const { chip, texts } = props
  // 값이 걷히면 판도 닫는다(다음에 칩이 다시 서도 닫힌 채).
  if (!chip && open) setOpen(false)
  if (!chip) return null
  const title = processChipTitle(chip, texts)
  const toggle = () => {
    const field = document.querySelector<HTMLButtonElement>(PROCESS_FIELD)
    setCanPick(Boolean(field) && !(field as HTMLButtonElement | null)?.disabled)
    setOpen((before) => !before)
  }
  return (
    <span className="capa-chip-host" data-key="capa-process-chip">
      <button
        type="button"
        className="capa-chip capa-chip-proc"
        data-on={chip.on || undefined}
        data-miss={chip.absent > 0 || undefined}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={`${fill(texts.process_aria ?? '', { n: chip.count })} — ${title}`}
        title={title}
        onClick={toggle}
      >
        <Funnel className="capa-chip-funnel" />
        <span className="capa-chip-word">{texts.process_word}</span>
        <b className="capa-chip-count">{chip.count}</b>
        <span className="capa-chip-sep">·</span>
        <span className="capa-chip-top">{chip.top}</span>
        {chip.absent ? (
          <>
            <span className="capa-chip-msep">·</span>
            <span className="capa-chip-miss">{fill(texts.process_absent ?? '', { n: chip.absent })}</span>
            <span className="capa-chip-mdot" aria-hidden="true" />
          </>
        ) : null}
      </button>
      <Panel open={open} label={fill(texts.process_panel ?? '', { n: chip.count })} onClose={() => setOpen(false)} className="capa-chip-panel-proc">
        <div className="capa-chip-panel-head">
          <h2>{fill(texts.process_panel ?? '', { n: chip.count })}</h2>
          <span className="capa-chip-panel-grow" />
          <span className="capa-chip-panel-sum">{chip.origin ? fill(texts.process_from ?? '', { origin: chip.origin }) : ''}</span>
          <button type="button" className="capa-chip-panel-x" aria-label={texts.close ?? ''} onClick={() => setOpen(false)}>
            ×
          </button>
        </div>
        <ul className="capa-chip-plist">
          {chip.rows.map((row) => (
            <li key={row.value} className="capa-chip-prow" data-absent={row.absent || undefined}>
              <span className="capa-chip-pm" aria-hidden="true">
                {chip.follows ? (row.absent ? '–' : '✓') : '·'}
              </span>
              <span className="capa-chip-pn">{row.label}</span>
              {row.absent ? <span className="capa-chip-pa">{texts.process_absent_row}</span> : null}
            </li>
          ))}
        </ul>
        <div className="capa-chip-pacts">
          {canPick ? (
            <button
              type="button"
              className="capa-button"
              data-key="capa-process-chip-pick"
              onClick={() => {
                setOpen(false)
                document.querySelector<HTMLButtonElement>(PROCESS_FIELD)?.click()
              }}
            >
              {texts.process_pick}
            </button>
          ) : null}
          <button
            type="button"
            className="capa-button"
            data-key="capa-process-chip-clear"
            onClick={() => {
              setOpen(false)
              props.onClear()
            }}
          >
            {texts.process_clear}
          </button>
        </div>
      </Panel>
    </span>
  )
}

/** 줄에 「그 화면으로」 를 세우나 — 지금 화면을 가리키는 줄은 열 탭이 있을 때만(지금 showsGo). */
export function showsGo(href: string | null, tab: string, here: string): href is string {
  return typeof href === 'string' && (href !== here || Boolean(tab))
}

export function ChangeLines(props: {
  items: readonly ChangeItem[]
  groups: readonly [string, string][]
  here: string
  goText: string
  onGo: (href: string, tab: string) => void
}) {
  return (
    <div className="capa-chip-cbody">
      {props.groups.map(([group, label]) => {
        const members = props.items.filter((item) => item.group === group)
        if (!members.length) return null
        return (
          <div key={group} className="capa-chip-cgroup">
            <div className="capa-chip-cg">{label}</div>
            {members.map((item, index) => (
              <div key={`${item.page}-${item.text}-${index}`} className="capa-chip-cline">
                <span className="capa-chip-d" data-assume={item.group === 'assume' || undefined} />
                <span className="capa-chip-pg">{item.page}</span>
                <span className="capa-chip-what" title={item.text}>
                  {item.text}
                </span>
                {showsGo(item.href, item.tab, props.here) ? (
                  <button
                    type="button"
                    className="capa-link-button capa-chip-go"
                    data-key="capa-changes-go"
                    onClick={() => props.onGo(item.href as string, item.tab)}
                  >
                    {props.goText}
                  </button>
                ) : null}
              </div>
            ))}
          </div>
        )
      })}
    </div>
  )
}

export function ChangesChip(props: {
  items: readonly ChangeItem[]
  groups: readonly [string, string][]
  texts: Record<string, string>
  here: string
  onGo: (href: string, tab: string) => void
}) {
  const [open, setOpen] = useState(false)
  const chip = chipOf(props.items)
  const { texts } = props
  if (!chip.count && open) setOpen(false)
  if (!chip.count) return null
  return (
    <span className="capa-chip-host" data-key="capa-changes-chip">
      <button
        type="button"
        className="capa-chip capa-chip-changes"
        data-only-assume={chip.onlyAssume || undefined}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={fill(texts.changes_aria ?? '', { n: chip.count, top: chip.top })}
        title={texts.changes_title}
        onClick={() => setOpen((before) => !before)}
      >
        <span className="capa-chip-mark" aria-hidden="true" />
        <span className="capa-chip-word">{texts.changes_word}</span>
        <b className="capa-chip-count">{chip.count}</b>
        <span className="capa-chip-sep">·</span>
        <span className="capa-chip-top">{chip.top}</span>
      </button>
      <Panel open={open} label={texts.changes ?? ''} onClose={() => setOpen(false)} className="capa-chip-panel-changes">
        <div className="capa-chip-panel-head">
          <h2>{texts.changes}</h2>
          <span className="capa-chip-panel-sum">{fill(texts.changes_sum ?? '', { n: chip.count })}</span>
          <span className="capa-chip-panel-grow" />
          <button type="button" className="capa-chip-panel-x" aria-label={texts.close ?? ''} onClick={() => setOpen(false)}>
            ×
          </button>
        </div>
        <ChangeLines
          items={props.items}
          groups={props.groups}
          here={props.here}
          goText={texts.go ?? ''}
          onGo={(href, tab) => {
            setOpen(false)
            props.onGo(href, tab)
          }}
        />
      </Panel>
    </span>
  )
}
