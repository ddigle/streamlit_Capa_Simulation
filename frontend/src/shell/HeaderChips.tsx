// Purpose: 머리 툴바 칩 셋(지금 alert_center 의 공정 칩 · 변경 칩 · 공지 칩 — 2026-11-09 보드 C1 (라) · 2026-11-03 보드 D5 (가) · 2026-11-17 공지 보드).
// - 공용 공정 칩: 공용 공정 값이 있을 때만 툴바 맨 왼쪽 — 깔때기 · 「공정」 · 수 · 「Mold 외 2개」 · 이 화면이 따라가는데 없는 공정이
//   있으면 주황 「n개 이 화면 없음」. 이 화면에 걸리면 강조색, 아니면 흐린 테두리(풍선 「이 화면엔 안 걸림」). 누르면 판 — 공정마다
//   ✓ / – 「이 화면에 없음」, 「공정 고르기」(이 화면에 사이드바 공정 칸이 있을 때만), 「모든 화면에서 해제」.
// - 변경 칩: 이 탭에 바꾼 것이 있을 때만 Guide 왼쪽 — 「● 변경 n · 맨 위 한 줄」. 누르면 묶음별 줄 판(「그 화면으로」 는 그 화면 안 탭까지).
// - 공지 칩: 개발자가 보낸 공지가 서 있는 동안 Guide 왼쪽 「공지」. 누르면 머리 · 글 · 끝 시각 판(state/notice — 공지 받기).
// 판은 브라우저 안에서만 열고 닫는다. 판에는 설명 글을 두지 않는다(alarm-02 · alarm-11).
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from 'react'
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

/** 판 안 Tab 자리(지금 alert_center PANEL_TABBABLE 의 :enabled 를 [disabled] 아님으로 — 보이는 것만). */
const PANEL_TABBABLE = 'button:not([disabled]), input:not([disabled]), textarea:not([disabled]), a[href], [tabindex="0"], select:not([disabled])'

/** 판 안 Tab 이 판 끝을 넘는가(지금 alert_center panelTabExit) — `at` 은 초점 칸 차례(-1 = 판 자체 · 탭 자리 아닌 칸).
 *  'next' = 마지막 칸 다음 Tab(판을 닫고 칩 다음 차례로), 'back' = 첫 칸 · 판 자체 앞 Shift+Tab(판을 닫고 칩으로), null = 판 안. */
export function panelTabExit(count: number, at: number, shift: boolean): 'next' | 'back' | null {
  if (shift) return at <= 0 ? 'back' : null
  if (count === 0) return 'next'
  return at === count - 1 ? 'next' : null
}

/** 공정 판 왼쪽(지금 alert_center placeUnderChip) — 칩 왼쪽 끝에 맞추되 화면 양 끝 12px 안으로 당긴다. 폭을 모르면 336. */
export function underChipLeft(chipLeft: number, panelWidth: number, viewport: number): number {
  const width = panelWidth || 336
  return Math.round(Math.max(12, Math.min(chipLeft, viewport - width - 12)))
}

/** 칩 아래 판 — 모달이 아니다(지금 alert_center 머리 띠 판). 바깥 누름은 닫기만, Esc · × 는 닫고 칩으로 초점, 판 끝을 넘는 Tab 은
 *  판을 닫고 칩 차례로 돌아간다(마지막 칸 다음 Tab 은 브라우저 기본이 칩 다음 차례로 넘기고, 첫 칸 · 판 자체 앞 Shift+Tab 은 칩에 선다).
 *  자리는 지금 .panel — 머리 띠 바로 아래 고정(CSS), `underChip` 이면 여는 때 칩 왼쪽 끝으로(지금 togglePanel → placeUnderChip), 아니면
 *  오른쪽 0.75rem(변경 판). */
function Panel(props: {
  open: boolean
  label: string
  onClose: () => void
  chip: RefObject<HTMLButtonElement | null>
  className: string
  underChip?: boolean
  children: ReactNode
}) {
  const panel = useRef<HTMLDialogElement>(null)
  const { open, chip, underChip } = props
  useLayoutEffect(() => {
    const box = panel.current
    const host = box?.parentElement
    if (!open || !underChip || !box || !host) return
    box.style.left = `${underChipLeft(host.getBoundingClientRect().left, box.offsetWidth, window.innerWidth)}px`
    box.style.right = 'auto'
  }, [open, underChip])
  // 닫기 손잡이는 회차마다 새 함수다 — 판 초점은 여는 때 한 번만 두므로(지금 togglePanel) 효과는 열림에만 매고 손잡이는 ref 로 읽는다.
  const onClose = useRef(props.onClose)
  useLayoutEffect(() => {
    onClose.current = props.onClose
  })
  useEffect(() => {
    if (!open) return
    const shut = (refocus: boolean) => {
      onClose.current()
      if (refocus) chip.current?.focus({ preventScroll: true })
    }
    const onDown = (event: PointerEvent) => {
      const target = event.target as Node | null
      const host = panel.current?.parentElement
      if (target && host && !host.contains(target)) shut(false)
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopPropagation()
        shut(true)
        return
      }
      if (event.key !== 'Tab' || event.altKey || event.ctrlKey || event.metaKey) return
      const box = panel.current
      if (!box || !event.composedPath().includes(box)) return
      const stops = [...box.querySelectorAll<HTMLElement>(PANEL_TABBABLE)].filter((stop) => stop.getClientRects().length > 0)
      const exit = panelTabExit(stops.length, stops.indexOf(event.target as HTMLElement), event.shiftKey)
      if (!exit) return
      shut(true)
      if (exit === 'back') event.preventDefault()
    }
    document.addEventListener('pointerdown', onDown)
    document.addEventListener('keydown', onKey, true)
    panel.current?.focus()
    return () => {
      document.removeEventListener('pointerdown', onDown)
      document.removeEventListener('keydown', onKey, true)
    }
  }, [open, chip])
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
  const button = useRef<HTMLButtonElement>(null)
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
    // 글자 언어는 문서(en)를 따른다 — 지금 칩 · 판은 알림 칸(Streamlit 문서 <html lang="en">) 안이다.
    <span className="capa-chip-host" data-key="capa-process-chip">
      <button
        ref={button}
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
      <Panel
        open={open}
        label={fill(texts.process_panel ?? '', { n: chip.count })}
        onClose={() => setOpen(false)}
        chip={button}
        className="capa-chip-panel-proc"
        underChip
      >
        <div className="capa-chip-panel-head">
          <h2>{fill(texts.process_panel ?? '', { n: chip.count })}</h2>
          <span className="capa-chip-panel-grow" />
          <span className="capa-chip-panel-sum">{chip.origin ? fill(texts.process_from ?? '', { origin: chip.origin }) : ''}</span>
          <button
            type="button"
            className="capa-chip-panel-x"
            aria-label={texts.close ?? ''}
            onClick={() => {
              setOpen(false)
              button.current?.focus({ preventScroll: true })
            }}
          >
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
  const button = useRef<HTMLButtonElement>(null)
  const chip = chipOf(props.items)
  const { texts } = props
  if (!chip.count && open) setOpen(false)
  if (!chip.count) return null
  return (
    <span className="capa-chip-host" data-key="capa-changes-chip">
      <button
        ref={button}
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
      <Panel open={open} label={texts.changes ?? ''} onClose={() => setOpen(false)} chip={button} className="capa-chip-panel-changes">
        <div className="capa-chip-panel-head">
          <h2>{texts.changes}</h2>
          <span className="capa-chip-panel-sum">{fill(texts.changes_sum ?? '', { n: chip.count })}</span>
          <span className="capa-chip-panel-grow" />
          <button
            type="button"
            className="capa-chip-panel-x"
            aria-label={texts.close ?? ''}
            onClick={() => {
              setOpen(false)
              button.current?.focus({ preventScroll: true })
            }}
          >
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

/** 공지 칩 아이콘 — 머티리얼 campaign(지금 알림 칸 CAMPAIGN_PATH). */
const CAMPAIGN_PATH =
  'M18 11v2h4v-2h-4zm-2 6.61c.96.71 2.21 1.65 3.2 2.39.4-.53.8-1.07 1.2-1.6-.99-.74-2.24-1.68-3.2-2.4-.4.54-.8 1.08-1.2 1.61zM20.4 5.6c-.4-.53-.8-1.07-1.2-1.6-.99.74-2.24 1.68-3.2 2.4.4.53.8 1.07 1.2 1.6.96-.72 2.21-1.65 3.2-2.4zM4 9c-1.1 0-2 .9-2 2v2c0 1.1.9 2 2 2h1v4h2v-4h1l5 3V6L8 9H4zm11.5 3c0-1.33-.58-2.53-1.5-3.35v6.69c.92-.81 1.5-2.01 1.5-3.34z'

/** 공지 칩(지금 alert_center 공지 칩 — 2026-11-17 공지 보드 q-look): 공지가 서 있는 동안 Guide 바로 왼쪽 「공지」(닫기 없음). 누르면 작은
 *  판 — 머리 「공지 · 개발자 · 17:40」 · 글 · 끝 줄 「18:20 까지」 · 닫기. 판은 브라우저 안에서만 열고 닫는다. 글은 개발자가 쓴 평문이라
 *  글로만 그린다. 칩 풍선 · 읽기 이름은 고정 글이다(개발자 글을 싣지 않는다). */
export function NoticeChip(props: {
  notice: { text: string; sender: string; sent: string; until: string } | null
  texts: { notice: string; notice_title: string; notice_head: string; notice_until: string; close?: string | undefined }
}) {
  const [open, setOpen] = useState(false)
  const button = useRef<HTMLButtonElement>(null)
  const { notice, texts } = props
  if (!notice && open) setOpen(false)
  if (!notice) return null
  return (
    <span className="capa-chip-host" data-key="capa-notice-chip">
      <button
        ref={button}
        type="button"
        className="capa-notice-mark"
        data-key="alert_center_notice"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={texts.notice_title}
        title={texts.notice_title}
        onClick={() => setOpen((before) => !before)}
      >
        <svg className="capa-notice-horn" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
          <path d={CAMPAIGN_PATH} />
        </svg>
        <span className="capa-notice-word">{texts.notice}</span>
      </button>
      <Panel open={open} label={texts.notice} onClose={() => setOpen(false)} chip={button} className="capa-chip-panel-notice">
        <div className="capa-chip-panel-head">
          <h2>{fill(texts.notice_head, { sender: notice.sender, sent: notice.sent })}</h2>
          <span className="capa-chip-panel-grow" />
          <button
            type="button"
            className="capa-chip-panel-x"
            aria-label={texts.close ?? ''}
            onClick={() => {
              setOpen(false)
              button.current?.focus({ preventScroll: true })
            }}
          >
            ×
          </button>
        </div>
        <p className="capa-chip-nbody">{notice.text}</p>
        <p className="capa-chip-nfoot">{fill(texts.notice_until, { until: notice.until })}</p>
      </Panel>
    </span>
  )
}
