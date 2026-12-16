// Purpose: 개발용 경로 /_dev/kit — 공통 부품 규격 열세 갈래(docs/react/kit.md)를 고른 방향 겉(iX)으로 한 장에 그린다(「하나 더」 확인 그림 재료 · 화면 목록 밖).
// 지은 갈래(팝업 · 단추 · 작업 줄 · 고르기 · 공정 고르기 판 · 탭 · 펼침 · 칩 · 배지 · 표 · 그림 틀 · KPI 칸)는 공용 부품(ui/kit) 그대로 — 팝업은 견본 표지(KitSpecimen) 안이라 모달이 아니라 제자리에
// 열린 채 선다. 아직 부품을 짓지 않은 갈래는 규격 견본 짜임(kitSpecimen.css)으로 그린다.
// 질의: ?theme=dark · ?density=view(기본 work — 촘촘). 두 밀도는 「밀도」 띠에서 나란히 본다.
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Icon } from '../ui/Icon.tsx'
import { ActionRow, SaveRow } from '../ui/kit/ActionBar.tsx'
import { Badge } from '../ui/kit/Badge.tsx'
import { Button } from '../ui/kit/Button.tsx'
import { Chip } from '../ui/kit/Chip.tsx'
import { FIRST_PINNED_LOCKED, type ColumnChoice } from '../ui/kit/ColumnPicker.tsx'
import { ConfirmDialog } from '../ui/kit/ConfirmDialog.tsx'
import { Dialog, KitSpecimen } from '../ui/kit/Dialog.tsx'
import { Expander } from '../ui/kit/Expander.tsx'
import { FigureFrame } from '../ui/kit/FigureFrame.tsx'
import { KpiCard } from '../ui/kit/KpiCard.tsx'
import { DownloadMenu, Menu } from '../ui/kit/Menu.tsx'
import { MonthSheetFrame, SelectedMonth } from '../ui/kit/MonthSheetFrame.tsx'
import { PasteWindow } from '../ui/kit/PasteWindow.tsx'
import { PeriodTable } from '../ui/kit/PeriodTable.tsx'
import { Pills } from '../ui/kit/Pills.tsx'
import { Popover } from '../ui/kit/Popover.tsx'
import { ProcessBoard, ProcessPicker } from '../ui/kit/ProcessPicker.tsx'
import { Radio } from '../ui/kit/Radio.tsx'
import { Segmented } from '../ui/kit/Segmented.tsx'
import { followStrip, SheetHead } from '../ui/kit/SheetHead.tsx'
import { SmallTable } from '../ui/kit/SmallTable.tsx'
import { EmptyLine, LoadingLine } from '../ui/kit/StateLine.tsx'
import { TableTools } from '../ui/kit/TableTools.tsx'
import { Tabs } from '../ui/kit/Tabs.tsx'
import { Toggle } from '../ui/kit/Toggle.tsx'
import { SidePane } from '../ui/SidePane.tsx'
import { StateBox } from '../ui/StateBox.tsx'
import { Help } from '../ui/Tip.tsx'
import '../tokens/gen/kit-ix.css'
import './kitSpecimen.css'

function Section(props: { id: string; title: string; children: ReactNode; wide?: boolean }) {
  return (
    <section className="kx-section" data-wide={props.wide || undefined} aria-labelledby={`kx-${props.id}`}>
      <h2 id={`kx-${props.id}`} className="kx-section-title">
        <span className="kx-tag">{props.id}</span>
        {props.title}
      </h2>
      <div className="kx-section-body">{props.children}</div>
    </section>
  )
}

const shut = () => undefined

function Field(props: { label: string; value: string; num?: boolean; trail?: string }) {
  return (
    <span className="kx-field">
      <span className="kx-label">{props.label}</span>
      <span className="kx-input" data-num={props.num || undefined}>
        <span className="kx-input-val">{props.value}</span>
        {props.trail ? <Icon name={props.trail} /> : null}
      </span>
    </span>
  )
}

const PERIODS = {
  labels: [
    { name: 'process', label: '공정', width: 120 },
    { name: 'product', label: '제품', width: 80 },
  ],
  periods: ['26.11', '26.12', '27.01', '27.02'].map((label) => ({ name: label, label, strong: label === '27.01' })),
  skeleton: { before: [], after: ['27.03'], label: (name: string) => name },
  rows: [
    { names: [{ text: 'DEMO-PROC-A' }, { text: 'DEMO-A' }], values: ['103.2', '101.0', '98.4', '97.1'], group: 0, bound: null },
    { names: [{ text: 'DEMO-PROC-A' }, { text: 'DEMO-B' }], values: ['110.5', '108.9', '106.0', ''], group: 0, bound: 1 },
    { names: [{ text: 'DEMO-PROC-B' }, { text: 'DEMO-A' }], values: ['92.7', '94.3', '99.9', '104.8'], group: 1, bound: 0 },
  ],
}
const VIEWS = [
  { value: 'value', label: '값' },
  { value: 'diff', label: '차이' },
  { value: 'percent', label: '% 차이' },
]
const TAB_ITEMS = [
  { key: 'upeh', label: 'UPEH', icon: 'speed' },
  { key: 'count', label: '보유대수', icon: 'table_rows' },
  { key: 'rate', label: '효율', icon: 'percent', pending: '적용 전 편집 있음' },
  { key: 'days', label: '일수' },
]
const MONTHS = ['26.11', '26.12', '27.01', '27.02']
const ROWS: [string, number[]][] = [
  ['DEMO-PROC-A', [104.2, 98.7, 96.1, 101.3]],
  ['DEMO-PROC-B', [88.4, 91.2, 93.5, 97.8]],
  ['DEMO-PROC-C', [112.0, 109.6, 107.4, 105.9]],
]

/** 칸 보이기 · 숨기기 견본 — 첫 칸은 켜진 채 잠김, 한 칸은 숨김. */
const COLUMN_CHOICE: ColumnChoice = {
  items: ['공정', ...MONTHS].map((label, index) => ({ key: label, label, shown: index !== 2, locked: index === 0 ? FIRST_PINNED_LOCKED : undefined })),
  onItem: shut,
  onAll: shut,
}

/** 읽기 표 겉 — 공용 작은 표(K3 small) 그대로. */
function ReadTable(props: { row?: 'compact' | 'regular' | 'relaxed'; label?: string }) {
  return (
    <SmallTable
      label={props.label ?? '읽기 표 견본'}
      row={props.row}
      columns={['공정', ...MONTHS]}
      rows={ROWS.map(([name, values]) => [name, ...values.map((value) => ({ text: value.toFixed(1), num: true }))])}
    />
  )
}

/** 편집 표 겉 — 칸 바탕 · 고른 줄 · 바뀐 칸(편집 표 바닥은 /_dev/grid). */
function EditTable() {
  return (
    <div className="kx-table" aria-label="편집 표 견본">
      <div className="kx-tr">
        <span className="kx-th">공정</span>
        {MONTHS.map((month) => (
          <span key={month} className="kx-th kx-num">
            {month}
          </span>
        ))}
      </div>
      {ROWS.map(([name, values], index) => (
        <div key={name} className="kx-tr" data-selected={index === 1 || undefined}>
          <span className="kx-td kx-pin">
            {name}
          </span>
          {values.map((value, column) => (
            <span
              key={MONTHS[column]}
              className="kx-td kx-num"
              data-edit=""
              data-changed={(index === 0 && column === 2) || undefined}
            >
              {value.toFixed(1)}
            </span>
          ))}
        </div>
      ))}
    </div>
  )
}

const PROCESSES = [
  ...['A', 'B', 'C', 'D', 'E'].map((name) => ({ value: `DEMO-PROC-${name}`, label: `DEMO-PROC-${name}` })),
  { value: 'DEMO-PROC-F', label: 'DEMO-PROC-A (DEMO-PROC-F)' },
]

function Toolbar() {
  return (
    <div className="kx-toolbar" role="toolbar" aria-label="표 도구">
      <span className="kx-find">
        <Icon name="search" />
        <span>찾기</span>
      </span>
      <Button label="되돌리기" icon="undo" iconOnly kind="tertiary" />
      <Button label="다시 실행" icon="redo" iconOnly kind="tertiary" />
      <Button label="칸 폭 맞춤" icon="fit_width" iconOnly kind="tertiary" />
      <Button label="적용 전 (1)" kind="tertiary" />
      <Button label="단축키" icon="keyboard" iconOnly kind="tertiary" />
      <Button label="전체 화면" icon="fullscreen" iconOnly kind="tertiary" />
    </div>
  )
}

function Bars() {
  const heights = [62, 48, 71, 55, 66, 40]
  return (
    <svg className="kx-plot" viewBox="0 0 240 90" role="img" aria-label="막대 그림 견본">
      <line className="kx-plot-grid" x1="0" y1="30" x2="240" y2="30" />
      <line className="kx-plot-grid" x1="0" y1="60" x2="240" y2="60" />
      {heights.map((height, index) => (
        <rect key={height} className={`kx-cat-${index + 1}`} x={12 + index * 38} y={88 - height} width="24" height={height} />
      ))}
      <line className="kx-plot-axis" x1="0" y1="88" x2="240" y2="88" />
    </svg>
  )
}

const SHEET_ROWS = ['가용', '소요', '과부족']
const SHEET_MONTHS = ['26.11', '26.12', '27.01', '27.02', '27.03', '27.04', '27.05', '27.06']
/** 월 시트 견본 그림 — 라벨 쪽은 줄 이름, 월 쪽은 달마다 값(합성). */
function SheetDrawing(props: { part: 'labels' | 'months' }) {
  const columns = props.part === 'labels' ? ['구분'] : SHEET_MONTHS
  return (
    <svg className="kx-sheet" width={props.part === 'labels' ? '100%' : columns.length * 100} height={120} role="img" aria-label={props.part === 'labels' ? '줄 이름 견본' : '월 시트 견본'}>
      {['머리', ...SHEET_ROWS].map((row, y) =>
        columns.map((month, x) => (
          <text key={`${row}-${month}`} x={props.part === 'labels' ? 8 : x * 100 + 50} y={y * 30 + 18} textAnchor={props.part === 'labels' ? 'start' : 'middle'} data-head={y === 0 || undefined}>
            {y === 0 ? month : props.part === 'labels' ? row : (x * 7 + y * 11) % 40}
          </text>
        )),
      )}
    </svg>
  )
}
function Sheet() {
  const scroller = useRef<HTMLDivElement>(null)
  const strip = useRef<HTMLDivElement>(null)
  return (
    <MonthSheetFrame
      labelWidth={120}
      narrowLabelWidth={90}
      barPx={10}
      width={SHEET_MONTHS.length * 100}
      height={120}
      scroller={scroller}
      onScroll={(event) => followStrip(strip.current, event.currentTarget.scrollLeft)}
      head={<SheetHead name="kit_sheet_head" label="구분" inset={8} cells={SHEET_MONTHS.map((text) => ({ text }))} columnPx={100} height={30} font={14} barPx={10} strip={strip} />}
      labels={<SheetDrawing part="labels" />}
      months={
        <>
          <SheetDrawing part="months" />
          <SelectedMonth index={1} columnPx={100} height={120} headerPx={30} widths={{ border: 2, underline: 2, outer: 1 }} colors={{ accent: 'var(--t-brand)', strong: 'var(--t-border-strong)' }} />
        </>
      }
    />
  )
}

function Density(props: { step: 'work' | 'view' }) {
  return (
    <div className="kx-density" data-density={props.step}>
      <span className="kx-density-name">{props.step === 'work' ? '촘촘(work)' : '덜(view)'}</span>
      <div className="kx-bar">
        <Button label="적용" icon="check" kind="primary" />
        <Button label="CSV" icon="download" />
        <Button label="더 보기" kind="tertiary" trailing={<Icon name="expand_more" />} />
      </div>
      <div className="kx-fields">
        <Field label="기간" value="26.11 → 27.10" trail="date_range" />
        <Field label="목표 확보율" value="110" num trail="percent" />
      </div>
      <ReadTable />
    </div>
  )
}

const SIDE_KEYS = { frame: 'kit_side', left: 'kit_side_left', right: 'kit_side_right', splitter: 'kit_side_splitter', body: 'kit_side_body' }

export default function KitDevPage() {
  const query = new URLSearchParams(window.location.search)
  const density = query.get('density') === 'view' ? 'view' : 'work'
  const [tab, setTab] = useState('upeh')
  const [past, setPast] = useState(true)
  const [fold, setFold] = useState(true)
  const [folded, setFolded] = useState(false)
  const [view, setView] = useState('value')
  const [picked, setPicked] = useState(['a'])
  const [revision, setRevision] = useState('r3')
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', query.get('theme') === 'dark' ? 'dark' : 'light')
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  return (
    <main className="kx-page" data-kit-theme="ix" data-density={density} data-testid="kit-dev">
      <h1 className="kx-title">공통 부품 규격 견본 · iX</h1>
      <div className="kx-grid">
        <Section id="K1" title="팝업 · 확인창 · 붙여넣기 창" wide>
          <KitSpecimen value>
            <div className="kx-dialogs">
              <PasteWindow
                title="Excel 붙여넣기 · DEMO 표"
                onClose={shut}
                sizeKey="kit-specimen"
                actions={
                  <>
                    <Button label="붙여넣기 적용" icon="content_paste" kind="primary" />
                    <Button label="CSV 양식 다운로드" icon="download" href="#template" download />
                  </>
                }
              >
                <textarea className="kx-paste" aria-label="붙여넣을 표" defaultValue={'공정\t26.11\t26.12\nDEMO-PROC-A\t104.2\t98.7'} />
              </PasteWindow>
              <Dialog
                open
                size="md"
                icon="layers"
                title="시나리오 · 리비전"
                onClose={shut}
                footer={
                  <>
                    <Button label="불러오기" icon="download" kind="primary" />
                    <Button label="편집 되돌리기" icon="restart_alt" />
                  </>
                }
              >
                <Field label="시나리오" value="DEMO-SIM-01 · 정기 검토" trail="expand_more" />
                <Field label="리비전 이름" value="r3 · 정기 확정" />
              </Dialog>
              <ConfirmDialog open title="입력 초기화" confirmLabel="초기화" confirmIcon="delete" danger onConfirm={shut} onClose={shut}>
                <p className="kx-line">DEMO 표 입력 12칸을 비웁니다. 되돌릴 수 없습니다.</p>
              </ConfirmDialog>
              <ProcessPicker
                options={PROCESSES}
                selected={['DEMO-PROC-B']}
                clear={{ kind: 'outer', ready: true, run: shut }}
                onApply={shut}
                onClose={shut}
              />
              <Dialog open size="md" kind="viewer" icon="help" title="Guide · DEMO 화면" onClose={shut}>
                <p className="kx-line">보는 팝업 — 작업 단추 없이 닫기만.</p>
              </Dialog>
              <Dialog
                open
                size="full"
                kind="viewer"
                icon="fullscreen"
                title="전체 화면 · DEMO 표"
                onClose={shut}
                footer={<Button label="닫기" />}
              >
                <ReadTable />
              </Dialog>
            </div>
          </KitSpecimen>
        </Section>

        <Section id="K5" title="단추 · 작업 줄 · 저장 줄">
          <ActionRow tools={<Button label="전체 화면" icon="fullscreen" iconOnly kind="tertiary" />}>
            <Button label="변경사항 적용" icon="check" kind="primary" />
            <Button label="Excel 붙여넣기" icon="content_paste" cut="Excel " />
            <Button label="내려받기" icon="download" trailing={<Icon name="expand_more" />} />
            <Button label="열 숨김" icon="visibility_off" kind="tertiary" count={2} expanded={false} />
          </ActionRow>
          <SaveRow
            save={<Button label="저장" icon="save" kind="primary" disabled why="바뀐 값이 없습니다" />}
            memo={
              <span className="kx-input kx-memo">
                <span className="kx-input-val kx-placeholder">변경 메모</span>
              </span>
            }
          >
            <Button label="삭제" icon="delete" kind="danger" size="sm" />
            <Button label="작게" size="sm" />
            <Button label="크게" size="lg" />
            <Button label="지도" icon="map" pressed />
            <Button label="일하는 중" busy />
          </SaveRow>
        </Section>

        <Section id="K6" title="고르기 · 입력 칸">
          <div className="kx-chips">
            <Segmented label="보기" options={VIEWS} value={view} onChange={setView} />
            <Segmented
              label="종류"
              size="sm"
              options={[
                { value: 'upeh', label: 'UPEH', pending: true },
                { value: 'count', label: '보유대수' },
                { value: 'rate', label: '효율', why: '고른 리비전에 효율이 없습니다' },
              ]}
              value="count"
              onChange={shut}
            />
            <Pills
              label="표시"
              options={[
                { value: 'a', label: 'DEMO-A' },
                { value: 'b', label: 'DEMO-B' },
                { value: 'c', label: 'DEMO-C', disabled: true },
              ]}
              selected={picked}
              onPress={(value) => setPicked(picked.includes(value) ? picked.filter((item) => item !== value) : [...picked, value])}
            />
          </div>
          <Radio
            label="리비전"
            options={[
              { value: 'r3', label: 'r3', caption: '11월 정기 확정' },
              { value: 'r2', label: 'r2', caption: '가용 보정' },
              { value: 'r1', label: 'r1', why: '보관된 리비전입니다' },
            ]}
            value={revision}
            onChange={setRevision}
          />
          <div className="kx-fields">
            <Field label="공정" value="DEMO-PROC-A 외 3" trail="expand_more" />
            <Field label="UPEH" value="1,240.5" num />
            <Toggle label="Past 포함" checked={past} onChange={setPast} />
            <Toggle label="비교" checked={false} disabled help="비교 시나리오가 없습니다" onChange={setPast} />
          </div>
          {/* 공정 고르기 판 — 조건 카드 팝오버 속 · HOME 변형(구역 · 전체 ON · OFF · 복원 · 그룹). 팝업 꼴은 K1 칸. */}
          <div className="kx-popover">
            <ProcessBoard
              name="specimen_card"
              options={PROCESSES}
              selected={['DEMO-PROC-B', 'DEMO-PROC-A']}
              order="picked"
              wholeIsAll={false}
              clear={{ kind: 'draft', label: '선택 해제' }}
              onApply={shut}
            />
          </div>
          <ProcessBoard
            name="specimen_home"
            options={PROCESSES.map((item, index) => ({ ...item, note: index < 3 ? `${96 + index}%` : null, marked: index === 0 }))}
            selected={['DEMO-PROC-B', 'DEMO-PROC-D']}
            clear={{ kind: 'outer', ready: true, run: shut }}
            bulk={{ applied: ['DEMO-PROC-B'] }}
            presets={[{ key: 'FRONT', label: 'FRONT', values: ['DEMO-PROC-A'], why: null }]}
            groups={[
              { key: 'shortfall', title: '확보 기준 미달', values: PROCESSES.slice(0, 3).map((item) => item.value) },
              { key: 'sufficient', title: '확보 기준 충족', values: PROCESSES.slice(3).map((item) => item.value) },
            ]}
            notes={() => ['공식버전 자동 갱신이 뺀 공정 1개']}
            resend
            onApply={shut}
          />
        </Section>

        <Section id="K7" title="탭">
          <Tabs label="탭 견본" items={TAB_ITEMS} value={tab} onChange={setTab} />
        </Section>

        <Section id="K2" title="편집 표(시트 편집기)">
          <Toolbar />
          <ActionRow tools={<TableTools rows={{ marked: false, onAdd: shut, onRemove: shut }} columns={COLUMN_CHOICE} onCsv={shut} onFind={shut} full={{ on: false, onToggle: shut }} />}>
            <Button label="변경사항 적용" icon="check" kind="primary" />
          </ActionRow>
          <EditTable />
        </Section>

        <Section id="K3" title="읽기 표">
          <ActionRow tools={<TableTools columns={COLUMN_CHOICE} onCsv={shut} onFind={shut} full={{ on: false, onToggle: shut }} />}>{null}</ActionRow>
          <ReadTable row="compact" label="촘촘 줄 견본" />
          <ReadTable />
          <ReadTable row="relaxed" label="넉넉 줄 견본" />
          <PeriodTable screen="kit-dev" name="kit_period" label="달 표 견본" {...PERIODS} />
        </Section>

        <Section id="K4" title="그림 틀">
          <FigureFrame
            title="월별 확보율"
            help={<Help text="고른 공정의 달마다 확보율" />}
            note="단위 %"
            legend={
              <>
                <i className="kx-cat-1" />
                Case1
                <i className="kx-cat-2" />
                Case2
              </>
            }
            tools={<DownloadMenu label="내려받기" size="sm" align="end" quiet items={[{ label: 'CSV', href: '#csv', file: 'demo.csv' }]} />}
          >
            <Bars />
          </FigureFrame>
          <FigureFrame title="히트맵" empty={<EmptyLine>고른 공정에 값이 없습니다</EmptyLine>} figure={null} />
          <FigureFrame title="월별 시트" note="단위 대">
            <Sheet />
          </FigureFrame>
        </Section>

        <Section id="K8" title="옆 판" wide>
          <SidePane
            left={<ReadTable />}
            head={<span className="kx-side-title">호기 상세</span>}
            railLabel="호기 상세"
            folded={folded}
            onFold={setFolded}
            store="capa-kit-specimen-side"
            stackMedia="(max-width: 640px)"
            keys={SIDE_KEYS}
          >
            <dl className="kx-pairs">
              <dt>호기</dt>
              <dd>DEMO-EQ-07</dd>
              <dt>상태</dt>
              <dd>가용</dd>
            </dl>
          </SidePane>
        </Section>

        <Section id="K9" title="빈 칸 · 받는 중 · 못 그림 · 거부 글">
          <div className="kx-states">
            <EmptyLine>고른 공정에 값이 없습니다</EmptyLine>
            <LoadingLine />
            <StateBox state="error" height={44} mark={{ code: 'DEMO', text: '데이터 Error', next: 'Alarm 확인 필요', dataKey: null }} />
            <p className="kx-refusal" role="alert">
              0 ~ 200 사이 수만 받습니다
            </p>
          </div>
        </Section>

        <Section id="K10" title="KPI 칸">
          <div className="kx-kpis">
            <KpiCard
              item={{ label: '최저 확보율', value: '93.8', unit: '%', verdict: { text: '부족', tone: 'shortage' }, note: '28.02', spark: { points: [[0, 0.2], [0.4, 0.5], [0.7, 1], [1, 0.4]], goal: 0.1, alt: '26.11–28.02 달별 확보율 꺾은선' } }}
              help={<Help text="고른 공정의 달 가운데 가장 낮은 확보율" />}
              link={{ href: '#K10' }}
            />
            <KpiCard
              item={{
                label: '평균 확보율',
                aside: '(목표 110%)',
                value: '103.2%',
                verdict: { text: '경고', tone: 'warning' },
                compare: [
                  { label: '앞 달 대비', value: '−2.5%', mark: '▼', tone: 'increase' },
                  { label: '확보 기준 대비', value: '−6.8%' },
                ],
              }}
            />
            <KpiCard item={{ label: '충족 공정', value: '9', unit: '개', verdict: { text: '확보', tone: 'secure' }, notes: ['26.12', '27.01'] }} />
            <KpiCard
              item={{ label: '단축 필요일수', value: '2,175', unit: '일' }}
              more={[{ label: '신규 투자', value: <><b>0</b>대 → <b>6</b>대</> }]}
              beside={<span>지난 기록보다 158일 늘어남</span>}
            />
          </div>
        </Section>

        <Section id="K11" title="펼침">
          <Expander label="요약 공지" open={fold} onToggle={setFold}>
            DEMO 공지 두 줄
          </Expander>
          <Expander label="달마다 보기" icon="table_rows" open={!fold} onToggle={(open) => setFold(!open)}>
            26.11 · 26.12 · 27.01
          </Expander>
        </Section>

        <Section id="K12" title="팝오버 · 메뉴">
          <div className="kx-pop-room">
            <Popover open label="표 보기" icon="tune" onOpenChange={shut}>
              <Field label="줄" value="고른 공정만" trail="expand_more" />
            </Popover>
            <Popover label="줄 끝 판" align="end">
              DEMO
            </Popover>
            <Popover label="더 보기" icon="more_horiz" iconOnly quiet>
              DEMO
            </Popover>
            <Popover label="잠긴 판" disabled>
              DEMO
            </Popover>
          </div>
          <div className="kx-pop-room">
            <DownloadMenu
              open
              label="내려받기"
              onOpenChange={shut}
              items={[
                { label: 'CSV', href: '#csv', file: 'demo.csv' },
                { label: 'Excel(.xlsx)', href: '#xlsx', file: 'demo.xlsx' },
                { label: '그림(.png)', href: '#png', file: 'demo.png' },
              ]}
            />
            <Menu label="더 보기" icon="more_horiz" iconOnly quiet items={[{ label: '가상 제품 등록', icon: 'library_add', onPick: shut }]} />
          </div>
        </Section>

        <Section id="K13" title="칩 · 배지">
          <div className="kx-chips">
            <Chip text="공식 v4" on />
            <Chip text="Case1" />
            <Chip text="DEMO-PROC-A" onRemove={shut} />
            <Badge>숨김</Badge>
            <Badge tone="warning" icon="edit_note">
              적용 전
            </Badge>
            <Badge tone="shortage">부족</Badge>
            <Badge tone="secure">확보</Badge>
          </div>
        </Section>

        <Section id="밀도" title="촘촘 · 덜" wide>
          <div className="kx-densities">
            <Density step="work" />
            <Density step="view" />
          </div>
        </Section>
      </div>
    </main>
  )
}
