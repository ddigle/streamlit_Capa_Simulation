// Purpose: 「가용설비 설정」 팝업 — 공정별 Cut-off(그 공정 이후 TAT 누적 합 — 사람이 적는 원장).
// 지금 cutoff_management 와 같은 꼴: 제목 →
// (빠진 공정 경고) → 제출 줄(「Cut-off 저장」 · 「설비 공정으로 채우기」 · 끝에 「표 보기 ▾」(볼 컬럼 · 공정 거름 · 「보기 적용」)) →
// 표(공정 · Cutoff일수 · 비고). 표는 지금 st.data_editor 꼴 — 편집 표 바닥의 로컬 편집 꾸러미(grid/model/local · EditGrid local): 줄 표지
// 칸(눌러 줄 고름) · 머리 편집 표지 · 표 안 끝 줄(눌러 줄 더하기) · 고른 줄 지우기(Delete · 막대) · 표 위 막대 넷(줄 더하기 ↔ 고른 줄
// 지우기 · 칸 보이기 · CSV · 찾기) · 높이 상한 350px. 저장은 표 통째 갈아 끼우기 + 초안을 세운 저장본 지문 대조(서버). 초안은 팝업이 열린
// 동안만 산다(지금과 같음 — 닫으면 버림). 보기는 고른 것(요청)과 표에 건 것(적용)이 갈리고 제출 단추(「보기 적용」 · 저장 · 채우기)가
// 건다(지금 폼 안 보기 — 2026-11-08 X1). 거름이 행을 줄인 동안은 줄 표지 · 줄 더하기 · 지우기가 없다(지금 num_rows fixed) — 보이지 않는
// 행도 저장에는 그대로 든다. 가정 설비 시나리오는 잠긴 읽기 표(「Cut-off 잠김」 + 풍선), 저장 등급 밖이면 잠김 표지 없이 값만(두 꼴 모두
// 「표 보기」 없음 — 읽기 표는 지금 st.dataframe 막대: 칸 보이기 · CSV · 찾기).
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { ApiError } from '../../api/client.ts'
import { invalidateSharedData } from '../../api/queries.ts'
import type { CellValue } from '../../grid/core/format.ts'
import { LocalTable, type LocalColumn } from '../../grid/model/local.ts'
import { EditGrid } from '../../grid/view/EditGrid.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { MODAL_PROPS, useModal } from '../../ui/modal.ts'
import { Popover } from '../../ui/stlike/stlike.tsx'
import { Help, Tipped } from '../../ui/Tip.tsx'
import { narrowed, viewButton } from '../../ui/tableView.ts'
import { saveCutoff, SCREEN, useCutoff, type CutoffPayload, type CutoffRow } from './api.ts'
import { headingParts, MultiSelect } from './controls.tsx'
import { TEXT } from './text.ts'
import './tables.css'

type Flash = { kind: 'success' | 'info' | 'warning' | 'error'; text: string }
/** 팝업이 든 초안 표 — 세운 저장본 지문(저장 대조 재료 — 지금 CUTOFF_BASE_KEY) · 손댔나(손대지 않은 표는 저장본이 바뀌면 다시 선다). */
type Draft = { table: LocalTable; base: string; touched: boolean }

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

/** 표 칸 — 지금 편집 표 column_config(공정 · 비고 글, Cutoff일수 NumberColumn min 0 · format "%.1f" · help). */
function cutoffColumns(help: Record<string, string> | undefined): LocalColumn[] {
  const [process, days, note] = TEXT.cutoffColumns
  return [
    { name: process, fmt: { kind: 'text' }, help: help?.[process] ?? null },
    { name: days, fmt: { kind: 'fixed', digits: 1, min: 0 }, help: help?.[days] ?? null },
    { name: note, fmt: { kind: 'text' }, help: help?.[note] ?? null },
  ]
}

function cellsOf(rows: readonly CutoffRow[]): CellValue[][] {
  return rows.map((row) => [row.공정, row.Cutoff일수, row.비고])
}

/** 표의 지금 값 → 저장 줄(빈 글 칸은 빈 글, 일수는 수 또는 빈칸). */
function rowsOf(values: readonly (readonly CellValue[])[]): CutoffRow[] {
  const text = (value: CellValue | undefined) => (value === null || value === undefined ? '' : String(value))
  return values.map((line) => ({
    공정: text(line[0]),
    Cutoff일수: typeof line[1] === 'number' && Number.isFinite(line[1]) ? line[1] : null,
    비고: text(line[2]),
  }))
}

function newDraft(data: CutoffPayload): Draft {
  return {
    table: new LocalTable({ table: 'process_cutoff', title: TEXT.cutoffColumns.join(' · '), columns: cutoffColumns(data.column_help), rows: cellsOf(data.rows) }),
    base: data.fingerprint,
    touched: false,
  }
}

export function CutoffDialog(props: { open: boolean; onClose: () => void }) {
  // 여닫기 · 초점 · 가림막 누름은 공용 팝업 거동(ui/modal.ts — 지금 st.dialog).
  const dialog = useModal(props.open)
  // 팝업 이름은 보이는 제목(h2)에서 읽는다(aria-labelledby — 팝업 이름 한 길).
  const titleId = useId()
  // Esc 를 누른 때 「표 보기」 팝오버가 열려 있었나 — 그 Esc 는 팝오버만 닫고 팝업(초안)은 남긴다(지금 st.dialog 안 팝오버의 Esc).
  // 팝오버가 창 Esc 로 먼저 닫히므로 누른 순간(잡는 단계)에 본다.
  const escapingPopover = useRef(false)
  const queryClient = useQueryClient()
  const cutoff = useCutoff(props.open)
  const data = cutoff.data
  // 초안 표 — 연 때 저장본에서 선다. 손대지 않은 동안 저장본이 바뀌면(다시 받음) 새 저장본으로 다시 선다. null 이면 다음 그림에서 선다
  // (연 때 · 닫음 · 저장 · 충돌 뒤 — 지금 _reset_draft).
  const [draft, setDraft] = useState<Draft | null>(null)
  let current = draft
  if (props.open && data && (!draft || (!draft.touched && draft.base !== data.fingerprint))) {
    current = newDraft(data)
    setDraft(current)
  }
  const table = props.open ? (current?.table ?? null) : null
  // 처음 고치면 손댄 표 — 그 뒤로는 저장본이 바뀌어도 초안을 지킨다(지문은 세운 때 그대로).
  useEffect(() => {
    if (!table) return
    return table.store.subscribe(() => setDraft((held) => (held && held.table === table && !held.touched ? { ...held, touched: true } : held)))
  }, [table])
  const [flash, setFlash] = useState<Flash | null>(null)
  const [busy, setBusy] = useState(false)
  // 「표 보기」 — 팝오버에서 고른 보기(요청)와 표에 건 보기(적용). 제출 단추가 요청을 건다.
  const [requested, setRequested] = useState<CutoffView>(NO_VIEW)
  const [applied, setApplied] = useState<CutoffView>(NO_VIEW)
  // 거름을 판정한 표의 공정 이름(줄 자리마다) — 제출 때의 표다. 지금 Cut-off 표는 폼 안이라 친 칸은 다음 제출까지 회차를 돌리지
  // 않는다 — 거른 줄의 공정을 고쳐 쳐도 그 줄이 사라지거나 거름이 풀리지 않는다. null 이면 저장본 그대로(연 때 · 저장 · 충돌 뒤).
  const [judged, setJudged] = useState<string[] | null>(null)

  // 닫으면 초안 · 표에 건 보기를 버린다 — 다시 열면 최신 저장본에서 선다(지금 forget_cutoff_draft — 적용 보기도 걷는다). 고른
  // 보기(팝오버 칸 — 지금 persist_state="session" 위젯 값)는 남는다.
  const close = () => {
    setDraft(null)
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
  const rowCount = table?.store.rows ?? 0
  const { filtered, visibleRows } = useMemo(() => {
    const chosen = new Set(applied.공정.filter((value) => names.includes(value)))
    const narrowedNow = chosen.size > 0 && narrowed(names.filter((name) => chosen.has(name)).length, names.length)
    if (!narrowedNow) return { filtered: false, visibleRows: null }
    const shown: number[] = []
    for (let index = 0; index < rowCount; index += 1) if (index >= names.length || chosen.has(names[index] ?? '')) shown.push(index)
    return { filtered: true, visibleRows: Int32Array.from(shown) }
  }, [rowCount, applied, names])
  const hiddenCols = useMemo(() => TEXT.cutoffColumns.flatMap((name, c) => (applied.hidden.includes(name) ? [c] : [])), [applied.hidden])
  const view = viewButton(filtered)
  // 제출 단추(「보기 적용」 · 저장 · 채우기)가 고른 보기를 건다 — 지금 폼 제출이 칸 편집과 새 보기를 함께 가져가고, 거름은 그
  // 제출 뒤의 표로 다시 판정한다.
  const applyView = (after: readonly CutoffRow[] | null) => {
    setApplied(requested)
    setJudged(after ? after.map((row) => row.공정.trim()) : null)
  }

  /** 표의 지금 값 — 열린 칸 편집 · 보내는 중인 고침이 표에 닿은 뒤 읽는다(UI-INP-07 — Enter 직후 누름도 버리지 않는다). */
  const readTable = async (): Promise<CutoffRow[] | null> => {
    if (!table) return null
    await table.sender.settled()
    return rowsOf(table.values())
  }

  const fill = async () => {
    if (!data || !table) return
    const rows = await readTable()
    if (!rows) return
    const present = new Set(rows.map((row) => row.공정.trim()))
    const added = data.processes.filter((name) => !present.has(name))
    if (!added.length) {
      applyView(rows)
      setFlash({ kind: 'info', text: TEXT.cutoffNoFill })
      return
    }
    const next = [...rows, ...added.map((name) => ({ 공정: name, Cutoff일수: null, 비고: '' }))]
    applyView(next)
    table.replace(cellsOf(next))
    setFlash({ kind: 'info', text: TEXT.cutoffFilled(added.length) })
  }

  const save = async () => {
    if (!table || !current || busy) return
    const base = current.base
    setBusy(true)
    try {
      const rows = await readTable()
      if (!rows) return
      applyView(rows)
      const answer = await saveCutoff(rows, base)
      setFlash({ kind: answer.saved ? 'success' : 'info', text: answer.message })
      // Cut-off 은 필요 단축 일정 · 공정 Capa 상세도 읽는다 — 저장했으면 모두 다시 받게.
      await (answer.saved ? invalidateSharedData(queryClient) : queryClient.invalidateQueries({ queryKey: [SCREEN] }))
      if (answer.saved) {
        setDraft(null)
        setJudged(null)
      }
    } catch (error) {
      const text = error instanceof ApiError ? (error.detail ?? TEXT.failed) : TEXT.failed
      setFlash({ kind: error instanceof ApiError && error.code === 'conflict' ? 'warning' : 'error', text })
      if (error instanceof ApiError && error.code === 'conflict') {
        // 최신 저장본으로 다시 연다 — 옛 초안을 남기면 다음 저장도 같은 충돌이다(지금 _reset_draft).
        setDraft(null)
        setJudged(null)
        await queryClient.invalidateQueries({ queryKey: [SCREEN] })
      }
    } finally {
      setBusy(false)
    }
  }

  // 읽기 표(잠김 · 저장 등급 밖)는 같은 부품의 읽기 꼴 — 지금 st.dataframe(줄 표지 · 끝 줄 · 편집 표지 없음, 막대는 칸 보이기 · CSV ·
  // 찾기). 막대 CSV 는 화면이 든 표(초안)를 브라우저가 짓는다 — 설비 내려받기 등급 안(왕복 양식 단추가 선 때)에만 선다.
  const csvOn = Boolean(data?.csv)
  const grid = table ? (
    <div className="eq-cutoff-grid" data-testid="equipment_cutoff_table">
      <div className="capa-table-room" aria-hidden="true" />
      <EditGrid
        store={table.store}
        sender={editable ? table.sender : null}
        readOnly={!editable}
        label={TEXT.cutoffColumns.join(' · ')}
        visibleRows={editable ? visibleRows : null}
        hiddenCols={editable ? hiddenCols : []}
        local={{
          dynamic: editable && !filtered,
          onAddRow: () => table.addRow(),
          onDeleteRows: (picked) => table.deleteRows(picked),
          csv: csvOn ? (shown) => table.csv(shown) : null,
          name: 'equipment_cutoff_editor',
        }}
      />
    </div>
  ) : null

  return (
    <dialog
      ref={dialog}
      className="capa-dialog capa-dialog-st eq-dialog"
      data-key="equipment_settings_dialog"
      aria-labelledby={titleId}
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
        <h2 id={titleId}>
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
        {editable && data?.missing_text ? (
          <div className="eq-flash" data-kind="warning">
            <StrongWord text={data.missing_text} word={data.missing_strong ?? null} />
          </div>
        ) : null}
        <div className={editable ? 'eq-cutoff-form' : 'eq-cutoff-plain'} data-key="equipment_cutoff_actions_v1">
          {data?.locked ? (
            // 잠긴 창 — 표지 한 마디와 왕복 양식 CSV 가 한 줄(지금 st.container(horizontal, distribute, center) — 표지 왼쪽 · CSV 오른쪽 끝).
            // 자리에는 표지 한 마디, 까닭은 풍선 — 지금 st.caption(help=locked_reason)의 ⓘ 풍선(공용 풍선 · help= 는 마크다운).
            <div className="eq-cutoff-lockrow">
              <p className="capa-caption">
                <Icon name="lock" /> {TEXT.cutoffLocked}
                <Help text={data.locked} />
              </p>
              {data.csv ? (
                <a className="capa-button eq-cutoff-csv" href={data.csv.href} download="process_cutoff.csv" data-key="equipment_cutoff_csv_v1">
                  <Icon name="download" /> {data.csv.label}
                </a>
              ) : null}
            </div>
          ) : data?.csv ? (
            <a className="capa-button eq-cutoff-csv" href={data.csv.href} download="process_cutoff.csv" data-key="equipment_cutoff_csv_v1">
              <Icon name="download" /> {data.csv.label}
            </a>
          ) : null}
          {editable ? (
            <div className="eq-save-row" data-key="equipment_cutoff_submit_row_v1">
              {/* 단추 풍선은 지금 form_submit_button(help=) 의 Streamlit 풍선 — 공용 풍선(title 아님). */}
              <Tipped text={data?.save_help ?? ''} focusable={busy || !table}>
                <button
                  type="button"
                  className="capa-button capa-button-primary"
                  disabled={busy || !table}
                  onClick={() => void save()}
                  data-testid="equipment_cutoff_save"
                >
                  <Icon name="save" /> {TEXT.cutoffSave}
                </button>
              </Tipped>
              <Tipped text={data?.fill_help ?? ''}>
                <button type="button" className="capa-button" onClick={() => void fill()} data-testid="equipment_cutoff_fill">
                  <Icon name="playlist_add" /> {TEXT.cutoffFill}
                </button>
              </Tipped>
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
                        // 표가 보이는 값(보내는 중인 고침의 미리보기까지)으로 판정한다 — 칸 고침은 곧바로 표에 칠해진다.
                        applyView(table ? rowsOf(table.values()) : null)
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
          {grid}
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
