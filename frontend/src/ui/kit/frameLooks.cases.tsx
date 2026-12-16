// Purpose: 시험 견본 — KPI 칸 · 달 · 주차 표 · 월 시트 틀 · 그림 틀 옛 겉 상자(cs · plan)가 화면마다 서는 꼴(합성 DEMO 값)을 이름마다 하나씩 그린다. frameLooks.test.tsx 가 그려 낸 글을 옮기기 전 표(frameLooks.table.ts)와 견준다.
import type { ReactElement } from 'react'
import type { FigurePayload } from '../../charts/index.ts'
import { GapMain } from '../../screens/available_equipment_status/Gap.tsx'
import { GAP_EMPTY, type ViewData } from '../../screens/available_equipment_status/api.ts'
import { MonthTable, type MonthTableBlock } from '../../screens/calculation_result/MonthTable.tsx'
import { SheetCanvas } from '../../screens/constraint_simulation/index.tsx'
import { Help as CsHelp } from '../../screens/constraint_simulation/widgets.tsx'
import { HomeBoard } from '../../screens/home/HomeBoard.tsx'
import type { BoardLayout } from '../../screens/home/types.ts'
import { SplitTable, type Layout } from '../../screens/load_conversion/ConversionTab.tsx'
import type { Frame } from '../../screens/process_capa_detail/api.ts'
import { Canvas } from '../../screens/process_capa_detail/Canvas.tsx'
import { ProgressSummaryView, type ProgressSummary } from '../../screens/required_shortening/progress.tsx'
import type { WeekTable as WeekTablePayload } from '../../screens/standard_target_capa/api.ts'
import { WeekTable } from '../../screens/standard_target_capa/WeekTable.tsx'
import { Icon } from '../Icon.tsx'
import { Metric as LikeMetric } from '../stlike/stlike.tsx'
import { Help } from '../Tip.tsx'
import { ValueBand } from '../ValueBand.tsx'
import { FigureFrame } from './FigureFrame.tsx'
import { KpiCard, type KpiData } from './KpiCard.tsx'

const none = () => undefined
const MINUS = '−'
const LOWEST: KpiData = {
  label: '최저 확보율',
  value: '93.8%',
  tone: 'critical',
  note: '28.02',
  verdict: { text: '부족', tone: 'shortage' },
  compare: [
    { label: '앞 달 대비', value: `${MINUS}7.5%`, mark: '▼', tone: 'increase' },
    { label: '확보 기준 대비', value: `${MINUS}16.3%` },
  ],
  spark: { points: [[0, 0.2], [0.5, 1], [1, 0.4]], goal: 0.1, alt: '26.01–26.03 달별 확보율 꺾은선' },
}
const PROGRESS: ProgressSummary = {
  total: {
    label: '단축 필요일수 합계',
    target: '(목표 110%)',
    value: '2,175일',
    notes: ['필요 시점 지난 5대 빼고 견줌'],
    bars: [
      { tag: '과거', share: 7, text: '158일', now: false },
      { tag: '현재', share: 100, text: '2,175일', now: true },
    ],
    change: { text: '2017일 늘어남', tone: 'increase' },
  },
  units: {
    label: '호기 변동',
    counts: [
      { label: '개선', value: 2, tone: 'accent' },
      { label: '변동 없음', value: 2, tone: null },
    ],
    virtualLabel: '신규 투자(추가N)',
    virtual: [0, 6],
  },
  reference: { label: '기준선', name: 'DEMO 기준선', lines: ['저장 2026-10-13', '조회 26.11–27.12'] },
} as unknown as ProgressSummary

const MONTHS: MonthTableBlock = {
  columns: [
    { name: '공정', label: '공정', kind: 'class' },
    { name: '제품', label: '제품', kind: 'class' },
    ...['202611', '202612', '202701'].map((name) => ({ name, label: `${name.slice(2, 4)}.${name.slice(4)}`, kind: 'month' as const })),
  ],
  rows: [
    ['DEMO-P01', 'DEMO-A', 101.2, 98, null],
    ['DEMO-P01', 'DEMO-B', 88.1, 90, 92],
    ['DEMO-P02', 'DEMO-A', 120, 121, 122],
  ].map((row) => row.map((value) => ({ value, text: value === null ? '' : String(value) }))),
  classes: 2,
  widths: [140, 90],
  groups: [0, 0, 1],
  bounds: [
    [1, 1],
    [2, 0],
  ],
  format: { decimals: 1, kind: 'percent' },
  page: null,
}
const TAIL: MonthTableBlock['tail'] = {
  label: '미달 첫 달',
  kind: 'first_short',
  px: 84,
  cells: [{ value: null, text: '' }, { value: 202611, text: '26.11' }, { value: 202612, text: '26.12' }],
  links: [null, { process: 'DEMO-P01', month: 202611 }, null],
}
const WEEKS: WeekTablePayload = {
  columns: [
    { name: '공정', label: '공정' },
    { name: '설비', label: '설비' },
  ],
  weeks: [
    { name: '26-W45', label: '26-W45' },
    { name: '26-W46', label: '26-W46' },
  ],
  widths: [150, 110],
  rows: [
    { cells: ['DEMO-P01', 'DEMO-E1'], values: ['1,200', ''], group: 0, boundary: null },
    { cells: ['DEMO-P01', 'DEMO-E2'], values: ['900', '950'], group: 0, boundary: 1 },
    { cells: ['DEMO-P02', 'DEMO-E3'], values: ['10', '20'], group: 1, boundary: 0 },
  ],
} as unknown as WeekTablePayload
const FIGURE: FigurePayload = { data: [], layout: { height: 425 }, config: {}, chart: { schema: '1', theme: 'light', traces: [], click: null } }
const DETAIL: Frame = {
  months: [202701, 202702, 202703],
  height: 1200,
  header_height: 36,
  head: { label: '구분 · DEMO 공정', months: ['27.01', '27.02', '27.03'], label_font: 13, font: 14, inset: 10, shortage: [1], strip_px: 4 },
  column_px: 100,
  label_px: 260,
  narrow_label_px: 150,
  visible_months: 6,
  scrollbar_px: 10,
  outer_px: 3.6,
  border_px: 2,
  underline_px: 1.5,
  colors: { accent: 'var(--capa-accent)', strong: 'var(--capa-border-strong)', shortage: 'var(--capa-status-shortage)' },
  hidden_units: 0,
  hidden_arrow_units: 0,
}
const SPLIT: Layout = {
  widths: [120, 160, 80],
  floor_px: 300,
  month_count: 4,
  head: { labels: ['양산', '제품', 'Stack'], months: ['26.11', '26.12', '27.01', '27.02'], strong: [2], height: 30, font: 14, baseline: 23.12 },
}
const BOARD: BoardLayout = {
  label_width: 200,
  month_width: 100,
  title_band: 58,
  title_line: 24,
  scrollbar: 10,
  panel_gap: 16,
  section_gap: 24,
  title_sheet_gap: 10,
  scroll_threshold: 12,
  head: { label: '구분', height: 45, font: 21 },
}
const SECTIONS = { lob: 'Capa LOB 현황', plan_detail: '계획 세부수량', key_process: '주요공정', bottleneck: '상세 B/N 공정', bottleneck_mark: null }
const GAP = 'available_equipment_status@Summary/gap'
const GAP_DATA = {
  blocks: {
    [`${GAP}.row`]: { result: '분류별 내역', detail: '시트', help: 'DEMO 도움말', marks: [], files: null },
    [`${GAP}.sheet.frame`]: { fingerprint: 'fp1', months: [202612, 202701], label_px: 260, narrow_label_px: 150, narrow_max: 640, month_px: 100, visible: 2, height: 425, scrollbar_px: 10, cell: null },
    [`${GAP}.sheet.labels`]: FIGURE,
    [`${GAP}.sheet.months`]: FIGURE,
  },
  meta: { today: '2026-11-02' },
} as unknown as ViewData
const SHEET = { title: 'DEMO 월별 계산', help: '', label_width: 260, narrow_label_width: 150, narrow_max: 640, month_width: 100, visible_months: 6, months: [202612, 202701], height: 400 }

const canvas = (frame: Frame, month: number | null) => <Canvas labels={FIGURE} months={FIGURE} frame={frame} month={month} anchor="a" anchorPx={0} onMonth={none} pressedMonth={() => null} />

/** 이름 → 그릴 것. 이름이 「뼈대」 로 끝나면 다시 받는 동안(새 달 · 새 주 열 뼈대)이다. */
export const CASES: Record<string, () => ReactElement> = {
  'KPI card 판정 · 비교 · 꺾은선': () => <KpiCard look="card" item={LOWEST} dataKey="kpi_0" />,
  'KPI card 건수': () => <KpiCard look="card" item={{ label: '미달 공정', value: '3개', tone: 'attention' }} dataKey="kpi_1" />,
  'KPI card 풍선 · 이름 싸기': () => (
    <KpiCard look="card" item={{ label: '최저 확보율', value: '93.8%', tone: 'good', note: '27.01' }} dataKey="kpi_2" className="cs-metric" labelClass="cs-metric-label" noteClass="cs-metric-note" help={<Help text="DEMO 도움말" />} labelSpan />
  ),
  'KPI card 풍선 · 글 줄': () => <KpiCard look="card" item={{ label: '마감 낸 호기', value: '9대', note: '2027-01-21', tone: null }} help={<Help text="DEMO 도움말" />} noteClass="qcalc-metric-note" plainNote />,
  'KPI stl': () => <LikeMetric label="바꾸기 전" value="26.11 → 27.10" />,
  'KPI stc': () => <KpiCard item={{ label: '목표', value: '1,200' }} look="stc" testId="stc-metric" />,
  'KPI 진척 요약 셋': () => <ProgressSummaryView summary={PROGRESS} />,
  'KPI 값 띠': () => (
    <ValueBand
      label="DEMO 요약"
      dataKey="demo_band"
      items={[
        { label: '최저 확보율', value: '76.0%', tone: 'critical', verdict: { text: '부족', tone: 'shortage' }, chip: '28.05', help: 'DEMO 내역' },
        { label: '대책', value: '목표 충족' },
      ]}
    />
  ),
  '달 표 보통': () => <MonthTable screen="calculation_result" name="demo" table={MONTHS} />,
  '달 표 끝 칸 · 뼈대': () => <MonthTable screen="calculation_result" name="demo" table={{ ...MONTHS, tail: TAIL }} />,
  '주차 표 보통': () => <WeekTable screen="standard_target_capa" name="weekly" table={WEEKS} label="DEMO 주차 표" />,
  '주차 표 앞뒤 뼈대': () => (
    <WeekTable
      screen="standard_target_capa"
      name="weekly"
      table={WEEKS}
      label="DEMO 주차 표"
      dates={{ asked: ['2026-10-26', '2026-11-22'], shown: ['2026-11-02', '2026-11-15'], bounds: ['2026-10-01', '2026-12-31'] }}
    />
  ),
  '월 시트 공정 Capa 상세': () => canvas(DETAIL, 202703),
  '월 시트 공정 Capa 상세 — 머리 값 · 고른 달 없음': () => canvas({ ...DETAIL, head: undefined as never }, null),
  '월 시트 생산 계획 환산': () => <SplitTable labels={FIGURE} months={FIGURE} layout={SPLIT} name="환산" />,
  '월 시트 생산 계획 환산 — 머리 값 없음': () => <SplitTable labels={FIGURE} months={FIGURE} layout={{ widths: SPLIT.widths, floor_px: 300, month_count: 4 }} name="환산" />,
  '월 시트 제약 시뮬레이션': () => <SheetCanvas frame={SHEET} labels={FIGURE} months={FIGURE} onPress={none} />,
  '월 시트 Static 대비 일정': () => <GapMain data={GAP_DATA} picks={{ ...GAP_EMPTY, result: '분류별 내역' }} setPicks={none} loading={false} search="?x=1" />,
  '월 시트 HOME': () => (
    <HomeBoard layout={BOARD} sections={SECTIONS} monthLabels={['26.11', '26.12', '26년']} leadingPast={0} figures={{ lobLabels: FIGURE, lobMonths: FIGURE, planMonths: FIGURE }} toggles={{}} sheet={null} planEmpty={{ items: ['DEMO 빈 줄'], top: 40, height: 30 }} />
  ),
  '그림 틀 cs 그래프 상자 — 제목 · ⓘ · 줄이지 않는 폭': () => (
    <FigureFrame look="cs" name="constraint_sim_chart_card" title="DEMO 확보율 추이" help={<CsHelp text="DEMO 도움말" />} figure={FIGURE} label="DEMO 확보율 추이" minWidth={720} onPress={none} />
  ),
  '그림 틀 plan 표 상자 — 제목 · 곁글 · ⓘ · 도구 · 안 내용': () => (
    <FigureFrame
      look="plan"
      name="conversion_table_box"
      title="DEMO 환산 수량"
      note="DEMO 단위 · 기준"
      help={<Help text="DEMO 도움말" label="DEMO 단위 · 기준 도움말" />}
      tools={
        <a className="capa-button" href="?x=1" download="DEMO.csv" data-key="download_conversion_csv">
          <Icon name="download" />
          CSV
        </a>
      }
    >
      <p className="capa-st-caption">DEMO 값이 없습니다.</p>
    </FigureFrame>
  ),
}
