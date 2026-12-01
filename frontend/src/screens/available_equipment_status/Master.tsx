// 설비 마스터 탭 — 지금 equipment_master_tab 의 꼴: 맨 위 줄(표 고르기 · 설비 시나리오 알약 · 저장 전 변경 수) → 테두리 하나 안 두 칸
// (왼쪽: 불러오기 줄 + 39칸 표 / 오른쪽: 저장 전 변경 + 저장 구획). 편집본은 서버가 번호 뒤에 들고(결정 7 — /equipment/drafts),
// 칸 고침 · 붙여넣기 · 되돌리기는 지금 op 낱말 그대로 보내 바뀐 줄만 받는다. 칸 잠금 · 바뀐 칸 · 오류 · 경고 표지와 칸 정의
// (고르기 칸 선택지 · 머리 풍선)는 서버 표 모양(grid_data) 그대로다. 기존 보유대수 · 비가동 일정 작은 편집표 · 호기 상세 · 새 호기
// · 저장 이력 · 엑셀/CSV 팝업은 다음 판(open_points).
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent, type UIEvent } from 'react'
import { ApiError } from '../../api/client.ts'
import { parseClipboard } from '../../grid/core/clip.ts'
import { alertsStore } from '../../state/alerts.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { Icon } from '../../ui/Icon.tsx'
import { SCREEN, send, type ViewData } from './api.ts'
import { MultiSelect, Segmented } from './controls.tsx'
import { TITLE } from './text.ts'
import { invalidateSharedData } from '../../api/queries.ts'

export type MasterColumn = {
  name: string
  kind: string
  scope: string
  width: string
  help: string
  options?: string[]
  blank?: boolean
  optionsBy?: Record<string, Record<string, string[]>>
}

export type MasterRow = {
  id: string
  values: string[]
  tag?: string
  changed?: Record<string, string>
  errors?: Record<string, string>
  warns?: Record<string, string>
  locks?: string[]
  alert?: string
}

type GridPayload = {
  base: string
  columns: MasterColumn[]
  colSets: [string, string, string, number[]][]
  lockSets: Record<string, number[]>
  lockReasons: Record<string, string>
  rows: MasterRow[]
  counts: { loaded: number; total: number; limit: number }
  newRowsLocked: boolean
  deleteLock: string | null
  scenario: { name: string; official: boolean }
  limits?: { pasteCells?: number; outboxCells?: number }
}

type LoaderPayload = { names: string[]; processes: [string, number][]; total: number; loadedCount: number; limit: number }

type ChangesPayload = {
  counts: { cells: number; new: number; deleted: number; errors: number }
  errors: (string | null)[][]
  moreErrors: number
  units: { id: string; name: string; tag?: string; lines: string[][] }[]
  moreLines: number
  others: string
}

type Summary = { cells: number; new: number; deleted: number; errors: number; total: number; undo: number; overlay: number }

type DraftPayload = {
  editable?: boolean
  draft_id: string
  rev: number
  base: string
  session: Record<string, unknown>
  grid: GridPayload
  loader: LoaderPayload
  changes: ChangesPayload
  summary: Summary
  notice: string | null
}

type OpsReply = {
  rev: number
  base: string
  rows: MasterRow[]
  gone: string[]
  order: string[]
  moved: Record<string, string>
  toast: string | null
  summary: Summary
  changes: ChangesPayload
  loader: LoaderPayload | null
}

type Flash = { kind: 'success' | 'info' | 'warning' | 'error'; text: string }

const ROW_PX = 30
const VIEW_ROWS = 16
const WIDTHS: Record<string, number> = { short: 92, text: 140, name: 150, date: 104, long: 220, number: 90 }
const TABLES = ['설비 마스터', '기존 보유대수', '비가동 일정'] as const
const T = {
  table: '표',
  load: '불러오기',
  loadAll: '전체 불러오기',
  clear: '목록 비우기',
  names: '설비명',
  namesPlaceholder: '설비명 — 쉼표 · 줄바꿈으로 여럿',
  process: '공정소분류',
  processPlaceholder: '공정소분류로 불러오기',
  loaded: (loaded: number, total: number) => `불러온 호기 ${loaded.toLocaleString()}대 / 전체 ${total.toLocaleString()}대`,
  empty: '불러온 호기가 없습니다 — 위 불러오기 줄에서 설비명 · 공정소분류로 불러옵니다.',
  colSet: '칸 묶음',
  changes: '저장 전 변경',
  counts: (c: ChangesPayload['counts']) => `고친 칸 ${c.cells} · 새 호기 ${c.new} · 지울 호기 ${c.deleted} · 고칠 것 ${c.errors}`,
  fix: '저장하기 전에 고칠 것',
  noChange: '저장하지 않은 변경이 없습니다.',
  note: '변경 메모',
  savedBy: '저장자(선택)',
  undo: '한 단계 되돌리기',
  undoHelp: '마지막 고침 하나를 되돌립니다. 되돌릴 것이 없으면 알림창이 알립니다.',
  discard: '모두 버리기',
  discardConfirm: '저장하지 않은 설비 편집을 모두 버립니다. 버릴까요?',
  save: '리비전 저장',
  saveHelp:
    '올라와 있는 설비 시나리오에 저장합니다 — 공통 칸은 공통 대장, 일정·시나리오 메모·비가동은 이 설비 시나리오로, 바뀐 쪽만 새 리비전이 됩니다.',
  nothing: '저장할 변경이 없습니다.',
  failed: '서버에 닿지 않았습니다 — 잠시 뒤 다시 합니다.',
  pending: '다음 판에서 옮깁니다 — 연결 대기',
  pasteLimit: (limit: number) => `한 번에 붙일 수 있는 칸은 ${limit.toLocaleString()}칸입니다 — 나눠 붙여넣으세요.`,
} as const

function lockOf(row: MasterRow, col: number, grid: GridPayload): string | null {
  if (row.tag === 'deleted') return 'deleted'
  for (const kind of row.locks ?? []) if (grid.lockSets[kind]?.includes(col)) return kind
  return null
}

function scenarioLabel(session: Record<string, unknown>): string {
  const name = String(session.scenario_name ?? '')
  const release = session.release_no
  const revision = session.revision_no
  const parts = [name]
  if (session.official_pair && release) parts.push(`공식 v${String(release)}`)
  if (revision) parts.push(`r${String(revision)}`)
  return parts.filter(Boolean).join(' · ')
}

export function Master(props: { data: ViewData | undefined; onDirty: (dirty: boolean) => void }) {
  const { onDirty } = props
  const queryClient = useQueryClient()
  const [draft, setDraft] = useState<DraftPayload | null>(null)
  const [rows, setRows] = useState<MasterRow[]>([])
  const [changes, setChanges] = useState<ChangesPayload | null>(null)
  const [summary, setSummary] = useState<Summary | null>(null)
  const [loader, setLoader] = useState<LoaderPayload | null>(null)
  const [flash, setFlash] = useState<Flash | null>(null)
  const [toast, setToast] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState('')
  const [savedBy, setSavedBy] = useState('')
  const [names, setNames] = useState('')
  const [processes, setProcesses] = useState<string[]>([])
  const [colSet, setColSet] = useScreenValue<string>(SCREEN, 'master.colSet', '')
  const [table, setTable] = useScreenValue<string>(SCREEN, 'master.table', TABLES[0])
  const queue = useRef<Promise<unknown>>(Promise.resolve())

  const adopt = useCallback((payload: DraftPayload) => {
    setDraft(payload)
    setRows(payload.grid.rows)
    setChanges(payload.changes)
    setSummary(payload.summary)
    setLoader(payload.loader)
    if (payload.notice) {
      alertsStore
        .getState()
        .ingest([{ code: 'EQ-05', kind: 'event', level: 'check', short: payload.notice, full: payload.notice }], { title: TITLE, href: SCREEN })
    }
  }, [])

  useEffect(() => {
    let alive = true
    send<DraftPayload>('POST', '/equipment/drafts')
      .then((payload) => {
        if (alive) adopt(payload)
      })
      .catch((error: unknown) => {
        if (alive) setFlash({ kind: 'error', text: error instanceof ApiError ? (error.detail ?? T.failed) : T.failed })
      })
    return () => {
      alive = false
    }
  }, [adopt])

  useEffect(() => onDirty(Boolean(summary && (summary.total || summary.overlay))), [summary, onDirty])

  // op 는 한 줄로 차례차례 보낸다(답이 오면 다음 — 서버가 정본, 바뀐 줄만 받아 덮는다).
  const sendOps = useCallback(
    (ops: Record<string, unknown>[]) => {
      if (!draft) return
      const run = queue.current.then(async () => {
        try {
          const reply = await send<OpsReply>('POST', `/equipment/drafts/${draft.draft_id}/ops`, { ops: ops.map((op) => ({ ...op, base: draft.base })) })
          setRows((current) => {
            const byId = new Map(current.map((row) => [row.id, row]))
            for (const [from, to] of Object.entries(reply.moved)) {
              const row = byId.get(from)
              if (row) byId.set(to, { ...row, id: to })
            }
            for (const row of reply.rows) byId.set(row.id, row)
            return reply.order.map((id) => byId.get(id)).filter((row): row is MasterRow => Boolean(row))
          })
          setChanges(reply.changes)
          setSummary(reply.summary)
          if (reply.loader) setLoader(reply.loader)
          setToast(reply.toast)
        } catch (error) {
          setFlash({ kind: 'error', text: error instanceof ApiError ? (error.detail ?? T.failed) : T.failed })
        }
      })
      queue.current = run
      return run
    },
    [draft],
  )

  const load = useCallback(
    async (body: Record<string, unknown>) => {
      if (!draft) return
      try {
        const payload = await send<DraftPayload & { loaded_result?: { added: number; already: number; cut: number } }>(
          'POST',
          `/equipment/drafts/${draft.draft_id}/load`,
          body,
        )
        adopt(payload)
      } catch (error) {
        setFlash({ kind: 'error', text: error instanceof ApiError ? (error.detail ?? T.failed) : T.failed })
      }
    },
    [draft, adopt],
  )

  const discard = useCallback(async () => {
    if (!draft || !window.confirm(T.discardConfirm)) return
    await queue.current
    try {
      adopt(await send<DraftPayload>('POST', `/equipment/drafts/${draft.draft_id}/discard`))
      setFlash(null)
    } catch (error) {
      setFlash({ kind: 'error', text: error instanceof ApiError ? (error.detail ?? T.failed) : T.failed })
    }
  }, [draft, adopt])

  const save = useCallback(async () => {
    if (!draft || busy) return
    setBusy(true)
    await queue.current
    try {
      const answer = await send<{ saved: boolean; message: string; draft?: DraftPayload }>('POST', `/equipment/drafts/${draft.draft_id}/save`, {
        note,
        saved_by: savedBy,
      })
      setFlash({ kind: answer.saved ? 'success' : 'info', text: answer.message })
      if (answer.saved && answer.draft) {
        adopt(answer.draft)
        setNote('')
        // 설비 저장본은 Space · 공정 Capa 상세 · 제약 시뮬레이션 · 필요 단축도 읽는다 — 모두 다시 받게.
        await invalidateSharedData(queryClient)
      }
    } catch (error) {
      setFlash({ kind: 'warning', text: error instanceof ApiError ? (error.detail ?? T.failed) : T.failed })
    } finally {
      setBusy(false)
    }
  }, [draft, busy, note, savedBy, adopt, queryClient])

  const grid = draft?.grid ?? null
  const shown = useMemo(() => {
    if (!grid) return [] as number[]
    const picked = grid.colSets.find((item) => item[0] === colSet)
    return picked ? picked[3] : grid.columns.map((_column, index) => index)
  }, [grid, colSet])
  const processChoices = useMemo(() => (loader?.processes ?? []).map(([name, count]) => ({ value: name, label: `${name} (${count})` })), [loader])
  const total = summary?.total ?? 0

  return (
    <div className="eq-master" data-testid="equipment-master">
      <div className="eq-row eq-master-head">
        <Segmented options={TABLES} value={table} onChange={setTable} label={T.table} disabled={new Set(TABLES.slice(1))} testId="equipment_master_table_v1" />
        {draft ? <span className="eq-pill">{scenarioLabel(draft.session)}</span> : null}
        <span className="eq-head-count" data-testid="equipment_master_change_count">
          {T.changes} {total}
        </span>
      </div>
      {table !== TABLES[0] ? (
        <div className="eq-wait">{T.pending}</div>
      ) : (
        <div className="eq-master-body">
          <div className="eq-master-left">
            <div className="eq-loader" data-testid="equipment_grid_loader">
              <MultiSelect label={T.process} options={processChoices} value={processes} onChange={setProcesses} placeholder={T.processPlaceholder} testId="equipment_loader_processes" />
              <label className="eq-input eq-input-wide">
                <span className="eq-field-label">{T.names}</span>
                <input value={names} placeholder={T.namesPlaceholder} onChange={(event) => setNames(event.currentTarget.value)} data-testid="equipment_loader_names" />
              </label>
              <button
                type="button"
                className="capa-button capa-button-primary"
                disabled={!draft}
                onClick={() => void load({ names: names.split(/[\n,]+/).map((name) => name.trim()).filter(Boolean), processes })}
                data-testid="equipment_loader_load"
              >
                <Icon name="download" /> {T.load}
              </button>
              <button type="button" className="capa-button" disabled={!draft} onClick={() => void load({ all: true })} data-testid="equipment_loader_all">
                {T.loadAll}
              </button>
              <button type="button" className="capa-button" disabled={!draft || !rows.length} onClick={() => void load({ clear: true })} data-testid="equipment_loader_clear">
                {T.clear}
              </button>
              {grid ? <span className="capa-caption">{T.loaded(rows.length, grid.counts.total)}</span> : null}
            </div>
            {toast ? (
              <output className="eq-flash" data-kind="info">
                {toast}
              </output>
            ) : null}
            {grid ? (
              <>
                <div className="eq-row">
                  <label className="eq-inline">
                    <span className="eq-field-label">{T.colSet}</span>
                    <select className="eq-select" value={colSet} onChange={(event) => setColSet(event.currentTarget.value)} data-testid="equipment_master_colset">
                      <option value="">39칸 전체</option>
                      {grid.colSets.map(([key, label, tip]) => (
                        <option key={key} value={key} title={tip}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
                {rows.length ? (
                  <MasterGrid
                    grid={grid}
                    rows={rows}
                    columns={shown}
                    onOps={sendOps}
                    readOnly={draft?.editable === false}
                    onRefuse={(text) => setFlash({ kind: 'warning', text })}
                  />
                ) : (
                  <p className="capa-caption">{T.empty}</p>
                )}
              </>
            ) : null}
          </div>
          <aside className="eq-master-side" data-testid="equipment_master_side">
            <h4 className="eq-heading">
              <Icon name="pending_actions" /> <span>{T.changes}</span>
            </h4>
            {changes ? (
              <>
                <p className="capa-caption" data-testid="equipment_master_change_counts">
                  {T.counts(changes.counts)}
                </p>
                {changes.errors.length ? (
                  <div className="eq-fix">
                    <strong>{T.fix}</strong>
                    <ul>
                      {changes.errors.map((item, index) => (
                        <li key={index}>{item.filter(Boolean).join(' · ')}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}
                {changes.units.length ? (
                  <ul className="eq-changes">
                    {changes.units.map((unit) => (
                      <li key={unit.id}>
                        <strong>{unit.name}</strong>
                        {unit.tag ? <span className="eq-tag">{unit.tag === 'new' ? '새 호기' : unit.tag === 'deleted' ? '지울 호기' : unit.tag}</span> : null}
                        {unit.lines.map(([column, , before, after], index) => (
                          <div key={index} className="eq-change-line">
                            {column}: <s>{before || '(빈칸)'}</s> → {after || '(빈칸)'}
                          </div>
                        ))}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="capa-caption">{T.noChange}</p>
                )}
                {changes.others ? <p className="capa-caption">{changes.others}</p> : null}
              </>
            ) : null}
            <div className="eq-save-section" data-key="equipment_master_save_section">
              <label className="eq-input">
                <span className="eq-field-label">{T.note}</span>
                <input value={note} onChange={(event) => setNote(event.currentTarget.value)} data-testid="equipment_master_note" />
              </label>
              <label className="eq-input">
                <span className="eq-field-label">{T.savedBy}</span>
                <input value={savedBy} onChange={(event) => setSavedBy(event.currentTarget.value)} data-testid="equipment_master_saved_by" />
              </label>
              <div className="eq-save-row">
                <button type="button" className="capa-button" title={T.undoHelp} disabled={!draft} onClick={() => void sendOps([{ op: 'undo' }])} data-testid="equipment_master_undo_v1">
                  <Icon name="undo" /> {T.undo}
                </button>
                {total ? (
                  <button type="button" className="capa-button" onClick={() => void discard()} data-testid="equipment_master_discard">
                    {T.discard}
                  </button>
                ) : null}
                <button
                  type="button"
                  className="capa-button capa-button-primary"
                  title={total ? T.saveHelp : `${T.nothing} ${T.saveHelp}`}
                  disabled={!draft || busy || !total}
                  onClick={() => void save()}
                  data-testid="equipment_master_save"
                >
                  <Icon name="save" /> {T.save}
                </button>
              </div>
              {flash ? (
                <output className="eq-flash" data-kind={flash.kind} data-testid="equipment_master_flash">
                  {flash.text}
                </output>
              ) : null}
            </div>
          </aside>
        </div>
      )}
    </div>
  )
}

/** 편집 칸이 서면 초점을 준다(autoFocus 대신 — 칸을 열 때만). */
function focusOnMount(element: HTMLInputElement | HTMLSelectElement | null): void {
  element?.focus()
}

/** 39칸 표 — 줄 가상 스크롤(줄 높이 고정) · 설비명 칸 고정 · 칸 고르기 · Enter/두 번 눌러 편집 · 붙여넣기 · Ctrl+Z. */
function MasterGrid(props: {
  grid: GridPayload
  rows: MasterRow[]
  columns: number[]
  onOps: (ops: Record<string, unknown>[]) => unknown
  readOnly: boolean
  onRefuse: (text: string) => void
}) {
  const { grid, rows, columns, onOps, readOnly, onRefuse } = props
  const [scroll, setScroll] = useState(0)
  const [cursor, setCursor] = useState<{ r: number; c: number }>({ r: 0, c: 0 })
  const [editing, setEditing] = useState<string | null>(null)
  const body = useRef<HTMLDivElement>(null)
  const start = Math.max(0, Math.floor(scroll / ROW_PX) - 4)
  const end = Math.min(rows.length, start + VIEW_ROWS + 8)
  const width = (col: number) => WIDTHS[grid.columns[col]?.width ?? 'text'] ?? 120
  const nameCol = grid.columns.findIndex((column) => column.kind === 'name')
  const buildingCol = grid.columns.findIndex((column) => column.name === '동')
  // 잠긴 칸 — 열람 등급은 모든 칸이 잠긴다(지금 화면 열람 모습).
  const locked = (row: MasterRow, col: number) => (readOnly ? 'grade' : lockOf(row, col, grid))
  // 고르기 칸 선택지 — 층은 그 줄의 동으로 좁힌다(optionsBy — 지금 grid.js choiceOptions).
  const choices = (row: MasterRow, column: MasterColumn | undefined): string[] => {
    const by = column?.optionsBy?.['동']
    const building = buildingCol >= 0 ? (row.values[buildingCol] ?? '') : ''
    return (by && building && by[building]) || column?.options || []
  }

  const commit = (row: MasterRow, col: number, text: string) => {
    setEditing(null)
    if ((row.values[col] ?? '') === text) return
    onOps([{ op: 'cell', id: row.id, col: grid.columns[col]?.name, text }])
  }

  const onKey = (event: KeyboardEvent<HTMLDivElement>) => {
    if (editing !== null) return
    const visible = columns.indexOf(cursor.c)
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'z') {
      event.preventDefault()
      onOps([{ op: 'undo' }])
      return
    }
    const moves: Record<string, [number, number]> = { ArrowDown: [1, 0], ArrowUp: [-1, 0], ArrowRight: [0, 1], ArrowLeft: [0, -1], Tab: [0, 1] }
    const step = moves[event.key]
    if (step) {
      event.preventDefault()
      const r = Math.min(Math.max(cursor.r + step[0], 0), rows.length - 1)
      const nextVisible = Math.min(Math.max(visible + step[1], 0), columns.length - 1)
      setCursor({ r, c: columns[nextVisible] ?? cursor.c })
      const element = body.current
      if (element) {
        const top = r * ROW_PX
        if (top < element.scrollTop) element.scrollTop = top
        if (top + ROW_PX > element.scrollTop + VIEW_ROWS * ROW_PX) element.scrollTop = top - (VIEW_ROWS - 1) * ROW_PX
      }
      return
    }
    const row = rows[cursor.r]
    if (!row) return
    if (event.key === 'Enter' || event.key === 'F2') {
      event.preventDefault()
      if (!locked(row, cursor.c)) setEditing(`${row.id}:${cursor.c}`)
      return
    }
    if (event.key === 'Delete' || event.key === 'Backspace') {
      event.preventDefault()
      if (!locked(row, cursor.c)) commit(row, cursor.c, '')
    }
  }

  const onPaste = (event: React.ClipboardEvent<HTMLDivElement>) => {
    if (editing !== null || readOnly) return
    const matrix = parseClipboard(event.clipboardData.getData('text/plain'))
    if (!matrix.length) return
    event.preventDefault()
    const limit = grid.limits?.pasteCells ?? 5000
    const cells = matrix.reduce((sum, line) => sum + line.length, 0)
    if (cells > limit) {
      onRefuse(T.pasteLimit(limit))
      return
    }
    const at = columns.indexOf(cursor.c)
    const cols = columns.slice(at, at + (matrix[0]?.length ?? 0)).map((col) => grid.columns[col]?.name ?? '')
    const ids = rows.slice(cursor.r, cursor.r + matrix.length).map((row) => row.id)
    onOps([{ op: 'paste', ids, cols, rows: matrix.slice(0, ids.length).map((line) => line.slice(0, cols.length)) }])
  }

  return (
    <div
      className="eq-grid"
      role="grid"
      aria-label="설비 마스터"
      aria-rowcount={rows.length}
      tabIndex={0}
      onKeyDown={onKey}
      onPaste={onPaste}
      data-testid="equipment_grid_table"
    >
      <div className="eq-grid-scroll" ref={body} style={{ maxHeight: VIEW_ROWS * ROW_PX + 34 }} onScroll={(event: UIEvent<HTMLDivElement>) => setScroll(event.currentTarget.scrollTop)}>
        <table className="eq-grid-table">
          <thead>
            <tr>
              {columns.map((col) => (
                <th key={col} title={grid.columns[col]?.help} style={{ minWidth: width(col) }} data-sticky={col === nameCol || undefined} data-scope={grid.columns[col]?.scope}>
                  {grid.columns[col]?.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {start > 0 ? (
              <tr style={{ height: start * ROW_PX }} aria-hidden="true">
                {/* oxlint-disable-next-line jsx-a11y/control-has-associated-label -- 가상 스크롤 자리 메움 줄(보이지 않음) */}
                <td colSpan={columns.length} />
              </tr>
            ) : null}
            {rows.slice(start, end).map((row, offset) => {
              const r = start + offset
              return (
                <tr key={row.id} data-tag={row.tag} data-row={row.id}>
                  {columns.map((col) => {
                    const key = String(col)
                    const lock = locked(row, col)
                    const error = row.errors?.[key]
                    const warn = row.warns?.[key]
                    const changed = row.changed?.[key]
                    const active = cursor.r === r && cursor.c === col
                    const id = `${row.id}:${col}`
                    const column = grid.columns[col]
                    const title = error ?? warn ?? (lock ? (grid.lockReasons[lock] ?? undefined) : changed !== undefined ? `저장본: ${changed || '(빈칸)'}` : undefined)
                    return (
                      <td
                        key={col}
                        aria-selected={active}
                        data-locked={lock || undefined}
                        data-error={error ? true : undefined}
                        data-warn={warn ? true : undefined}
                        data-changed={changed !== undefined || undefined}
                        data-sticky={col === nameCol || undefined}
                        title={title}
                        onMouseDown={() => setCursor({ r, c: col })}
                        onDoubleClick={() => (!lock ? setEditing(id) : undefined)}
                      >
                        {editing === id ? (
                          column?.kind === 'choice' ? (
                            <select
                              ref={focusOnMount}
                              aria-label={column.name}
                              defaultValue={row.values[col]}
                              onBlur={(event) => commit(row, col, event.currentTarget.value)}
                              onChange={(event) => commit(row, col, event.currentTarget.value)}
                              onKeyDown={(event) => event.key === 'Escape' && setEditing(null)}
                            >
                              {column.blank ? <option value="" aria-label="(빈칸)" /> : null}
                              {choices(row, column).map((option) => (
                                <option key={option} value={option}>
                                  {option}
                                </option>
                              ))}
                            </select>
                          ) : (
                            <input
                              ref={focusOnMount}
                              aria-label={column?.name ?? ''}
                              defaultValue={row.values[col]}
                              onBlur={(event) => commit(row, col, event.currentTarget.value)}
                              onKeyDown={(event) => {
                                if (event.key === 'Enter') commit(row, col, event.currentTarget.value)
                                if (event.key === 'Escape') setEditing(null)
                                event.stopPropagation()
                              }}
                            />
                          )
                        ) : (
                          row.values[col]
                        )}
                      </td>
                    )
                  })}
                </tr>
              )
            })}
            {end < rows.length ? (
              <tr style={{ height: (rows.length - end) * ROW_PX }} aria-hidden="true">
                {/* oxlint-disable-next-line jsx-a11y/control-has-associated-label -- 가상 스크롤 자리 메움 줄(보이지 않음) */}
                <td colSpan={columns.length} />
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  )
}
