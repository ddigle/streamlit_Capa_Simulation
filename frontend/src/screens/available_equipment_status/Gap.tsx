// Purpose: Summary › 「Static 대비 일정」 탭 본문과 사이드바 「설비 조회 조건」 카드 몫을 그린다.
// Summary › 「Static 대비 일정」 — 지금 availability_gap_panel 의 본문(조회 결과 · 표시 전환 줄 + 줄 끝 풍선 · 표지 · 「내려받기 ▾」,
// 가용대수 그림 / 9행 시트 캔버스 + 근거 카드 / 호기 목록 / 확보율 교차검증 표)과 사이드바 「설비 조회 조건」 카드 몫(조회일 · 공정 ·
// 호기 필터 · 분류). 값 · 글 · 그림은 모두 서버 덩이(결정 4 — /views/available-equipment/gap)이고, 고른 값은 화면 값 칸이라 탭을
// 다녀와도 남는다. 시트 칸을 누르면 (범위 지문 · 달 · 행)을 적어 창구를 다시 부르고, 같은 칸을 다시 누르면 닫는다(닫기 단추 없음).
import { useEffect, useRef, useState } from 'react'
import type { TableBlock } from '../../api/types.ts'
import type { ChartPress } from '../../charts/index.ts'
import { PlotlyFigure } from '../../charts/PlotlyFigure.tsx'
import type { FigurePayload } from '../../charts/types.ts'
import { SidebarCard } from '../../shell/slots.tsx'
import { DataTable } from '../../ui/DataTable.tsx'
import { Help } from '../../ui/controls.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { staleMark } from '../../ui/stale.ts'
import { block, gapFileHref, SCREEN, type ExploreQuery, type GapPicks, type ViewData } from './api.ts'
import { MultiSelect, Segmented } from './controls.tsx'
import { TEXT } from './text.ts'
import './gap.css'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'

const G = `${SCREEN}@Summary/gap`
export const RESULT_VIEWS = ['가용대수 비교', '분류별 내역', '확보율 교차검증'] as const
export const DETAIL_MODES = ['시트', '호기 목록'] as const

type Choice = { value: string; label: string }
type UnitCard = {
  label: string
  columns_label: string
  placeholder: string
  reset: string
  columns: string[]
  chosen: string[]
  values: { column: string; options: string[]; picked: string[] }[]
}
type GapCard = {
  period: [string, string]
  default_period: [string, string]
  process?: { label: string; options: Choice[]; value: string }
  units?: UnitCard
  categories?: { label: string; placeholder: string; help: string; options: string[]; picked: string[] }
}
type Mark = { text: string; help?: string; icon?: string }
type Row = { result: string; detail?: string; help?: string; marks: Mark[]; files?: { csv: string; xlsx: string } }
type Line = { text: string; help?: string }
type Frame = {
  fingerprint: string
  months: number[]
  label_px: number
  narrow_label_px: number
  narrow_max: number
  month_px: number
  visible: number
  height: number
  scrollbar_px: number
  cell: [number, string] | null
}
type Part =
  | { kind: 'formula' | 'caption' | 'line'; text: string; help?: string; icon?: string }
  | { kind: 'warning'; text: string }
  | { kind: 'table'; table: TableBlock }
  | { kind: 'link'; label: string; icon: string; process: string; month: number }
type Evidence = { label?: string; help?: string; empty?: string; heading?: string; parts?: Part[] }

export type GapProps = {
  data: ViewData | undefined
  picks: GapPicks
  setPicks: (next: GapPicks) => void
}

/** 사이드바 「설비 조회 조건」 카드(Main 과 한 카드) — 조회일 · 공정 · (분류별 내역) 호기 필터 · (호기 목록) 분류. */
export function GapConditions(props: GapProps & { explore: ExploreQuery; setExplore: (next: ExploreQuery) => void }) {
  const { data, explore, setExplore, picks, setPicks } = props
  const card = block<GapCard>(data, `${G}.card`)
  if (!card) return null
  const start = explore.start ?? card.default_period[0]
  const end = explore.end ?? card.default_period[1]
  const units = card.units
  const categories = card.categories
  return (
    <SidebarCard screen={SCREEN} name="equipment" label={TEXT.card} icon="filter_alt">
      <div className="eq-card-fields">
        <div className="eq-date-range" data-testid="equipment_gap_period">
          <span className="eq-field-label">{TEXT.period}</span>
          <div className="eq-date-pair">
            <input
              type="date"
              aria-label={`${TEXT.period} 시작`}
              value={start}
              onChange={(event) => setExplore({ ...explore, start: event.currentTarget.value || null })}
            />
            <span aria-hidden="true">–</span>
            <input
              type="date"
              aria-label={`${TEXT.period} 끝`}
              value={end}
              onChange={(event) => setExplore({ ...explore, end: event.currentTarget.value || null })}
            />
          </div>
        </div>
        {card.process ? (
          <label className="eqg-field" data-testid="equipment_gap_process_filter_v1">
            <span className="eq-field-label">{card.process.label}</span>
            <select
              className="eq-select"
              value={card.process.value}
              onChange={(event) => setPicks({ ...picks, process: event.currentTarget.value, cell: null })}
            >
              {card.process.options.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
        ) : null}
        {units ? (
          <div className="eqg-units" data-testid="equipment_gap_unit_filter">
            <strong className="eqg-units-title">{units.label}</strong>
            <MultiSelect
              label={units.columns_label}
              options={units.columns.map((column) => ({ value: column, label: column }))}
              value={units.chosen}
              placeholder={units.placeholder}
              // 컬럼을 빼면 그 값 선택도 푼다 — 남기면 다시 고를 때 잊은 조건이 되살아난다(지금 _drop_unchosen_values).
              onChange={(columns) => {
                const kept: Record<string, readonly string[]> = {}
                for (const column of columns) kept[column] = picks.uvals[column] ?? []
                setPicks({ ...picks, ucols: columns, uvals: kept, cell: null })
              }}
              testId="equipment_gap_unit_filter_columns_v1"
            />
            {units.values.map((item) => (
              <UnitValues
                key={item.column}
                column={item.column}
                options={item.options}
                picked={item.picked}
                onChange={(values) => setPicks({ ...picks, uvals: { ...picks.uvals, [item.column]: values }, cell: null })}
              />
            ))}
            <button
              type="button"
              className="eqg-reset"
              data-key="equipment_gap_unit_filter_reset_v1"
              onClick={() => setPicks({ ...picks, ucols: [], uvals: {}, cell: null })}
            >
              <Icon name="filter_alt_off" />
              <span>{units.reset}</span>
            </button>
          </div>
        ) : null}
        {categories ? (
          <div className="eqg-field" data-testid="equipment_gap_detail_category_v1">
            <div className="eqg-label-row">
              <span className="eq-field-label">{categories.label}</span>
              <Help text={categories.help} />
            </div>
            <MultiSelect
              label={categories.label}
              options={categories.options.map((value) => ({ value, label: value }))}
              value={categories.picked}
              placeholder={categories.placeholder}
              onChange={(values) => setPicks({ ...picks, cats: values })}
              testId="equipment_gap_detail_category_multi"
            />
          </div>
        ) : null}
      </div>
    </SidebarCard>
  )
}

/** 호기 필터 한 컬럼의 값 고르기 — 지금 st.multiselect(select_all=True) 처럼 「모두 고르기」 를 함께 둔다. */
function UnitValues(props: { column: string; options: string[]; picked: string[]; onChange: (values: string[]) => void }) {
  const left = props.options.filter((value) => !props.picked.includes(value))
  return (
    <div className="eqg-unit-values">
      <MultiSelect
        label={props.column}
        options={props.options.map((value) => ({ value, label: value }))}
        value={props.picked}
        placeholder={TEXT.all}
        onChange={props.onChange}
        testId={`equipment_gap_unit_filter_v1_${props.column}`}
      />
      {left.length ? (
        <button type="button" className="eqg-select-all" onClick={() => props.onChange([...props.picked, ...left])}>
          모두 고르기
        </button>
      ) : null}
    </div>
  )
}

function DownloadMenu(props: { label: string; items: { label: string; href: string; file: string }[]; name: string }) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const close = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false)
    }
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', escape)
    }
  }, [open])
  return (
    <div className="eqg-download" ref={box} data-key={props.name}>
      <button type="button" className="eqg-download-button" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Icon name="download" />
        <span>{props.label}</span>
        <Icon name="expand_more" />
      </button>
      {open ? (
        <div className="eqg-download-menu" role="menu">
          {props.items.map((item) => (
            <a key={item.label} role="menuitem" href={item.href} download={item.file} className="eqg-download-item" onClick={() => setOpen(false)}>
              <Icon name="download" />
              <span>{item.label}</span>
            </a>
          ))}
        </div>
      ) : null}
    </div>
  )
}

function Caption(props: { text: string; help?: string | undefined; icon?: string | undefined; dataKey?: string }) {
  return (
    <p className="capa-caption eqg-caption" data-key={props.dataKey}>
      {props.icon ? <Icon name={props.icon} /> : null}
      <span>{props.text}</span>
      <Help text={props.help} />
    </p>
  )
}

/** 9행 시트 — HOME 틀(라벨 칸 260px · 좁은 창 150px + 월 칸 가로 스크롤, 위 스크롤바). 칸 누름은 (달, 행)을 돌려준다. */
function SheetCanvas(props: { frame: Frame; labels: FigurePayload | null; months: FigurePayload | null; onCell: (month: number, row: string) => void }) {
  const { frame } = props
  const scroller = useRef<HTMLDivElement>(null)
  const bar = useRef<HTMLDivElement>(null)
  const width = frame.months.length * frame.month_px
  const sync = (from: HTMLDivElement | null, to: HTMLDivElement | null) => {
    if (from && to && to.scrollLeft !== from.scrollLeft) to.scrollLeft = from.scrollLeft
  }
  const onPress = (press: ChartPress) => {
    for (const point of press.points) {
      const data = point.customdata
      if (!Array.isArray(data) || data.length < 2) continue
      const [month, row] = data as unknown[]
      if (typeof month !== 'number' || typeof row !== 'string') continue
      props.onCell(month, row)
      return
    }
  }
  return (
    <div
      className="eqg-canvas"
      data-key="equipment_gap_sheet_frame"
      style={
        {
          '--eqg-label-px': `${frame.label_px}px`,
          '--eqg-narrow-label-px': `${frame.narrow_label_px}px`,
        } as React.CSSProperties
      }
    >
      <div className="eqg-canvas-labels" data-key="equipment_gap_sheet_label_canvas" style={{ paddingTop: frame.scrollbar_px }}>
        <PlotlyFigure figure={props.labels} label="Static 대비 일정 시트 줄 이름" />
      </div>
      <div className="eqg-canvas-months" data-key="equipment_gap_sheet_month_region">
        <div className="eqg-scrollbar" ref={bar} style={{ height: frame.scrollbar_px }} onScroll={() => sync(bar.current, scroller.current)} aria-hidden="true">
          <div style={{ width, height: 1 }} />
        </div>
        <div className="eqg-month-scroll" ref={scroller} onScroll={() => sync(scroller.current, bar.current)}>
          <div style={{ width, height: frame.height }}>
            <PlotlyFigure figure={props.months} label="Static 대비 일정 시트" onPress={onPress} />
          </div>
        </div>
      </div>
    </div>
  )
}

function linkHref(process: string, month: number): string {
  const params = new URLSearchParams({ process, month: String(month), from: 'gap' })
  return `/process_capa_detail?${params.toString()}`
}

function openLink(href: string) {
  window.history.pushState(null, '', href)
  window.dispatchEvent(new PopStateEvent('popstate'))
}

/** 근거 카드(테두리 상자) — 빈 자리 · 머리 · 식 줄 · 표 · 참고 줄 · 공정 Capa 상세 링크. */
function EvidenceCard(props: { evidence: Evidence }) {
  const { evidence } = props
  return (
    <section className="eqg-evidence" data-key="equipment_gap_sheet_evidence">
      {evidence.empty ? (
        <>
          <p className="eqg-evidence-label">
            <strong>{evidence.label}</strong>
            <Help text={evidence.help} />
          </p>
          <Caption text={evidence.empty} />
        </>
      ) : (
        <>
          {evidence.heading ? <h5 className="eqg-evidence-heading">{evidence.heading}</h5> : null}
          {(evidence.parts ?? []).map((part, index) => {
            if (part.kind === 'formula') {
              return (
                <p key={index} className="eqg-formula">
                  <span>{part.text}</span>
                  <Help text={part.help} />
                </p>
              )
            }
            if (part.kind === 'warning') {
              return (
                <output key={index} className="eq-flash eqg-warning" data-kind="warning">
                  <Icon name="warning" /> {part.text}
                </output>
              )
            }
            if (part.kind === 'table') {
              return <DataTable key={index} screen={SCREEN} name={`gap.evidence.${index}`} table={part.table} />
            }
            if (part.kind === 'link') {
              const href = linkHref(part.process, part.month)
              return (
                <a
                  key={index}
                  className="eqg-page-link"
                  href={href}
                  onClick={(event) => {
                    event.preventDefault()
                    openLink(href)
                  }}
                >
                  <Icon name={part.icon} />
                  <span>{part.label}</span>
                </a>
              )
            }
            return <Caption key={index} text={part.text} help={part.help} icon={part.icon} />
          })}
        </>
      )}
    </section>
  )
}

/** 본문 — 호기 없음 표지 · 멈춤 줄 · 전환 줄 · 결과 하나. */
export function GapMain(props: GapProps & { loading: boolean; search: string }) {
  const { data, picks, setPicks } = props
  const mark = block<Mark>(data, `${G}.mark`)
  const lines = block<{ items: Line[] }>(data, `${G}.lines`)?.items ?? []
  const error = block<{ code: string; mark: string; next: string | null }>(data, `${G}.error`)
  const periodError = block<{ items: string[] }>(data, `${G}.period_error`)?.items[0]
  const row = block<Row>(data, `${G}.row`)
  const figure = block<FigurePayload>(data, `${G}.figure`) ?? null
  const frame = block<Frame>(data, `${G}.sheet.frame`)
  const labels = block<FigurePayload>(data, `${G}.sheet.labels`) ?? null
  const months = block<FigurePayload>(data, `${G}.sheet.months`) ?? null
  const evidence = block<Evidence>(data, `${G}.evidence`)
  const units = block<TableBlock>(data, `${G}.units`)
  const unitFiles = block<{ csv: string; xlsx: string }>(data, `${G}.units.files`)
  const check = block<TableBlock>(data, `${G}.check`)
  const result = row?.result ?? picks.result
  const onCell = (month: number, rowId: string) => {
    if (!frame) return
    const chosen: [string, number, string] = [frame.fingerprint, month, rowId]
    const same = picks.cell !== null && picks.cell.every((value, index) => value === chosen[index])
    // 같은 칸을 다시 누르면 닫는다 — 닫는 길은 이것뿐이다(지금 pick_gap_sheet_cell).
    setPicks({ ...picks, cell: same ? null : chosen })
  }
  return (
    <div className="eqg" data-testid="equipment-gap-main" aria-busy={props.loading || undefined} data-stale={staleMark({ isFetching: props.loading, data })}>
      {mark ? <Caption text={mark.text} help={mark.help} dataKey="equipment_gap_no_units" /> : null}
      {periodError ? (
        <div className="eq-error" role="alert">
          {periodError}
        </div>
      ) : null}
      {row ? (
        <div className="eqg-row" data-key="equipment_gap_switch_row">
          <div className="eqg-group">
            <Segmented
              options={RESULT_VIEWS}
              value={result}
              onChange={(value) => setPicks({ ...picks, result: value, cell: null })}
              label="조회 결과"
              testId="equipment_gap_result_view_v1"
            />
            {row.detail === undefined ? <Help text={row.help} label="조회 결과 도움말" /> : null}
          </div>
          {row.detail !== undefined ? (
            <div className="eqg-group">
              <Segmented
                options={DETAIL_MODES}
                value={row.detail}
                onChange={(value) => setPicks({ ...picks, detail: value, cell: null })}
                label="표시"
                testId="equipment_gap_detail_mode_v2"
              />
              <Help text={row.help} label="조회 결과 · 표시 도움말" />
            </div>
          ) : null}
          {row.marks.length || row.files ? (
            <div className="eqg-row-end" data-key="equipment_gap_row_end">
              {row.marks.map((item) => (
                <Caption key={item.text} text={item.text} help={item.help} icon={item.icon} />
              ))}
              {row.files ? (
                <DownloadMenu
                  label="내려받기"
                  name="equipment_gap_sheet_menu"
                  items={[
                    { label: '시트 CSV', href: gapFileHref('sheet.csv', props.search), file: row.files.csv },
                    { label: '시트 엑셀', href: gapFileHref('sheet.xlsx', props.search), file: row.files.xlsx },
                  ]}
                />
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}
      {lines.map((line, index) => (
        <Caption key={index} text={line.text} help={line.help} />
      ))}
      {error ? (
        <DataErrorMark code={error.code} text={error.mark} next={error.next} />
      ) : null}
      {figure ? <PlotlyFigure figure={figure} label="Static · 설비 일정 기준 가용대수 비교" /> : null}
      {frame ? <SheetCanvas frame={frame} labels={labels} months={months} onCell={onCell} /> : null}
      {evidence ? <EvidenceCard evidence={evidence} /> : null}
      {units ? (
        <>
          <DataTable screen={SCREEN} name="gap.units" table={units} label="호기 목록" />
          {unitFiles ? (
            <div className="eqg-below">
              <DownloadMenu
                label="내려받기"
                name="equipment_gap_unit_list_menu"
                items={[
                  { label: 'CSV', href: gapFileHref('units.csv', props.search), file: unitFiles.csv },
                  { label: '시트 엑셀', href: gapFileHref('units.xlsx', props.search), file: unitFiles.xlsx },
                ]}
              />
            </div>
          ) : null}
        </>
      ) : null}
      {check ? <DataTable screen={SCREEN} name="gap.check" table={check} label="확보율 교차검증" /> : null}
    </div>
  )
}
