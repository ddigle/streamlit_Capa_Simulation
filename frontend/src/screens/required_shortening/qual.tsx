// Purpose: 「Qual 마감 계산기」 팝업 — 지금 components/qual_deadline_calculator.py 와 같은 모습 · 같은 동작.
// 넓으면 입력 칸(고정 폭)
// 옆에 결과 칸, 줄이 좁으면 위아래(컨테이너 질의). 입력은 이 화면 값 칸(`qual`)에 들어 닫았다 다시 열어도 · 탭을 다녀와도
// 남고(지금 persist_state · 원본 표 칸), 닫기가 지우는 것은 붙여넣기 글 초안 하나다(팝업 본문이 닫히면 내려간다).
// 계산 · 보일 글(지표 · 두 표 · 예시 표지 · 붙여넣기 알림)은 서버 창구가 같은 서비스 함수로 짓는다(결정 4).
// 질의는 팝업이 열렸을 때만 돈다 — 닫힌 채 탭을 오가도 창구를 부르지 않는다(필요 단축 일정 계산과 잇지 않는다).
import { useQuery } from '@tanstack/react-query'
import { useState, type CSSProperties } from 'react'
import { ApiError, getJson } from '../../api/client.ts'
import type { Column, TableBlock } from '../../api/types.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { Badge, Button, Expander, Help, TextArea } from '../../ui/controls.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { staleMark } from '../../ui/stale.ts'
import { sendJson } from './api.ts'
import { Modal } from './dialogs.tsx'

const SCREEN = 'required_shortening'
const EXAMPLE_PATH = '/views/required-shortening/qual-deadline'
const TOOL_PATH = '/tools/qual-deadline'
const PREFIX = 'required_shortening/qual'
// 지금 계산기 배치 값(qual_deadline_calculator.py) — 입력 칸 폭 · 두 칸 틈 · 결과 칸 가장 좁은 폭 · 팝업 폭.
const INPUTS_BOX_PX = 420
const EDITOR_COLUMN_PX = { month: 46, target: 114, units: 106 }
const UNIT_COLUMN_PX: Record<string, number> = { 호기: 80, '쓰이는 달': 72, '그 달 기여': 80, 'Qual 완료 마감': 108, '기여 시작': 96, 메모: 250 }
const MAX_VISIBLE_UNIT_ROWS = 15
const DIALOG_WIDTH = 'min(1400px, calc(100vw - 48px))'

export type QualMonth = { target: number | null; units: string }
export type QualState = { cutoff: number | null; year: number | null; base: number | null; today: string | null; months: QualMonth[] }
type Kpi = { label: string; value: string; note?: string | null; tone?: 'critical' | 'neutral'; help?: string }
type QualTable = TableBlock & { marks?: (string | null)[]; tones?: string[] }
type Texts = {
  intro: string
  fields: Record<'cutoff' | 'year' | 'base' | 'today' | 'target' | 'units', { label: string; help: string | null }>
  paste: { title: string; label: string; help: string; apply: string }
  reset: string
  clear: string
  exampleBadge: string
  headings: { inputs: string; results: string; units: string; checks: string }
  limits: { cutoff: [number, number]; year: [number, number]; today: [string, string] }
}
type Answer = { state: QualState; blocks: Record<string, unknown>; notice: { kind: 'success' | 'info'; text: string } | null; texts: Texts }

async function post(body: Record<string, unknown>): Promise<Answer> {
  // 쓰기가 아니라 계산이다 — 같은 보내기 도우미(봉투 · 머리)를 쓴다.
  const done = await sendJson('POST', TOOL_PATH, null, body)
  return done as unknown as Answer
}

function useExample(open: boolean) {
  return useQuery({
    queryKey: ['qual_deadline', 'example'] as const,
    queryFn: () => getJson<Answer>(EXAMPLE_PATH),
    enabled: open,
    staleTime: Infinity,
  })
}

function useResult(state: QualState | null, open: boolean) {
  return useQuery({
    queryKey: ['qual_deadline', 'run', state] as const,
    queryFn: () => post({ action: 'compute', state }),
    enabled: open && state !== null,
    staleTime: Infinity,
    placeholderData: (previous) => previous,
  })
}

export function QualDialog(props: { open: boolean; title: string; icon: string; onClose: () => void }) {
  return (
    <Modal open={props.open} title={props.title} icon={props.icon} name="qual_calculator_dialog" widthCss={DIALOG_WIDTH} onClose={props.onClose}>
      <QualBody />
    </Modal>
  )
}

function QualBody() {
  const example = useExample(true)
  const [held, setHeld] = useScreenValue<QualState | null>(SCREEN, 'qual', null)
  const state = held ?? example.data?.state ?? null
  const result = useResult(held, held !== null)
  const answer = held === null ? example.data : (result.data ?? example.data)
  const texts = answer?.texts
  if (!texts || !state || !answer) {
    if (example.isError) {
      return <p className="shk-caption">{example.error instanceof ApiError ? (example.error.detail ?? '계산기를 열지 못했습니다.') : '계산기를 열지 못했습니다.'}</p>
    }
    return <p className="shk-caption">불러오는 중…</p>
  }
  const blocks = answer.blocks
  const isExample = Boolean(blocks[`${PREFIX}.example`])
  return (
    <div className="qcalc">
      <p className="qcalc-intro">{texts.intro}</p>
      <div className="qcalc-layout" data-key="equipment_qualcalc_layout">
        <section className="qcalc-box qcalc-inputs" data-key="equipment_qualcalc_inputs_box">
          <Inputs
            state={state}
            texts={texts}
            isExample={isExample}
            setState={setHeld}
            stale={staleMark({ isFetching: result.isFetching, data: answer })}
          />
        </section>
        <section
          className="qcalc-box qcalc-results"
          data-key="equipment_qualcalc_results_box"
          aria-busy={result.isFetching || undefined}
          data-stale={staleMark({ isFetching: result.isFetching, data: answer })}
        >
          <Results blocks={blocks} texts={texts} />
        </section>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- 입력
function NumberField(props: {
  label: string
  help: string | null
  value: number | null
  onChange: (value: number | null) => void
  min?: number
  max?: number
  integer?: boolean
  digits?: number
  dataKey: string
}) {
  // 치는 동안의 글만 들고 확정(Enter · 초점 떠남)하면 값으로 — 빈 칸은 비운 값, 범위 밖 · 수 아닌 글은 받지 않고 앞
  // 값으로 돌아간다(지금 st.number_input 이 확정하지 않는 값).
  const [typing, setTyping] = useState<string | null>(null)
  const shown = props.value === null ? '' : props.digits !== undefined ? props.value.toFixed(props.digits) : String(props.value)
  const commit = () => {
    if (typing === null) return
    const raw = typing.trim()
    setTyping(null)
    if (raw === '') {
      if (props.value !== null) props.onChange(null)
      return
    }
    const parsed = Number(raw)
    if (!Number.isFinite(parsed)) return
    if (props.integer && !Number.isInteger(parsed)) return
    if (props.min !== undefined && parsed < props.min) return
    if (props.max !== undefined && parsed > props.max) return
    if (parsed !== props.value) props.onChange(parsed)
  }
  // 한 걸음 — 정수 칸 1, 소수 칸은 보이는 자리(digits)의 끝자리(지금 number_input 의 step). 범위 밖은 끝에 멈춘다.
  const step = props.integer ? 1 : props.digits !== undefined ? 10 ** -props.digits : 1
  const stepBy = (direction: 1 | -1) => {
    const base = props.value ?? props.min ?? 0
    const raw = props.value === null ? base : base + direction * step
    const rounded = props.digits !== undefined ? Number(raw.toFixed(props.digits)) : raw
    const bounded = Math.min(props.max ?? Infinity, Math.max(props.min ?? -Infinity, rounded))
    setTyping(null)
    if (bounded !== props.value) props.onChange(bounded)
  }
  return (
    <label className="shk-field" data-key={props.dataKey}>
      <span className="shk-field-label">
        {props.label} <Help text={props.help} />
      </span>
      {/* 지금 st.number_input 꼴 — 칸 오른쪽에 지우기(값이 있을 때) · 내리기 · 올리기 단추. */}
      <span className="qcalc-number">
        <input
          className="shk-input"
          inputMode="decimal"
          value={typing ?? shown}
          onChange={(event) => setTyping(event.target.value)}
          onBlur={commit}
          onKeyDown={(event) => {
            if (event.key === 'Enter') commit()
          }}
        />
        {props.value !== null ? (
          <button type="button" className="qcalc-number-clear" aria-label={`${props.label} 지우기`} onClick={() => props.onChange(null)}>
            <Icon name="close" />
          </button>
        ) : null}
        <button type="button" className="stl-number-step" aria-label={`${props.label} 줄이기`} onClick={() => stepBy(-1)}>
          <Icon name="remove" />
        </button>
        <button type="button" className="stl-number-step" aria-label={`${props.label} 늘리기`} onClick={() => stepBy(1)}>
          <Icon name="add" />
        </button>
      </span>
    </label>
  )
}

function TodayField(props: { label: string; value: string | null; limits: [string, string]; onChange: (value: string | null) => void }) {
  return (
    <label className="shk-field" data-key="equipment_qualcalc_today_v1">
      <span className="shk-field-label">{props.label}</span>
      <span className="qcalc-date">
        <input
          className="shk-input"
          type="date"
          min={props.limits[0]}
          max={props.limits[1]}
          value={props.value ?? ''}
          onChange={(event) => {
            const value = event.target.value
            if (!value) return props.onChange(null)
            if (value >= props.limits[0] && value <= props.limits[1]) props.onChange(value)
          }}
        />
        {props.value ? (
          <button type="button" className="qcalc-date-clear" aria-label="날짜 지우기" onClick={() => props.onChange(null)}>
            <Icon name="close" />
          </button>
        ) : null}
      </span>
    </label>
  )
}

function monthTargetText(value: number | null): string {
  if (value === null) return ''
  // 칸 설정 없는 수 칸 — 소수 넷째 자리까지, 뒤 0 없음(Streamlit 기본 꼴). 값은 그대로 둔다(자르지 않는다).
  return String(Number(value.toFixed(4)))
}

function MonthEditor(props: { months: QualMonth[]; texts: Texts; onChange: (months: QualMonth[]) => void }) {
  const [typing, setTyping] = useState<{ row: number; column: 'target' | 'units'; text: string } | null>(null)
  const set = (row: number, patch: Partial<QualMonth>) => props.onChange(props.months.map((month, index) => (index === row ? { ...month, ...patch } : month)))
  const commit = () => {
    if (!typing) return
    const { row, column, text } = typing
    setTyping(null)
    if (column === 'units') {
      if (text !== props.months[row]?.units) set(row, { units: text })
      return
    }
    const raw = text.trim()
    if (raw === '') return set(row, { target: null })
    const parsed = Number(raw.replace(',', ''))
    if (Number.isFinite(parsed) && parsed !== props.months[row]?.target) set(row, { target: parsed })
  }
  const fields = props.texts.fields
  return (
    <div className="qcalc-editor" data-key="equipment_qualcalc_editor_v1">
      <table aria-label="월별 목표 가용대수 · 신규 호기">
        <colgroup>
          <col style={{ width: EDITOR_COLUMN_PX.month }} />
          <col />
          <col />
        </colgroup>
        <thead>
          <tr>
            <th scope="col">월</th>
            <th scope="col" style={{ minWidth: EDITOR_COLUMN_PX.target }}>
              <span className="qcalc-th">
                <Icon name="edit" />
                {fields.target.label} <Help text={fields.target.help} />
              </span>
            </th>
            <th scope="col" style={{ minWidth: EDITOR_COLUMN_PX.units }}>
              <span className="qcalc-th">
                <Icon name="edit" />
                {fields.units.label} <Help text={fields.units.help} />
              </span>
            </th>
          </tr>
        </thead>
        <tbody>
          {props.months.map((month, row) => (
            <tr key={row}>
              <th scope="row">{row + 1}월</th>
              <td data-align="right">
                <input
                  aria-label={`${row + 1}월 ${fields.target.label}`}
                  inputMode="decimal"
                  value={typing && typing.row === row && typing.column === 'target' ? typing.text : monthTargetText(month.target)}
                  onChange={(event) => setTyping({ row, column: 'target', text: event.target.value })}
                  onBlur={commit}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') commit()
                  }}
                />
              </td>
              <td>
                <input
                  aria-label={`${row + 1}월 ${fields.units.label}`}
                  value={typing && typing.row === row && typing.column === 'units' ? typing.text : month.units}
                  onChange={(event) => setTyping({ row, column: 'units', text: event.target.value })}
                  onBlur={commit}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') commit()
                  }}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function PasteBox(props: { texts: Texts; state: QualState; onPasted: (state: QualState) => void }) {
  // 펼침은 기억하고(지금 remembered_expander) 글은 초안이라 팝업을 닫으면 내려간다(지금 닫기가 지우는 칸 하나).
  const [open, setOpen] = useScreenValue(SCREEN, 'qual.pasteOpen', false)
  const [text, setText] = useState('')
  const [notice, setNotice] = useState<Answer['notice']>(null)
  const [busy, setBusy] = useState(false)
  const paste = props.texts.paste
  const apply = async () => {
    setBusy(true)
    try {
      const done = await post({ action: 'paste', state: props.state, text })
      setNotice(done.notice)
      if (done.notice?.kind === 'success') props.onPasted(done.state)
    } catch (error) {
      setNotice({ kind: 'info', text: error instanceof ApiError ? (error.detail ?? '넣지 못했습니다.') : '서버에 닿지 못했습니다.' })
    } finally {
      setBusy(false)
    }
  }
  return (
    <Expander
      label={
        <span className="qcalc-th">
          <Icon name="content_paste" />
          {paste.title}
        </span>
      }
      open={open}
      onToggle={setOpen}
      dataKey="equipment_qualcalc_paste_box_v1"
    >
      <form
        className="qcalc-paste"
        onSubmit={(event) => {
          event.preventDefault()
          void apply()
        }}
      >
        <TextArea label={paste.label} value={text} onChange={setText} help={paste.help} height={150} dataKey="equipment_qualcalc_paste_text_v1" />
        <Button label={paste.apply} icon="input" type="submit" busy={busy} disabled={busy} dataKey="equipment_qualcalc_paste_apply_v1" />
      </form>
      {notice ? (
        <output className="shk-flash" data-kind={notice.kind} data-key="equipment_qualcalc_paste_notice_v1">
          <Icon name={notice.kind === 'success' ? 'check_circle' : 'info'} />
          {notice.text}
        </output>
      ) : null}
    </Expander>
  )
}

function Inputs(props: {
  state: QualState
  texts: Texts
  isExample: boolean
  setState: (state: QualState) => void
  /** 다시 계산하는 동안 흐림 표지 — 「지금 값은 예시입니다」 표지만(지금 앱은 계산 뒤에 그 표지를 그려 회차 동안 낡음으로 흐리고 입력 칸은 진함). */
  stale: 'true' | undefined
}) {
  const { state, texts } = props
  const fields = texts.fields
  const patch = (next: Partial<QualState>) => props.setState({ ...state, ...next })
  const run = async (action: 'reset' | 'clear') => {
    const done = await post({ action, state })
    props.setState(done.state)
  }
  return (
    <>
      <h5 className="qcalc-heading">
        <Icon name="edit_note" />
        {texts.headings.inputs}
      </h5>
      <div className="shk-two">
        <NumberField
          label={fields.cutoff.label}
          help={fields.cutoff.help}
          value={state.cutoff}
          min={texts.limits.cutoff[0]}
          max={texts.limits.cutoff[1]}
          integer
          dataKey="equipment_qualcalc_cutoff_v1"
          onChange={(cutoff) => patch({ cutoff })}
        />
        <NumberField
          label={fields.year.label}
          help={fields.year.help}
          value={state.year}
          min={texts.limits.year[0]}
          max={texts.limits.year[1]}
          integer
          dataKey="equipment_qualcalc_year_v1"
          onChange={(year) => patch({ year })}
        />
      </div>
      <div className="shk-two">
        <NumberField label={fields.base.label} help={fields.base.help} value={state.base} digits={2} dataKey="equipment_qualcalc_base_v1" onChange={(base) => patch({ base })} />
        <TodayField label={fields.today.label} value={state.today} limits={texts.limits.today} onChange={(today) => patch({ today })} />
      </div>
      {/* 표 도구 막대 띄움 — 표 위로 솟는 막대가 바로 위 「오늘」 칸을 덮지 않게(지금 toolbar_clearance). */}
      <div className="qcalc-clearance" aria-hidden="true" />
      <MonthEditor months={state.months} texts={texts} onChange={(months) => patch({ months })} />
      <PasteBox texts={texts} state={state} onPasted={props.setState} />
      <div className="qcalc-actions">
        <Button label={texts.reset} icon="restart_alt" dataKey="equipment_qualcalc_reset_v1" onClick={() => void run('reset')} />
        <Button label={texts.clear} icon="clear_all" dataKey="equipment_qualcalc_clear_v1" onClick={() => void run('clear')} />
        {props.isExample ? (
          <span className="qcalc-example" data-stale={props.stale}>
            <Badge color="orange">{texts.exampleBadge}</Badge>
          </span>
        ) : null}
      </div>
    </>
  )
}

// ---------------------------------------------------------------- 결과
function Kpis(props: { items: Kpi[] }) {
  return (
    <div className="capa-metric-row qcalc-kpis" data-key="equipment_qualcalc_kpis">
      {props.items.map((item) => (
        <div className="capa-metric" data-tone={item.tone === 'critical' ? 'critical' : undefined} key={item.label}>
          <div className="capa-metric-label">
            {item.label} <Help text={item.help ?? null} />
          </div>
          <div className="capa-metric-value">{item.value}</div>
          {item.note ? <div className="qcalc-metric-note">{item.note}</div> : null}
        </div>
      ))}
    </div>
  )
}

function columnStyle(column: Column, widths: Record<string, number> | null): CSSProperties | undefined {
  const width = widths?.[column.name]
  return width ? { width, minWidth: width } : undefined
}

function ResultTable(props: { table: QualTable; label: string; widths: Record<string, number> | null; dataKey: string; scrollRows?: number }) {
  const { table } = props
  const scroll = props.scrollRows !== undefined && table.rows.length > props.scrollRows
  return (
    <div className="qcalc-table" data-key={props.dataKey} style={scroll ? { maxHeight: (MAX_VISIBLE_UNIT_ROWS + 1) * 35 } : undefined}>
      <table aria-label={props.label}>
        <thead>
          <tr>
            {table.columns.map((column, index) => (
              <th key={column.name} scope="col" data-align={column.align} data-pinned={index === 0 && props.widths ? '' : undefined} style={columnStyle(column, props.widths)}>
                <span className="qcalc-th">
                  {column.label} <Help text={column.help ?? null} />
                </span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row, rowIndex) => {
            const mark = table.marks?.[rowIndex] ?? null
            const tone = table.tones?.[rowIndex] ?? null
            return (
              <tr key={rowIndex} data-mark={mark ?? undefined}>
                {row.map((cell, index) => {
                  const column = table.columns[index]
                  const deadline = column?.name === 'Qual 완료 마감'
                  const verdict = column?.name === '판정'
                  return (
                    <td
                      key={column?.name ?? index}
                      data-align={column?.align}
                      data-pinned={index === 0 && props.widths ? '' : undefined}
                      data-deadline={deadline && mark !== 'leftover' ? (mark === 'past' ? 'past' : 'due') : undefined}
                      data-tone={verdict ? (tone ?? undefined) : undefined}
                    >
                      {cell.text}
                    </td>
                  )
                })}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function Results(props: { blocks: Record<string, unknown>; texts: Texts }) {
  const { blocks, texts } = props
  const kpis = blocks[`${PREFIX}.kpis`] as { items: Kpi[] } | undefined
  const units = blocks[`${PREFIX}.units`] as QualTable | null | undefined
  const empty = blocks[`${PREFIX}.units.empty`] as string | null | undefined
  const checks = blocks[`${PREFIX}.checks`] as QualTable | undefined
  return (
    <>
      <h5 className="qcalc-heading">
        <Icon name="insights" />
        {texts.headings.results}
      </h5>
      {kpis ? <Kpis items={kpis.items} /> : null}
      <h5 className="qcalc-heading">{texts.headings.units}</h5>
      {units ? (
        <ResultTable table={units} label={texts.headings.units} widths={UNIT_COLUMN_PX} dataKey="equipment_qualcalc_units" scrollRows={MAX_VISIBLE_UNIT_ROWS} />
      ) : (
        <p className="shk-caption">{empty}</p>
      )}
      <h5 className="qcalc-heading">{texts.headings.checks}</h5>
      {checks ? <ResultTable table={checks} label={texts.headings.checks} widths={null} dataKey="equipment_qualcalc_checks" /> : null}
    </>
  )
}

export const QUAL_LAYOUT = { INPUTS_BOX_PX, UNIT_COLUMN_PX, EDITOR_COLUMN_PX }
