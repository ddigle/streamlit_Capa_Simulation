// Purpose: HOME 「Capa 요약」 접힌 상자 몸통 — 사람이 쓴 공용 요약 글을 서버 표지 자리(home/summary_note.spans) 그대로 그린다. 링크 낱말(「26.12 Pre B/D」)은
// 점선 밑줄 표지 · 올림 · 초점이면 그 칸 값 풍선 · 누름 · Enter 면 그 구획으로 세로 굴림 + 월 칸을 그 달로 가로 굴림만 한다(도착 깜빡임 · 테 빛 없음 — UI-NAV-02).
// 글 · 자리 · 풍선 값은 모두 서버 덩이 그대로다(결정 4 — 공정 표시명 · 판정은 서버 몫). 자리는 코드 포인트 차례(서버 파이썬 글자 차례와 같음)라
// 글을 Array.from 으로 갈라 자른다. 표지가 없으면 지금과 같은 DOM(글 한 덩이)이다.
// 달 · 퍼센트 · 「경고」 · 「확보」 는 굵게, 「부족」 은 KPI 칸과 같은 판정 글자(VerdictMark — 네모만 판정 색 · 낱말은 본문 색), 링크 글 앞 달도 굵게.
import { Fragment, type ReactNode } from 'react'
import { useTip, TipBubble } from '../../ui/Tip.tsx'
import { landing, type RailItem } from '../../ui/SectionRail.tsx'
import { VerdictMark } from '../../ui/VerdictMark.tsx'
import './summary.css'

/** 풍선 값 — 확보율 · 판정(서버 판정 이름과 낱말) · 가용 · 소요(그림 풍선과 같은 꼴 「12.0대」). */
export type SummaryTip = { rate: string | null; verdict: string | null; word: string | null; avail: string; need: string }
/** 링크 자리 — 달 · 공정 표시명 · 이을 구획(오른쪽 차례 줄 키) · 달 칸 번호 · 풍선 값. */
export type SummaryLinkSpan = { start: number; end: number; kind: 'link'; month: string; process: string; section: string; m: number; tip: SummaryTip }
/** 판정 글자 자리(「부족」 하나 — tone 은 서버 판정 이름). */
export type SummaryVerdictSpan = { start: number; end: number; kind: 'verdict'; tone: string }
export type SummarySpan = SummaryLinkSpan | SummaryVerdictSpan | { start: number; end: number; kind: string }
export type SummarySpans = { items: SummarySpan[] }

function calm(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

/** 풍선 조각 하나 — 판정 갈래(tone)가 있으면 판정 글자(VerdictMark)로 그린다. */
type TipPart = { text: string; tone?: string | undefined }

/** 풍선 머리 「26.12 · Pre B/D — 」 와 조각(확보율 · 판정 낱말 · 가용 · 소요 — 값이 없는 칸은 뺌). 맨 글(summaryTipText)과 풍선 몸(TipBody)이 이 하나에서 짓는다. */
function tipParts(item: SummaryLinkSpan): { head: string; parts: TipPart[] } {
  const { tip } = item
  const parts: TipPart[] = []
  if (tip.rate !== null) parts.push({ text: `확보율 ${tip.rate}` })
  if (tip.word) parts.push({ text: tip.word, tone: tip.verdict ?? undefined })
  parts.push({ text: `가용 ${tip.avail}` }, { text: `소요 ${tip.need}` })
  return { head: `${item.month} · ${item.process} — `, parts }
}

/** 풍선 맨 글 — 「26.12 · Pre B/D — 확보율 96% · 부족 · 가용 12.0대 · 소요 13.0대」(풍선 몸과 같은 글 · 판정 네모 없이). */
export function summaryTipText(item: SummaryLinkSpan): string {
  const { head, parts } = tipParts(item)
  return head + parts.map((part) => part.text).join(' · ')
}

/** 누른 링크의 구획 · 달로 — 세로는 그 구획 머리를 붙는 구획 띠 밑(SectionRail.landing)으로, 가로는 달 칸 번호 × 칸 폭. */
export function goToCell(from: HTMLElement, item: SummaryLinkSpan, rail: readonly RailItem[], monthWidth: number): void {
  const behavior: ScrollBehavior = calm() ? 'auto' : 'smooth'
  const months = from.closest('.capa-home')?.querySelector<HTMLElement>('[data-key=production_lob_month_scroll]')
  months?.scrollTo({ left: item.m * monthWidth, behavior })
  const row = rail.find((entry) => entry.key === item.section)
  const box = from.closest<HTMLElement>('.capa-screen')
  if (!row || !box) return
  const root = from.closest('.capa-rail-frame') ?? document
  const head = root.querySelector(row.target)
  const mark = row.anchor ? root.querySelector(row.anchor) : head
  if (!mark) return
  const top = box.scrollTop + mark.getBoundingClientRect().top - box.getBoundingClientRect().top - landing(box, head)
  box.scrollTo({ top: Math.max(0, top), behavior })
}

/** 풍선 몸 — 글은 summaryTipText 와 같은 조각이고 판정 낱말만 판정 글자(VerdictMark). */
function TipBody(props: { item: SummaryLinkSpan }) {
  const { head, parts } = tipParts(props.item)
  return (
    <>
      {head}
      {parts.map((part, at) => (
        <Fragment key={at}>
          {at ? ' · ' : null}
          {part.tone ? <VerdictMark tone={part.tone} text={part.text} /> : part.text}
        </Fragment>
      ))}
    </>
  )
}

function SummaryLink(props: { item: SummaryLinkSpan; text: string; rail: readonly RailItem[]; monthWidth: number }) {
  const tip = useTip('center')
  const month = props.text.startsWith(props.item.month) ? props.item.month : ''
  return (
    <>
      <button
        type="button"
        className="capa-summary-link"
        data-section={props.item.section}
        aria-describedby={tip.id}
        {...tip.handlers}
        onClick={(event) => {
          // 누르면(마우스 · Enter) 풍선을 먼저 닫는다 — 키보드 초점 풍선은 고정이 아니라 굴려도 따라 다시 재지 않아, 표지가 창 밖으로 나간 뒤 그 자리에 남는다.
          tip.hide()
          goToCell(event.currentTarget, props.item, props.rail, props.monthWidth)
        }}
      >
        {month ? <strong>{month}</strong> : null}
        {props.text.slice(month.length)}
      </button>
      <TipBubble tip={tip} text={summaryTipText(props.item)}>
        <TipBody item={props.item} />
      </TipBubble>
    </>
  )
}

export function SummaryNote(props: { text: string; spans?: SummarySpans | undefined; rail: readonly RailItem[]; monthWidth: number }) {
  const items = [...(props.spans?.items ?? [])].sort((a, b) => a.start - b.start)
  if (!items.length) return <div className="capa-summary-note">{props.text}</div>
  const chars = Array.from(props.text)
  const parts: ReactNode[] = []
  let at = 0
  for (const item of items) {
    if (item.start < at || item.end <= item.start || item.end > chars.length) continue
    if (item.start > at) parts.push(chars.slice(at, item.start).join(''))
    const text = chars.slice(item.start, item.end).join('')
    if (item.kind === 'link') {
      parts.push(<SummaryLink key={item.start} item={item as SummaryLinkSpan} text={text} rail={props.rail} monthWidth={props.monthWidth} />)
    } else if (item.kind === 'verdict') {
      parts.push(<VerdictMark key={item.start} tone={(item as SummaryVerdictSpan).tone} text={text} />)
    } else if (item.kind === 'bold') {
      parts.push(<strong key={item.start}>{text}</strong>)
    } else {
      parts.push(text)
    }
    at = item.end
  }
  if (at < chars.length) parts.push(chars.slice(at).join(''))
  return <div className="capa-summary-note">{parts}</div>
}
