// Purpose: 공용 KPI 칸 부품 — 이름 · 큰 값 · 판정 글자(■ 부족 · 경고 · 확보) · 값 아래 회색 줄 · 비교 최대 셋(▲▼ · 부호 · 유불리 색) · 뒤 옅은 꺾은선(칸이 좁으면 숨음)을 한 부품이 그린다(개편 views-19 · views-21 · views-20).
// 글 · 판정 · 방향 · 점은 모두 서버 덩이 그대로이고(결정 4 — 판정 한 길 views-22) 부품은 그리기만 한다. 겉꼴은 공용 .capa-metric(지금
// st.metric(border=True) 잰 꼴 — styles/screens.css)이고, 지금 st.metric 꼴 그대로인 자리(가져오기 창 · 시나리오 관리 시프트 판 — stl ·
// 표준 목표 — stc)는 같은 부품을 그 자리 겉꼴 이름으로 부른다(꼴 바뀜 0).
import type { ReactNode } from 'react'

/** 판정 글자 — 서버가 실은 낱말(부족 · 경고 · 확보)과 판정 갈래(색). 색 없이도 「■ 부족」 글로 읽힌다(UI-ACC-03). */
export type KpiVerdict = { text: string; tone: 'shortage' | 'warning' | 'secure' | string }
/** 비교 줄 하나 — 이름 · 부호 붙은 차이(소수 한 자리 %) · 방향 표지(▲ · ▼ — 앞 달 대비만) · 유불리 tone(increase = 불리 · accent = 유리). */
export type KpiCompare = { label: string; value: string; mark?: string | null; tone?: 'increase' | 'accent' | string | null }
/** 뒤 옅은 꺾은선 — 0~1 점(y 는 위가 0) · 목표 점선 자리 · 대체 글(값 글자 · 풍선 없음). */
export type KpiSpark = { points: [number, number][]; goal: number | null; alt: string }

export type KpiData = {
  label: string
  value: string
  note?: string | null
  tone?: string | null
  verdict?: KpiVerdict | null
  compare?: KpiCompare[] | null
  spark?: KpiSpark | null
}

/** 겉꼴 — card = 공용 지표 카드(.capa-metric), stl = st.metric 꼴(stlike), stc = 표준 목표 지표(stc-metric). */
export type KpiLook = 'card' | 'stl' | 'stc'
const LOOKS: Record<KpiLook, { root: string; label: string; value: string; note: string }> = {
  card: { root: 'capa-metric', label: 'capa-metric-label', value: 'capa-metric-value', note: 'capa-metric-note' },
  stl: { root: 'stl-metric', label: 'stl-metric-label', value: 'stl-metric-value', note: 'stl-metric-note' },
  stc: { root: 'stc-metric', label: 'stc-metric-label', value: 'stc-metric-value', note: 'stc-metric-note' },
}

function join(...names: (string | null | undefined | false)[]): string {
  return names.filter(Boolean).join(' ')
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
 * 「이름 ⓘ」 글 이음(Qual 계산). `className` · `labelClass` · `valueClass` · `noteClass` 는 그 화면 자리 이름을 덧붙이고, `plainNote` 면
 * 회색 줄에 공용 이름(알약)을 달지 않는다(Qual 계산 회색 줄은 알약이 아님 — 그 화면 이름만).
 * 꺾은선은 칸 안 절대 자리 그릇(컨테이너 쿼리 — 칸 크기를 내용으로 정하는 꼴을 건드리지 않음)에 서고 칸이 좁으면 숨는다.
 */
export function KpiCard(props: {
  item: KpiData
  look?: KpiLook
  dataKey?: string | undefined
  testId?: string | undefined
  className?: string | undefined
  labelClass?: string | undefined
  valueClass?: string | undefined
  noteClass?: string | undefined
  plainNote?: boolean
  help?: ReactNode
  labelSpan?: boolean
}) {
  const { item } = props
  const look = LOOKS[props.look ?? 'card']
  const verdict = item.verdict ?? null
  const compare = (item.compare ?? []).slice(0, 3)
  const label = props.help ? (
    props.labelSpan ? (
      <>
        <span>{item.label}</span>
        {props.help}
      </>
    ) : (
      <>
        {item.label} {props.help}
      </>
    )
  ) : (
    item.label
  )
  return (
    <div className={join(look.root, props.className)} data-tone={item.tone ?? undefined} data-key={props.dataKey} data-testid={props.testId} data-spark={item.spark ? '' : undefined}>
      {item.spark ? (
        <div className="capa-metric-spark-box">
          <Sparkline spark={item.spark} />
        </div>
      ) : null}
      <div className={join(look.label, props.labelClass)}>{label}</div>
      {verdict ? (
        <div className={join(look.value, props.valueClass)} data-verdict-row="">
          <span className="capa-metric-number">{item.value}</span>
          <span className="capa-metric-verdict" data-verdict={verdict.tone}>
            <span className="capa-metric-verdict-mark" aria-hidden="true">
              ■
            </span>
            {verdict.text}
          </span>
        </div>
      ) : (
        <div className={join(look.value, props.valueClass)}>{item.value}</div>
      )}
      {item.note ? <div className={join(props.plainNote ? null : look.note, props.noteClass)}>{item.note}</div> : null}
      {compare.length ? (
        <ul className="capa-metric-compare" data-key={props.dataKey ? `${props.dataKey}_compare` : undefined}>
          {compare.map((line) => (
            <li key={line.label}>
              <span className="capa-metric-compare-label">{line.label}</span>{' '}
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
