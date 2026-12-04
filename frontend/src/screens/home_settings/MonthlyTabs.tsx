// Purpose: `판정 기준` 탭(기본 두 칸 + 월별 표)과 `선행 · 보정` 탭(선행 B/O · 선행 입고 실적 · 확보율 보정).
// 월별 표는 편집 표 바닥(EditGrid —
// 폼 표, glide 꼴 — 구분 칸은 지금 TextColumn width="small"(75px) · 흐리지 않음(잰 값 24,24,33 — editorLook "whole"))이고 저장은 표에 보이는 달만 보낸다(조회기간 밖 저장분은 서버가 그대로 둔다 — 지금 규칙). 확보율 보정은 줄을 더하고 빼는 표다.
import { useState } from 'react'
import { EditGrid } from '../../grid/index.ts'
import { Icon } from '../../ui/Icon.tsx'
import type { Execution, ExecutionRow, Monthly, SettingsData, Threshold } from './api.ts'
import { gridHeight, readRows, useFormGrid } from './formGrid.ts'
import { Box, Caption, Checkbox, Heading, HelpTip, NoticeLine, NumberField, SaveRow, numberText, toNumber, useNote, useSaver } from './parts.tsx'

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
      <div className="hs-columns hs-columns-even">
        <NumberField name="home_threshold_secure" label={String(t.secure_label)} value={secure} onChange={setSecure} help={String(t.secure_help)} disabled={readOnly} />
        <NumberField name="home_threshold_warning" label={String(t.warning_label)} value={warning} onChange={setWarning} help={String(t.warning_help)} disabled={readOnly} />
      </div>
      {/* 달 칸 머리 풍선은 지금 NumberColumn(help=) — glide 머리 풍선(공용 풍선, 표를 감싼 title 아님). */}
      {months.length ? (
        <div className="hs-grid" data-key="home_threshold_table">
          <EditGrid store={grid.store} sender={readOnly ? null : grid.sender} readOnly={readOnly} label={String(t.title)} height={gridHeight(2)} keyWidth={75} valueWidth={64} editorLook="whole" valueHelp={String(t.month_help)} />
        </div>
      ) : (
        <Caption>{String(t.no_months)}</Caption>
      )}
      {profile.outside && !readOnly ? (
        <Checkbox name="home_threshold_clear_outside" label={profile.outside.label} checked={clearOutside} onChange={setClearOutside} help={String(t.clear_outside_help)} />
      ) : null}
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
            />
          )}
          <NoticeLine notice={saver.notice} />
          <div className="hs-grid" data-key={`home_${kind}_table`}>
            <EditGrid store={grid.store} sender={readOnly ? null : grid.sender} readOnly={readOnly} label={String(t.title)} height={gridHeight(1)} keyWidth={75} valueWidth={64} editorLook="whole" />
          </div>
        </>
      )}
    </Box>
  )
}

type Draft = { month: string; process: string; delta: string; note: string }

function toDraft(row: ExecutionRow): Draft {
  return { month: row.month === null ? '' : String(row.month), process: row.process ?? '', delta: numberText(row.delta, 1), note: row.note }
}

function ExecutionEditor(props: { data: SettingsData; profile: Execution }) {
  const { data, profile } = props
  const t = texts(data, 'execution')
  const readOnly = data.read_only
  const columns = t.columns as string[]
  const [rows, setRows] = useState<Draft[]>(profile.rows.map(toDraft))
  const [note, setNote] = useNote('home_execution')
  const saver = useSaver('home_execution')
  const months = data.inputs.months
  const processes = data.inputs.processes
  const ready = months.length > 0 && processes.length > 0
  const edit = (index: number, patch: Partial<Draft>) => setRows(rows.map((row, at) => (at === index ? { ...row, ...patch } : row)))
  const save = () =>
    void saver.run('PUT', '/profiles/execution-capacity', {
      rows: rows.map((row) => ({ month: row.month ? Number(row.month) : null, process: row.process || null, delta: toNumber(row.delta), note: row.note })),
      note,
      expected_version: profile.version,
    })
  return (
    <Box name="home_execution">
      <Heading icon={String(t.icon)} title={String(t.title)} caption={profile.caption} />
      {!ready ? (
        <Caption>{String(t.no_rows)}</Caption>
      ) : (
        <>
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
              onSave={save}
            />
          )}
          <NoticeLine notice={saver.notice} />
          <div className="hs-table-scroll">
            <table className="hs-table" aria-label={String(t.title)}>
              <thead>
                <tr>
                  {columns.map((column) => (
                    <th key={column}>{column}</th>
                  ))}
                  {readOnly ? null : <th aria-label={String(t.remove_row)} />}
                </tr>
              </thead>
              <tbody>
                {rows.map((row, index) => (
                  // oxlint-disable-next-line no-array-index-key
                  <tr key={index}>
                    <td>
                      <select className="hs-cell-select" aria-label={columns[0]} value={row.month} disabled={readOnly} onChange={(event) => edit(index, { month: event.target.value })}>
                        <option value="" aria-label="비움" />
                        {months.map((month, at) => (
                          <option key={month} value={String(month)}>
                            {data.inputs.month_labels[at]}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <select className="hs-cell-select" aria-label={columns[1]} value={row.process} disabled={readOnly} onChange={(event) => edit(index, { process: event.target.value })}>
                        <option value="" aria-label="비움" />
                        {processes.map((process) => (
                          <option key={process.value} value={process.value}>
                            {process.label}
                          </option>
                        ))}
                        {row.process && !processes.some((process) => process.value === row.process) ? <option value={row.process}>{row.process}</option> : null}
                      </select>
                    </td>
                    <td>
                      <input className="hs-cell-input hs-num" aria-label={columns[2]} type="number" step={0.1} value={row.delta} disabled={readOnly} onChange={(event) => edit(index, { delta: event.target.value })} />
                    </td>
                    <td>
                      <input className="hs-cell-input" aria-label={columns[3]} value={row.note} disabled={readOnly} onChange={(event) => edit(index, { note: event.target.value })} />
                    </td>
                    {readOnly ? null : (
                      <td className="hs-cell-action">
                        <button type="button" className="hs-icon-button" aria-label={String(t.remove_row)} title={String(t.remove_row)} onClick={() => setRows(rows.filter((_row, at) => at !== index))}>
                          <Icon name="delete" />
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
            {readOnly ? null : (
              <button type="button" className="hs-add-row" onClick={() => setRows([...rows, { month: '', process: '', delta: '', note: '' }])}>
                <Icon name="add" />
                <span>{String(t.add_row)}</span>
              </button>
            )}
          </div>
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

