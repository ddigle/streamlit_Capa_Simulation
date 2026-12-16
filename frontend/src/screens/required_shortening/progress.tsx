// Purpose: 진척 비교(기준선을 고른 화면) 부품 — 지금 shortening_progress_panel 의 요약(progress_summary_markup) · 범위 주의 한 줄 · 공정 카드(progress_card_markup — 호기마다 과거 · 현재 두 줄) · 지금 범위 밖 공정(접은 상자)을 같은 모습으로 다시 지은 판.
// 글 · 자리 백분율 · 색 갈래 이름(accent · increase · muted · text)은 모두 서버 값이고(결정 4) 색은 토큰 변수다.
import type { ReactNode } from 'react'
import { Icon } from '../../ui/Icon.tsx'
import { Badge } from '../../ui/kit/Badge.tsx'
import { Expander } from '../../ui/kit/Expander.tsx'
import { Help, linkHref } from './parts.tsx'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'

export type Tone = 'accent' | 'increase' | 'muted' | 'text'
export type ProgressSummary = {
  total: {
    label: string
    target: string
    value: string
    notes: string[]
    bars: { tag: string; now: boolean; share: number; text: string }[]
    change: { text: string; tone: Tone }
  }
  units: { label: string; counts: { label: string; value: number; tone: Tone | null }[]; virtualLabel: string; virtual: [number, number] }
  reference: { label: string; name: string; lines: string[] }
}
type Lane = { kind: 'bar'; need: number; secure: number; width: number; past: boolean; tone: Tone } | { kind: 'dot'; need: number; past: boolean } | null
type LaneText = { text: string; bold: string | null; tone?: Tone | null }
type ProgressRow = {
  name: string
  title: string
  badge: { text: string; tone: Tone }
  renamed: string | null
  late: string | null
  movement: string | null
  manager: string | null
  lanes: [Lane, Lane]
  past: LaneText
  now: LaneText
}
type ProgressUnits = { axis: { text: string; left: number }[]; lines: number[]; today: number | null; rows: ProgressRow[]; empty: string | null }
export type ProgressCardView = {
  process: string
  name: string
  original: string | null
  cutoff: string | null
  units: ProgressUnits
  outside: boolean
  outsideText?: string
  highlight?: string | null
  late?: string | null
  past?: string
  current?: string
  change?: { text: string; tone: Tone; help: string | null }
  links?: { detail: Record<string, string>; space: Record<string, string> } | null
}
export type ProgressCards = { items: ProgressCardView[]; outside: ProgressCardView[]; empty: string | null }
export type ProgressNote = { marks: string[]; title: string; detail: string[] } | null

export function ProgressSummaryView(props: { summary: ProgressSummary }) {
  const { total, units, reference } = props.summary
  return (
    <section className="shk-prog-summary" aria-label="진척 비교 요약" data-key="shk-prog-summary">
      <div className="shk-kpi shk-prog-total">
        <div className="shk-prog-total-figure">
          <span className="shk-kpi-label">
            {total.label} <span className="shk-prog-target">{total.target}</span>
          </span>
          <span className="shk-kpi-value">{total.value}</span>
          {total.notes.map((note) => (
            <span className="shk-kpi-note" key={note}>
              {note}
            </span>
          ))}
        </div>
        <div className="shk-prog-bars">
          {total.bars.map((bar) => (
            <div className={bar.now ? 'shk-prog-bar-row now' : 'shk-prog-bar-row'} key={bar.tag}>
              <span className="shk-prog-bar-tag">{bar.tag}</span>
              <span className="shk-prog-bar-track">
                <span className="shk-prog-bar" data-now={bar.now || undefined} style={{ width: `${bar.share}%` }} />
              </span>
              <span className="shk-prog-bar-value">{bar.text}</span>
            </div>
          ))}
        </div>
        <span className="shk-prog-change" data-tone={total.change.tone}>
          {total.change.text}
        </span>
      </div>
      <div className="shk-kpi">
        <span className="shk-kpi-label">{units.label}</span>
        <span className="shk-prog-line">
          {units.counts.map((count, index) => (
            <span key={count.label}>
              {index > 0 ? ' · ' : null}
              <b data-tone={count.tone ?? undefined}>
                {count.label} {count.value}
              </b>
            </span>
          ))}
        </span>
        <span className="shk-kpi-label">{units.virtualLabel}</span>
        <span className="shk-prog-line">
          <b>{units.virtual[0]}</b>대 → <b>{units.virtual[1]}</b>대
        </span>
      </div>
      <div className="shk-kpi">
        <span className="shk-kpi-label">{reference.label}</span>
        <span className="shk-prog-line">
          <b>{reference.name}</b>
        </span>
        {reference.lines.map((line) => (
          <span className="shk-kpi-note" key={line}>
            {line}
          </span>
        ))}
      </div>
    </section>
  )
}

/** 범위 주의 — 표지만 자리에, 이름 · 까닭은 풍선(지금 st.caption(note.caption, help=note.detail)). */
export function ProgressNoteLine(props: { note: NonNullable<ProgressNote> }) {
  const { note } = props
  return (
    <p className="shk-mark-line-text" data-key="shk-prog-note">
      <Icon name="info" />
      {note.title} · {note.marks.join(' · ')} <Help text={note.detail.join('\n')} />
    </p>
  )
}

function LaneMark(props: { lane: Lane }) {
  const { lane } = props
  if (!lane) return null
  if (lane.kind === 'dot') {
    return <span className="shk-prog-dot" data-past={lane.past || undefined} style={{ left: `${lane.need}%` }} />
  }
  return (
    <>
      <span className="shk-prog-stroke" data-past={lane.past || undefined} data-tone={lane.tone} style={{ left: `${lane.need}%`, width: `${lane.width}%` }} />
      <span className="shk-prog-arrow" data-past={lane.past || undefined} data-tone={lane.tone} style={{ left: `${lane.need}%` }} />
      <span className="shk-prog-end" data-past={lane.past || undefined} data-tone={lane.tone} style={{ left: `${lane.secure}%` }} />
    </>
  )
}

function laneText(text: LaneText): ReactNode {
  if (text.tone) return <span data-tone={text.tone}>{text.text}</span>
  return (
    <>
      {text.text}
      {text.bold ? <b>{text.bold}</b> : null}
    </>
  )
}

function Base(props: { units: ProgressUnits }) {
  return (
    <>
      {props.units.lines.map((left, index) => (
        <span key={index} className="shk-grid-line" style={{ left: `${left}%` }} />
      ))}
      {props.units.today !== null ? <span className="shk-today" title="오늘" style={{ left: `${props.units.today}%` }} /> : null}
    </>
  )
}

function ProgressUnitsView(props: { units: ProgressUnits }) {
  const { units } = props
  if (units.empty) {
    return (
      <div className="shk-units">
        <EmptyLine look="board">{units.empty}</EmptyLine>
      </div>
    )
  }
  return (
    <div className="shk-units">
      <div className="shk-scroll">
        <div className="shk-prog-units-inner">
          <div className="shk-prog-unit shk-unit-axis" aria-hidden="true">
            <span />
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
            <div className="shk-prog-unit" title={row.title} key={`${row.name}-${index}`}>
              <div className="shk-prog-label">
                <span className="shk-unit-name">
                  <span dir="ltr">{row.name}</span>
                </span>
                <span className="shk-prog-meta">
                  <Badge look="prog" mark={row.badge.tone}>
                    {row.badge.text}
                  </Badge>
                  {row.renamed ? (
                    <Badge look="prog" mark="muted" name="shk-prog-renamed">
                      {row.renamed}
                    </Badge>
                  ) : null}
                  {row.late ? (
                    <Badge look="prog" mark="increase">
                      {row.late}
                    </Badge>
                  ) : null}
                  {row.movement ? <span>{row.movement}</span> : null}
                  {row.manager ? <span>{row.manager}</span> : null}
                </span>
              </div>
              <div className="shk-prog-tags">
                <span>과거</span>
                <span className="now">현재</span>
              </div>
              <div className="shk-prog-tracks">
                <Base units={units} />
                <div className="shk-prog-lane">
                  <LaneMark lane={row.lanes[0]} />
                </div>
                <div className="shk-prog-lane">
                  <LaneMark lane={row.lanes[1]} />
                </div>
              </div>
              <div className="shk-prog-results">
                <span className="past">{laneText(row.past)}</span>
                <span className="now">{laneText(row.now)}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

function CardName(props: { card: ProgressCardView }) {
  const { card } = props
  return (
    <>
      <span className="shk-card-name" title={card.original ? `원본 공정명 ${card.original}` : undefined}>
        {card.name}
      </span>
      {card.cutoff ? <span className="shk-card-cutoff">{card.cutoff}</span> : null}
    </>
  )
}

export function ProgressCard(props: { card: ProgressCardView; onLink?: (screen: string, params: Record<string, string>) => void }) {
  const { card } = props
  if (card.outside) {
    return (
      <Expander
        look="out"
        boxLabel={`진척 ${card.name}`}
        name="shk-prog-out"
        label={
          <>
            <CardName card={card} />
            <span>{card.outsideText}</span>
          </>
        }
      >
        <ProgressUnitsView units={card.units} />
      </Expander>
    )
  }
  const link = (path: string, params: Record<string, string>, icon: string, label: string, key: string) => (
    <a
      className="shk-link"
      href={linkHref(path, params)}
      data-key={key}
      onClick={(event) => {
        if (!props.onLink) return
        event.preventDefault()
        props.onLink(path, params)
      }}
    >
      <Icon name={icon} />
      {label}
    </a>
  )
  return (
    <div className="shk-card-slot" data-process={card.process}>
      <section className="shk-card shk-prog" aria-label={`진척 ${card.name}`} data-highlight={card.highlight ?? undefined} data-key="shk-prog-card">
        <div className="shk-card-head">
          <div>
            <CardName card={card} />
          </div>
          <span className="shk-prog-head-sum">
            {card.highlight ? (
              <Badge look="shk" mark="highlight">
                {card.highlight}
              </Badge>
            ) : null}
            {card.late ? (
              <Badge look="prog" mark="increase">
                {card.late}
              </Badge>
            ) : null}
            {card.past}
            <b>{card.current}</b>
            {card.change ? (
              <span className="shk-prog-delta" data-tone={card.change.tone} title={card.change.help ?? undefined}>
                {card.change.text}
              </span>
            ) : null}
          </span>
        </div>
        <ProgressUnitsView units={card.units} />
      </section>
      {card.links ? (
        <div className="shk-links">
          {link('/process_capa_detail', card.links.detail, 'troubleshoot', '공정 Capa 상세에서 근거 보기', 'shk-detail-link')}
          {link('/space_status', card.links.space, 'grid_view', '도면에서 보기', 'shk-space-link')}
        </div>
      ) : null}
    </div>
  )
}
