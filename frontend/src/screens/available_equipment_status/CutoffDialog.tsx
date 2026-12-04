// Purpose: 「가용설비 설정」 팝업 — 공정별 Cut-off(그 공정 이후 TAT 누적 합 — 사람이 적는 원장).
// 지금 cutoff_management 와 같은 꼴: 제목 →
// (빠진 공정 경고) → 제출 줄(「Cut-off 저장」 · 「설비 공정으로 채우기」 · 끝에 「표 보기 ▾」(볼 컬럼 · 공정 거름 · 「보기 적용」)) →
// 표(공정 · Cutoff일수 · 비고 — 줄 더하기 · 지우기). 저장은 표 통째 갈아 끼우기 + 연 때 지문 대조(서버). 초안은 팝업이 열린 동안만
// 산다(지금과 같음 — 닫으면 버림). 보기는 고른 것(요청)과 표에 건 것(적용)이 갈리고 제출 단추(「보기 적용」 · 저장 · 채우기)가 건다
// (지금 폼 안 보기 — 2026-11-08 X1). 거름이 행을 줄인 동안은 줄 더하기 · 지우기를 잠근다(지금 num_rows fixed) — 보이지 않는 행도 저장에는
// 그대로 든다. 가정 설비 시나리오는 잠긴 읽기 표(「Cut-off 잠김」 + 풍선), 저장 등급 밖이면 잠김 표지 없이 값만(두 꼴 모두 「표 보기」 없음).
import { useQueryClient } from '@tanstack/react-query'
import { useMemo, useRef, useState } from 'react'
import { ApiError } from '../../api/client.ts'
import { Icon } from '../../ui/Icon.tsx'
import { MODAL_PROPS, useModal } from '../../ui/modal.ts'
import { Popover } from '../../ui/stlike/stlike.tsx'
import { narrowed, TABLE_VIEW, viewButton } from '../../ui/tableView.ts'
import { saveCutoff, SCREEN, useCutoff, type CutoffRow } from './api.ts'
import { headingParts, MultiSelect } from './controls.tsx'
import { TEXT } from './text.ts'
import { invalidateSharedData } from '../../api/queries.ts'

type Flash = { kind: 'success' | 'info' | 'warning' | 'error'; text: string }
/** 고치는 줄 — 일수는 적는 동안의 글(「21.」)을 그대로 쥐고 수는 따로 읽는다. */
type EditRow = CutoffRow & { text?: string }

/** 표 보기 — 감춘 칸(감출 수 있는 칸은 비고뿐 — 공정 · Cutoff일수는 고정)과 공정 거름(빈 목록 = 거르지 않음). */
type CutoffView = { hidden: string[]; 공정: string[] }
const NO_VIEW: CutoffView = { hidden: [], 공정: [] }
// 지금 render_table_view_controls(locked_columns=["공정", "Cutoff일수"]) — 감출 수 있는 칸 · 볼 컬럼 풍선 · 거름 칸 안내 글.
const HIDEABLE = ['비고'] as const
const VIEW_TEXT = {
  columns: '볼 컬럼',
  columnsHelp: '고정 컬럼은 여기서 감출 수 없습니다. 감춘 컬럼의 값도 그대로 저장됩니다.',
  columnsPlaceholder: 'Choose options',
  filterPlaceholder: '전체',
  apply: '보기 적용',
} as const

/** 일수 칸 글 — 지금 편집 표 NumberColumn(format="%.1f")처럼 소수 첫째 자리(고치는 동안 친 글은 그대로). */
function daysText(value: number | null): string {
  return value === null || Number.isNaN(value) ? '' : value.toFixed(1)
}

function parseDays(text: string): number | null {
  const value = text.trim().replace(/,/g, '')
  if (!value) return null
  const number = Number(value)
  return Number.isFinite(number) ? number : Number.NaN
}

export function CutoffDialog(props: { open: boolean; onClose: () => void }) {
  // 여닫기 · 초점 · 가림막 누름은 공용 팝업 거동(ui/modal.ts — 지금 st.dialog).
  const dialog = useModal(props.open)
  // Esc 를 누른 때 「표 보기」 팝오버가 열려 있었나 — 그 Esc 는 팝오버만 닫고 팝업(초안)은 남긴다(지금 st.dialog 안 팝오버의 Esc).
  // 팝오버가 창 Esc 로 먼저 닫히므로 누른 순간(잡는 단계)에 본다.
  const escapingPopover = useRef(false)
  const queryClient = useQueryClient()
  const cutoff = useCutoff(props.open)
  // 고친 표(null = 손대지 않음 — 저장본 그대로 보인다). 처음 고칠 때 그때 본 지문을 붙든다(저장 대조 재료).
  const [edited, setEdited] = useState<EditRow[] | null>(null)
  const [base, setBase] = useState<string>('')
  const [flash, setFlash] = useState<Flash | null>(null)
  const [busy, setBusy] = useState(false)
  // 「표 보기」 — 팝오버에서 고른 보기(요청)와 표에 건 보기(적용). 제출 단추가 요청을 건다.
  const [requested, setRequested] = useState<CutoffView>(NO_VIEW)
  const [applied, setApplied] = useState<CutoffView>(NO_VIEW)
  // 거름을 판정한 표의 공정 이름(줄 자리마다) — 제출 때의 표다. 지금 Cut-off 표는 폼 안이라 친 칸은 다음 제출까지 회차를 돌리지
  // 않는다 — 거른 줄의 공정을 고쳐 쳐도 그 줄이 사라지거나 거름이 풀리지 않는다. null 이면 저장본 그대로(연 때 · 저장 · 충돌 뒤).
  const [judged, setJudged] = useState<string[] | null>(null)
  const data = cutoff.data
  const rows: EditRow[] | null = edited ?? (data ? data.rows : null)
  const setRows = (next: EditRow[] | null) => {
    if (next !== null && edited === null && data) setBase(data.fingerprint)
    setEdited(next)
  }

  // 닫으면 초안 · 표에 건 보기를 버린다 — 다시 열면 최신 저장본에서 선다(지금 forget_cutoff_draft — 적용 보기도 걷는다). 고른
  // 보기(팝오버 칸 — 지금 persist_state="session" 위젯 값)는 남는다.
  const close = () => {
    setEdited(null)
    setFlash(null)
    // 다시 열면 고른 보기가 처음 그리는 회차에 걸린다(지금 _applied_view — 적용 보기를 걷은 뒤 첫 회차는 고른 보기 그대로).
    setApplied(requested)
    setJudged(null)
    props.onClose()
  }

  const editable = Boolean(data && !data.locked && data.can_save)
  const heading = headingParts(data?.heading ?? '')
  const names = useMemo(() => judged ?? (data?.rows ?? []).map((row) => row.공정.trim()), [judged, data])
  // 공정 거름 선택지 — 판정한 표의 공정(앞뒤 공백 뗀 빈 것 아닌 값)을 보이는 글자순으로(지금 _options · unique_format_func — 글자는
  // 서버).
  const processOptions = useMemo(() => {
    const values = [...new Set(names.filter(Boolean))]
    const text = (value: string) => data?.filter_labels?.[value] ?? value
    // 지금 sorted(key=(보이는 글자, 원본)) — 글자 코드 차례(파이썬 문자열 견줌과 같음).
    const order = (left: string, right: string) => (left < right ? -1 : left > right ? 1 : 0)
    return values.sort((left, right) => order(text(left), text(right)) || order(left, right)).map((value) => ({ value, label: text(value) }))
  }, [names, data])
  // 표에 건 보기 — 거름이 판정한 표의 행을 줄였을 때만 행을 거르고 줄 더하기 · 지우기를 잠근다(지금 view_of · row_mode). 판정 뒤
  // 생긴 줄(판정 표 밖 자리)은 보인다.
  const { filtered, visible } = useMemo(() => {
    const chosen = new Set(applied.공정.filter((value) => names.includes(value)))
    const narrowedNow = chosen.size > 0 && narrowed(names.filter((name) => chosen.has(name)).length, names.length)
    const entries = (rows ?? []).map((row, index) => ({ row, index }))
    const shown = narrowedNow ? entries.filter(({ index }) => index >= names.length || chosen.has(names[index] ?? '')) : entries
    return { filtered: narrowedNow, visible: shown }
  }, [rows, applied, names])
  const hidden = new Set(applied.hidden)
  const columns = TEXT.cutoffColumns.filter((name) => !hidden.has(name))
  const view = viewButton(filtered)
  // 제출 단추(「보기 적용」 · 저장 · 채우기)가 고른 보기를 건다 — 지금 폼 제출이 칸 편집과 새 보기를 함께 가져가고, 거름은 그
  // 제출 뒤의 표로 다시 판정한다.
  const applyView = (after: readonly EditRow[] | null) => {
    setApplied(requested)
    setJudged(after ? after.map((row) => row.공정.trim()) : null)
  }

  const update = (index: number, patch: Partial<EditRow>) => {
    setRows((rows ?? []).map((row, position) => (position === index ? { ...row, ...patch } : row)))
  }

  const fill = () => {
    if (!data || !rows) return
    const present = new Set(rows.map((row) => row.공정.trim()))
    const added = data.processes.filter((name) => !present.has(name))
    if (!added.length) {
      applyView(rows)
      setFlash({ kind: 'info', text: TEXT.cutoffNoFill })
      return
    }
    const next = [...rows, ...added.map((name) => ({ 공정: name, Cutoff일수: null, 비고: '' }))]
    applyView(next)
    setRows(next)
    setFlash({ kind: 'info', text: TEXT.cutoffFilled(added.length) })
  }

  const save = async () => {
    if (!rows || busy) return
    applyView(rows)
    setBusy(true)
    try {
      const plain = rows.map(({ text: _text, ...row }) => row)
      const answer = await saveCutoff(plain, edited === null && data ? data.fingerprint : base)
      setFlash({ kind: answer.saved ? 'success' : 'info', text: answer.message })
      // Cut-off 은 필요 단축 일정 · 공정 Capa 상세도 읽는다 — 저장했으면 모두 다시 받게.
      await (answer.saved ? invalidateSharedData(queryClient) : queryClient.invalidateQueries({ queryKey: [SCREEN] }))
      if (answer.saved) {
        setRows(null)
        setJudged(null)
      }
    } catch (error) {
      const text = error instanceof ApiError ? (error.detail ?? TEXT.failed) : TEXT.failed
      setFlash({ kind: error instanceof ApiError && error.code === 'conflict' ? 'warning' : 'error', text })
      if (error instanceof ApiError && error.code === 'conflict') {
        // 최신 저장본으로 다시 연다 — 옛 초안을 남기면 다음 저장도 같은 충돌이다(지금 _reset_draft).
        setRows(null)
        setJudged(null)
        await queryClient.invalidateQueries({ queryKey: [SCREEN] })
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <dialog
      ref={dialog}
      className="capa-dialog capa-dialog-st eq-dialog"
      data-key="equipment_settings_dialog"
      onClose={close}
      {...MODAL_PROPS}
      onKeyDownCapture={(event) => {
        if (event.key === 'Escape') escapingPopover.current = Boolean(dialog.current?.querySelector('.stl-popover > button[aria-expanded="true"]'))
      }}
      onCancel={(event) => {
        if (!escapingPopover.current) return
        escapingPopover.current = false
        event.preventDefault()
      }}
    >
      <header className="capa-dialog-head">
        <h2>
          <Icon name="settings" /> {data?.title ?? TEXT.settings}
        </h2>
        <button type="button" className="capa-dialog-close" aria-label={TEXT.close} title={TEXT.close} onClick={close}>
          <Icon name="close" />
        </button>
      </header>
      <div className="capa-dialog-body">
        <h4 className="eq-heading">
          {heading.icon ? <Icon name={heading.icon} /> : null}
          <span>{heading.text}</span>
        </h4>
        {cutoff.isError ? <p className="eq-error">{TEXT.failed}</p> : null}
        {data?.locked ? (
          <p className="capa-caption" title={data.locked}>
            <Icon name="lock" /> {TEXT.cutoffLocked}
          </p>
        ) : null}
        {editable && data?.missing_text ? (
          <div className="eq-flash" data-kind="warning">
            <StrongWord text={data.missing_text} word={data.missing_strong ?? null} />
          </div>
        ) : null}
        <div className={editable ? 'eq-cutoff-form' : 'eq-cutoff-plain'} data-key="equipment_cutoff_actions_v1">
        {data?.csv ? (
          <a className="capa-button eq-cutoff-csv" href={data.csv.href} download="process_cutoff.csv" data-key="equipment_cutoff_csv_v1">
            <Icon name="download" /> {data.csv.label}
          </a>
        ) : null}
        {editable ? (
          <div className="eq-save-row" data-key="equipment_cutoff_submit_row_v1">
            <button
              type="button"
              className="capa-button capa-button-primary"
              title={data?.save_help}
              disabled={busy || !rows}
              onClick={() => void save()}
              data-testid="equipment_cutoff_save"
            >
              <Icon name="save" /> {TEXT.cutoffSave}
            </button>
            <button type="button" className="capa-button" title={data?.fill_help} onClick={fill} data-testid="equipment_cutoff_fill">
              <Icon name="playlist_add" /> {TEXT.cutoffFill}
            </button>
            <Popover label={view.label} icon={view.icon} help={view.help} name="equipment_cutoff_view_v1_view_popover">
              {(closeView) => (
                <div className="eqm-menu eqm-view eq-cutoff-view" data-testid="equipment_cutoff_view">
                  <MultiSelect
                    label={VIEW_TEXT.columns}
                    help={VIEW_TEXT.columnsHelp}
                    options={HIDEABLE.map((name) => ({ value: name, label: name }))}
                    value={HIDEABLE.filter((name) => !requested.hidden.includes(name))}
                    onChange={(shown) => setRequested({ ...requested, hidden: HIDEABLE.filter((name) => !shown.includes(name)) })}
                    placeholder={VIEW_TEXT.columnsPlaceholder}
                    testId="equipment_cutoff_view_v1_columns"
                  />
                  {processOptions.length ? (
                    <MultiSelect
                      label={TEXT.cutoffColumns[0]}
                      options={processOptions}
                      value={requested.공정.filter((value) => processOptions.some((option) => option.value === value))}
                      onChange={(next) => setRequested({ ...requested, 공정: next })}
                      placeholder={VIEW_TEXT.filterPlaceholder}
                      testId="equipment_cutoff_view_v1_filter_공정"
                    />
                  ) : null}
                  <button
                    type="button"
                    className="capa-button"
                    data-testid="equipment_cutoff_view_apply_v1"
                    onClick={() => {
                      applyView(rows)
                      closeView()
                    }}
                  >
                    {VIEW_TEXT.apply}
                  </button>
                </div>
              )}
            </Popover>
          </div>
        ) : null}
        {flash ? (
          <output className="eq-flash" data-kind={flash.kind}>
            {flash.text}
          </output>
        ) : null}
        <div className="eq-cutoff-scroll">
          <table className="eq-cutoff" data-testid="equipment_cutoff_table">
            <thead>
              <tr>
                {columns.map((name) => (
                  <th key={name} scope="col">
                    {name}
                    {data?.column_help?.[name] ? (
                      <span className="capa-th-help" title={data.column_help[name]} data-help={data.column_help[name]}>
                        <Icon name="help" />
                      </span>
                    ) : null}
                  </th>
                ))}
                {editable && !filtered ? <th scope="col" aria-label={TEXT.cutoffRemove} /> : null}
              </tr>
            </thead>
            <tbody>
              {(editable ? visible : (rows ?? []).map((row, index) => ({ row, index }))).map(({ row, index }) => (
                <tr key={index}>
                  <td>
                    {editable ? (
                      <input aria-label={`${TEXT.cutoffColumns[0]} ${index + 1}`} value={row.공정} onChange={(event) => update(index, { 공정: event.currentTarget.value })} />
                    ) : (
                      row.공정
                    )}
                  </td>
                  <td className="eq-number">
                    {editable ? (
                      <input
                        aria-label={`${TEXT.cutoffColumns[1]} ${index + 1}`}
                        inputMode="decimal"
                        value={row.text ?? daysText(row.Cutoff일수)}
                        onChange={(event) => update(index, { text: event.currentTarget.value, Cutoff일수: parseDays(event.currentTarget.value) })}
                      />
                    ) : (
                      daysText(row.Cutoff일수)
                    )}
                  </td>
                  {hidden.has(TEXT.cutoffColumns[2]) ? null : (
                    <td>
                      {editable ? (
                        <input aria-label={`${TEXT.cutoffColumns[2]} ${index + 1}`} value={row.비고} onChange={(event) => update(index, { 비고: event.currentTarget.value })} />
                      ) : (
                        row.비고
                      )}
                    </td>
                  )}
                  {editable && !filtered ? (
                    <td>
                      <button
                        type="button"
                        className="eq-icon-button"
                        aria-label={`${TEXT.cutoffRemove} ${index + 1}`}
                        onClick={() => setRows((rows ?? []).filter((_row, position) => position !== index))}
                      >
                        <Icon name="delete" />
                      </button>
                    </td>
                  ) : null}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {editable ? (
          <button
            type="button"
            className="capa-button eq-add-row"
            disabled={filtered}
            title={filtered ? TABLE_VIEW.notice : undefined}
            onClick={() => setRows([...(rows ?? []), { 공정: '', Cutoff일수: null, 비고: '' }])}
          >
            <Icon name="add" /> {TEXT.cutoffAdd}
          </button>
        ) : null}
        </div>
      </div>
    </dialog>
  )
}

/** 글 안 첫 `word` 하나만 굵게(지금 st.warning 의 「**빠집니다**」 — 이름 목록은 막은 평문이라 다른 표지는 그리지 않는다). */
export function StrongWord(props: { text: string; word: string | null }) {
  const at = props.word ? props.text.indexOf(props.word) : -1
  if (!props.word || at < 0) return <>{props.text}</>
  return (
    <>
      {props.text.slice(0, at)}
      <strong>{props.word}</strong>
      {props.text.slice(at + props.word.length)}
    </>
  )
}
