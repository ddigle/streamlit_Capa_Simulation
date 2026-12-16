// Purpose: 표준 목표 결과 상자 본문 — 주차 표(제목 줄 · CSV · 표시 범위 · 표) · 빈 결과 한 줄 · 로직 분석(지표 · 식 세 줄 · 비중 · 기여 표) · 「데이터 Error」 마크.
// 수 · 글은 모두 서버 덩이 그대로다(결정 4).
import type { TableBlock } from '../../api/types.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { KpiCard } from '../../ui/kit/KpiCard.tsx'
import type { DayRange } from '../../ui/newColumns.ts'
import { SCREEN, type Body, type ErrorBlock, type MetricItem, type SmallTable, type Texts } from './api.ts'
import { WeekTable } from './WeekTable.tsx'
import { Expander } from './widgets.tsx'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'

export function asTable(table: SmallTable): TableBlock {
  return {
    columns: table.columns.map((column) => ({
      name: column.name,
      label: column.label,
      kind: column.kind ?? 'text',
      align: column.align ?? 'left',
      ...(column.help ? { help: column.help } : {}),
    })),
    rows: table.rows,
    height: table.height ?? 'content',
    // 표 도구 막대 CSV 자리(getJson 이 바꾼 것)는 그대로 넘긴다.
    ...(table.csv !== undefined ? { csv: table.csv } : {}),
  }
}

export function ErrorMark(props: { error: ErrorBlock }) {
  if (props.error.line) return <EmptyLine look="line">{props.error.line}</EmptyLine>
  return (
    // 자리에는 마크만 — 글은 ST-20 알림(알림창 · Alarm)으로만 간다(지금 data_error_mark).
    <DataErrorMark code={props.error.code} text={props.error.mark} next={props.error.next} />
  )
}

/** 서버 글의 `…` 를 글자 표지로(지금 st.caption 마크다운과 같은 꼴). */
export function inlineCode(text: string) {
  return text.split('`').map((part, index) =>
    index % 2 === 1 ? (
      <code key={index} className="stc-inline-code">
        {part}
      </code>
    ) : (
      part
    ),
  )
}

/** 지표 — 공용 KPI 칸 부품을 지금 st.metric(테두리 없음) 꼴 이름으로(개편 views-19 ③ — 값만, 꼴 그대로). */
function Metric(props: { item: MetricItem }) {
  return <KpiCard item={props.item} look="stc" testId="stc-metric" />
}

export function WeeklyBody(props: {
  body: Extract<Body, { kind: 'weekly' }>
  csvHref: string
  texts: Texts
  onPage: (page: number) => void
  /** 화면 조회일 — 고른 값 · 지금 답의 값(주차 표 새 열 뼈대 판정 — 리드 L21 D9). */
  dates?: { asked: DayRange | null; shown: DayRange | null; bounds?: DayRange | null } | undefined
}) {
  const { body } = props
  const [missingOpen, setMissingOpen] = useScreenValue(SCREEN, 'missing.open', false)
  return (
    <>
      {body.missing ? (
        // 알림에 싣기에 큰 누락 목록만 결과 상자 안 펼침에 남는다(지금 「누락 공정·주차 확인」).
        <Expander label={props.texts.missing_title} open={missingOpen} onToggle={setMissingOpen} testId="stc-missing">
          {/* 지금 toolbar_clearance — 표가 펼침의 첫 요소라 도구 막대가 펼침 머리를 덮지 않게 띄운다(standard_target_capa.py 1277). 지금 머리
              아래 → 표 위 53px(가름줄 1 + 본문 위 14 + st.space 24 + 칸 사이 14, 두 앱 장면 w12-screens-misc stc)에서 펼침 한 벌 몸 위
              (가름줄 1 + 안쪽 14) · 표 위 30 을 뺀 8px. */}
          <div className="capa-table-room" aria-hidden="true" style={{ height: 8 }} />
          <DataTable screen={SCREEN} name="missing" table={asTable(body.missing)} label={props.texts.missing_title} />
        </Expander>
      ) : null}
      <div className="stc-heading-row" data-testid="stc-weekly-heading">
        <h3 className="stc-subheader">{body.heading}</h3>
        <a className="stc-button stc-button-row" href={props.csvHref} download={body.csv.name} data-testid="stc-weekly-csv">
          <Icon name="download" />
          <span>{props.texts.csv}</span>
        </a>
        {body.table.page ? (
          <div className="stc-select stc-page-select">
            <select
              aria-label="표시 범위"
              value={body.table.page.index}
              onChange={(event) => props.onPage(Number(event.target.value))}
            >
              {body.table.page.options.map((option, index) => (
                <option key={option} value={index}>
                  {option}
                </option>
              ))}
            </select>
            <Icon name="expand_more" className="stc-select-chevron" />
          </div>
        ) : null}
      </div>
      {body.table.empty ? (
        <p className="stc-caption">{body.table.empty}</p>
      ) : (
        <WeekTable screen={SCREEN} name="weekly" table={body.table} label={body.heading} dates={props.dates} />
      )}
    </>
  )
}

export function LogicBody(props: { body: Extract<Body, { kind: 'logic' }> }) {
  const { body } = props
  const result = body.result
  return (
    <div className="stc-logic" data-testid="stc-logic">
      <h3 className="stc-subheader">{body.heading}</h3>
      {body.empty ? <p className="stc-caption">{body.empty}</p> : null}
      {body.error ? <ErrorMark error={body.error} /> : null}
      {result ? (
        <>
          <h4 className="stc-h4">{result.heading}</h4>
          {result.metrics.map((row, index) => (
            <div key={index} className="stc-metric-grid">
              {row.map((item) => (
                <Metric key={item.label} item={item} />
              ))}
            </div>
          ))}
          <pre className="stc-code" data-testid="stc-formula">
            <code>{result.formula}</code>
          </pre>
          <div className="stc-metric-row">
            {result.share.map((item) => (
              <Metric key={item.label} item={item} />
            ))}
          </div>
          <h4 className="stc-h4">{result.contribution_heading}</h4>
          <p className="stc-caption">{inlineCode(result.contribution_caption)}</p>
          <DataTable
            screen={SCREEN}
            name="contribution"
            table={asTable(result.contribution)}
            label={result.contribution_heading}
          />
        </>
      ) : null}
    </div>
  )
}
