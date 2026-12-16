// Purpose: Admin Area 안쪽 탭 몸 — 지금 화면 조각(process_rename_management · display_order_management · source_quality · extra_process_admin · process_group_editor · route_load_exception_admin · notice_admin)과 같은 차례 · 글.
// 그리는 값 · 글은 서버 덩이 그대로다(결정 4). 쓰기는 창구로 보내고, 결과는 알림창(성공) · 저장 줄 아래 칸
// (거부 · 바뀐 것 없음)에 낸다. 고친 값 · 고른 범위 · 쓰다 만 글은 화면 값 칸이라 탭을 다녀와도 남는다.
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState, type ReactNode } from 'react'
import type { AlertNote, Blocks, Cell, TableBlock } from '../../api/types.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { ConfirmDialog } from '../../ui/kit/ConfirmDialog.tsx'
import { PasteWindow } from '../../ui/kit/PasteWindow.tsx'
import { ADMIN_KEY, block, fileHref, invalidateAfterWrite, send, SCREEN, type RawTable, type WriteAnswer } from './api.ts'
import { Button, flash, flashNote, HeadingRow, Help, InlineMarkdown, LinkButton, Notice, Popover } from './parts.tsx'
import { seedOf, staleSeed, type SeedValue } from './noticeSeed.ts'
import { RowEditor, sendableRows, useEditorRows, type EditColumn, type Row } from './RowEditor.tsx'
import type { LocalBand } from '../../grid/view/EditGrid.tsx'
import { LOCAL_TEXT } from '../../grid/view/LocalBar.tsx'
import { TOOL_TEXT } from '../../ui/kit/TableTools.tsx'
import { SelectionBand } from '../../ui/SelectionBand.tsx'

const B = (name: string) => `${SCREEN}/${name}`

/** 서버 표(낱값 · {value, text}) → 공용 읽기 표 꼴. 글은 서버가 준 것, 낱값은 그대로 글로. */
export function toTable(raw: RawTable, height: TableBlock['height'] = 'content'): TableBlock {
  const rows: Cell[][] = raw.rows.map((row) =>
    row.map((cell) =>
      cell !== null && typeof cell === 'object'
        ? { value: cell.value, text: cell.text }
        : { value: cell, text: cell === null ? '' : String(cell) },
    ),
  )
  const columns = raw.columns.map((column, index) => {
    const numeric = rows.length > 0 && rows.every((row) => typeof row[index]?.value === 'number' || row[index]?.value === null)
    return {
      name: column.name,
      label: column.label,
      kind: numeric ? 'number' : 'text',
      align: numeric ? ('right' as const) : ('left' as const),
      ...(column.help ? { help: column.help } : {}),
      // 칸 폭(px) — 지금 column_config 의 수 폭을 준 표(「통합인증 점검」 환경변수 표).
      ...(column.px ? { px: column.px } : {}),
    }
  })
  // 표 도구 막대 CSV 자리(getJson 이 바꾼 것)는 그대로 넘긴다.
  return { columns, rows, height, ...(raw.csv !== undefined ? { csv: raw.csv } : {}) }
}

function rawRows(raw: RawTable | undefined): Row[] {
  return (raw?.rows ?? []).map((row) => row.map((cell) => (cell !== null && typeof cell === 'object' ? cell.value : cell)))
}

type SaveState = { kind: 'error' | 'info' | 'warning'; text: string } | null

function useSaver() {
  const client = useQueryClient()
  const [busy, setBusy] = useState(false)
  const run = async (method: 'POST' | 'PUT', path: string, body: unknown): Promise<WriteAnswer | null> => {
    if (busy) return null
    setBusy(true)
    try {
      const answer = await send(method, path, body)
      if (answer.ok && answer.data?.saved) invalidateAfterWrite(client)
      // 남이 먼저 저장해 거절되면(409) 최신 저장본을 다시 받는다 — 그 판에서 고쳐 다시 누르면 저장된다
      // (지금 화면이 거부 뒤 회차에 최신 저장본을 그리는 것과 같다). 쓴 메모는 화면 값 칸에 남는다.
      if (!answer.ok && answer.status === 409) void client.invalidateQueries({ queryKey: ADMIN_KEY })
      return answer
    } finally {
      setBusy(false)
    }
  }
  return { busy, run }
}

type Paste = {
  title: string
  text_label: string
  apply: string
  opening: string
  confirm: string
  /** 창 제목 줄 양식 단추 글 · 잠긴 「적용」 의 까닭 · 연 회차 알림 코드 · 등급(지금 paste_form — 서버가 같은 상수로 싣는다). */
  template?: string
  empty_why?: string
  confirm_why?: string
  opening_code?: string
  opening_level?: AlertNote['level']
}

/** 「Excel 붙여넣기」 팝업 — 지금 paste_form.render_paste_form 꼴: 창 제목 줄에 「적용」 · 「CSV 양식 다운로드」, 글 칸, 전체 교체 확인 체크.
 *  창 안에는 글을 두지 않는다 — 연 회차 알림(PA-01) · 거절(FL-04) · 바뀐 것 없음(FL-02)은 알림창 · Alarm 으로만(지금 announce_on_open ·
 *  refuse_paste · tell_paste). 글 칸이 비거나 확인 체크가 꺼진 동안 「적용」 은 잠기고 감싼 칸이 까닭 풍선을 연다(지금 paste_window lockReason). */
function PasteDialog(props: { paste: Paste; template: string; templateName: string; path: string; name: string; onClose: () => void }) {
  const { paste } = props
  const [text, setText] = useScreenValue(SCREEN, `${props.name}.paste.text`, '')
  const [confirmed, setConfirmed] = useState(false)
  const saver = useSaver()
  useEffect(() => {
    // 연 순간 한 번(다시 그려도 알리지 않는다) — 지금 announce_on_open(PA-01 · 확인 필요).
    flashNote(paste.opening_code ?? 'PA-01', paste.opening_level ?? 'check', paste.opening)
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  const why = !text.trim() ? (paste.empty_why ?? '') : !confirmed ? (paste.confirm_why ?? '') : ''
  const apply = async () => {
    if (why) return
    const answer = await saver.run('POST', props.path, { text, confirmed })
    if (!answer) return
    if (!answer.ok) {
      flash(answer.message, 'error')
      return
    }
    if (answer.data?.saved) {
      flash(answer.message)
      setText('')
      props.onClose()
    } else flash(answer.message, 'info')
  }
  return (
    // 공용 붙여넣기 창(옛 겉 adm) — 글 칸 밖 높이는 확인 체크까지.
    <PasteWindow
      look="adm"
      title={paste.title}
      onClose={props.onClose}
      last=".adm-paste-confirm"
      actions={
        <>
          <Button
            label={paste.apply}
            icon="content_paste"
            kind="primary"
            disabled={Boolean(why) || saver.busy}
            help={why || null}
            onClick={apply}
            name={`capa_paste_apply_${props.name}`}
          />
          <LinkButton label={paste.template ?? 'CSV 양식 내려받기'} icon="download" href={props.template} name={`${props.name}_template`} />
        </>
      }
    >
      <textarea
        className="adm-textarea adm-paste-text"
        aria-label={paste.text_label}
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
      <label className="adm-check adm-paste-confirm">
        <input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} />
        <span>{paste.confirm}</span>
      </label>
    </PasteWindow>
  )
}

// ---------------------------------------------------------------- Proc Rename
type RenameHeading = {
  title: string
  caption: string
  short: string | null
  version: number
  mark: { text: string; help: string } | null
  available: string | null
  csv: string
  save: string
  placeholder: string
  paste: Paste
}

export function ProcessRenameTab(props: { blocks: Blocks }) {
  const heading = block<RenameHeading>(props.blocks, B('process_rename.heading'))
  const table = block<RawTable>(props.blocks, B('process_rename.table'))
  const available = block<RawTable>(props.blocks, B('process_rename.available'))
  const initial = rawRows(table)
  const editor = useEditorRows(SCREEN, 'process_rename', heading?.version ?? 0, initial)
  const [note, setNote] = useScreenValue(SCREEN, 'process_rename.note', '')
  const [status, setStatus] = useState<SaveState>(null)
  // 고른 줄 띠(views-04) — 표가 알린 고른 수 · 지우기 · 풀기.
  const [band, setBand] = useState<LocalBand | null>(null)
  const [pasting, setPasting] = useScreenValue(SCREEN, 'process_rename.pasting', false)
  const saver = useSaver()
  if (!heading || !table) return null
  const csv = fileHref('/admin/process-rename.csv')
  const save = async () => {
    const answer = await saver.run('PUT', '/admin/process-rename', {
      rows: editor.rows,
      note,
      expected_version: heading.version,
    })
    if (!answer) return
    if (!answer.ok) setStatus({ kind: 'error', text: answer.message })
    else if (answer.data?.saved) {
      setStatus(null)
      flash(answer.message)
      setNote('')
      editor.reset()
    } else setStatus({ kind: 'info', text: answer.message })
  }
  const columns: EditColumn[] = [
    { name: '공정', label: table.columns[0]?.label ?? '공정', kind: 'text' },
    { name: '표시명', label: table.columns[1]?.label ?? '표시명', kind: 'text' },
  ]
  return (
    <div className="adm-tab-body" data-key="admin_area_process_rename">
      <HeadingRow
        name="admin_area_process_rename_heading_row"
        title={heading.title}
        caption={heading.caption}
        short={heading.short}
        mark={heading.mark}
        tools={
          <>
            {heading.available && available ? (
              <Popover label={heading.available} icon="list" name="admin_area_process_rename_available_popover">
                <DataTable screen={SCREEN} name="process_rename_available" table={toTable(available, 240)} label="보유 공정" fullscreen={false} />
              </Popover>
            ) : null}
            <LinkButton href={csv} label="CSV 내려받기" cut=" 내려받기" icon="download" name="admin_area_process_rename_download" />
            <Button label="Excel 붙여넣기" cut="Excel " icon="content_paste" name="admin_area_process_rename_open_paste" onClick={() => setPasting(true)} />
          </>
        }
      />
      {status?.kind === 'error' ? (
        // 지금 save_status.error(refused) — 아이콘 없는 st.error 마크다운(겹친 값은 줄 안 코드).
        <Notice kind="error">
          <InlineMarkdown text={status.text} />
        </Notice>
      ) : null}
      {/* 지금 st.form 상자 — 저장 줄 · 결과 칸 · 편집 표를 한 테두리 안에(테 1px · 안 여백 13px · 틈 14px). 저장 줄 오른쪽 끝은 표 도구
          막대 자리(toolbar_room_css — 120px)로 비워 막대가 표 앞 띄움 없이 그 빈 자리 위에 선다. */}
      <div className="adm-form adm-edit-form" data-key="admin_area_process_rename_edit_form">
        <SaveRow
          label={heading.save}
          busy={saver.busy}
          note={note}
          setNote={setNote}
          placeholder={heading.placeholder}
          onSave={save}
          name="admin_area_process_rename_save_row"
          room="toolbar"
          band={<RowBand band={band} name="admin_area_process_rename" />}
        />
        {status && status.kind !== 'error' ? (
          <Notice kind="info" icon="info">
            {status.text}
          </Notice>
        ) : null}
        <RowEditor
          name="admin_area_process_rename_editor"
          label="공정 표시명"
          columns={columns}
          rows={editor.rows}
          onChange={editor.set}
          dynamic
          height={420}
          fit
          onBand={setBand}
        />
      </div>
      {pasting ? (
        <PasteDialog
          paste={heading.paste}
          template={csv}
          templateName={heading.csv}
          path="/admin/process-rename/paste"
          name="process_rename"
          onClose={() => setPasting(false)}
        />
      ) : null}
    </div>
  )
}

function SaveRow(props: {
  label: string
  busy: boolean
  note: string
  setNote: (value: string) => void
  placeholder: string
  onSave: () => void
  name: string
  help?: string
  /** 오른쪽 끝을 비우는 몫 — 'toolbar' 표 도구 막대 자리(지금 toolbar_room_css 120px), 'tools' 그 앞 CSV · Excel 칸까지(지금 표시순서
   *  ACTION_ROW_CSS — 20rem + 120px). */
  room?: 'toolbar' | 'tools'
  /** 고른 줄 띠(views-04) — 서면 저장 줄(표시순서는 같은 줄 CSV · Excel 칸까지)을 같은 높이로 덮는다. 적어 둔 메모는 띠 아래 그대로. */
  band?: ReactNode
}) {
  return (
    <form
      className="adm-save-row"
      data-room={props.room}
      data-band={props.band ? true : undefined}
      data-key={props.name}
      onSubmit={(event) => {
        event.preventDefault()
        props.onSave()
      }}
    >
      <Button label={props.label} icon="save" kind="primary" type="submit" disabled={props.busy} help={props.help} />
      <input
        className="adm-input adm-note"
        aria-label="변경 메모"
        placeholder={props.placeholder}
        value={props.note}
        onChange={(event) => props.setNote(event.target.value)}
      />
      {props.band}
    </form>
  )
}

/** 고른 줄 띠 — 고른 수 · 「고른 줄 지우기」 · 「선택 풀기」(Esc 도) — 초점은 표로(LocalBand). */
function RowBand(props: { band: LocalBand | null; name: string }) {
  const { band } = props
  if (!band) return null
  return (
    <SelectionBand countText={LOCAL_TEXT.bandCount.replace('{n}', band.count.toLocaleString('ko-KR'))} clearLabel={LOCAL_TEXT.bandClear} onClear={band.clear} dataKey={`${props.name}_band`}>
      <button type="button" className="capa-button" data-danger="" data-key={`${props.name}_band_remove`} onClick={band.remove}>
        {TOOL_TEXT.remove}
      </button>
    </SelectionBand>
  )
}

// ---------------------------------------------------------------- 표시순서 관리
type OrderRules = RawTable & {
  scopes: { page: string; tabs: string[] }[]
  choices: Record<string, string[]>
  numbers: string[]
}
type OrderHeading = { title: string; caption: string; help: string; version: number; csv: string; save: string; placeholder: string; paste: Paste }

export function DisplayOrderTab(props: { blocks: Blocks }) {
  const rules = block<OrderRules>(props.blocks, B('display_order.rules'))
  const heading = block<OrderHeading>(props.blocks, B('display_order.heading'))
  const first = rules?.scopes[0]
  const [page, setPage] = useScreenValue(SCREEN, 'display_order.page', first?.page ?? '')
  const scope = rules?.scopes.find((item) => item.page === page) ?? first
  const [tabPick, setTab] = useScreenValue(SCREEN, `display_order.tab.${scope?.page ?? ''}`, scope?.tabs[0] ?? '')
  const tab = scope?.tabs.includes(tabPick) ? tabPick : (scope?.tabs[0] ?? '')
  const initial = (rules?.rows ?? []).filter((row) => row[0] === scope?.page && row[1] === tab).map((row) => row.slice(2) as Row)
  const editor = useEditorRows(SCREEN, `display_order.${scope?.page ?? ''}.${tab}`, heading?.version ?? 0, initial)
  const [note, setNote] = useScreenValue(SCREEN, 'display_order.note', '')
  const [status, setStatus] = useState<{ kind: 'error' | 'info'; text: string; warnings?: string[] } | null>(null)
  // 고른 줄 띠(views-04) — 표가 알린 고른 수 · 지우기 · 풀기.
  const [band, setBand] = useState<LocalBand | null>(null)
  const [pasting, setPasting] = useScreenValue(SCREEN, 'display_order.pasting', false)
  const saver = useSaver()
  if (!rules || !heading || !scope) return null
  const columns: EditColumn[] = rules.columns.slice(2).map((column) => ({
    name: column.name,
    label: column.label,
    kind: rules.numbers.includes(column.name) ? 'number' : rules.choices[column.name] ? 'select' : 'text',
    options: rules.choices[column.name],
    required: Boolean(rules.choices[column.name]),
    // 지금 column_config — 정렬우선순위 · 값표시순서 NumberColumn(min_value=1, step=1).
    ...(rules.numbers.includes(column.name) ? { min: 1 } : {}),
  }))
  const csv = fileHref('/admin/display-order.csv')
  const save = async () => {
    const answer = await saver.run('PUT', '/admin/display-order', {
      page: scope.page,
      tab,
      // 필수 칸(정렬방식 · 활성여부)을 비운 새 줄은 보내지 않는다(지금 st.data_editor 와 같다).
      rows: sendableRows(columns, editor.rows),
      note,
      expected_version: heading.version,
    })
    if (!answer) return
    const warnings = (answer.data?.warnings as string[] | undefined) ?? []
    if (!answer.ok) setStatus({ kind: 'error', text: answer.message })
    else if (answer.data?.saved) {
      flash(answer.message)
      setNote('')
      editor.reset()
      setStatus(warnings.length ? { kind: 'info', text: '', warnings } : null)
    } else setStatus({ kind: 'info', text: answer.message, warnings })
  }
  return (
    <div className="adm-tab-body" data-key="admin_area_display_order">
      <div className="adm-heading-row adm-heading-row-scope" data-key="display_order_heading_row">
        <div className="adm-heading-box">
          <h4 className="adm-heading">
            {heading.title}
            <Help text={heading.help} />
          </h4>
          <span className="adm-caption adm-version" title={heading.caption}>
            {heading.caption}
          </span>
        </div>
        <div className="adm-heading-tools">
          <select className="adm-select" aria-label="페이지 구분" value={scope.page} onChange={(event) => setPage(event.target.value)}>
            {rules.scopes.map((item) => (
              <option key={item.page} value={item.page}>
                {item.page}
              </option>
            ))}
          </select>
          <select className="adm-select" aria-label="탭 구분" value={tab} onChange={(event) => setTab(event.target.value)}>
            {scope.tabs.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>
      </div>
      {status?.kind === 'error' ? (
        // 지금 save_status.error(refused) — 아이콘 없는 st.error 마크다운(겹친 값은 줄 안 코드).
        <Notice kind="error">
          <InlineMarkdown text={status.text} />
        </Notice>
      ) : null}
      {/* 지금 편집 상자(EDIT_BOX_KEY) — CSV · Excel 칸(폼 바로 앞 · 문서 차례가 앞이라 Tab 은 범위 → CSV → Excel → 저장 → 메모 → 표)을
          ACTION_ROW_CSS 처럼 저장 줄 높이(폼 위 1rem)의 막대 자리(오른쪽 1rem + 120px) 앞에 얹고, st.form 상자 안 저장 줄은 그 폭과 막대
          자리만큼(20rem + 120px) 오른쪽을 비운다 — 표 도구 막대는 표 앞 띄움 없이 저장 줄 끝 빈 자리 위에 선다. */}
      <div className="adm-edit-box" data-key="display_order_edit_box">
        <div className="adm-edit-tools" data-key="display_order_edit_tools">
          <LinkButton href={csv} label="CSV 내려받기" cut=" 내려받기" icon="download" name="display_order_download" />
          <Button label="Excel 붙여넣기" cut="Excel " icon="content_paste" name="display_order_open_paste" onClick={() => setPasting(true)} />
        </div>
        <div className="adm-form adm-edit-form" data-key="display_order_edit_form">
          <SaveRow
            label={heading.save}
            busy={saver.busy}
            note={note}
            setNote={setNote}
            placeholder={heading.placeholder}
            onSave={save}
            name="display_order_save_row"
            room="tools"
            band={<RowBand band={band} name="display_order" />}
          />
          {status && status.kind === 'info' && status.text ? (
            <Notice kind="info" icon="info">
              {status.text}
            </Notice>
          ) : null}
          {(status?.warnings ?? []).map((text) => (
            <Notice key={text} kind="warning" icon="help">
              {text}
            </Notice>
          ))}
          <RowEditor
            name={`display_order_editor::${scope.page}::${tab}`}
            label="표시순서"
            columns={columns}
            rows={editor.rows}
            onChange={editor.set}
            dynamic
            height={460}
            fit
            onBand={setBand}
          />
        </div>
      </div>
      {pasting ? (
        <PasteDialog paste={heading.paste} template={csv} templateName={heading.csv} path="/admin/display-order/paste" name="display_order" onClose={() => setPasting(false)} />
      ) : null}
    </div>
  )
}

// ---------------------------------------------------------------- 원천 품질
export function SourceQualityTab(props: { blocks: Blocks }) {
  const key = `${SCREEN}@원천 품질/source_quality`
  const table = block<RawTable>(props.blocks, `${key}.table`)
  const caption = block<{ items: string[]; grade_help?: string }>(props.blocks, `${key}.caption`)
  const items = caption?.items ?? []
  if (!table) {
    return (
      <div className="adm-tab-body" data-key="admin_area_source_quality">
        {items.map((text) => (
          <p key={text} className="adm-caption">
            {text}
          </p>
        ))}
      </div>
    )
  }
  // 보는 표 — 높이 상한(560) 없이 내용 높이로 페이지째 굴리고 머리 줄은 탭 줄 밑에 붙는다(보드 답 MA-FIT 줄 9 · D3-FIT 줄 1 꼴 — UI-DAT-13 가칭).
  const shaped = toTable(table, 'content')
  shaped.bar = { column: '결측률', min: 0, max: 1, tone: 'warning' }
  return (
    <div className="adm-tab-body" data-key="admin_area_source_quality">
      <p className="adm-caption">{items[0]}</p>
      <DataTable screen={SCREEN} name="source_quality" table={shaped} label="원천 품질" pageHead />
      <p className="adm-caption">
        <strong>{(items[1] ?? '').split(' · ')[0]}</strong>
        {items[1]?.includes(' · ') ? ` · ${items[1].split(' · ').slice(1).join(' · ')}` : ''}
      </p>
    </div>
  )
}

// ---------------------------------------------------------------- 부대공정
type ExtraBlock = {
  status: string
  lock: string | null
  seq: number
  toggle: { action: 'off' | 'resume'; label: string; icon: string; disabled: boolean; help: string }
  download: { label: string; help: string; file: string }
  entry: { label: string; icon: string; disabled: boolean; help: string }
}

export function ExtraProcessTab(props: { blocks: Blocks }) {
  const extra = block<ExtraBlock>(props.blocks, B('extra_process'))
  const history = block<RawTable>(props.blocks, B('extra_process.history'))
  const saver = useSaver()
  if (!extra) return null
  const toggle = async () => {
    const answer = await saver.run('POST', `/admin/extra-process/${extra.toggle.action}`, { expected_seq: extra.seq })
    if (answer) flash(answer.message, answer.ok ? 'success' : 'error')
  }
  return (
    <div className="adm-tab-body" data-key="admin_area_extra_process">
      <p className="adm-caption">{extra.status}</p>
      <div className="adm-row">
        <Button label={extra.entry.label} icon={extra.entry.icon} disabled={extra.entry.disabled} help={extra.entry.help} name="extra_process_open" />
        <LinkButton label={extra.download.label} icon="download" href={fileHref('/admin/extra-process/template.zip')} help={extra.download.help} name="extra_process_download" />
        <Button label={extra.toggle.label} icon={extra.toggle.icon} disabled={extra.toggle.disabled || saver.busy} help={extra.toggle.help} onClick={toggle} name="extra_process_toggle" />
      </div>
      {history ? <DataTable screen={SCREEN} name="extra_process_history" table={toTable(history)} label="부대공정 판 이력" /> : null}
    </div>
  )
}

// ---------------------------------------------------------------- 라인 그룹
type GroupHeading = {
  title: string
  caption: string
  version: number
  save: string
  save_help: string
  placeholder: string
  read_only: boolean
  options: string[]
  absent_help: string
  empty: string | null
  texts?: string[]
}

export function ProcessGroupTab(props: { blocks: Blocks }) {
  const heading = block<GroupHeading>(props.blocks, B('process_group.heading'))
  const table = block<RawTable>(props.blocks, B('process_group.table'))
  const editor = useEditorRows(SCREEN, 'process_group', heading?.version ?? 0, rawRows(table))
  const [note, setNote] = useScreenValue(SCREEN, 'process_group.note', '')
  const [status, setStatus] = useState<SaveState>(null)
  const saver = useSaver()
  if (!heading) return null
  const save = async () => {
    const answer = await saver.run('PUT', '/admin/process-group', { rows: editor.rows, note, expected_version: heading.version })
    if (!answer) return
    if (!answer.ok) setStatus({ kind: 'error', text: answer.message })
    else if (answer.data?.saved) {
      setStatus(null)
      flash(answer.message)
      setNote('')
      editor.reset()
    } else setStatus({ kind: 'info', text: answer.message })
  }
  const absent = (heading.texts ?? []).some((text) => text.endsWith(' · 보유 공정 밖'))
  const columns: EditColumn[] = [
    { name: '공정', label: '공정', kind: 'text', readOnly: true, texts: heading.texts, help: absent ? heading.absent_help : null },
    { name: '공정그룹', label: table?.columns[1]?.label ?? '라인 그룹', kind: 'select', options: table?.columns[1]?.options ?? heading.options },
  ]
  return (
    <div className="adm-tab-body" data-key="admin_area_process_group">
      <HeadingRow name="home_process_group" title={heading.title} caption={heading.caption} />
      {heading.empty ? <p className="adm-caption">{heading.empty}</p> : null}
      {table ? (
        // 저장 줄 · 결과 · 편집 표를 한 테두리 상자 안에(지금 st.form — Proc Rename · 표시순서와 같은 폼 상자 13px · 1rem), 편집 표 높이 상한은 창
        // 바닥까지(D3-FIT 줄 3 — 지금 st.data_editor 기본 상한 350 을 갈음, 줄이 적으면 내용 높이), 저장 줄 오른쪽 끝은 표 도구 막대 자리(지금
        // toolbar_room_css 120px).
        <div className={heading.read_only ? undefined : 'adm-form adm-edit-form adm-edit-form-auto'} data-key="home_process_group_form">
          {heading.read_only ? null : (
            <SaveRow
              label={heading.save}
              busy={saver.busy}
              note={note}
              setNote={setNote}
              placeholder={heading.placeholder}
              onSave={save}
              name="home_process_group_save_row"
              help={heading.save_help}
              room="toolbar"
            />
          )}
          {status ? (
            <Notice kind={status.kind === 'error' ? 'error' : 'info'} {...(status.kind === 'error' ? {} : { icon: 'info' })}>
              <InlineMarkdown text={status.text} />
            </Notice>
          ) : null}
          <RowEditor
            name="home_process_group_editor"
            label="라인 그룹"
            columns={columns}
            rows={editor.rows}
            onChange={editor.set}
            readOnly={heading.read_only}
            fit
          />
        </div>
      ) : null}
    </div>
  )
}

// ---------------------------------------------------------------- 부하 예외
type RouteBlock = {
  status: string
  seq: number
  lock: string | null
  pick_help: string
  save: string
  save_help: string
  formulas: { id: string; label: string; options: { value: string; text: string }[]; picked: string[] }[]
}

export function RouteExceptionsTab(props: { blocks: Blocks }) {
  const route = block<RouteBlock>(props.blocks, B('route_exceptions'))
  const history = block<RawTable>(props.blocks, B('route_exceptions.history'))
  const [picks, setPicks] = useScreenValue<{ seq: number; picks: Record<string, string[]> } | null>(SCREEN, 'route_exceptions.picks', null)
  const saver = useSaver()
  // 저장한 새 판 — 묶음이 그 판을 다시 실어 올 때까지 단추를 잠근다. 그 사이의 둘째 누름은 지난 판이라 창구가 409 로 거절한다
  // (지금 탭은 제 저장 짝을 알아봐 성공을 다시 알린다 — 새 화면은 누름이 서지 않게 막는다).
  const [awaiting, setAwaiting] = useState<number | null>(null)
  if (!route) return null
  const held = picks && picks.seq === route.seq ? picks.picks : Object.fromEntries(route.formulas.map((item) => [item.id, item.picked]))
  const locked = route.lock !== null
  const settling = awaiting !== null && route.seq < awaiting
  const save = async () => {
    const answer = await saver.run('POST', '/admin/route-exceptions', { picks: held, expected_seq: route.seq })
    if (!answer) return
    flash(answer.message, answer.ok ? (answer.data?.saved ? 'success' : 'info') : 'error')
    if (answer.ok) setPicks(null)
    if (answer.ok && answer.data?.saved && typeof answer.data.seq === 'number') setAwaiting(answer.data.seq)
  }
  return (
    <div className="adm-tab-body" data-key="admin_area_route_exceptions">
      <p className="adm-caption">{route.status}</p>
      {route.formulas.map((formula) => (
        // 까닭 · 뜻은 라벨 곁 ⓘ 풍선 하나(지금 st.multiselect(help=lock or PICK_HELP)) — 칸 전체에 브라우저 title 을 두지 않는다.
        // 첫 legend 안의 ⓘ 단추는 칸이 잠겨도(fieldset disabled) 살아 있다.
        <fieldset key={formula.id} className="adm-multi" disabled={locked}>
          <legend>
            {formula.label}
            <Help text={route.lock ?? route.pick_help} />
          </legend>
          <select
            multiple
            className="adm-select adm-select-multi"
            aria-label={formula.label}
            value={held[formula.id] ?? []}
            onChange={(event) =>
              setPicks({
                seq: route.seq,
                picks: { ...held, [formula.id]: Array.from(event.target.selectedOptions, (option) => option.value) },
              })
            }
          >
            {formula.options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.text}
              </option>
            ))}
          </select>
        </fieldset>
      ))}
      <div className="adm-row">
        <Button
          label={route.save}
          icon="save"
          disabled={locked || saver.busy || settling}
          help={route.lock ?? route.save_help}
          onClick={save}
          name="admin_route_exception_save"
        />
      </div>
      {history ? <DataTable screen={SCREEN} name="route_exceptions_history" table={toTable(history)} label="부하 예외 판 이력" /> : null}
    </div>
  )
}

// ---------------------------------------------------------------- 공지
type NoticeBlock = {
  standing: { id: string; text: string; stamp: string } | null
  default_until: string
  /** 심은 끝(날짜 · 시각대까지)과 이 묶음의 서버 지금 — 칸 심기 판정(noticeSeed.staleSeed). */
  default_seed: string
  now: string
  limit: number
  step_minutes: number
  text_label: string
  until_label: string
  send: string
  withdraw: string
  confirm_title: string
  cancel: string
}
type Pending = { text: string; until: string; expected: string; confirm: string }

export function NoticeTab(props: { blocks: Blocks }) {
  const notice = block<NoticeBlock>(props.blocks, B('notice'))
  const [text, setText] = useScreenValue(SCREEN, 'notice.text', '')
  // 끝 시각 칸 값과 심은 끝(지금 UNTIL_KEY · SEEDED_KEY) — 칸이 비었거나(처음) 손대지 않은 기본값이 지났으면 그 묶음의 기본값을
  // 다시 심는다(지금 render_notice_admin 앞머리 — 묶음을 다시 받는 때가 지금 앱의 회차다). 사람이 고른 시각은 지났어도 그대로다.
  const [until, setUntil] = useScreenValue<string | null>(SCREEN, 'notice.until', null)
  const [seed, setSeed] = useScreenValue<string | null>(SCREEN, 'notice.seed', null)
  const [typing, setTyping] = useState(false)
  const [pending, setPending] = useState<Pending | null>(null)
  const [refusal, setRefusal] = useState<string | null>(null)
  const saver = useSaver()
  const client = useQueryClient()
  const plant = (value: SeedValue | null) => {
    if (!value) return
    setUntil(value.until)
    setSeed(value.seed)
  }
  useEffect(() => {
    if (!notice) return
    if (until === null || seed === null || staleSeed(until, seed, notice.now)) {
      setUntil(notice.default_until)
      setSeed(notice.default_seed)
    }
  }, [notice, until, seed, setUntil, setSeed])
  if (!notice) return null
  const clock = until ?? notice.default_until
  const open = async () => {
    // 「보내기」 콜백과 같게 — 손대지 않은 기본값이 그 사이 지났으면 서버가 지금 기준 새 기본값으로 바꿔 보고 그 값을 돌려준다.
    const answer = await saver.run('POST', '/admin/notice/check', { text, until: clock, seed: seed ?? notice.default_seed })
    if (!answer) return
    plant(seedOf(answer.data?.renewed))
    if (!answer.ok) {
      if (answer.status === 422) setRefusal(answer.message)
      else flash(answer.message, 'error')
      return
    }
    setRefusal(null)
    setPending(answer.data as unknown as Pending)
  }
  const submit = async () => {
    if (!pending) return
    const answer = await saver.run('POST', '/admin/notice', pending)
    setPending(null)
    if (!answer) return
    flash(answer.message, answer.ok ? 'success' : 'warning')
    if (answer.ok) {
      // 보낸 뒤 첫 회차 — 글 상자를 비우고 끝 시각을 그때의 새 기본값으로(지금 CLEAR_KEY → _seed_until).
      setText('')
      const fresh = seedOf(answer.data?.fresh)
      if (fresh) plant(fresh)
      else setUntil(null)
    }
    invalidateAfterWrite(client)
  }
  const withdraw = async (id: string) => {
    const answer = await saver.run('POST', '/admin/notice/withdraw', { id })
    if (!answer) return
    flash(answer.message, answer.ok ? 'success' : 'warning')
    invalidateAfterWrite(client)
  }
  return (
    <div className="adm-tab-body" data-key="admin_area_notice">
      {notice.standing ? (
        <div className="adm-card" data-key="notice_admin_card">
          <p className="adm-notice-text">{notice.standing.text}</p>
          <div className="adm-row">
            <span className="adm-caption">{notice.standing.stamp}</span>
            <Button label={notice.withdraw} icon="notifications_off" name="notice_admin_withdraw" onClick={() => withdraw(notice.standing!.id)} />
          </div>
        </div>
      ) : null}
      <textarea
        className="adm-textarea"
        aria-label={notice.text_label}
        placeholder={notice.text_label}
        maxLength={notice.limit}
        rows={3}
        value={text}
        onChange={(event) => setText(event.target.value)}
        onFocus={() => setTyping(true)}
        onBlur={() => setTyping(false)}
      />
      {/* 글자 수는 지금 st.text_area 처럼 칸에 초점이 있을 때만 — 자리는 두어 초점이 빠질 때 줄이 움직이지 않게. */}
      <div className="adm-counter adm-caption" style={typing ? undefined : { visibility: 'hidden' }}>
        {text.length}/{notice.limit}
      </div>
      <div className="adm-row adm-row-bottom">
        <label className="adm-field">
          <span>{notice.until_label}</span>
          <input
            className="adm-input adm-time"
            type="time"
            step={notice.step_minutes * 60}
            value={clock}
            onChange={(event) => setUntil(event.target.value || null)}
          />
        </label>
        <Button label={notice.send} icon="campaign" name="notice_admin_send" disabled={saver.busy} onClick={open} />
      </div>
      {refusal ? (
        <Notice kind="error" icon="block">
          {refusal}
        </Notice>
      ) : null}
      <ConfirmDialog
        open={pending !== null}
        title={notice.confirm_title}
        confirmLabel={notice.send}
        confirmIcon="campaign"
        cancelLabel={notice.cancel}
        busy={saver.busy}
        onConfirm={() => void submit()}
        onClose={() => setPending(null)}
        returnTo={() => document.querySelector<HTMLElement>('[data-key="notice_admin_send"]')}
        name="notice_admin"
      >
        <p>{pending?.confirm}</p>
      </ConfirmDialog>
    </div>
  )
}
