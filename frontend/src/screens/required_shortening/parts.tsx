// Purpose: 필요 단축 일정 그리는 부품 — 지금 화면이 파이썬으로 짓던 HTML 조각(KPI · LOB 요약 · 공정 카드 · 호기 줄 · 누적 진척 띠)을 같은 모습의 부품으로 다시 지은 판(나중 물음 L29 권장 「첫 판부터 부품」).
// 수 · 글 · 자리 백분율은 모두 서버 값이고(결정 4)
// 부품은 그리기만 한다. 색은 상태 이름 → 토큰 변수(shortening.css)라 테마를 바꿔도 다시 묻지 않는다.
import { useCallback, useId, useRef, useState, type KeyboardEvent, type MouseEvent, type ReactNode } from 'react'
import { ExpanderHeadParts } from '../../ui/ExpanderHead.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Badge } from '../../ui/kit/Badge.tsx'
import { Chip as KitChip } from '../../ui/kit/Chip.tsx'
import { Sparkline } from '../../ui/KpiCard.tsx'
import { StateBox } from '../../ui/StateBox.tsx'
import { HScrollbar } from '../../ui/HScrollbar.tsx'
import { usePopoverDismiss } from '../../ui/modal.ts'
import { usePanelPlace } from '../../ui/popoverPlace.ts'
import { usePageHead } from '../../ui/pageHead.ts'
import { TipBubble, Tipped, useTip } from '../../ui/Tip.tsx'
import { SCROLL_X_ATTR } from '../../ui/sharedScrollX.ts'
import type { CardView, Cell, Chip, GridRow, LobCell, Strip, UnitRow, Units } from './api.ts'

/** 같은 달 칸 폭으로 그린 달 표 무리(계획 · LOB 요약 · 공정 카드) — 한 표를 가로로 굴리면 다른 표도 같은 달에 선다(D3-Q3 가 ·
 *  ui/sharedScrollX). 호기 일정 줄(날짜 축)은 축이 달라 이 무리에 넣지 않는다. */
export const MONTHS_GROUP = 'shk-months'
const MONTHS_SCROLL = { [SCROLL_X_ATTR]: MONTHS_GROUP }

const LABEL_PX = 170
const MONTH_PX = 74
const SPARK_W = 150
const SPARK_H = 32

export function gridStyle(count: number) {
  const months = Math.max(count, 1)
  return {
    gridTemplateColumns: `${LABEL_PX}px repeat(${months}, minmax(${MONTH_PX}px, 1fr))`,
    minWidth: `${LABEL_PX + months * MONTH_PX}px`,
  }
}

/** 풍선 ⓘ — 지금 Streamlit help(공용 풍선 부품: Streamlit 풍선 모습 · 마우스 1초 · 키보드 초점 곧바로 · 누른 초점 0.8초 · Esc 닫힘).
 *  글은 지금 help= 처럼 마크다운이다 — 앱 글의 **굵게**(「현재 일정」 풍선의 **Static** · **설비 마스터**)는 굵게 서고, 서버가 이름을
 *  막아 보낸 역빗금(literal_names — 「Die\-Attach」)은 걷힌다(ui/markdown). 이 화면은 ⓘ 를 고르기 · 칸을 감싼 <label> 안 칸 앞에 두므로
 *  표지는 단추가 아닌 칸이다 — 단추면 라벨이 칸 대신 그 단추를 가리킨다. 초점은 받는다(Tab — 키보드로 풍선). 표지 꼴은 이 화면 것.
 *  누르거나 Enter · Space 면 곧바로 열려 고정된다(공용 Help 와 같은 줄 끝 ⓘ — 개편 shell-09) — 누름이 라벨을 거쳐 칸으로 초점을
 *  옮기면 고정이 곧바로 풀리므로 ⓘ 누름은 라벨에 넘기지 않는다. */
export function Help(props: { text: string | null | undefined }) {
  const tip = useTip('start')
  if (!props.text) return null
  const press = {
    onClick: (event: MouseEvent<HTMLElement>) => {
      event.preventDefault()
      tip.press(event.currentTarget)
    },
    onKeyDown: (event: KeyboardEvent<HTMLElement>) => {
      tip.handlers.onKeyDown(event)
      if (event.key !== 'Enter' && event.key !== ' ') return
      event.preventDefault()
      tip.press(event.currentTarget)
    },
  }
  return (
    <>
      {/* oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- 라벨 안 ⓘ 는 단추가 될 수 없어(라벨이 가리킬 칸을 빼앗음) 칸이 초점을 받는다 */}
      <span className="shk-help" tabIndex={0} aria-label="도움말" aria-describedby={tip.open ? tip.id : undefined} data-help="" {...tip.handlers} {...press}>
        <Icon name="help" />
      </span>
      <TipBubble tip={tip} text={props.text} markdown />
    </>
  )
}

function ChipView(props: { chip: Chip | null | undefined }) {
  if (!props.chip) return <span className="shk-muted">—</span>
  return (
    <KitChip look="shk" mark={props.chip.status} text={props.chip.text} />
  )
}

function MonthHead(props: { months: string[]; first: string; stick?: boolean }) {
  // 공정 카드 달 머리는 페이지째 굴러도 그 카드가 보이는 동안 카드 머리 밑에 붙는다(ui/pageHead — D3-FIT 줄 1).
  const head = props.stick ? 'shk-head capa-pagehead-row' : 'shk-head'
  return (
    <>
      <div className={`${head} shk-row-muted`}>{props.first}</div>
      {props.months.map((month, index) => (
        <div className={head} key={`${month}-${index}`}>
          {month}
        </div>
      ))}
    </>
  )
}

function LobCellView(props: { cell: LobCell; bn: boolean }) {
  const { cell } = props
  if (!cell) return <div><span className="shk-muted">—</span></div>
  if (!props.bn) return <div><span className="shk-num">{cell.num}</span></div>
  return (
    <div>
      <ChipView chip={cell.chip} />
      <span className="shk-sub shk-bn-name" title={cell.name}>
        {cell.name}
      </span>
    </div>
  )
}

/** 계획 · LOB 요약 — 제목 줄 끝 작은 글은 화면 기준 값(「Static 역산 가용(환산) · 오늘 …」 — D3-Q5 줄 3 move · UI-TXT-04). */
export function Lob(props: {
  lob: { title: string; months: string[]; rows: (GridRow & { cells: LobCell[] })[]; error: string | null }
  basis?: string | null | undefined
}) {
  const { lob } = props
  return (
    <section className="shk-panel" aria-label={lob.title} data-key="shk-lob">
      <div className="shk-title-row">
        <h2 className="shk-title">{lob.title}</h2>
        {props.basis ? <span className="shk-basis">{props.basis}</span> : null}
      </div>
      <div className="shk-scroll" {...MONTHS_SCROLL}>
        <div className="shk-grid" style={gridStyle(lob.months.length)}>
          <MonthHead months={lob.months} first="월" />
          {lob.rows.map((row) => (
            <LobRow key={row.label} label={row.label} cells={row.cells} bn={row.bn ?? false} />
          ))}
        </div>
      </div>
      {lob.error ? <div className="shk-sub shk-lob-error">{lob.error}</div> : null}
    </section>
  )
}

function LobRow(props: { label: string; cells: LobCell[]; bn: boolean }) {
  return (
    <>
      <div className="shk-row-muted">{props.label}</div>
      {props.cells.map((cell, index) => (
        <LobCellView key={index} cell={cell} bn={props.bn} />
      ))}
    </>
  )
}

function CardCell(props: { cell: Cell }) {
  const { cell } = props
  if (!cell) return <div><span className="shk-muted">—</span></div>
  if (cell.chip !== undefined) return <div><ChipView chip={cell.chip} /></div>
  return (
    <div title={cell.title}>
      <span className={cell.short ? 'shk-num shk-short' : 'shk-num'}>{cell.num}</span>
      {(cell.subs ?? []).map((sub, index) => (
        <span className="shk-sub" key={index}>
          {sub}
        </span>
      ))}
      {cell.pad ? (
        <span className="shk-sub" aria-hidden="true">
          {' '}
        </span>
      ) : null}
    </div>
  )
}

function UnitMarks(props: { row: UnitRow }) {
  const { marks, kind } = props.row
  const parts: ReactNode[] = []
  if (marks.other !== undefined) {
    parts.push(<span key="other" className="shk-other" aria-hidden="true" style={{ left: `${marks.other}%` }} />)
  }
  if (kind === 'cut' && marks.target !== undefined && marks.current !== undefined) {
    parts.push(<span key="line" className="shk-mark-line" style={{ left: `${marks.target}%`, width: `${marks.width ?? 0}%` }} />)
    parts.push(<span key="arrow" className="shk-mark-arrow" style={{ left: `${marks.target}%` }} />)
    parts.push(<span key="current" className="shk-mark-current" style={{ left: `${marks.current}%` }} />)
  } else if (marks.need !== undefined) {
    parts.push(<span key="need" className="shk-mark-need" style={{ left: `${marks.need}%` }} />)
  }
  return <>{parts}</>
}

function TrackBase(props: { units: Units }) {
  return (
    <>
      {props.units.lines.map((left, index) => (
        <span key={index} className="shk-grid-line" style={{ left: `${left}%` }} />
      ))}
      {props.units.today !== null ? <span className="shk-today" title="오늘" style={{ left: `${props.units.today}%` }} /> : null}
    </>
  )
}

function UnitLine(props: { row: UnitRow; units: Units }) {
  const { row } = props
  return (
    <div className="shk-unit" title={row.title} data-kind={row.kind}>
      <div className="shk-unit-label">
        <span className="shk-unit-name">
          <span dir="ltr">{row.name}</span>
        </span>
        <span className="shk-unit-dates">
          {row.dates.map(([word, day], index) => (
            <span key={word}>
              {index > 0 ? ' → ' : null}
              <span className="shk-muted">{word}</span> {day}
            </span>
          ))}
        </span>
      </div>
      <div className="shk-track">
        <TrackBase units={props.units} />
        <UnitMarks row={row} />
      </div>
      <div className="shk-result">
        {row.kind === 'cut' ? <span className="shk-cut">{row.result}</span> : <span className="shk-new">{row.result}</span>}
      </div>
    </div>
  )
}

export function UnitsView(props: { units: Units }) {
  const { units } = props
  if (units.empty) {
    return (
      <div className="shk-units">
        <div className="shk-empty">{units.empty}</div>
      </div>
    )
  }
  if (!units.rows.length) return null
  return (
    <div className="shk-units">
      <div className="shk-scroll">
        <div className="shk-units-inner">
          <div className="shk-unit shk-unit-axis" aria-hidden="true">
            <span />
            <div className="shk-axis">
              {units.axis.map((label) => (
                <span key={label.text} style={{ left: `${label.left}%` }}>
                  {label.text}
                </span>
              ))}
            </div>
            <span />
          </div>
          {units.rows.map((row, index) => (
            <UnitLine key={`${row.name}-${index}`} row={row} units={units} />
          ))}
        </div>
      </div>
    </div>
  )
}

export function ProcessCard(props: { card: CardView; onLink?: (screen: string, params: Record<string, string>) => void }) {
  const { card } = props
  // 카드 머리(제목 · 가로 손잡이)는 그 카드가 보이는 동안 위에 붙고, 달 머리는 그 밑에 붙는다(보드 답 D3-FIT 줄 1 · UI-DAT-13 가칭).
  // 달 머리가 내려갈 끝은 달 표 높이 − 머리 높이(ui/pageHead), 내림은 카드 머리가 붙은 뒤 달 표 위 여백(8px)만큼 지나서부터다.
  // 붙은 손잡이는 세로 휠을 페이지로 넘긴다 — 페이지를 내리는 동안 포인터 밑을 지나는 손잡이가 휠을 가두지 않게(UI-PRF-03).
  const section = useRef<HTMLElement>(null)
  const body = useRef<HTMLDivElement>(null)
  usePageHead(section, '.shk-grid > .shk-head', [], '.shk-grid')
  return (
    <div className="shk-card-slot" data-process={card.process}>
      <section
        ref={section}
        className="shk-card capa-pagehead-box"
        aria-label={card.name}
        data-highlight={card.highlight ?? undefined}
        data-key="shk-card"
      >
        <div className="shk-card-top">
          <div className="shk-card-head">
            <div>
              <span className="shk-card-name" title={card.original ? `원본 공정명 ${card.original}` : undefined}>
                {card.name}
              </span>
              <span className="shk-card-cutoff">{card.cutoff}</span>
            </div>
            <span className="shk-badges">
              <Badge look="shk" mark={card.badge.status}>
                {card.badge.text}
              </Badge>
              {card.highlight ? (
                <Badge look="shk" mark="highlight">
                  {card.highlight}
                </Badge>
              ) : null}
            </span>
          </div>
          <HScrollbar target={body} className="shk-card-bar" dataKey="shk-card-scrollbar" passVertical />
        </div>
        <div ref={body} className="shk-card-body shk-scroll" {...MONTHS_SCROLL}>
          <div className="shk-grid" style={gridStyle(card.months.length)}>
            <MonthHead months={card.months} first="" stick />
            {card.rows.map((row) => (
              <CardRow key={row.label} label={row.label} cells={row.cells} />
            ))}
          </div>
        </div>
        <UnitsView units={card.units} />
      </section>
      {card.links ? (
        <div className="shk-links">
          <a
            className="shk-link"
            href={linkHref('/process_capa_detail', card.links.detail)}
            data-key="shk-detail-link"
            onClick={(event) => {
              if (!props.onLink) return
              event.preventDefault()
              props.onLink('/process_capa_detail', card.links?.detail ?? {})
            }}
          >
            <Icon name="troubleshoot" />
            공정 Capa 상세에서 근거 보기
          </a>
          <a
            className="shk-link"
            href={linkHref('/space_status', card.links.space)}
            data-key="shk-space-link"
            onClick={(event) => {
              if (!props.onLink) return
              event.preventDefault()
              props.onLink('/space_status', card.links?.space ?? {})
            }}
          >
            <Icon name="grid_view" />
            도면에서 보기
          </a>
        </div>
      ) : null}
    </div>
  )
}

export function linkHref(path: string, params: Record<string, string>): string {
  const query = new URLSearchParams(params).toString()
  return query ? `${path}?${query}` : path
}

function CardRow(props: { label: string; cells: Cell[] }) {
  return (
    <>
      <div className="shk-row">{props.label}</div>
      {props.cells.map((cell, index) => (
        <CardCell key={index} cell={cell} />
      ))}
    </>
  )
}

/** 누적 진척 띠 자리의 접힌 높이 CSS 변수 — 띠를 이 화면에서 아직 그리지 않은 회차의 높이(shortening.css 가 띠 상자 폭마다 정함). */
export const STRIP_CLOSED_HEIGHT = 'var(--shk-strip-closed-height)'

/** 누적 진척 기록을 못 읽은 회차의 띠 자리 — 마크(「데이터 Error | Alarm 확인 필요」)를 띠 접힌 높이 그릇에 담아 아래 KPI 줄 자리를 지킨다
 *  (views-25 — 상태 그릇 grid-05). 띠를 그린 적이 있으면 그 접힌 높이를 잰 값(`measured`), 없으면 띠 상자 폭에 따른 접힌 높이 CSS 변수 —
 *  감싼 칸(.shk-strip-slot)이 그 폭을 재는 컨테이너다. */
export function StripErrorSlot(props: { measured: number | null; mark: string | null | undefined; next: string | null | undefined }) {
  return (
    <div className="shk-strip-slot">
      <StateBox state="error" height={props.measured ?? STRIP_CLOSED_HEIGHT} mark={{ code: 'RS-01', text: props.mark, next: props.next, dataKey: null }} />
    </div>
  )
}

export function CumulativeStrip(props: { strip: Strip; open: boolean; onToggle: () => void; children?: ReactNode }) {
  const { strip } = props
  const goal = strip.goal
  return (
    // 지금 앱은 이 띠를 계산 앞에 다시 그려 화면이 다시 읽는 동안에도 진하다(.capa-stale-keep — screens.css parts).
    <div className="shk-cum-box capa-stale-keep" data-key="shortening_cumulative_strip_box">
      <div className="shk-cum-line">
        <section className="shk-cum" aria-label={strip.label}>
          <span className="shk-cum-label">{strip.label}</span>
          {/* 공용 꺾은선 부품(ui/KpiCard — 개편 views-20)을 이 띠 크기 · 이름으로 — 꼴 그대로. */}
          {strip.spark ? <Sparkline spark={strip.spark} width={SPARK_W} height={SPARK_H} className="shk-cum-spark" /> : null}
          {strip.latest ? (
            <span className="shk-cum-now">
              <span className="shk-cum-days">{strip.latest.days}</span>
              <span className="shk-cum-week">{strip.latest.week}</span>
            </span>
          ) : (
            <span className="shk-cum-mark">기록 없음</span>
          )}
          {strip.change ? (
            <span className="shk-cum-change" data-tone={strip.change.tone}>
              {strip.change.text}
            </span>
          ) : null}
          {goal === null ? (
            <span className="shk-cum-mark">최종 목표 미지정</span>
          ) : goal.route === null ? (
            <span className="shk-cum-route-text">{goal.target}</span>
          ) : (
            <span className="shk-cum-goal">
              <span className="shk-cum-route">
                <span className="shk-cum-route-text" title={`${goal.route.from} ${goal.target}`}>
                  <span className="shk-cum-route-from">{goal.route.from}</span>
                  <span className="shk-cum-route-goal">{goal.target}</span>
                </span>
                <span className="shk-cum-track">
                  <span className="shk-cum-fill" style={{ width: `${goal.route.share}%` }} />
                </span>
              </span>
              <span className="shk-cum-left" data-tone={goal.route.left.tone}>
                {goal.route.left.text}
                {goal.route.left.note ? <span className="shk-cum-left-note">{goal.route.left.note}</span> : null}
              </span>
            </span>
          )}
        </section>
        <WeeksToggle disabled={strip.weeksDisabled} help={strip.weeksHelp ?? null} open={props.open} onToggle={props.onToggle} />
      </div>
      {props.open ? props.children : null}
    </div>
  )
}

/** 「주차별」 단추 — 풍선(지금 st.button(help=))은 공용 풍선 부품, 잠긴 동안은 감싼 칸이 마우스 · Tab 을 받아 까닭을 연다(UI-INP-07). */
function WeeksToggle(props: { disabled: boolean; help: string | null; open: boolean; onToggle: () => void }) {
  const button = (
    <button type="button" className="capa-button" data-key="shortening_cumulative_weeks_toggle" disabled={props.disabled} onClick={props.onToggle}>
      <Icon name={props.open ? 'expand_less' : 'expand_more'} />
      주차별
    </button>
  )
  if (!props.help) return button
  return (
    <Tipped text={props.help} className="shk-weeks-tip" focusable={props.disabled}>
      {button}
    </Tipped>
  )
}

/** 접는 상자(지금 st.expander — 처음 접힘, 펼침은 화면 값 칸). */
export function Expander(props: {
  title: string
  icon?: string
  open: boolean
  onToggle: (open: boolean) => void
  children: ReactNode
  name: string
}) {
  return (
    // 머리를 품은 칸(.capa-stale-split) — 화면이 다시 읽는 동안 펼침 머리만 천천히 흐린다(지금 st.expander 머리 기본 낡음 흐림, screens.css).
    <details
      className="shk-expander capa-exp capa-stale-split"
      open={props.open}
      data-key={props.name}
      onToggle={(event) => props.onToggle(event.currentTarget.open)}
    >
      <summary className="capa-exp-head capa-stale-head" data-icon={props.icon ? '' : undefined}>
        <ExpanderHeadParts icon={props.icon} open={props.open} label={props.title} />
      </summary>
      <div className="shk-expander-body">{props.children}</div>
    </details>
  )
}

/** 팝오버(지금 st.popover) — 테 두른 단추를 누르면 밑으로 판이 펴진다. 바깥을 누르거나 Esc 면 닫힌다. */
export function Popover(props: {
  label: ReactNode
  icon?: string
  name: string
  wide?: boolean
  title?: string | undefined
  children: (close: () => void) => ReactNode
}) {
  const [open, setOpen] = useState(false)
  const panelId = useId()
  const box = useRef<HTMLDivElement>(null)
  const toggle = useRef<HTMLButtonElement>(null)
  const panel = useRef<HTMLDivElement>(null)
  // 단추 풍선(지금 st.popover(help=)) — 공용 풍선 부품(Streamlit 풍선 모습 · 마우스 1초 · Esc 닫힘).
  const tip = useTip('center')
  const close = useCallback(() => setOpen(false), [])
  // 바깥 누름 · Esc 로 닫고, Esc 면 안에 있던 초점을 이 단추로 돌린다(지금 st.popover — 공용 팝오버 거동 ui/modal.ts).
  usePopoverDismiss(open, close, box, toggle)
  usePanelPlace(open, panel, toggle)
  return (
    <div ref={box} className={props.wide ? 'shk-popover shk-popover-wide' : 'shk-popover'} data-key={props.name}>
      <button
        ref={toggle}
        type="button"
        className="capa-button"
        aria-expanded={open}
        aria-controls={panelId}
        aria-describedby={props.title ? tip.id : undefined}
        onClick={() => setOpen(!open)}
        {...(props.title ? tip.handlers : {})}
      >
        <Icon name={props.icon} />
        <span>{props.label}</span>
        <Icon name={open ? 'expand_less' : 'expand_more'} />
      </button>
      {props.title ? <TipBubble tip={tip} text={props.title} /> : null}
      {open ? (
        <div ref={panel} className="shk-popover-panel" id={panelId}>
          {props.children(() => setOpen(false))}
        </div>
      ) : null}
    </div>
  )
}
