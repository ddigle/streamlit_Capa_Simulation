// Purpose: `판정 기준` 탭(기본 두 칸 + 월별 표)과 `선행 · 보정` 탭(선행 B/O · 선행 입고 실적 · 확보율 보정).
// 월별 표는 편집 표 바닥(EditGrid —
// 폼 표, glide 꼴 — 구분 칸은 지금 TextColumn width="small"(75px) · 흐리지 않음(잰 값 24,24,33 — editorLook "whole"))이고 저장은 표에 보이는 달만 보낸다(조회기간 밖 저장분은 서버가 그대로 둔다 — 지금 규칙).
// 세 월별 표 · 확보율 보정 표는 로컬 편집 꾸러미(지금 st.data_editor 짝 — 표에 올리면 막대: 칸 보이기 · CSV · 찾기, 확보율 보정은 줄을 더하고
// 지우는 표라 줄 표지 칸 · 표 안 끝 줄 · 막대 「줄 더하기」 ↔ 「고른 줄 지우기」 가 더 선다 — 팝업 안이라 전체 화면은 없다).
// 확보율 보정 칸은 지금 column_config — 년월 · 공정 SelectboxColumn(값은 YYYYMM · 원본 공정, 보이는 글은 「26.07」 · 표시명 — 필수), 증감
// 확보율(%) NumberColumn "%.1f"(필수), 비고 글. 필수 칸을 하나라도 비운 줄은 저장 때 보내지 않는다(지금 st.data_editor 가 그런 새 줄을 보내지 않는다).
import { useState } from 'react'
import { EditGrid } from '../../grid/index.ts'
import type { CellValue } from '../../grid/core/format.ts'
import { LocalTable } from '../../grid/model/local.ts'
import { Icon } from '../../ui/Icon.tsx'
import type { Execution, ExecutionRow, Monthly, SettingsData, Threshold } from './api.ts'
import { gridHeight, readRows, useFormGrid } from './formGrid.ts'
import { Box, Caption, Checkbox, Form, Heading, HelpTip, NoticeLine, NumberField, SaveRow, numberText, toNumber, useNote, useSaver } from './parts.tsx'

type T = Record<string, string | number | string[]>

function texts(data: SettingsData, name: string): T {
  return data.texts[name] as T
}

function ThresholdEditor(props: { data: SettingsData; profile: Threshold }) {
  const { data, profile } = props
  const t = texts(data, 'threshold')
  const readOnly = data.read_only
  const months = data.inputs.month_labels
  const [secure, setSecure] = useState(numberText(profile.secure))
  const [warning, setWarning] = useState(numberText(profile.warning))
  const [note, setNote] = useNote('home_threshold')
  const [clearOutside, setClearOutside] = useState(false)
  const saver = useSaver('home_threshold')
  const rowLabels = t.rows as string[]
  const grid = useFormGrid({
    table: 'HOME_THRESHOLD',
    title: String(t.title),
    dimension: data.texts.dimension,
    rowLabels,
    months,
    values: [profile.monthly.map((cells) => cells[0]), profile.monthly.map((cells) => cells[1])],
    fmt: { kind: 'fixed', digits: 0 },
    identity: `${profile.version}:${months.join(',')}`,
  })
  const save = () => {
    const { rows, bad } = readRows(grid)
    if (bad) {
      saver.setNotice({ kind: 'error', text: String(data.texts.grid_bad) })
      return
    }
    void saver.run('PUT', '/profiles/securement-threshold', {
      secure: toNumber(secure),
      warning: toNumber(warning),
      months: data.inputs.months,
      monthly: data.inputs.months.map((_month, index) => [rows[0]?.[index] ?? null, rows[1]?.[index] ?? null]),
      clear_outside: clearOutside,
      note,
      expected_version: profile.version,
    })
  }
  return (
    <Box name="home_threshold">
      <Heading icon={String(t.icon)} title={String(t.title)} caption={profile.caption} />
      <Form name="home_threshold" plain={readOnly}>
      {readOnly ? null : (
        <SaveRow
          name="home_threshold"
          label={String(t.save)}
          help={data.texts.shared_save_help}
          busy={saver.busy}
          note={note}
          setNote={setNote}
          noteLabel={data.texts.note_label}
          placeholder={String(t.note_placeholder)}
          onSave={save}
        />
      )}
      <NoticeLine notice={saver.notice} />
      <div className="hs-columns hs-columns-even hs-columns-small">
        <NumberField name="home_threshold_secure" label={String(t.secure_label)} value={secure} onChange={setSecure} help={String(t.secure_help)} disabled={readOnly} />
        <NumberField name="home_threshold_warning" label={String(t.warning_label)} value={warning} onChange={setWarning} help={String(t.warning_help)} disabled={readOnly} />
      </div>
      {/* 표 앞 띄움(지금 toolbar_clearance 24px) — 표 도구 막대가 바로 위 「기본 경고 기준(%)」 칸 −/+ 를 덮지 않게 표 위 따로 줄에 선다. */}
      {months.length ? <div className="hs-table-room" aria-hidden="true" data-key="home_threshold_table_room" /> : null}
      {/* 달 칸 머리 풍선은 지금 NumberColumn(help=) — glide 머리 풍선(공용 풍선, 표를 감싼 title 아님). */}
      {months.length ? (
        <div className="hs-grid" data-key="home_threshold_table">
          <EditGrid store={grid.store}
            sender={readOnly ? null : grid.sender}
            readOnly={readOnly}
            label={String(t.title)}
            height={gridHeight(2)}
            keyWidth={75}
            valueWidth={64}
            editorLook="whole"
            valueHelp={String(t.month_help)}
            local={{ dynamic: false, csv: (shown) => grid.table.csv(shown), name: 'home_threshold_table' }}
          />
        </div>
      ) : (
        <Caption>{String(t.no_months)}</Caption>
      )}
      {profile.outside && !readOnly ? (
        <Checkbox name="home_threshold_clear_outside" label={profile.outside.label} checked={clearOutside} onChange={setClearOutside} help={String(t.clear_outside_help)} />
      ) : null}
      </Form>
    </Box>
  )
}

function MonthlyEditor(props: { data: SettingsData; profile: Monthly; kind: 'advance_load' | 'advance_shipment' }) {
  const { data, profile, kind } = props
  const t = texts(data, kind)
  const readOnly = data.read_only
  const months = data.inputs.month_labels
  const [note, setNote] = useNote(`home_${kind}`)
  const saver = useSaver(`home_${kind}`)
  const grid = useFormGrid({
    table: `HOME_${kind.toUpperCase()}`,
    title: String(t.title),
    dimension: data.texts.dimension,
    rowLabels: [String(t.row_label)],
    months,
    values: [profile.values],
    fmt: { kind: 'fixed', digits: 2 },
    identity: `${profile.version}:${months.join(',')}`,
  })
  const save = () => {
    const { rows, bad } = readRows(grid)
    if (bad) {
      saver.setNotice({ kind: 'error', text: String(data.texts.grid_bad) })
      return
    }
    void saver.run('PUT', `/profiles/${kind === 'advance_load' ? 'advance-load' : 'advance-shipment'}`, {
      months: data.inputs.months,
      values: rows[0] ?? [],
      note,
      expected_version: profile.version,
    })
  }
  const mark = profile.hidden ? (
    <span className="hs-badge-line">
      <span className="hs-badge">
        <Icon name="visibility_off" />
        {profile.hidden.label}
      </span>
      <HelpTip text={profile.hidden.help} />
    </span>
  ) : null
  return (
    <Box name={`home_${kind}`}>
      <Heading icon={String(t.icon)} title={String(t.title)} caption={profile.caption} />
      {!months.length ? (
        <Caption>{String(data.texts.monthly_no_months)}</Caption>
      ) : (
        <>
          {mark}
          <Form name={`home_${kind}`} plain={readOnly}>
          {readOnly ? null : (
            <SaveRow
              name={`home_${kind}`}
              label={String(t.save)}
              help={data.texts.shared_save_help}
              busy={saver.busy}
              note={note}
              setNote={setNote}
              noteLabel={data.texts.note_label}
              placeholder={String(t.note_placeholder)}
              onSave={save}
              room
            />
          )}
          <NoticeLine notice={saver.notice} />
          <div className="hs-grid" data-key={`home_${kind}_table`}>
            <EditGrid store={grid.store}
              sender={readOnly ? null : grid.sender}
              readOnly={readOnly}
              label={String(t.title)}
              height={gridHeight(1)}
              // 「구분」 칸 폭은 서버가 싣는 지금 셈(가장 긴 행 이름 글 폭 + 20 — 「선행 입고 실적」 이 다 보임). 판정 기준 표는 small 75.
              keyWidth={Number(t.key_width) || 75}
              valueWidth={64}
              editorLook="whole"
              local={{ dynamic: false, csv: (shown) => grid.table.csv(shown), name: `home_${kind}_table` }}
            />
          </div>
          </Form>
        </>
      )}
    </Box>
  )
}

/** 고르기 목록 밖 저장값의 칸 글 — 지금 SelectboxColumn 은 목록(조회기간 달 · 이번 계산 공정) 밖 저장값을 빈칸으로 그리되 필수 세모를 달지 않고,
 *  손대지 않으면 그 값을 그대로 저장한다(st.data_editor 는 고친 칸만 바꾼다 — 27.03 줄 공정). 표 칸에는 공백 한 칸을 두고(빈 값이 아니라 필수 빈칸 표지 ·
 *  저장 거름에 걸리지 않는다) 원래 값은 줄 열쇠로 쥐어 저장 때 되돌린다. 고르면 고른 값이 간다. */
export const OUTSIDE_CHOICE = ' '

export type ExecutionGrid = { table: LocalTable; outside: Map<string, { month?: number; process?: string }> }

/** 확보율 보정 표 칸 — 값 칸 글(년월 · 공정은 보이는 글, 저장 때 값으로 되돌림). */
export function executionTable(data: SettingsData, profile: Execution): ExecutionGrid {
  const t = texts(data, 'execution')
  const columns = t.columns as string[]
  const monthLabel = new Map(data.inputs.months.map((month, at) => [month, data.inputs.month_labels[at] ?? String(month)]))
  const processLabel = new Map(data.inputs.processes.map((option) => [option.value, option.label]))
  const cells = (row: ExecutionRow): CellValue[] => [
    row.month === null ? null : (monthLabel.get(row.month) ?? OUTSIDE_CHOICE),
    row.process === null ? null : (processLabel.get(row.process) ?? OUTSIDE_CHOICE),
    row.delta,
    row.note || null,
  ]
  const table = new LocalTable({
    table: 'HOME_EXECUTION',
    title: String(t.title),
    columns: [
      { name: columns[0] ?? '년월', fmt: { kind: 'pick', options: data.inputs.month_labels }, required: true },
      { name: columns[1] ?? '공정', fmt: { kind: 'pick', options: data.inputs.processes.map((option) => option.label) }, required: true },
      { name: columns[2] ?? '증감 확보율(%)', fmt: { kind: 'fixed', digits: 1 }, required: true },
      { name: columns[3] ?? '비고', fmt: { kind: 'text' }, width: 200 },
    ],
    rows: profile.rows.map(cells),
  })
  const outside = new Map<string, { month?: number; process?: string }>()
  profile.rows.forEach((row, at) => {
    const key = table.store.shell.keys[at]
    if (key === undefined) return
    const held: { month?: number; process?: string } = {}
    if (row.month !== null && !monthLabel.has(row.month)) held.month = row.month
    if (row.process !== null && !processLabel.has(row.process)) held.process = row.process
    if (held.month !== undefined || held.process !== undefined) outside.set(key, held)
  })
  return { table, outside }
}

export type ExecutionSendRow = { month: number | null; process: string | null; delta: number | null; note: string }

/** 확보율 보정 저장 본문 줄 — 보이는 글(년월 · 공정)을 값으로 되돌리고, 목록 밖 저장값을 빈칸으로 그린 칸은 손대지 않았으면 쥔 값 그대로(지금 st.data_editor).
 *  쥔 값이 없는 표지 칸(채우기 등으로 다른 줄에 옮겨진 공백)은 빈칸으로 보고, 필수 칸이 빈 줄은 보내지 않는다(incomplete). */
export function executionRowsToSend(
  data: SettingsData,
  values: readonly (readonly CellValue[])[],
  keys: readonly string[],
  outside: ExecutionGrid['outside'],
  incomplete: (row: readonly CellValue[]) => boolean,
): ExecutionSendRow[] {
  const months = data.inputs.months
  const monthOf = new Map(data.inputs.month_labels.map((label, at) => [label, months[at] ?? null]))
  const processOf = new Map(data.inputs.processes.map((option) => [option.label, option.value]))
  return values
    .map((row, at) => {
      const held = outside.get(keys[at] ?? '')
      const clean = row.map((cell, c) =>
        cell === OUTSIDE_CHOICE && !((c === 0 && held?.month !== undefined) || (c === 1 && held?.process !== undefined)) ? null : cell,
      )
      return { row: clean, held }
    })
    .filter(({ row }) => !incomplete(row))
    .map(({ row, held }) => {
      const month =
        row[0] === OUTSIDE_CHOICE && held?.month !== undefined
          ? held.month
          : row[0] === null
            ? null
            : (monthOf.get(String(row[0])) ?? (Number.isFinite(Number(row[0])) ? Number(row[0]) : null))
      const process =
        row[1] === OUTSIDE_CHOICE && held?.process !== undefined ? held.process : row[1] === null ? null : (processOf.get(String(row[1])) ?? String(row[1]))
      return { month, process, delta: typeof row[2] === 'number' ? row[2] : toNumber(String(row[2] ?? '')), note: row[3] === null ? '' : String(row[3]) }
    })
}

function ExecutionEditor(props: { data: SettingsData; profile: Execution }) {
  const { data, profile } = props
  const t = texts(data, 'execution')
  const readOnly = data.read_only
  const [{ table, outside }] = useState(() => executionTable(data, profile))
  const [note, setNote] = useNote('home_execution')
  const saver = useSaver('home_execution')
  const months = data.inputs.months
  const processes = data.inputs.processes
  const ready = months.length > 0 && processes.length > 0
  const save = async () => {
    // 열린 칸 편집 · 보내는 중인 고침이 표에 닿은 뒤 읽는다.
    await table.sender.settled()
    const rows = executionRowsToSend(data, table.values(), table.store.shell.keys, outside, (row) => table.incomplete(row))
    void saver.run('PUT', '/profiles/execution-capacity', { rows, note, expected_version: profile.version })
  }
  return (
    <Box name="home_execution">
      <Heading icon={String(t.icon)} title={String(t.title)} caption={profile.caption} />
      {!ready ? (
        <Caption>{String(t.no_rows)}</Caption>
      ) : (
        <>
          <Form name="home_execution" plain={readOnly}>
          {readOnly ? null : (
            <SaveRow
              name="home_execution"
              label={String(t.save)}
              help={data.texts.shared_save_help}
              busy={saver.busy}
              note={note}
              setNote={setNote}
              noteLabel={data.texts.note_label}
              placeholder={String(t.note_placeholder)}
              onSave={() => void save()}
              room
            />
          )}
          <NoticeLine notice={saver.notice} />
          <div className="hs-grid" data-key="home_execution_table">
            <EditGrid
              store={table.store}
              sender={readOnly ? null : table.sender}
              readOnly={readOnly}
              label={String(t.title)}
              local={{
                dynamic: !readOnly,
                onAddRow: () => table.addRow(),
                onDeleteRows: (picked) => table.deleteRows(picked),
                csv: (shown) => table.csv(shown),
                name: 'home_execution_table',
              }}
            />
          </div>
          </Form>
          {data.inputs.notices.map((notice) => (
            <NoticeLine key={notice.text} notice={{ kind: 'warning', text: notice.text }} icon={notice.icon} />
          ))}
        </>
      )}
    </Box>
  )
}

export function ThresholdTab(props: { data: SettingsData }) {
  return <ThresholdEditor key={`th${props.data.threshold.version}:${props.data.inputs.months.join(',')}`} data={props.data} profile={props.data.threshold} />
}

export function MonthlyTab(props: { data: SettingsData }) {
  const { data } = props
  const months = data.inputs.months.join(',')
  return (
    <div className="hs-stack">
      <MonthlyEditor key={`al${data.advance_load.version}:${months}`} data={data} profile={data.advance_load} kind="advance_load" />
      <MonthlyEditor key={`as${data.advance_shipment.version}:${months}`} data={data} profile={data.advance_shipment} kind="advance_shipment" />
      <ExecutionEditor key={`ex${data.execution.version}`} data={data} profile={data.execution} />
    </div>
  )
}

