// Purpose: 표 고르기 「기존 보유대수」 의 작은 편집표 — 지금 render_small_editor(기존 보유대수 갈래)의 꼴.
// 손대지 않은 예시 행 경고 ·
// 「예시 행 n건 지우기」 → 작업 줄 한 줄(「편집본에 적용」(풍선 — 필수 칸 · 적용 전 편집) · 「모두 선택」 · 「선택 ▾」(선택 해제 ·
// 선택 행 삭제) · 끝에 「표 보기 ▾」(공정 · 분류 거름 · 「보기 적용」)) → 삭제 확인 줄(값 한 줄 · 「삭제 확정」 · 「취소」) → 편집표.
// 편집표는 지금 st.data_editor 꼴 — 편집 표 바닥의 로컬 편집 꾸러미(grid/model/local · EditGrid local): 맨 앞 「선택」 불 칸(고정 · 저장되지
// 않음) · 공정(고정 칸 — 흐린 글) · 분류 · 기존 보유대수(「%.2f 대」, 0 이상) · 비고, 줄 표지 칸 · 표 안 끝 줄(줄 더하기) · 고른 줄 지우기 ·
// 표에 올리면 막대(줄 더하기 ↔ 고른 줄 지우기 · 칸 보이기 · CSV(설비 내려받기 등급) · 찾기 · 전체 화면) · 높이 상한 350. 적용 전 편집은 이
// 화면 안 값이고(탭 점 · 떠나기 확인은 onDirty), 「편집본에 적용」 이 서버 편집본에 넣는다(PUT …/tables/baseline — 결정 7) — 필수 칸을
// 하나라도 비운 줄은 보내지 않는다(지금 st.data_editor 가 그런 새 줄을 보내지 않음). 「선택 행 삭제 → 삭제 확정」 은 남은 줄로 적용을 한 번
// 부른다(되살리기 단계 없음 — AE2 그대로). 거름이 행을 줄인 동안은 줄 표지 · 끝 줄 · 줄 지우기가 없다(지금 num_rows fixed). 열람 등급은
// 같은 표를 잠근 꼴(작업 줄 단추 · 예시 행 줄 · 「선택」 칸 없이 「표 보기 ▾」 와 잠긴 표).
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { ApiError } from '../../api/client.ts'
import type { CellValue } from '../../grid/core/format.ts'
import { LocalTable, type LocalColumn } from '../../grid/model/local.ts'
import { EditGrid } from '../../grid/view/EditGrid.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Popover } from '../../ui/stlike/stlike.tsx'
import { Tipped } from '../../ui/Tip.tsx'
import { viewButton, viewRows } from '../../ui/tableView.ts'
import { LoadingLine } from '../../ui/kit/StateLine.tsx'
import { isDraftMoved, reopenedRefusal, send, SCREEN } from './api.ts'
import { MultiSelect } from './controls.tsx'
import { flash, MT, type ChangesPayload, type FlashKind, type Summary } from './masterTypes.ts'

type Row = [string, string, number | null, string]

type BaselinePayload = {
  rev: number
  columns: string[]
  rows: Row[]
  examples: number
  examplesWarning: string | null
  readOnly: string | null
  applyHelp: string
  notice: string | null
  /** 표 막대 CSV 를 세우나(설비 화면 내려받기 등급 — 지금 toolbar_scope("equipment.export")). */
  csv?: boolean
}

type ApplyReply = {
  results: { kind: FlashKind; text: string }[]
  baseline: BaselinePayload
  summary: Summary
  changes: ChangesPayload
  rev: number
}

type View = { 공정: string[]; 분류: string[] }

const BASELINE_COLUMNS = ['공정', '분류', '기존 보유대수', '비고'] as const

const EMPTY_VIEW: View = { 공정: [], 분류: [] }
const DELETE_CONFIRM_HELP =
  '확정해도 「저장 전 변경」 의 「리비전 저장」 을 눌러야 새 리비전에 반영되고, 그 전에는 같은 칸의 「한 단계 되돌리기」 로 되살립니다.'

function sameRows(left: readonly Row[], right: readonly Row[]): boolean {
  return left.length === right.length && left.every((row, index) => row.every((cell, at) => cell === right[index]?.[at]))
}

// 「선택」 칸 머리 풍선 — 지금 _selectable_editor CheckboxColumn help.
const SELECT_HELP = '일괄 삭제할 행을 고릅니다. 필터를 걸어도 고를 수 있고, 저장되지 않습니다.'

/** 표 칸 — 지금 column_config(공정 TextColumn required pinned · 분류 required · 기존보유대수 NumberColumn min 0 "%.2f 대" required · 비고). */
function baselineColumns(editable: boolean): LocalColumn[] {
  const data: LocalColumn[] = [
    { name: BASELINE_COLUMNS[0], fmt: { kind: 'text' }, required: true, faded: true },
    { name: BASELINE_COLUMNS[1], fmt: { kind: 'text' }, required: true },
    { name: BASELINE_COLUMNS[2], fmt: { kind: 'unit', digits: 2, min: 0, suffix: ' 대' }, required: true },
    { name: BASELINE_COLUMNS[3], fmt: { kind: 'text' } },
  ]
  return editable ? [{ name: '선택', fmt: { kind: 'bool' }, help: SELECT_HELP }, ...data] : data
}

/** 표의 지금 값(「선택」 칸을 뗀 네 칸) → 줄. */
function rowOf(line: readonly CellValue[], off: number): Row {
  const text = (value: CellValue | undefined) => (value === null || value === undefined ? '' : String(value))
  const count = line[off + 2]
  return [text(line[off]), text(line[off + 1]), typeof count === 'number' && Number.isFinite(count) ? count : null, text(line[off + 3])]
}

/** 받은 표 → 편집표(「선택」 칸은 고칠 수 있는 등급만 — `picked` 는 앞 표에서 고른 줄의 업무 키, 표가 새로 서도 고른 줄이 남는다). */
function baselineTable(data: BaselinePayload, picked: ReadonlySet<string>): LocalTable {
  return new LocalTable({
    table: 'equipment_baseline',
    title: '기존 보유대수',
    columns: baselineColumns(!data.readOnly),
    pinned: data.readOnly ? 1 : 2,
    rows: data.rows.map((row) => (data.readOnly ? [...row] : [picked.has(pickKey(row)) ? 1 : 0, ...row])),
  })
}

/** 고른 줄을 잇는 업무 키(공정 · 분류 — 지금 row_keys 기존 보유대수). */
function pickKey(row: Row): string {
  return JSON.stringify([row[0].trim(), row[1].trim()])
}

/** 필수 칸(공정 · 분류 · 기존 보유대수)을 하나라도 비운 줄. */
function incomplete(row: Row): boolean {
  return !row[0].trim() || !row[1].trim() || row[2] === null
}

export function Baseline(props: {
  draftId: string
  rev: number
  onApplied: (reply: { summary: Summary; changes: ChangesPayload; rev: number }) => void
  onDirty: (dirty: boolean) => void
}) {
  const { draftId, rev, onDirty } = props
  const queryClient = useQueryClient()
  const key = [SCREEN, 'baseline', draftId, rev] as const
  const query = useQuery({
    queryKey: key,
    queryFn: () => send<BaselinePayload>('GET', `/equipment/drafts/${draftId}/tables/baseline`),
    staleTime: Infinity,
    placeholderData: (previous) => previous,
  })
  const data = query.data
  const editable = Boolean(data && !data.readOnly)
  const off = editable ? 1 : 0
  // 고른 줄의 업무 키(공정 · 분류) — 표가 새로 서도 「선택」 을 이어 준다.
  const pickedKeys = useRef<ReadonlySet<string>>(new Set())
  // 편집표 — 받은 표의 줄이 바뀔 때만 새로 선다(적용 · 예시 행 지우기 · 되돌리기로 줄이 바뀌면). 다른 표 고침으로 판(rev)만 오르고 줄이 같으면
  // 적용 전 편집이 남는다(지금 st.data_editor 는 받은 표가 같으면 편집 상태를 지킨다). 제 「편집본에 적용」 · 「예시 행 지우기」 답은 받은 줄이
  // 같아도 다시 선다(`seat`) — 지금 화면은 제출 회차에 편집표를 비우고(`_clear_editors`) 다시 세워, 보내지 않은 빈 필수 새 줄이 사라진다.
  const [seat, setSeat] = useState(0)
  const signature = data ? JSON.stringify([data.rows, Boolean(data.readOnly), seat]) : ''
  const table = useMemo(
    // 고른 줄 키는 세우는 순간의 값만 쓴다(그 뒤 고름은 표 값이 쥔다) — 그림마다 따르는 값이 아니다.
    // oxlint-disable-next-line react/memo-dependencies, react/refs
    () => (data ? baselineTable(data, pickedKeys.current) : null),
    // 받은 표는 줄 글 열쇠(signature)로 본다 — 판만 오른 새 답 객체로는 다시 세우지 않는다.
    // oxlint-disable-next-line react/memo-dependencies, react-hooks/exhaustive-deps
    [signature],
  )
  // 받은 표에서 온 줄(열쇠) — 새로 더한 줄만 필수 칸이 비면 보내지 않는다.
  const origin = useMemo(() => new Set(table?.store.shell.keys ?? []), [table])
  const version = useSyncExternalStore(
    (listener) => (table ? table.store.subscribe(listener) : () => {}),
    () => (table ? table.store.version() : 0),
  )
  const [pendingDelete, setPendingDelete] = useState<number[] | null>(null)
  const [requested, setRequested] = useState<View>(EMPTY_VIEW)
  const [applied, setApplied] = useState<View>(EMPTY_VIEW)
  const [busy, setBusy] = useState(false)
  // 표의 지금 값(네 칸) · 고른 줄(「선택」 칸) — 표가 바뀔 때마다 다시 읽는다.
  const { shown, checked } = useMemo(() => {
    void version
    const values = table?.values() ?? []
    return { shown: values.map((line) => rowOf(line, off)), checked: editable ? values.flatMap((line, index) => (line[0] === 1 ? [index] : [])) : [] }
    // 표 판(version)이 바뀌면 값을 다시 읽는다(값은 표 저장소에서 읽는다).
    // oxlint-disable-next-line react/memo-dependencies
  }, [table, version, off, editable])
  useEffect(() => {
    pickedKeys.current = new Set(checked.map((index) => pickKey(shown[index] ?? ['', '', null, ''])))
  }, [checked, shown])
  // 적용 전 편집 — 보낼 줄(필수 칸을 비운 새 줄은 뺌)이 받은 표와 다를 때만. 지금 st.data_editor 는 그런 새 줄을 서버에 보내지 않아
  // 탭 점 · 떠나기 확인 · 「적용 전」 표지가 서지 않는다.
  const kept = useMemo(() => {
    const keys = table?.store.shell.keys ?? []
    return shown.filter((row, index) => origin.has(keys[index] ?? '') || !incomplete(row))
  }, [shown, table, origin])
  const dirty = Boolean(data && !sameRows(kept, data.rows))
  useEffect(() => onDirty(dirty), [dirty, onDirty])
  // 표 고르기를 옮겨 이 편집표가 사라지면 적용 전 편집도 사라진다(지금 그리지 않은 위젯) — 탭 점을 걷는다.
  useEffect(() => () => onDirty(false), [onDirty])
  // 표지 · 잠김은 적용 보기가 읽어 온 표의 행을 줄였을 때만(모든 값을 고른 거름은 아님 — 지금 view_of). 줄이지 않는 거름이면
  // 모든 행(새로 더한 빈 행 포함)을 그대로 보인다 — 거름이 새 행을 숨기지 않게(지금 view_of 가 원본을 그대로 쓴다).
  const { filtered, visible } = useMemo(() => {
    const keeps = ({ row }: { row: Row }) =>
      (!applied.공정.length || applied.공정.includes(row[0])) && (!applied.분류.length || applied.분류.includes(row[1]))
    const entries = shown.map((row, index) => ({ row, index }))
    const read = (data?.rows ?? shown).map((row, index) => ({ row, index }))
    return viewRows(entries, read, keeps)
  }, [shown, applied, data])
  const visibleRows = useMemo(() => (filtered ? Int32Array.from(visible.map(({ index }) => index)) : null), [filtered, visible])
  const view = viewButton(filtered)
  const options = (at: 0 | 1) => [...new Set(shown.map((row) => row[at]).filter(Boolean))].map((value) => ({ value, label: value }))
  if (!data || !table) return <LoadingLine />
  const readOnly = data.readOnly

  const adopt = (reply: ApplyReply) => {
    for (const item of reply.results) flash(item.text, item.kind)
    setSeat((value) => value + 1)
    queryClient.setQueryData([SCREEN, 'baseline', draftId, reply.rev], reply.baseline)
    props.onApplied(reply)
  }
  const apply = async (next: Row[]) => {
    setBusy(true)
    try {
      adopt(await send<ApplyReply>('PUT', `/equipment/drafts/${draftId}/tables/baseline`, { rows: next }))
    } catch (error) {
      // 남의 저장 뒤 첫 「편집본에 적용」 — 넣지 않았다는 지금 거절 글(others-save (나)). 다시 연 편집본은 설비 마스터가 들인다.
      const reopened = reopenedRefusal(error)
      if (reopened) flash(reopened, 'error')
      // 옛 번호 요청의 답(편집본이 다른 저장본에서 다시 섬)은 알리지 않는다 — 설비 마스터가 다시 연다.
      else if (!isDraftMoved(error)) flash(error instanceof ApiError ? (error.detail ?? MT.failed) : MT.failed, 'error')
    } finally {
      setBusy(false)
    }
  }
  /** 표의 지금 값 — 열린 칸 편집 · 보내는 중인 고침이 표에 닿은 뒤 읽는다. 필수 칸을 하나라도 비운 새 줄은 뺀다(지금 st.data_editor 가
   *  그런 새 줄을 서버에 보내지 않는다 — 단추 풍선이 미리 말한다). `drop` 은 지울 줄(표 줄 번호). */
  const current = async (drop: ReadonlySet<number> = new Set()): Promise<Row[]> => {
    await table.sender.settled()
    const keys = table.store.shell.keys
    return table
      .values()
      .map((line, index) => ({ row: rowOf(line, off), fresh: !origin.has(keys[index] ?? ''), index }))
      .filter(({ row, fresh, index }) => !drop.has(index) && !(fresh && incomplete(row)))
      .map(({ row }) => row)
  }
  const dropExamples = async () => {
    try {
      adopt(await send<ApplyReply>('POST', `/equipment/drafts/${draftId}/tables/baseline/examples`))
    } catch (error) {
      // 옛 번호 요청의 답(편집본이 다른 저장본에서 다시 섬)은 알리지 않는다 — 설비 마스터가 다시 연다.
      if (!isDraftMoved(error)) flash(error instanceof ApiError ? (error.detail ?? MT.failed) : MT.failed, 'error')
    }
  }
  const pick = (rows: readonly number[], on: boolean) => table.write(rows, 0, on ? 'true' : 'false')

  return (
    <div className="eqm-small" data-testid="equipment_small_baseline">
      {!readOnly && data.examplesWarning ? (
        <div className="eqm-examples">
          <output className="capa-notice" data-kind="warning">
            <Icon name="warning" /> {data.examplesWarning}
          </output>
          <button type="button" className="capa-button" data-key="equipment_workspace_drop_examples_button_v1" onClick={() => void dropExamples()}>
            <Icon name="delete_sweep" /> 예시 행 {data.examples.toLocaleString()}건 지우기
          </button>
        </div>
      ) : null}
      <div className="eqm-action-row eqm-small-actions" data-key="equipment_small_baseline_action_row_v1">
        {!readOnly ? (
          <>
            {/* 단추 풍선은 지금 st.button(help=) 의 Streamlit 풍선 — 공용 풍선(title 아님). */}
            <Tipped text={data.applyHelp} className="eqm-tipwrap" focusable={busy}>
              <button type="button" className="capa-button capa-button-primary" disabled={busy} onClick={() => void current().then(apply)} data-testid="equipment_baseline_apply">
                <Icon name="check" /> 편집본에 적용
              </button>
            </Tipped>
            <Tipped text="「표 보기」 의 필터에 맞는 행을 모두 고릅니다.">
              <button type="button" className="capa-button" onClick={() => pick(visible.map(({ index }) => index), true)}>
                <Icon name="checklist" /> 모두 선택
              </button>
            </Tipped>
            <Popover label="선택" icon="check_box" name="equipment_baseline_selection_menu_v1">
              {(close) => (
                <div className="eqm-menu">
                  <button type="button" className="capa-button" onClick={() => pick(checked, false)}>
                    <Icon name="deselect" /> 선택 해제
                  </button>
                  <button
                    type="button"
                    className="capa-button"
                    disabled={checked.length === 0}
                    onClick={() => {
                      setPendingDelete([...checked])
                      close()
                    }}
                  >
                    <Icon name="delete" /> 선택 행 삭제
                  </button>
                </div>
              )}
            </Popover>
          </>
        ) : null}
        <Popover label={view.label} icon={view.icon} help={view.help} name="equipment_baseline_view_v1_view_popover">
          {(close) => (
            <div className="eqm-menu eqm-view">
              <MultiSelect label="공정" options={options(0)} value={requested.공정} onChange={(next) => setRequested({ ...requested, 공정: next })} placeholder="Choose options" testId="equipment_baseline_view_filter_공정" />
              <MultiSelect label="분류" options={options(1)} value={requested.분류} onChange={(next) => setRequested({ ...requested, 분류: next })} placeholder="Choose options" testId="equipment_baseline_view_filter_분류" />
              <button
                type="button"
                className="capa-button"
                onClick={() => {
                  setApplied(requested)
                  close()
                }}
              >
                보기 적용
              </button>
            </div>
          )}
        </Popover>
      </div>
      {pendingDelete && pendingDelete.length ? (
        <div className="eqm-delete-row">
          <span className="capa-caption">기존 보유대수 {pendingDelete.length.toLocaleString()}행 지움</span>
          <Tipped text={DELETE_CONFIRM_HELP} className="eqm-tipwrap">
            <button
              type="button"
              className="capa-button capa-button-primary"
              onClick={() => {
                const drop = new Set(pendingDelete)
                setPendingDelete(null)
                // 지운 뒤에는 고른 줄이 풀린다.
                pickedKeys.current = new Set()
                void current(drop).then(apply)
              }}
            >
              <Icon name="delete_forever" /> 삭제 확정
            </button>
          </Tipped>
          <button type="button" className="capa-button" onClick={() => setPendingDelete(null)}>
            <Icon name="close" /> 취소
          </button>
        </div>
      ) : null}
      <div className="eqm-small-table" data-testid="equipment_baseline_table">
        <EditGrid
          store={table.store}
          sender={readOnly ? null : table.sender}
          readOnly={Boolean(readOnly)}
          label="기존 보유대수"
          visibleRows={visibleRows}
          local={{
            dynamic: !readOnly && !filtered,
            onAddRow: () => table.addRow(),
            onDeleteRows: (picked) => table.deleteRows(picked),
            csv: data.csv ? (shownCols) => table.csv(shownCols) : null,
            name: 'equipment_baseline_editor',
            fullscreen: true,
            // 표 꼴 작은 편집표 — 칸 폭 합이 넘치면 끝 칸을 줄여 그릇에 맞춘다(지금 glide — 비가동 일정 비고 칸 잰 값).
            shrink: true,
          }}
        />
      </div>
    </div>
  )
}
