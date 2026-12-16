// Purpose: 공용 KPI 칸(규격 K10) — 이름 · 큰 값(단위) · 판정 글자(■ 부족 · 경고 · 확보 — 네모만 판정 색) · 값 아래 회색 줄 · 비교 최대 셋(▲▼ · 부호 · 유불리 색) · 뒤 옅은 꺾은선(칸이 좁으면 숨음) · 갈 곳(링크) · 둘째 값 · 오른쪽 곁 자리를 한 부품이 그린다.
// 글 · 판정 · 방향 · 점은 모두 서버 덩이 그대로이고(결정 4 — 판정 한 길) 부품은 그리기만 한다. 작업 면 위 한 줄 값 띠는 ui/ValueBand 다.
// look 은 옮기는 동안만 쓰는 옛 겉 이름이다 — 그 자리 지금 짜임 · 클래스를 그대로 그려 꼴 바뀜 0 으로 한 벌에 모으고, 겉 입힘(규격 ④)에서 'kit' 하나로
// 걷는다: card = 공용 지표 카드(.capa-metric — 왼쪽 상태색 띠), stl = st.metric 꼴(가져오기 창 · 시프트 판), stc = 표준 목표 지표, shk = 진척 비교 요약.
import { Fragment, type ReactNode } from 'react'
import { VerdictMark, type VerdictLook } from './VerdictMark.tsx'
import './kpiCard.css'

/** 판정 글자 — 서버가 실은 낱말(부족 · 경고 · 확보)과 판정 갈래(색). 색 없이도 「■ 부족」 글로 읽힌다(UI-ACC-03). */
export type KpiVerdict = { text: string; tone: 'shortage' | 'warning' | 'secure' | string }
/** 비교 줄 하나 — 이름 · 부호 붙은 차이(소수 한 자리 %) · 방향 표지(▲ · ▼ — 앞 달 대비만) · 유불리 tone(increase = 불리 · accent = 유리). */
export type KpiCompare = { label: string; value: string; mark?: string | null; tone?: 'increase' | 'accent' | string | null }
/** 뒤 옅은 꺾은선 — 0~1 점(y 는 위가 0) · 목표 점선 자리 · 대체 글(값 글자 · 풍선 없음). */
export type KpiSpark = { points: [number, number][]; goal: number | null; alt: string }

export type KpiData = {
  label: string
  /** 큰 값 — 글이면 큰 수 꼴, 짜 넣은 글(굵은 수 · 낱말 줄)이면 본문 크기 줄. */
  value: ReactNode
  /** 값 뒤 작은 단위(규격 겉 — 옛 겉 자리는 단위가 서버 값 글 안에 있다). */
  unit?: string | null
  /** 이름 곁 조건 글(예 「(목표 110%)」). */
  aside?: string | null
  note?: string | null
  /** 회색 줄이 여럿일 때. */
  notes?: readonly string[]
  tone?: string | null
  verdict?: KpiVerdict | null
  compare?: KpiCompare[] | null
  spark?: KpiSpark | null
}

/** 겉 — kit = 규격 겉. 나머지는 옮기는 동안만 쓰는 옛 겉(규격 ④ 에서 걷는다). */
export type KpiLook = 'kit' | LegacyKpiLook
export type LegacyKpiLook = 'card' | 'stl' | 'stc' | 'shk'
type Skin = {
  root: string
  label: string
  value: string
  note: string
  /** 짜 넣은 값 줄 · 이름 곁 조건 글 · 오른쪽 곁 자리가 있을 때 값 쪽을 묶는 칸. */
  rich: string
  aside: string
  figure: string
  verdict: VerdictLook
  /** 이름 · 값 · 회색 줄을 세우는 요소. */
  tag: 'div' | 'span'
}
const METRIC = { rich: '', aside: '', figure: '', verdict: 'metric', tag: 'div' } as const
const SKINS: Record<KpiLook, Skin> = {
  kit: { root: 'kit-kpi', label: 'kit-kpi-label', value: 'kit-kpi-value', note: 'kit-kpi-note', rich: 'kit-kpi-line', aside: 'kit-kpi-aside', figure: 'kit-kpi-figure', verdict: 'kit', tag: 'div' },
  card: { ...METRIC, root: 'capa-metric', label: 'capa-metric-label', value: 'capa-metric-value', note: 'capa-metric-note' },
  stl: { ...METRIC, root: 'stl-metric', label: 'stl-metric-label', value: 'stl-metric-value', note: 'stl-metric-note' },
  stc: { ...METRIC, root: 'stc-metric', label: 'stc-metric-label', value: 'stc-metric-value', note: 'stc-metric-note' },
  shk: { root: 'shk-kpi', label: 'shk-kpi-label', value: 'shk-kpi-value', note: 'shk-kpi-note', rich: 'shk-prog-line', aside: 'shk-prog-target', figure: 'shk-prog-total-figure', verdict: 'metric', tag: 'span' },
}
/** 옛 겉 이름 목록(그물이 읽는다) — 겉 입힘(규격 ④)이 끝나면 'kit' 하나만 남는다. */
export const KPI_LOOKS = Object.keys(SKINS) as KpiLook[]

function join(...names: (string | null | undefined | false)[]): string | undefined {
  return names.filter(Boolean).join(' ') || undefined
}

const SPARK_W = 64
const SPARK_H = 26

/** 옅은 꺾은선(손 SVG) — 필요 단축 누적 진척 띠의 꺾은선과 같은 그림(그 띠는 크기 · 이름을 주어 부른다). 값 글자 · 풍선은 없고 대체 글만. */
export function Sparkline(props: { spark: KpiSpark; width?: number; height?: number; className?: string }) {
  const { spark } = props
  const width = props.width ?? SPARK_W
  const height = props.height ?? SPARK_H
  const point = ([x, y]: [number, number]) => [2 + (width - 4) * x, 3 + (height - 6) * y] as const
  const points = spark.points.map(point)
  const end = points[points.length - 1]
  const goalY = spark.goal === null ? null : 3 + (height - 6) * spark.goal
  return (
    <svg className={props.className ?? 'capa-metric-spark'} width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={spark.alt}>
      {goalY !== null ? <line x1="2" y1={goalY} x2={width - 2} y2={goalY} stroke="var(--capa-text-muted)" strokeDasharray="3 3" /> : null}
      <polyline fill="none" stroke="var(--capa-accent)" strokeWidth="2" points={points.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ')} />
      {end ? <circle cx={end[0]} cy={end[1]} r="3.5" fill="var(--capa-accent)" stroke="var(--capa-surface)" strokeWidth="1.5" /> : null}
    </svg>
  )
}

/**
 * KPI 칸 하나. `help` 는 그 화면의 ⓘ 부품(이름 곁) — `labelSpan` 이면 이름을 <span> 으로 싸 ⓘ 와 나란히(공정 Capa 상세 · 제약), 아니면
 * 「이름 ⓘ」 글 이음(Qual 계산). `className` · `labelClass` · `noteClass` 는 그 화면 자리 이름을 덧붙이고, `plainNote` 면
 * 회색 줄에 공용 이름(알약)을 달지 않는다(Qual 계산 회색 줄은 알약이 아님 — 그 화면 이름만).
 * `more` 는 같은 칸에 이어 서는 둘째 값, `beside` 는 값 오른쪽 곁 자리(견줌 막대 · 바뀐 몫)다. `link` 를 주면 큰 값이 갈 곳을 여는 링크다.
 * 꺾은선은 칸 안 절대 자리 그릇(컨테이너 쿼리 — 칸 크기를 내용으로 정하는 꼴을 건드리지 않음)에 서고 칸이 좁으면 숨는다.
 */
export function KpiCard(props: {
  item: KpiData
  more?: readonly KpiData[] | undefined
  beside?: ReactNode
  look?: KpiLook
  dataKey?: string | undefined
  testId?: string | undefined
  className?: string | undefined
  labelClass?: string | undefined
  noteClass?: string | undefined
  plainNote?: boolean
  help?: ReactNode
  labelSpan?: boolean
  link?: { href: string; onOpen?: () => void } | undefined
}) {
  const { item, more = [], beside, link } = props
  const look = props.look ?? 'kit'
  const skin = SKINS[look]
  const Tag = skin.tag
  const compare = (item.compare ?? []).slice(0, 3)

  const name = (data: KpiData, help: ReactNode) => {
    const text = data.aside ? (
      <>
        {data.label} <span className={skin.aside}>{data.aside}</span>
      </>
    ) : (
      data.label
    )
    if (!help) return text
    if (!props.labelSpan)
      return (
        <>
          {text} {help}
        </>
      )
    return (
      <>
        <span>{text}</span>
        {help}
      </>
    )
  }
  const shown = (data: KpiData) => {
    if (typeof data.value !== 'string') return <Tag className={skin.rich}>{data.value}</Tag>
    const value = (
      <>
        {data.value}
        {data.unit ? <span className="kit-kpi-unit">{data.unit}</span> : null}
      </>
    )
    const linked =
      link && data === item ? (
        <a
          className="kit-kpi-link"
          href={link.href}
          aria-label={`${data.label} ${data.value}${data.unit ?? ''} 열기`}
          onClick={(event) => {
            if (!link.onOpen || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey) return
            event.preventDefault()
            link.onOpen()
          }}
        >
          {value}
        </a>
      ) : (
        value
      )
    if (!data.verdict) return <Tag className={skin.value}>{linked}</Tag>
    return (
      <Tag className={skin.value} data-verdict-row="">
        <span className={look === 'kit' ? 'kit-kpi-number' : 'capa-metric-number'}>{linked}</span>
        <VerdictMark look={skin.verdict} tone={data.verdict.tone} text={data.verdict.text} />
      </Tag>
    )
  }
  const notes = (data: KpiData) =>
    (data.notes ?? (data.note ? [data.note] : [])).map((note) => (
      <Tag className={join(props.plainNote ? null : skin.note, props.noteClass)} key={note}>
        {note}
      </Tag>
    ))

  const body = (
    <>
      <Tag className={join(skin.label, props.labelClass)}>{name(item, props.help)}</Tag>
      {shown(item)}
      {notes(item)}
    </>
  )
  return (
    <div className={join(skin.root, props.className)} data-tone={item.tone ?? undefined} data-key={props.dataKey} data-testid={props.testId} data-spark={item.spark ? '' : undefined}>
      {item.spark ? (
        <div className={look === 'kit' ? 'kit-kpi-spark-box' : 'capa-metric-spark-box'}>
          <Sparkline spark={item.spark} {...(look === 'kit' ? { className: 'kit-kpi-spark' } : {})} />
        </div>
      ) : null}
      {beside ? <div className={skin.figure}>{body}</div> : body}
      {beside}
      {more.map((data) => (
        <Fragment key={data.label}>
          <Tag className={skin.label}>{name(data, null)}</Tag>
          {shown(data)}
          {notes(data)}
        </Fragment>
      ))}
      {compare.length ? (
        <ul className={look === 'kit' ? 'kit-kpi-compare' : 'capa-metric-compare'} data-key={props.dataKey ? `${props.dataKey}_compare` : undefined}>
          {compare.map((line) => (
            <li key={line.label}>
              <span className={look === 'kit' ? undefined : 'capa-metric-compare-label'}>{line.label}</span>{' '}
              <span className="capa-delta" data-tone={line.tone ?? undefined}>
                {line.mark ? `${line.mark} ` : ''}
                {line.value}
              </span>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  )
}
