// Purpose: 공용 달 · 주차 표(규격 K3 month) — 이름 칸(붙박이) + 달 · 주차 칸(칸마다 100px · 가로 굴림)의 읽기 전용 표 한 벌: 머리 줄 · 묶음 줄무늬 · 묶음 경계 선 · 분기 앞 굵은 선 · 새로 생길 열의 회색 뼈대.
// 칸 글은 부르는 쪽이 준 글 그대로다(결정 4) — 정렬 · 찾기 · 내려받기가 있는 표는 공용 읽기 표(ui/DataTable)이고 이 표에는 도구 막대가 없다.
// 묶음 줄무늬는 맨 앞 이름이 바뀔 때마다, 묶음 경계 선은 앞 줄과 처음 갈린 이름 칸부터(깊을수록 가늘게 — periodWidths.boundaryWidth) 긋는다.
// look 은 옮기는 동안만 쓰는 옛 겉 이름이다 — 그 자리 지금 짜임 · 클래스를 그대로 그려 꼴 바뀜 0 으로 한 벌에 모으고 겉 입힘(규격 ④)에서 'kit' 하나로 걷는다:
//  - calc(산출 결과) — 이름 표 · 달 표 두 칸이 나란하고 칸마다 위 손수 가로 막대. 본문이 좁으면 이름 칸이 같은 비율로 줄고 제 막대로 민다.
//  - stc(표준 목표) — 이름 칸이 왼쪽에 붙은 표 하나만. 굴림 상자와 막대는 그 화면(WeekTable)이 쥔다 — 막대 걸음 · 길이 셈이 공용 막대와 달라서다.
// 규격 겉은 이름 칸이 왼쪽에 붙은 표 하나 + 공용 가로 막대다. 가로 자리는 화면 값 칸(`screen` · `name`)에 두어 탭을 다녀와도 남고, 손잡이와 머리 줄은 탭 줄
// 밑에 붙는다(ui/pageHead — UI-DAT-13).
import { useLayoutEffect, useRef, type CSSProperties, type ReactNode, type UIEvent } from 'react'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { HScrollbar, SCROLLBAR_PX } from '../HScrollbar.tsx'
import { usePageHead } from '../pageHead.ts'
import { boundaryWidth, classificationFloorPx, LABEL_SCROLL_LABEL, labelColumnCss, PERIOD_COLUMN_PX } from './periodWidths.ts'
import './periodTable.css'

/** 겉 — kit = 규격 겉. 나머지는 옮기는 동안만 쓰는 옛 겉(규격 ④ 에서 걷는다). */
export type PeriodLook = 'kit' | LegacyPeriodLook
export type LegacyPeriodLook = 'calc' | 'stc'

/** 이름 칸 — 폭(px)은 부르는 쪽(서버)이 준다. `kind` 는 값 칸처럼 읽는 끝 칸의 갈래(예 「미달 첫 달」) — 그 칸 꼴이 다르다. */
export type PeriodLabel = { name: string; label: string; width: number; kind?: string }
/** 달 · 주차 칸 — `strong` 이면 그 칸 앞에 굵은 선(분기가 바뀌는 달). */
export type PeriodColumn = { name: string; label: string; strong?: boolean }
/** 이름 칸 글 — 잘릴 수 있는 글은 `title` 로 온 글을, 누를 것이 든 칸은 `node` 로 그릴 것을 준다. */
export type PeriodName = { text: string; title?: string | undefined; node?: ReactNode }
export type PeriodRow = {
  names: readonly PeriodName[]
  values: readonly string[]
  /** 묶음 차례 — 홀짝이 줄무늬다. */
  group: number
  /** 앞 줄과 처음 갈린 이름 칸 차례 — 없으면 경계 선 없음. */
  bound: number | null
}
/** 다시 받는 동안 새로 생길 열 — 앞 · 뒤 열 이름과 읽기 도구가 읽을 이름. */
export type PeriodSkeleton = { before: readonly string[]; after: readonly string[]; label: (name: string) => string }

export type PeriodTableProps = {
  screen: string
  name: string
  labels: readonly PeriodLabel[]
  periods: readonly PeriodColumn[]
  rows: readonly PeriodRow[]
  skeleton?: PeriodSkeleton | undefined
  /** 표 접근성 이름 — 표 위 제목이 말하면 생략. */
  label?: string | undefined
  look?: PeriodLook
}

type Skin = {
  name: string
  /** 갈래를 단 끝 칸(`kind`). */
  kind: string
  value?: string
  nameTag: 'td' | 'th'
  /** 묶음 줄무늬 · 경계 선을 싣는 법 — mark = 줄 · 칸 표지(선 굵기는 줄의 변수), inline = 줄 이름 + 칸마다 선. */
  lines: 'mark' | 'inline'
  lineVar?: string
}
const SKINS: Record<PeriodLook, Skin> = {
  kit: { name: 'kit-period-name', kind: 'kit-period-name kit-period-kind', nameTag: 'th', lines: 'mark', lineVar: '--c-period-line' },
  calc: { name: 'calc-mt-c', kind: 'calc-mt-c calc-mt-tail', value: 'calc-mt-m', nameTag: 'td', lines: 'mark', lineVar: '--calc-bw' },
  stc: { name: 'stc-week-frozen', kind: 'stc-week-frozen', nameTag: 'th', lines: 'inline' },
}
/** 옛 겉 이름 목록(그물이 읽는다) — 겉 입힘(규격 ④)이 끝나면 'kit' 하나만 남는다. */
export const PERIOD_LOOKS = Object.keys(SKINS) as PeriodLook[]

// 머리 줄은 손잡이(10px) 밑에 붙는다 — 굴림 연동 기준선을 손잡이 높이만큼 안쪽으로.
const PAGEHEAD_INSET = { ['--capa-pagehead-inset' as string]: `${SCROLLBAR_PX}px` } as CSSProperties
const NO_SKELETON: PeriodSkeleton = { before: [], after: [], label: (name) => name }
const total = (labels: readonly PeriodLabel[]) => labels.reduce((sum, item) => sum + item.width, 0)

/** 경계 선 굵기(px — 소수 둘째 자리까지). */
const linePx = (bound: number) => Number(boundaryWidth(bound).toFixed(2))

function inlineLine(bound: number): CSSProperties {
  return { borderTopWidth: `${linePx(bound)}px`, borderTopStyle: 'solid', borderTopColor: 'var(--capa-border-strong)' }
}

/** 표 하나 — `part` 는 이름 칸만 · 달 칸만 · 둘 다. 둘 다면 이름 칸이 왼쪽에 붙는다(칸마다 앞 칸 폭 합만큼 들임). */
function Sheet(props: Omit<PeriodTableProps, 'screen' | 'name'> & { part: 'names' | 'periods' | 'both'; className?: string; style: CSSProperties }) {
  const { part, labels, periods, rows } = props
  const look = props.look ?? 'kit'
  const skin = SKINS[look]
  const { before, after, label: spoken } = props.skeleton ?? NO_SKELETON
  const names = part !== 'periods'
  const values = part !== 'names'
  const wide = total(labels)
  const left = (index: number): CSSProperties | undefined => (part === 'both' ? { left: labels.slice(0, index).reduce((sum, item) => sum + item.width, 0) } : undefined)
  const last = (item: PeriodLabel, index: number) => (index === labels.length - 1 ? (item.kind ? '' : true) : undefined)
  const nameClass = (item: PeriodLabel) => (item.kind ? skin.kind : skin.name)
  const boneClass = skin.value ? `${skin.value} capa-skeleton-cell` : 'capa-skeleton-cell'
  const bone = <span className="capa-skeleton-bar" />
  const boneHead = (name: string) => (
    <th key={`s${name}`} scope="col" className={boneClass} data-skeleton="" aria-label={spoken(name)}>
      {bone}
    </th>
  )
  const boneCell = (name: string, style: CSSProperties | undefined) => (
    <td key={`s${name}`} className={boneClass} data-skeleton="" aria-hidden="true" style={style}>
      {bone}
    </td>
  )
  const Name = skin.nameTag
  return (
    <table className={props.className} aria-label={props.label} style={props.style}>
      <colgroup>
        {names ? labels.map((item) => <col key={item.name} style={{ width: part === 'both' ? item.width : `${(item.width / Math.max(wide, 1)) * 100}%` }} />) : null}
        {values
          ? [...before.map((name) => `s${name}`), ...periods.map((item) => item.name), ...after.map((name) => `s${name}`)].map((key) => <col key={key} style={{ width: PERIOD_COLUMN_PX }} />)
          : null}
      </colgroup>
      <thead className="capa-pagehead-row">
        <tr>
          {names
            ? labels.map((item, index) => (
                <th key={item.name} scope="col" className={nameClass(item)} data-kind={item.kind} data-last={last(item, index)} style={left(index)}>
                  {item.label}
                </th>
              ))
            : null}
          {values ? (
            <>
              {before.map(boneHead)}
              {periods.map((item) => (
                <th key={item.name} scope="col" className={skin.value} data-quarter={item.strong || undefined}>
                  {item.label}
                </th>
              ))}
              {after.map(boneHead)}
            </>
          ) : null}
        </tr>
      </thead>
      <tbody>
        {rows.map((row, rowIndex) => {
          const odd = row.group % 2 === 1
          const { bound } = row
          const marked = skin.lines === 'mark'
          const line = !marked && bound !== null ? inlineLine(bound) : undefined
          const mark = (index: number) => (marked && bound !== null && index >= bound ? '' : undefined)
          const rowStyle = marked && bound !== null ? ({ [skin.lineVar ?? '']: `${look === 'calc' ? boundaryWidth(bound) : linePx(bound)}px` } as CSSProperties) : undefined
          return (
            // oxlint-disable-next-line react/no-array-index-key -- 줄 이름이 없는 보기 표(줄을 옮기지 않는다)
            <tr key={rowIndex} data-odd={marked && odd ? true : undefined} data-group={marked ? undefined : odd ? 'odd' : 'even'} style={rowStyle}>
              {names
                ? row.names.map((cell, index) => {
                    const item = labels[index]
                    if (!item) return null
                    return (
                      <Name
                        key={item.name}
                        scope={Name === 'th' ? 'row' : undefined}
                        className={nameClass(item)}
                        data-kind={item.kind}
                        data-last={last(item, index)}
                        data-bound={mark(index)}
                        title={cell.title || undefined}
                        style={line && bound !== null && index >= bound ? { ...left(index), ...line } : left(index)}
                      >
                        {cell.node ?? cell.text}
                      </Name>
                    )
                  })
                : null}
              {values ? (
                <>
                  {before.map((name) => boneCell(name, line))}
                  {row.values.map((value, index) => (
                    <td key={periods[index]?.name ?? index} className={skin.value} data-quarter={periods[index]?.strong || undefined} data-bound={mark(labels.length)} style={line}>
                      {value}
                    </td>
                  ))}
                  {after.map((name) => boneCell(name, line))}
                </>
              ) : null}
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

/** 달 · 주차 칸이 차지하는 폭(px) — 뼈대 열까지. */
function periodsPx(props: Pick<PeriodTableProps, 'periods' | 'skeleton'>): number {
  return (props.periods.length + (props.skeleton?.before.length ?? 0) + (props.skeleton?.after.length ?? 0)) * PERIOD_COLUMN_PX
}

/** 기억한 가로 자리로 되돌리고(탭을 다녀오면 보던 자리) 옮길 때마다 적는 손잡이. */
function useHeldScroll(screen: string, name: string) {
  const box = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const element = box.current
    if (!element) return
    const held = readScreenValue(screen, `${name}.scrollLeft`, 0)
    if (held && element.scrollLeft !== held) element.scrollLeft = held
  }, [screen, name])
  const onScroll = (event: UIEvent<HTMLDivElement>) => writeScreenValue(screen, `${name}.scrollLeft`, event.currentTarget.scrollLeft)
  return { box, onScroll }
}

/** 이름 표 · 달 표 두 칸(옛 겉 calc). */
function SplitPeriods(props: PeriodTableProps) {
  const { name, labels } = props
  const widths = labels.map((item) => item.width)
  const names = useRef<HTMLDivElement>(null)
  const { box: months, onScroll } = useHeldScroll(props.screen, name)
  usePageHead(names, ':scope > table > thead')
  usePageHead(months, ':scope > table > thead')
  return (
    <div className="calc-mt" data-testid={`month-table-${name}`} data-key={name} style={{ ['--calc-mt-label' as string]: labelColumnCss(widths) }}>
      <div className="calc-mt-labels" data-key={`${name}_label_canvas`}>
        <HScrollbar target={names} label={LABEL_SCROLL_LABEL} dataKey={`${name}_label_scrollbar`} className="capa-pagehead-bar" />
        <div className="calc-mt-lscroll capa-hscroll-target capa-pagehead-box" ref={names} data-key={`${name}_label_scroll`} style={PAGEHEAD_INSET}>
          <Sheet {...props} part="names" className="calc-mt-ltable" style={{ minWidth: classificationFloorPx(widths) }} />
        </div>
      </div>
      <div className="calc-mt-months" data-key={`${name}_month_region`}>
        <HScrollbar target={months} dataKey={`${name}_scrollbar`} className="capa-pagehead-bar" />
        <div className="calc-mt-scroll capa-hscroll-target capa-pagehead-box" ref={months} onScroll={onScroll} data-key={`${name}_month_scroll`} style={PAGEHEAD_INSET}>
          <Sheet {...props} part="periods" className="calc-mt-mtable" style={{ width: periodsPx(props) }} />
        </div>
      </div>
    </div>
  )
}

/** 규격 겉 — 이름 칸이 왼쪽에 붙은 표 하나와 그 위 공용 가로 막대(이름 칸 폭만큼 들여 달 칸 위에만 선다). */
function PinnedPeriods(props: PeriodTableProps) {
  const { box, onScroll } = useHeldScroll(props.screen, props.name)
  const frozen = total(props.labels)
  const width = frozen + periodsPx(props)
  usePageHead(box, ':scope > table > thead')
  return (
    <div className="kit-period" data-key={props.name}>
      <HScrollbar target={box} inset={frozen} style={{ paddingLeft: frozen }} dataKey={`${props.name}_scrollbar`} className="capa-pagehead-bar" passVertical />
      <div className="kit-period-box capa-hscroll-target capa-pagehead-box" ref={box} onScroll={onScroll} style={PAGEHEAD_INSET}>
        <Sheet {...props} part="both" style={{ width, minWidth: width }} />
      </div>
    </div>
  )
}

export function PeriodTable(props: PeriodTableProps) {
  if (props.look === 'calc') return <SplitPeriods {...props} />
  if (props.look === 'stc') {
    const width = total(props.labels) + periodsPx(props)
    return <Sheet {...props} part="both" style={{ width, minWidth: width }} />
  }
  return <PinnedPeriods {...props} />
}
