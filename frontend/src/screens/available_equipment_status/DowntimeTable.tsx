// Purpose: 설비 마스터 탭 표 고르기 「비가동 일정」 — 지금 render_small_editor 의 비가동 갈래.
// 표 위 작업 줄 한 줄(「편집본에 적용」 · 「모두
// 선택」 · 「선택 ▾」(선택 해제 · 선택 행 삭제) · 오른쪽 끝 「표 보기 ▾」(거름 · 「보기 적용」)) → 삭제 확인 줄(「삭제 확정」 · 「취소」)
// → 편집표. 편집표는 지금 st.data_editor 꼴 — 편집 표 바닥의 로컬 편집 꾸러미(grid/model/local · EditGrid local): 맨 앞 「선택」 불 칸(고정 ·
// 저장되지 않음) · 설비명(고정 칸 — 흐린 글) · 비가동유형(선택지 판) · 시작일 · 종료일(YYYY-MM-DD) · 상세사유 · 비고, 줄 표지 칸 · 표 안
// 끝 줄(줄 더하기) · 고른 줄 지우기 · 표에 올리면 막대(줄 더하기 ↔ 고른 줄 지우기 · 칸 보이기 · CSV(그 표를 고치는 등급) · 찾기 · 전체 화면) ·
// 높이 상한은 창 바닥까지(ui/fitHeight). 칸 고침은 브라우저가 쥐고(적용 전 편집 — 탭 점), 「편집본에 적용」 이 표 통째로 서버 편집본에 넣는다(필수 칸을 비운 새
// 줄은 보내지 않음 — 지금 st.data_editor 와 같다). 「선택」 칸 값은 줄을 따라가 거름을 바꿔도 남고 「보기 적용」 이면 풀린다. 거름이 걸린
// 동안은 줄 더하기 · 지우기를 막는다(지금 num_rows fixed). 거름(요청 보기 · 적용 보기)은 화면 값이라 표 고르기를 다녀와도 남고, 「편집본에
// 적용」 · 표 밖에서 편집본이 바뀐 뒤(되돌리기 · 되살리기 · 넣기 · 다시 세움)에는 요청 보기가 적용 보기가 된다(지금 `_clear_editors` ·
// `_drop_changed_editors` 가 `{key}_applied_view` 를 걷고 다음 그림이 요청 보기를 세움 — 일괄 삭제는 걷지 않음). 열람 등급은 같은 표를
// 모든 칸을 잠근 채(작업 줄 · 「선택」 칸 없이 「표 보기 ▾」 만), 낡은 세션은 표 칸을 모두 잠근다(흐린 글 · 줄 수 고정 — 「선택」 칸만
// 고침). 알림은 모두 알림창 · Alarm.
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore, type MutableRefObject } from 'react'
import { ApiError } from '../../api/client.ts'
import type { AlertNote } from '../../api/types.ts'
import type { CellValue, Fmt } from '../../grid/core/format.ts'
import { LocalTable, type LocalColumn } from '../../grid/model/local.ts'
import { EditGrid } from '../../grid/view/EditGrid.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { readScreenValue, useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { Popover, StButton } from '../../ui/stlike/stlike.tsx'
import { filterChoices, viewButton, viewRows } from '../../ui/tableView.ts'
import { isDraftMoved, reopenedRefusal, SCREEN } from './api.ts'
import { MultiSelect } from './controls.tsx'
import {
  applyDowntime,
  deleteDowntime,
  readDowntime,
  staleTable,
  type DowntimePayload,
  type SentRow,
  type SideReply,
  type TableReply,
  type Unapplied,
} from './tables.ts'
import { TITLE } from './text.ts'
import './tables.css'

type Row = { index: number; at: number | null; cells: string[]; picked: boolean }
type Filters = Record<string, string[]>
/** 「표 보기」 거름 — 요청 보기(고르는 칸) · 적용 보기(표가 거르는 것) · 적용 보기를 세운 편집본 표지(편집본 번호#바뀜 횟수). 화면 값이라
 *  표 고르기를 다녀와도(이 부품이 내려가도) 남는다 — 지금 거름 칸 위젯 값 · `{key}_applied_view` 세션 칸(두 앱 장면 w12-avail-undo legs). */
type ViewState = { requested: Filters; applied: Filters; mark: string | null }
const VIEW_VALUE = 'master.downtimeView'
const EMPTY_VIEW: ViewState = { requested: {}, applied: {}, mark: null }

function readView(): ViewState {
  return readScreenValue<ViewState>(SCREEN, VIEW_VALUE, EMPTY_VIEW)
}

function patchView(patch: Partial<ViewState>): void {
  writeScreenValue(SCREEN, VIEW_VALUE, { ...readView(), ...patch })
}

/** 받은 표 하나의 편집표 — 줄 열쇠 → 받은 줄 자리(새 줄은 없음). */
type Held = { payload: DowntimePayload; table: LocalTable; origin: Map<string, number>; off: number }

const T = {
  apply: '편집본에 적용',
  matching: '모두 선택',
  selection: '선택',
  clear: '선택 해제',
  deleteSelected: '선택 행 삭제',
  viewApply: '보기 적용',
  confirm: '삭제 확정',
  cancel: '취소',
  all: '전체',
  failed: '서버에 닿지 않았습니다 — 잠시 뒤 다시 합니다.',
} as const
const FILTER_COLUMNS = ['설비명', '비가동유형'] as const
const KEY_COLUMNS = [0, 1, 2] as const

/** 업무 키(지금 `row_keys` — 앞뒤 공백을 뗀 글 · 날짜는 YYYY-MM-DD) 글자. */
function keyOf(cells: readonly string[]): string {
  return JSON.stringify(KEY_COLUMNS.map((index) => (cells[index] ?? '').trim()))
}

/** 칸 형식 — 지금 column_config(SelectboxColumn · DateColumn "YYYY-MM-DD" · TextColumn). */
function fmtOf(column: DowntimePayload['columns'][number]): Fmt {
  if (column.kind === 'choice') return { kind: 'pick', options: column.options ?? [] }
  if (column.kind === 'date') return { kind: 'date' }
  return { kind: 'text' }
}

/** 받은 표 → 편집표(「선택」 칸은 고칠 수 있는 등급만, 낡은 세션은 표 칸을 모두 잠근 흐린 글). `picked` 는 앞 표에서 고른 줄의 업무 키 —
 *  표를 다시 받아도(적용 · 다시 읽기) 고른 줄이 남는다(지금 선택은 업무 키로 세션에 남아 편집표를 다시 그려도 선다). */
function hold(payload: DowntimePayload, picked: ReadonlySet<string>): Held {
  const editable = payload.readOnly === null
  const columns: LocalColumn[] = payload.columns.map((column) => ({
    name: column.name,
    fmt: fmtOf(column),
    required: Boolean(column.required),
    locked: payload.stale,
    faded: Boolean(column.pinned) || payload.stale,
  }))
  const off = editable ? 1 : 0
  const table = new LocalTable({
    table: 'equipment_downtime',
    title: '비가동 일정',
    columns: editable ? [{ name: T.selection, fmt: { kind: 'bool' }, help: payload.texts.selectHelp }, ...columns] : columns,
    pinned: off + payload.columns.filter((column) => column.pinned).length,
    rows: payload.rows.map((cells) => [...(editable ? [picked.has(keyOf(cells)) ? 1 : 0] : []), ...cells.map((cell) => (cell === '' ? null : cell))]),
  })
  return { payload, table, origin: new Map(table.store.shell.keys.map((key, index) => [key, index])), off }
}

function cellText(value: CellValue | undefined): string {
  return value === null || value === undefined ? '' : String(value)
}

function matches(row: Row, filters: Filters, columns: readonly string[]): boolean {
  return Object.entries(filters).every(([name, chosen]) => {
    if (!chosen.length) return true
    const position = columns.indexOf(name)
    return chosen.includes((row.cells[position] ?? '').trim())
  })
}

function failText(error: unknown): string {
  return error instanceof ApiError ? (error.detail ?? T.failed) : T.failed
}

function tell(notes: readonly AlertNote[] | undefined): void {
  if (notes?.length) alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
}

function tellText(level: AlertNote['level'], code: string, text: string): void {
  tell([{ id: `${code}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`, code, kind: 'event', level, short: text, full: text }])
}

export function DowntimeTable(props: {
  draftId: string
  epoch: number
  onSide: (reply: SideReply) => void
  onDirty: (dirty: boolean) => void
  flushRef: MutableRefObject<(() => Unapplied | null) | null>
}) {
  const { draftId, epoch, onSide, onDirty, flushRef } = props
  const [payload, setPayload] = useState<DowntimePayload | null>(null)
  // 고른 줄의 업무 키 — 표가 새로 서도 「선택」 을 이어 준다(「삭제 확정」 · 「보기 적용」 · 「선택 해제」 만 푼다).
  const pickedKeys = useRef<ReadonlySet<string>>(new Set())
  // 받은 표마다 편집표가 새로 선다(읽기 · 적용 · 삭제 · 되돌리기 뒤).
  const held = useMemo(() => (payload ? hold(payload, pickedKeys.current) : null), [payload])
  const table = held?.table ?? null
  const version = useSyncExternalStore(
    (listener) => (table ? table.store.subscribe(listener) : () => {}),
    () => (table ? table.store.version() : 0),
  )
  const [viewState] = useScreenValue<ViewState>(SCREEN, VIEW_VALUE, EMPTY_VIEW)
  const { applied, requested } = viewState
  const setRequested = (next: Filters) => patchView({ requested: next })
  const [pending, setPending] = useState<string[][] | null>(null)
  const [busy, setBusy] = useState(false)
  // 적용 전 편집이 나온 표가 그 사이 바뀌어 거절된 횟수 — 오르면 표를 다시 읽는다(지금 앱은 그 표의 편집표를 버리고 다시 그린다).
  const [reloads, setReloads] = useState(0)
  // 마지막으로 읽은 (편집본 번호, 바뀜 횟수) — 표 밖(되돌리기 · 버리기 · 저장 · 넣기)에서 바뀌면 다시 읽는다. 숨겼다 다시
  // 보일 때(<Activity> 가 효과를 다시 돌림)는 같은 값이라 읽지 않는다 — 적용 전 편집이 탭을 다녀와도 남는다.
  const seen = useRef<string | null>(null)
  const alive = useRef(true)
  // 표의 지금 줄 — 받은 줄 자리(새 줄은 null) · 칸 글 · 「선택」.
  const rows = useMemo((): Row[] => {
    void version
    if (!held) return []
    const { table: current, origin, off } = held
    return current.values().map((line, index) => ({
      index,
      at: origin.get(current.store.shell.keys[index] ?? '') ?? null,
      cells: line.slice(off).map(cellText),
      picked: off > 0 && line[0] === 1,
    }))
    // 표 판(version)이 바뀌면 값을 다시 읽는다(값은 표 저장소에서 읽는다).
    // oxlint-disable-next-line react/memo-dependencies
  }, [held, version])
  useEffect(() => {
    pickedKeys.current = new Set(rows.filter((row) => row.picked).map((row) => keyOf(row.cells)))
  }, [rows])
  const pickRows = useCallback(
    (indexes: readonly number[], on: boolean) => {
      if (held && held.off > 0) held.table.write(indexes, 0, on ? 'true' : 'false')
    },
    [held],
  )
  // 호기 상세 「비가동 일정 표에서 고치기」 가 적은 설비명 거르기(화면 값 `master.downtimeFilter`) — 요청 보기 · 적용 보기를 그
  // 이름으로 세우고 한 번 쓰고 비운다(지금 `_on_goto` — 설비명 거르기 칸을 그 이름으로, 적용 보기는 거둬 요청 보기가 선다).
  const [gotoFilter, setGotoFilter] = useScreenValue<string[]>(SCREEN, 'master.downtimeFilter', [])
  useEffect(() => {
    if (!gotoFilter.length) return
    const next: Filters = { [FILTER_COLUMNS[0]]: gotoFilter }
    // 다른 칸(호기 상세)이 화면 값으로 보낸 한 번짜리 요청을 받는 자리다 — 받은 뒤 그 값을 비운다.
    patchView({ requested: next, applied: next, mark: `${draftId}#${epoch}` })
    pickRows(
      rows.filter((row) => row.picked).map((row) => row.index),
      false,
    )
    setGotoFilter([])
    // 고른 줄은 그 순간의 표 값으로 푼다(표 값이 바뀔 때마다 다시 돌지 않는다).
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [gotoFilter, setGotoFilter])

  const adopt = useCallback(
    (reply: TableReply) => {
      setPayload(reply.table)
      onSide(reply)
      tell(reply.notices)
    },
    [onSide],
  )

  useEffect(() => {
    alive.current = true
    const mark = `${draftId}#${epoch}#${reloads}`
    if (seen.current === mark) return
    readDowntime(draftId)
      .then((reply) => {
        if (!alive.current) return
        seen.current = mark
        // 표 밖에서 편집본이 바뀐 뒤 처음 읽은 표면(편집본 번호 · 바뀜 횟수가 적용 보기를 세운 때와 다름) 요청 보기가 적용 보기가 된다 —
        // 지금 `_drop_changed_editors` · `_clear_editors` 가 적용 보기를 걷음. 표 고르기만 다녀온 것은 그대로다(같은 표지).
        const viewMark = `${draftId}#${epoch}`
        const now = readView()
        if (now.mark === null) patchView({ mark: viewMark })
        else if (now.mark !== viewMark) patchView({ mark: viewMark, applied: now.requested })
        setPayload(reply.table)
        setPending(null)
      })
      .catch((error: unknown) => {
        // 옛 번호 답(편집본이 다른 저장본에서 다시 섬)은 알리지 않는다 — 설비 마스터가 다시 열고 이 표도 새 번호로 다시 읽는다.
        if (alive.current && !isDraftMoved(error)) tellText('error', 'FL-04', failText(error))
      })
    return () => {
      alive.current = false
    }
  }, [draftId, epoch, reloads])

  // 보낼 줄 — 필수 칸을 하나라도 비운 새 줄은 넣지 않는다(지금 편집표가 그 줄을 보내지 않는 것과 같다 — 단추 풍선이 미리 말한다).
  const kept = useMemo(() => {
    const required = (payload?.columns ?? []).map((column, index) => (column.required ? index : -1)).filter((index) => index >= 0)
    return rows.filter((row) => row.at !== null || required.every((index) => (row.cells[index] ?? '').trim()))
  }, [rows, payload])
  // 적용 전 편집 — 보낼 줄이 받은 표와 줄 수 · 자리 · 칸 글이 다르면(「선택」 칸만 고른 것은 아님). 보내지 않을 빈 필수 새 줄만 더한
  // 것은 편집이 아니다(지금 st.data_editor 는 그 줄을 서버에 보내지 않아 탭 점 · 떠나기 확인이 서지 않는다).
  const dirty = Boolean(
    payload &&
      (kept.length !== payload.rows.length || kept.some((row, index) => row.at !== index || row.cells.some((cell, column) => cell !== (payload.rows[index]?.[column] ?? '')))),
  )
  useEffect(() => onDirty(dirty), [dirty, onDirty])

  const columns = useMemo(() => payload?.columns.map((column) => column.name) ?? [], [payload])
  const sent = useCallback((): SentRow[] => kept.map((row) => ({ at: row.at, cells: row.cells })), [kept])
  // 「한 단계 되돌리기」 가 적용 전 편집을 먼저 넣을 때 쓴다(지금 defer_grid_undo · restore_bulk_deletion).
  useEffect(() => {
    flushRef.current = () => (dirty && payload ? { rows: sent(), version: payload.version } : null)
    return () => {
      flushRef.current = null
    }
  }, [dirty, sent, flushRef, payload])

  // 표지 · 잠김은 적용 보기가 읽어 온 표의 행을 줄였을 때만(모든 값을 고른 거름은 아님 — 지금 view_of). 줄이지 않는 거름이면
  // 모든 행(새로 더한 빈 행 포함)을 그대로 보인다 — 거름이 새 행을 숨기지 않게(지금 view_of 가 원본을 그대로 쓴다).
  const { filtered, visible } = useMemo(
    () => viewRows(rows, rows.filter((row) => row.at !== null), (row) => matches(row, applied, columns)),
    [rows, applied, columns],
  )
  const visibleRows = useMemo(() => (filtered ? Int32Array.from(visible.map((row) => row.index)) : null), [filtered, visible])
  const view = viewButton(filtered)

  if (!payload || !table) return <div className="eq-dt" data-testid="equipment_small_downtime" />
  const readOnly = payload.readOnly !== null
  const locked = readOnly || payload.stale
  const texts = payload.texts

  // 거절 — 표가 그 사이 바뀌었으면(stale_table) 알리고 다시 읽는다(적용 전 편집은 버린다), 나머지는 알림만.
  const refused = (error: unknown) => {
    // 남의 저장 뒤 첫 「편집본에 적용」 — 넣지 않았다는 지금 거절 글을 이 표 자리에(others-save (나)). 다시 연 편집본은 설비 마스터가 들인다.
    const reopened = reopenedRefusal(error)
    if (reopened) {
      tellText('error', 'FL-04', reopened)
      return
    }
    // 옛 번호 요청의 답(편집본이 다른 저장본에서 다시 섬)은 알리지 않는다 — 설비 마스터가 다시 열고 이 표도 새 번호로 다시 읽는다.
    if (isDraftMoved(error)) return
    if (staleTable(error)) {
      tellText('check', 'FL-04', failText(error))
      setPending(null)
      setReloads((count) => count + 1)
      return
    }
    tellText('error', 'FL-04', failText(error))
  }

  const apply = async () => {
    if (busy) return
    setBusy(true)
    try {
      // 열린 칸 편집 · 보내는 중인 고침이 표에 닿은 뒤 읽는다.
      await table.sender.settled()
      const reply = await applyDowntime(draftId, { rows: sent(), version: payload.version })
      // 「편집본에 적용」 은 적용 보기를 걷는다 — 다음 표는 요청 보기로 선다(지금 `_remember_edits` → `_clear_editors`).
      patchView({ applied: readView().requested, mark: `${draftId}#${epoch}` })
      adopt(reply)
    } catch (error) {
      refused(error)
    } finally {
      setBusy(false)
    }
  }

  const selectMatching = () =>
    pickRows(
      rows.filter((row) => matches(row, requested, columns) && KEY_COLUMNS.some((index) => (row.cells[index] ?? '').trim())).map((row) => row.index),
      true,
    )

  const askDelete = (close: () => void) => {
    close()
    const chosen = rows.filter((row) => row.picked).map((row) => row.cells)
    if (!chosen.length) {
      tellText('info', 'FL-02', texts.nothingChosen)
      return
    }
    setPending([...new Map(chosen.map((cells) => [keyOf(cells), KEY_COLUMNS.map((index) => (cells[index] ?? '').trim())])).values()])
  }

  const confirmDelete = async () => {
    if (!pending || busy) return
    setBusy(true)
    try {
      const reply = await deleteDowntime(draftId, pending, dirty ? { rows: sent(), version: payload.version } : null)
      setPending(null)
      // 지운 뒤에는 고른 줄이 풀린다(지금 _apply_bulk_actions — 삭제 확정).
      pickedKeys.current = new Set()
      adopt(reply)
    } catch (error) {
      refused(error)
    } finally {
      setBusy(false)
    }
  }

  const applyView = (close: () => void) => {
    patchView({ applied: readView().requested })
    // 보기를 바꾸면 고른 행이 풀린다(지금 `_apply_bulk_actions` — view_applied).
    pickRows(
      rows.filter((row) => row.picked).map((row) => row.index),
      false,
    )
    close()
  }

  const pendingCount = pending
    ? rows.filter((row) => pending.some((key) => JSON.stringify(key) === keyOf(row.cells))).length || pending.length
    : 0

  return (
    <div className="eq-dt" data-testid="equipment_small_downtime" data-key="equipment_small_downtime_editor_v1">
      <div className="eq-dt-actions eqm-small-actions" data-key="equipment_small_downtime_action_row_v1">
        {!readOnly ? (
          <>
            <StButton kind="primary" icon="check" help={texts.applyHelp} busy={busy} onClick={() => void apply()} name="equipment_downtime_apply_v1">
              {T.apply}
            </StButton>
            <StButton icon="checklist" help={texts.matchingHelp} onClick={selectMatching} name="equipment_downtime_select_matching_v1">
              {T.matching}
            </StButton>
            <Popover label={T.selection} icon="check_box" name="equipment_downtime_selection_menu_v1">
              {(close) => (
                <div className="eq-dt-menu">
                  <StButton
                    icon="deselect"
                    onClick={() =>
                      pickRows(
                        rows.filter((row) => row.picked).map((row) => row.index),
                        false,
                      )
                    }
                    name="equipment_downtime_select_clear_v1"
                  >
                    {T.clear}
                  </StButton>
                  <StButton
                    icon="delete"
                    disabled={payload.deleteLock !== null}
                    help={payload.deleteLock}
                    onClick={() => askDelete(close)}
                    name="equipment_downtime_delete_selected_v1"
                  >
                    {T.deleteSelected}
                  </StButton>
                </div>
              )}
            </Popover>
          </>
        ) : null}
        {/* 「표 보기 ▾」 는 작업 줄 끝(오른쪽 끝은 표 막대 자리 — 지금 toolbar_room_css · 두 앱 그림 before-wl-dt). */}
        <Popover label={view.label} icon={view.icon} help={view.help} name="equipment_downtime_view_view_popover">
          {(close) => (
            <div className="eq-dt-view">
              {FILTER_COLUMNS.map((name) => {
                const choices = filterChoices(payload.filters[name] ?? [], requested[name] ?? [])
                return choices ? (
                  <MultiSelect
                    key={name}
                    label={name}
                    options={choices.map((value) => ({ value, label: value }))}
                    value={requested[name] ?? []}
                    onChange={(value) => setRequested({ ...requested, [name]: value })}
                    placeholder={T.all}
                    testId={`equipment_downtime_view_filter_${name}`}
                  />
                ) : null
              })}
              <StButton onClick={() => applyView(close)} name="equipment_downtime_view_apply_v1">
                {T.viewApply}
              </StButton>
            </div>
          )}
        </Popover>
      </div>
      {pending && !readOnly ? (
        <div className="eq-dt-confirm" data-testid="equipment_downtime_confirm">
          <span className="capa-caption">{texts.deletionValue.replace('{count:,}', pendingCount.toLocaleString('en-US'))}</span>
          <StButton kind="primary" icon="delete_forever" help={texts.deleteHelp} busy={busy} onClick={() => void confirmDelete()} name="equipment_delete_confirm_v1">
            {T.confirm}
          </StButton>
          <StButton icon="close" onClick={() => setPending(null)} name="equipment_delete_cancel_v1">
            {T.cancel}
          </StButton>
        </div>
      ) : null}
      <div className="eq-dt-grid" data-testid="equipment_downtime_table">
        <EditGrid
          store={table.store}
          sender={readOnly ? null : table.sender}
          readOnly={readOnly}
          label="비가동 일정"
          visibleRows={visibleRows}
          // 높이 상한은 창 바닥까지(아래 틈 24 · 최소 360 — 보드 답 D3-FIT 줄 2), 줄이 적으면 내용 높이 그대로.
          fitHeight
          local={{
            dynamic: !locked && !filtered,
            onAddRow: () => table.addRow(),
            onDeleteRows: (picked) => table.deleteRows(picked),
            csv: payload.csv ? (shown) => table.csv(shown) : null,
            name: 'equipment_downtime_editor',
            fullscreen: true,
            // 표 꼴 작은 편집표 — 칸 폭 합이 넘치면 끝 칸을 줄여 그릇에 맞춘다(지금 glide — 비가동 일정 비고 칸 잰 값).
            shrink: true,
          }}
        />
      </div>
    </div>
  )
}
