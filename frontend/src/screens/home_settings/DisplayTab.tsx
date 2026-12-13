// Purpose: `Capa 요약 · 표시` 탭 — 왼쪽 Capa 요약 · B/N Top5 구간, 오른쪽 주요공정 히트맵 프리셋 · 라인 그룹(지금 render_home_preference 차례).
// 편집기마다 저장본 version 을 열쇠로 다시 선다(남의 저장 뒤 새로 받으면 칸이 저장본으로 — 지금 위젯 key 의 version 꼬리와 같다).
import { useState } from 'react'
import { useScreenValue } from '../../state/screenValues.ts'
import { EditGrid } from '../../grid/index.ts'
import { LocalTable } from '../../grid/model/local.ts'
import { Icon } from '../../ui/Icon.tsx'
import type { KeyProcess, ProcessGroup, SettingsData, Summary, Top5 } from './api.ts'
import { Box, Button, Caption, Checkbox, Form, Heading, HelpTip, NoticeLine, NumberField, SaveRow, SelectField, numberText, toNumber, useNote, useSaver } from './parts.tsx'

type T = Record<string, string | number | string[]>

function texts(data: SettingsData, name: string): T {
  return data.texts[name] as T
}

function SummaryEditor(props: { data: SettingsData; profile: Summary }) {
  const t = texts(props.data, 'summary')
  const [note, setNote] = useState(props.profile.note)
  const saver = useSaver('home_summary')
  const readOnly = props.data.read_only
  return (
    <Box name="home_summary">
      <Heading icon={String(t.icon)} title={String(t.title)} caption={props.profile.caption} />
      <Form name="home_summary" plain={readOnly}>
        {readOnly ? null : (
          <SaveRow
            name="home_summary"
            label={String(t.save)}
            help={props.data.texts.shared_save_help}
            busy={saver.busy}
            onSave={() => void saver.run('PUT', '/profiles/summary-note', { note, expected_version: props.profile.version })}
          />
        )}
        <NoticeLine notice={saver.notice} />
        <textarea
          className="hs-input hs-textarea"
          aria-label={String(t.title)}
          placeholder={String(t.placeholder)}
          value={note}
          disabled={readOnly}
          onChange={(event) => setNote(event.target.value)}
        />
      </Form>
    </Box>
  )
}

function Top5Editor(props: { data: SettingsData; profile: Top5 }) {
  const t = texts(props.data, 'top5')
  const [low, setLow] = useState(numberText(props.profile.min))
  const [high, setHigh] = useState(numberText(props.profile.max))
  const saver = useSaver('home_top5')
  const readOnly = props.data.read_only
  return (
    <Box name="home_top5">
      <Heading icon={String(t.icon)} title={String(t.title)} caption={props.profile.caption} />
      <Form name="home_top5" plain={readOnly}>
      <div className="hs-row hs-row-bottom">
        {readOnly ? null : (
          <SaveRow
            name="home_top5"
            label={String(t.save)}
            help={props.data.texts.shared_save_help}
            busy={saver.busy}
            onSave={() =>
              void saver.run('PUT', '/profiles/top5-band', { min: toNumber(low), max: toNumber(high), expected_version: props.profile.version })
            }
          />
        )}
        <NumberField name="home_top5_min" label={String(t.min_label)} value={low} onChange={setLow} step={10} disabled={readOnly} />
        <NumberField name="home_top5_max" label={String(t.max_label)} value={high} onChange={setHigh} step={10} disabled={readOnly} />
      </div>
      <NoticeLine notice={saver.notice} />
      </Form>
    </Box>
  )
}

/** 공정 여럿 고르기 — 고른 차례가 행 순서(지금 st.multiselect). 칩의 ×로 빼고, 고르기 상자로 더한다. */
function ProcessChips(props: {
  label: string
  placeholder: string
  options: KeyProcess['options']
  selected: string[]
  limit: number
  help: string | null
  onChange: (next: string[]) => void
}) {
  const byValue = new Map(props.options.map((option) => [option.value, option]))
  const rest = props.options.filter((option) => !props.selected.includes(option.value))
  const full = props.selected.length >= props.limit
  return (
    <div className="hs-field" data-key="home_key_process_processes">
      <span className="hs-label">
        <span>{props.label}</span>
        {props.help ? <HelpTip text={props.help} /> : null}
      </span>
      <div className="hs-chips">
        {props.selected.map((value) => (
          <span key={value} className="hs-chip" data-absent={byValue.get(value)?.absent || undefined}>
            <span>{byValue.get(value)?.label ?? value}</span>
            <button type="button" aria-label={`${byValue.get(value)?.label ?? value} 빼기`} onClick={() => props.onChange(props.selected.filter((item) => item !== value))}>
              <Icon name="close" />
            </button>
          </span>
        ))}
        <select
          className="hs-chip-add"
          aria-label={props.placeholder}
          value=""
          disabled={full || !rest.length}
          onChange={(event) => {
            if (event.target.value) props.onChange([...props.selected, event.target.value])
          }}
        >
          <option value="">{props.selected.length ? '' : props.placeholder}</option>
          {rest.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>
    </div>
  )
}

function KeyProcessEditor(props: { data: SettingsData; profile: KeyProcess }) {
  const t = texts(props.data, 'key_process')
  const profile = props.profile
  const names = profile.presets.map((preset) => preset.name)
  const NEW = String(t.new_preset)
  // 고칠 프리셋 고름은 화면 값 칸 — 저장 뒤 새 저장본으로 편집기가 다시 서도 저장한 프리셋을 고른 채다(지금 _queue_selection).
  const [target, setTarget] = useScreenValue<string>('home', 'settings.key_process.target', names[0] ?? NEW)
  const chosen = target === NEW || names.includes(target) ? target : (names[0] ?? NEW)
  const readOnly = props.data.read_only
  if (readOnly) {
    return (
      <Box name="home_key_process">
        <Heading icon={String(t.icon)} title={String(t.title)} caption={profile.caption} />
        {profile.default ? (
          <Caption help={String(t.default_help)}>
            <strong>{String(t.default_label)}</strong> · 「{profile.default}」
          </Caption>
        ) : null}
        {profile.values.map((item) => (
          <p key={item.name} className="hs-value-line">
            <strong>{item.name}</strong> · {item.text || '—'}
          </p>
        ))}
      </Box>
    )
  }
  return (
    <Box name="home_key_process">
      <Heading icon={String(t.icon)} title={String(t.title)} caption={profile.caption} />
      <SelectField
        name="home_key_process_preset_edit"
        label={String(t.target_label)}
        value={chosen}
        options={[...names, NEW].map((name) => ({ value: name, label: name }))}
        onChange={setTarget}
      />
      {profile.default ? (
        <Caption help={String(t.default_help)}>
          <strong>{String(t.default_label)}</strong> · 「{profile.default}」
        </Caption>
      ) : null}
      <PresetForm
        key={`${profile.version}:${chosen}`}
        data={props.data}
        profile={profile}
        target={chosen === NEW ? null : chosen}
        onTarget={setTarget}
      />
    </Box>
  )
}

function PresetForm(props: { data: SettingsData; profile: KeyProcess; target: string | null; onTarget: (name: string) => void }) {
  const t = texts(props.data, 'key_process')
  const profile = props.profile
  const current = props.target === null ? [] : (profile.presets.find((preset) => preset.name === props.target)?.processes ?? [])
  const [name, setName] = useState(props.target ?? '')
  const [selected, setSelected] = useState<string[]>(current)
  const [confirmed, setConfirmed] = useState(false)
  const saver = useSaver('home_key_process')
  const seen = {
    version: profile.version,
    target: props.target ?? String(t.new_preset),
    processes: current,
    default: profile.default ?? '',
  }
  const absent = profile.options.some((option) => option.absent && selected.includes(option.value))
  const isDefault = props.target !== null && profile.default === props.target
  const act = (action: 'save' | 'default' | 'delete') =>
    void saver.run(
      'PUT',
      '/profiles/key-process-presets',
      { action, target: props.target, name, processes: selected, seen },
      (answer) => {
        if (answer.status === 'saved' && answer.target !== undefined) props.onTarget(answer.target ?? String(t.new_preset))
      },
    )
  return (
    <>
      <Form name="home_key_process">
      <div className="hs-row hs-row-bottom">
        <SaveRow name="home_key_process" label={String(t.save)} help={props.data.texts.shared_save_help} busy={saver.busy} onSave={() => act('save')} />
        <div className="hs-field hs-grow" data-key="home_key_process_name">
          <label className="hs-label" htmlFor="home_key_process_name">
            {String(t.name_label)}
          </label>
          <input
            id="home_key_process_name"
            className="hs-input"
            maxLength={Number(t.name_limit)}
            placeholder={String(t.name_placeholder)}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
      </div>
      <NoticeLine notice={saver.notice} />
      <ProcessChips
        label={String(t.processes_label)}
        placeholder={String(t.processes_placeholder)}
        options={profile.options}
        selected={selected}
        limit={Number(t.process_limit)}
        help={absent ? String(t.absent_help) : null}
        onChange={setSelected}
      />
      </Form>
      {props.target !== null ? (
        <div className="hs-row hs-row-center">
          <Button
            name="home_key_process_preset_default"
            label={String(t.make_default)}
            icon="vertical_align_top"
            disabled={isDefault}
            tip={isDefault ? String(t.make_default_locked) : String(t.make_default_help)}
            busy={saver.busy}
            onClick={() => act('default')}
          />
          <Checkbox
            name="home_key_process_delete_confirm"
            label={String(t.delete_confirm).replace('{name}', `「${props.target}」`)}
            checked={confirmed}
            onChange={setConfirmed}
          />
          <Button
            name="home_key_process_preset_delete"
            label={String(t.delete)}
            icon="delete"
            disabled={!confirmed}
            tip={confirmed ? null : String(t.delete_locked)}
            busy={saver.busy}
            onClick={() => act('delete')}
          />
        </div>
      ) : null}
    </>
  )
}

function ProcessGroupEditor(props: { data: SettingsData; profile: ProcessGroup }) {
  const t = texts(props.data, 'process_group')
  const profile = props.profile
  const columns = t.columns as string[]
  // 지금 st.data_editor(num_rows="fixed") — 공정(SelectboxColumn disabled — 값은 원본 · 글은 표시명, 흐리지 않음, 목록 밖이면 풍선) · 라인
  // 그룹(SelectboxColumn — 빈 칸 = 그룹 없음). 로컬 편집 꾸러미 표(막대 칸 보이기 · CSV · 찾기 — 팝업 안이라 전체 화면 없음).
  const [table] = useState(
    () =>
      new LocalTable({
        table: 'HOME_PROCESS_GROUP',
        title: String(t.title),
        columns: [
          { name: columns[0] ?? '공정', fmt: { kind: 'text' }, locked: true, help: profile.has_absent ? String(t.absent_help) : null },
          { name: columns[1] ?? '라인 그룹', fmt: { kind: 'pick', options: profile.groups } },
        ],
        rows: profile.rows.map((row) => [row.label, row.group]),
      }),
  )
  const [note, setNote] = useNote('home_process_group')
  const saver = useSaver('home_process_group')
  const readOnly = props.data.read_only
  const save = async () => {
    await table.sender.settled()
    const groups = table.values().map((row) => (row[1] === null || row[1] === '' ? null : String(row[1])))
    void saver.run('PUT', '/profiles/process-group', {
      rows: profile.rows.map((row, index) => ({ process: row.process, group: groups[index] ?? null })),
      note,
      expected_version: profile.version,
    })
  }
  return (
    <Box name="home_process_group">
      <Heading icon={String(t.icon)} title={String(t.title)} caption={profile.caption} />
      {!profile.rows.length ? (
        <Caption>{String(t.no_rows)}</Caption>
      ) : (
        <Form name="home_process_group" plain={readOnly}>
          {readOnly ? null : (
            <SaveRow
              name="home_process_group"
              label={String(t.save)}
              help={props.data.texts.shared_save_help}
              busy={saver.busy}
              note={note}
              setNote={setNote}
              placeholder={String(t.note_placeholder)}
              noteLabel={props.data.texts.note_label}
              onSave={() => void save()}
              room
            />
          )}
          <NoticeLine notice={saver.notice} />
          <div className="hs-grid" data-key="home_process_group_table">
            <EditGrid
              store={table.store}
              sender={readOnly ? null : table.sender}
              readOnly={readOnly}
              label={String(t.title)}
              // 팝업 몸 하나만 구르게 — 표는 높이 상한(350) 없이 내용 높이, 머리 줄은 팝업 굴림에 맞춰 탭 줄 밑에 붙는다(보드 답 MA-FIT 줄 9).
              local={{ dynamic: false, csv: (shown) => table.csv(shown), name: 'home_process_group_table', pageHead: true }}
            />
          </div>
        </Form>
      )}
    </Box>
  )
}

export function DisplayTab(props: { data: SettingsData }) {
  const { data } = props
  return (
    <div className="hs-columns hs-columns-even">
      <div className="hs-column">
        <SummaryEditor key={`s${data.summary.version}`} data={data} profile={data.summary} />
        <Top5Editor key={`t${data.top5.version}`} data={data} profile={data.top5} />
      </div>
      <div className="hs-column">
        <KeyProcessEditor key={`k${data.key_process.version}`} data={data} profile={data.key_process} />
        <ProcessGroupEditor key={`g${data.process_group.version}:${data.process_group.rows.length}`} data={data} profile={data.process_group} />
      </div>
    </div>
  )
}
