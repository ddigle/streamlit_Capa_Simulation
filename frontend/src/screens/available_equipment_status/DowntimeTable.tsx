// Purpose: 설비 마스터 탭 표 고르기 「비가동 일정」 — 지금 render_small_editor 의 비가동 갈래.
// 표 위 작업 줄 한 줄(「편집본에 적용」 · 「모두
// 선택」 · 「선택 ▾」(선택 해제 · 선택 행 삭제) · 오른쪽 끝 「표 보기 ▾」(거름 · 「보기 적용」)) → 삭제 확인 줄(「삭제 확정」 · 「취소」)
// → 맨 앞 「선택」 칸이 붙은 편집표(설비명 고정 · 비가동유형 고르기 · 시작일 · 종료일 날짜 칸). 칸 고침은 브라우저가 쥐고(적용 전
// 편집 — 탭 점), 「편집본에 적용」 이 표 통째로 서버 편집본에 넣는다. 고르기는 업무 키(설비명 · 비가동유형 · 시작일)로 기억한다 —
// 거름을 바꿔도 남고 「보기 적용」 이면 풀린다. 거름이 걸린 동안은 줄 더하기 · 지우기를 막는다(지금 표 보기 규칙). 열람 등급은 같은
// 표를 모든 칸을 잠근 채(작업 줄 · 고르기 칸 없이 「표 보기 ▾」 만), 낡은 세션은 표 통째로 잠근다. 알림은 모두 알림창 · Alarm.
import { useCallback, useEffect, useMemo, useRef, useState, type MutableRefObject } from 'react'
import { ApiError } from '../../api/client.ts'
import type { AlertNote } from '../../api/types.ts'
import { EditMark } from '../../grid/view/LocalBar.tsx'
import { useGlideWidths, type GlideColumn } from '../../grid/view/glideWidth.ts'
import { alertsStore } from '../../state/alerts.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { Icon } from '../../ui/Icon.tsx'
import { Popover, StButton } from '../../ui/stlike/stlike.tsx'
import { filterChoices, viewButton, viewRows } from '../../ui/tableView.ts'
import { isDraftMoved, SCREEN } from './api.ts'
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

type Row = { id: number; at: number | null; cells: string[] }
type Filters = Record<string, string[]>

const T = {
  apply: '편집본에 적용',
  matching: '모두 선택',
  selection: '선택',
  clear: '선택 해제',
  deleteSelected: '선택 행 삭제',
  viewApply: '보기 적용',
  confirm: '삭제 확정',
  cancel: '취소',
  addRow: '행 추가',
  removeRow: '행 지우기',
  all: '전체',
  failed: '서버에 닿지 않았습니다 — 잠시 뒤 다시 합니다.',
  blank: '(빈칸)',
  // 날짜 칸은 지금 DateColumn 꼴(YYYY-MM-DD)로 적고 보인다 — 브라우저 날짜 칸은 그 언어 꼴로 보여 쓰지 않는다.
  datePlaceholder: 'YYYY-MM-DD',
} as const
const FILTER_COLUMNS = ['설비명', '비가동유형'] as const
// 줄 끝 휴지통 칸 폭(지금 glide 밖 칸 — 행 지우기 단추 자리).
const TRASH_W = 38
const KEY_COLUMNS = [0, 1, 2] as const

let nextId = 1
const newId = () => nextId++

/** 업무 키(지금 `row_keys` — 앞뒤 공백을 뗀 글 · 날짜는 YYYY-MM-DD) 글자. */
function keyOf(cells: readonly string[]): string {
  return JSON.stringify(KEY_COLUMNS.map((index) => (cells[index] ?? '').trim()))
}

function rowsOf(payload: DowntimePayload): Row[] {
  return payload.rows.map((cells, index) => ({ id: newId(), at: index, cells: [...cells] }))
}

function sameRows(rows: readonly Row[], payload: DowntimePayload | null): boolean {
  if (!payload) return true
  if (rows.length !== payload.rows.length) return false
  return rows.every((row, index) => row.at === index && row.cells.every((cell, column) => cell === (payload.rows[index]?.[column] ?? '')))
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
  const [rows, setRows] = useState<Row[]>([])
  const [selected, setSelected] = useState<ReadonlySet<string>>(() => new Set())
  const [applied, setApplied] = useState<Filters>({})
  const [requested, setRequested] = useState<Filters>({})
  const [pending, setPending] = useState<string[][] | null>(null)
  const [busy, setBusy] = useState(false)
  // 적용 전 편집이 나온 표가 그 사이 바뀌어 거절된 횟수 — 오르면 표를 다시 읽는다(지금 앱은 그 표의 편집표를 버리고 다시 그린다).
  const [reloads, setReloads] = useState(0)
  // 마지막으로 읽은 (편집본 번호, 바뀜 횟수) — 표 밖(되돌리기 · 버리기 · 저장 · 넣기)에서 바뀌면 다시 읽는다. 숨겼다 다시
  // 보일 때(<Activity> 가 효과를 다시 돌림)는 같은 값이라 읽지 않는다 — 적용 전 편집이 탭을 다녀와도 남는다.
  const seen = useRef<string | null>(null)
  const alive = useRef(true)
  // 호기 상세 「비가동 일정 표에서 고치기」 가 적은 설비명 거르기(화면 값 `master.downtimeFilter`) — 요청 보기 · 적용 보기를 그
  // 이름으로 세우고 한 번 쓰고 비운다(지금 `_on_goto` — 설비명 거르기 칸을 그 이름으로, 적용 보기는 거둬 요청 보기가 선다).
  const [gotoFilter, setGotoFilter] = useScreenValue<string[]>(SCREEN, 'master.downtimeFilter', [])
  useEffect(() => {
    if (!gotoFilter.length) return
    const next: Filters = { [FILTER_COLUMNS[0]]: gotoFilter }
    // 다른 칸(호기 상세)이 화면 값으로 보낸 한 번짜리 요청을 받는 자리다 — 받은 뒤 그 값을 비운다.
    // oxlint-disable-next-line react/set-state-in-effect
    setRequested(next)
    setApplied(next)
    setSelected(new Set())
    setGotoFilter([])
  }, [gotoFilter, setGotoFilter])

  const adopt = useCallback(
    (reply: TableReply) => {
      setPayload(reply.table)
      setRows(rowsOf(reply.table))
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
        setPayload(reply.table)
        setRows(rowsOf(reply.table))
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

  const dirty = !sameRows(rows, payload)
  useEffect(() => onDirty(dirty), [dirty, onDirty])

  const columns = useMemo(() => payload?.columns.map((column) => column.name) ?? [], [payload])
  const sent = useCallback((): SentRow[] => {
    const required = (payload?.columns ?? []).map((column, index) => (column.required ? index : -1)).filter((index) => index >= 0)
    // 필수 칸을 하나라도 비운 새 줄은 넣지 않는다(지금 편집표가 그 줄을 보내지 않는 것과 같다 — 단추 풍선이 미리 말한다).
    return rows
      .filter((row) => row.at !== null || required.every((index) => (row.cells[index] ?? '').trim()))
      .map((row) => ({ at: row.at, cells: row.cells }))
  }, [rows, payload])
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
  const view = viewButton(filtered)
  // 칸 폭 — 지금 glide 자동 폭(머리 글 + 편집 표지 · 보이는 줄 글) + 남는 폭 고루(width="stretch"). 「선택」 은 불 칸(글 없음), 줄 끝
  // 휴지통 칸(glide 밖)은 고정 폭.
  const scroll = useRef<HTMLDivElement>(null)
  const glideColumns = useMemo((): GlideColumn[] => {
    if (!payload) return []
    const shut = payload.readOnly !== null || payload.stale
    const out: GlideColumn[] = []
    // 「선택」 은 고정 칸(지금 CheckboxColumn pinned) — 남는 폭을 받지 않는다.
    if (payload.readOnly === null) out.push({ label: T.selection, texts: [], icon: !shut, pinned: true })
    payload.columns.forEach((column, index) => out.push({ label: column.name, texts: visible.map((row) => row.cells[index] ?? ''), icon: !shut, pinned: Boolean(column.pinned) }))
    if (!shut && !filtered) out.push({ label: '', texts: [], icon: false, fixed: TRASH_W })
    return out
  }, [payload, visible, filtered])
  const widths = useGlideWidths(scroll, glideColumns)

  if (!payload) return <div className="eq-dt" data-testid="equipment_small_downtime" />
  const readOnly = payload.readOnly !== null
  const locked = readOnly || payload.stale
  const growable = !locked && !filtered
  const texts = payload.texts

  // 거절 — 표가 그 사이 바뀌었으면(stale_table) 알리고 다시 읽는다(적용 전 편집은 버린다), 나머지는 알림만.
  const refused = (error: unknown) => {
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
      const reply = await applyDowntime(draftId, { rows: sent(), version: payload.version })
      adopt(reply)
    } catch (error) {
      refused(error)
    } finally {
      setBusy(false)
    }
  }

  const selectMatching = () => {
    const next = new Set(selected)
    for (const row of rows) if (matches(row, requested, columns) && KEY_COLUMNS.some((index) => (row.cells[index] ?? '').trim())) next.add(keyOf(row.cells))
    setSelected(next)
  }

  const askDelete = (close: () => void) => {
    close()
    const chosen = rows.map((row) => row.cells).filter((cells) => selected.has(keyOf(cells)))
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
      setSelected(new Set())
      adopt(reply)
    } catch (error) {
      refused(error)
    } finally {
      setBusy(false)
    }
  }

  const applyView = (close: () => void) => {
    setApplied(requested)
    // 보기를 바꾸면 고른 행이 풀린다(지금 `_apply_bulk_actions` — view_applied).
    setSelected(new Set())
    close()
  }

  const update = (id: number, column: number, value: string) => {
    setRows((current) => current.map((row) => (row.id === id ? { ...row, cells: row.cells.map((cell, index) => (index === column ? value : cell)) } : row)))
  }
  const pendingCount = pending
    ? rows.filter((row) => pending.some((key) => JSON.stringify(key) === keyOf(row.cells))).length || pending.length
    : 0

  return (
    <div className="eq-dt" data-testid="equipment_small_downtime" data-key="equipment_small_downtime_editor_v1">
      <div className="eq-dt-actions" data-key="equipment_small_downtime_action_row_v1">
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
                  <StButton icon="deselect" onClick={() => setSelected(new Set())} name="equipment_downtime_select_clear_v1">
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
        <span className="eq-dt-spacer" />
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
      <div className="eq-dt-scroll" ref={scroll}>
        <table className="eq-dt-table eq-glide-table" data-testid="equipment_downtime_table" aria-label="비가동 일정" style={{ width: widths.reduce((sum, width) => sum + width, 0) || undefined }}>
          <colgroup>
            {widths.map((width, index) => (
              <col key={index} style={{ width }} />
            ))}
          </colgroup>
          <thead>
            <tr>
              {!readOnly ? (
                <th scope="col" className="eq-dt-pick" title={texts.selectHelp}>
                  {locked ? null : <EditMark />}
                  {T.selection}
                </th>
              ) : null}
              {payload.columns.map((column) => (
                <th key={column.name} scope="col" data-pinned={column.pinned || undefined} data-required={column.required || undefined}>
                  {locked ? null : <EditMark />}
                  {column.name}
                </th>
              ))}
              {growable ? <th scope="col" aria-label={T.removeRow} /> : null}
            </tr>
          </thead>
          <tbody>
            {visible.map((row) => {
              const key = keyOf(row.cells)
              return (
                <tr key={row.id} data-new={row.at === null || undefined}>
                  {!readOnly ? (
                    <td className="eq-dt-pick">
                      <input
                        type="checkbox"
                        aria-label={`${T.selection} ${row.cells[0] ?? ''}`}
                        checked={selected.has(key)}
                        onChange={(event) => {
                          const next = new Set(selected)
                          if (event.currentTarget.checked) next.add(key)
                          else next.delete(key)
                          setSelected(next)
                        }}
                      />
                    </td>
                  ) : null}
                  {payload.columns.map((column, index) => {
                    const value = row.cells[index] ?? ''
                    const label = `${column.name} ${row.cells[0] ?? ''}`
                    if (locked) {
                      return (
                        <td key={column.name} data-pinned={column.pinned || undefined} data-locked>
                          {value}
                        </td>
                      )
                    }
                    return (
                      <td key={column.name} data-pinned={column.pinned || undefined}>
                        {column.kind === 'choice' ? (
                          <select aria-label={label} value={value} onChange={(event) => update(row.id, index, event.currentTarget.value)}>
                            {value === '' ? <option value="">{T.blank}</option> : null}
                            {[...new Set([...(column.options ?? []), ...(value ? [value] : [])])].map((option) => (
                              <option key={option} value={option}>
                                {option}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <input
                            aria-label={label}
                            placeholder={column.kind === 'date' ? T.datePlaceholder : undefined}
                            inputMode={column.kind === 'date' ? 'numeric' : undefined}
                            value={value}
                            onChange={(event) => update(row.id, index, event.currentTarget.value)}
                          />
                        )}
                      </td>
                    )
                  })}
                  {growable ? (
                    <td>
                      <button
                        type="button"
                        className="eq-icon-button"
                        aria-label={`${T.removeRow} ${row.cells[0] ?? ''}`}
                        onClick={() => setRows((current) => current.filter((item) => item.id !== row.id))}
                      >
                        <Icon name="delete" />
                      </button>
                    </td>
                  ) : null}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {growable ? (
        <button
          type="button"
          className="capa-button eq-add-row"
          onClick={() => setRows((current) => [...current, { id: newId(), at: null, cells: payload.columns.map(() => '') }])}
          data-testid="equipment_downtime_add_row"
        >
          <Icon name="add" /> {T.addRow}
        </button>
      ) : null}
    </div>
  )
}
