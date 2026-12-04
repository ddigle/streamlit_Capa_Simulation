// Purpose: 표 고르기 「기존 보유대수」 의 작은 편집표 — 지금 render_small_editor(기존 보유대수 갈래)의 꼴.
// 손대지 않은 예시 행 경고 ·
// 「예시 행 n건 지우기」 → 작업 줄 한 줄(「편집본에 적용」(풍선 — 필수 칸 · 적용 전 편집) · 「모두 선택」 · 「선택 ▾」(선택 해제 ·
// 선택 행 삭제) · 끝에 「표 보기 ▾」(공정 · 분류 거름 · 「보기 적용」)) → 삭제 확인 줄(값 한 줄 · 「삭제 확정」 · 「취소」) → 고르기
// 칸 붙은 편집표(공정 · 분류 · 기존 보유대수(소수 둘째 자리 「대」) · 비고, 줄 더하기). 적용 전 편집은 이 화면 안 값이고(탭 점 ·
// 떠나기 확인은 onDirty), 「편집본에 적용」 이 서버 편집본에 넣는다(PUT …/tables/baseline — 결정 7). 열람 등급은 같은 표를 잠근
// 꼴(작업 줄 단추 · 예시 행 줄 · 고르기 칸 없이 「표 보기 ▾」 와 잠긴 표).
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import { ApiError } from '../../api/client.ts'
import { EditMark } from '../../grid/view/LocalBar.tsx'
import { useGlideWidths, type GlideColumn } from '../../grid/view/glideWidth.ts'
import { Icon } from '../../ui/Icon.tsx'
import { Popover } from '../../ui/stlike/stlike.tsx'
import { Tipped } from '../../ui/Tip.tsx'
import { viewButton, viewRows } from '../../ui/tableView.ts'
import { isDraftMoved, send, SCREEN } from './api.ts'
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

function countText(value: number | null): string {
  return value === null ? '' : `${value.toFixed(2)} 대`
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
  const [rows, setRows] = useState<Row[] | null>(null)
  const [checked, setChecked] = useState<ReadonlySet<number>>(() => new Set())
  const [pendingDelete, setPendingDelete] = useState<number[] | null>(null)
  const [requested, setRequested] = useState<View>(EMPTY_VIEW)
  const [applied, setApplied] = useState<View>(EMPTY_VIEW)
  const [editing, setEditing] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const shown = useMemo(() => rows ?? data?.rows ?? [], [rows, data])
  const dirty = Boolean(data && rows && !sameRows(rows, data.rows))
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
  const view = viewButton(filtered)
  // 칸 폭 — 지금 glide 자동 폭(머리 글 + 편집 표지 · 보이는 줄 글) + 남는 폭 고루(width="stretch"). 「선택」 은 불 칸(글 없음).
  const scroll = useRef<HTMLDivElement>(null)
  const glideColumns = useMemo((): GlideColumn[] => {
    if (!data) return []
    const editable = !data.readOnly
    // 「선택」 은 고정 칸(지금 CheckboxColumn pinned).
    const out: GlideColumn[] = editable ? [{ label: '선택', texts: [], icon: true, pinned: true }] : []
    BASELINE_COLUMNS.forEach((name, at) =>
      // 공정은 고정 칸(지금 TextColumn pinned) — 남는 폭을 받지 않는다.
      out.push({ label: name, texts: visible.map(({ row }) => (at === 2 ? countText(row[2] as number | null) : String(row[at] ?? ''))), icon: editable, pinned: at === 0 }),
    )
    return out
  }, [data, visible])
  const widths = useGlideWidths(scroll, glideColumns)
  const options = (at: 0 | 1) => [...new Set(shown.map((row) => row[at]).filter(Boolean))].map((value) => ({ value, label: value }))
  if (!data) return <p className="eqm-side-empty">…</p>
  const readOnly = data.readOnly

  const adopt = (reply: ApplyReply) => {
    for (const item of reply.results) flash(item.text, item.kind)
    queryClient.setQueryData([SCREEN, 'baseline', draftId, reply.rev], reply.baseline)
    setRows(null)
    setChecked(new Set())
    props.onApplied(reply)
  }
  const apply = async (next: Row[]) => {
    setBusy(true)
    try {
      adopt(await send<ApplyReply>('PUT', `/equipment/drafts/${draftId}/tables/baseline`, { rows: next }))
    } catch (error) {
      // 옛 번호 요청의 답(편집본이 다른 저장본에서 다시 섬)은 알리지 않는다 — 설비 마스터가 다시 연다.
      if (!isDraftMoved(error)) flash(error instanceof ApiError ? (error.detail ?? MT.failed) : MT.failed, 'error')
    } finally {
      setBusy(false)
    }
  }
  const dropExamples = async () => {
    try {
      adopt(await send<ApplyReply>('POST', `/equipment/drafts/${draftId}/tables/baseline/examples`))
    } catch (error) {
      // 옛 번호 요청의 답(편집본이 다른 저장본에서 다시 섬)은 알리지 않는다 — 설비 마스터가 다시 연다.
      if (!isDraftMoved(error)) flash(error instanceof ApiError ? (error.detail ?? MT.failed) : MT.failed, 'error')
    }
  }
  const setCell = (index: number, at: number, value: string | number | null) => {
    const next = shown.map((row) => [...row] as Row)
    const target = next[index]
    if (!target) return
    target[at] = value as never
    setRows(next)
  }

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
      <div className="eqm-action-row" data-key="equipment_small_baseline_action_row_v1">
        {!readOnly ? (
          <>
            {/* 단추 풍선은 지금 st.button(help=) 의 Streamlit 풍선 — 공용 풍선(title 아님). */}
            <Tipped text={data.applyHelp} className="eqm-tipwrap" focusable={busy}>
              <button type="button" className="capa-button capa-button-primary" disabled={busy} onClick={() => void apply(shown)} data-testid="equipment_baseline_apply">
                <Icon name="check" /> 편집본에 적용
              </button>
            </Tipped>
            <Tipped text="「표 보기」 의 필터에 맞는 행을 모두 고릅니다.">
              <button type="button" className="capa-button" onClick={() => setChecked(new Set(visible.map(({ index }) => index)))}>
                <Icon name="checklist" /> 모두 선택
              </button>
            </Tipped>
            <Popover label="선택" icon="check_box" name="equipment_baseline_selection_menu_v1">
              {(close) => (
                <div className="eqm-menu">
                  <button type="button" className="capa-button" onClick={() => setChecked(new Set())}>
                    <Icon name="deselect" /> 선택 해제
                  </button>
                  <button
                    type="button"
                    className="capa-button"
                    disabled={checked.size === 0}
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
                void apply(shown.filter((_row, index) => !drop.has(index)))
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
      <div className="eqm-small-table" ref={scroll}>
        <table className="eq-grid-table eq-glide-table" style={{ width: widths.reduce((sum, width) => sum + width, 0) || undefined }}>
          <colgroup>
            {widths.map((width, index) => (
              <col key={index} style={{ width }} />
            ))}
          </colgroup>
          <thead>
            <tr>
              {!readOnly ? (
                <th className="eqm-check-cell">
                  <EditMark />
                  선택
                </th>
              ) : null}
              {BASELINE_COLUMNS.map((name) => (
                <th key={name}>
                  {readOnly ? null : <EditMark />}
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visible.map(({ row, index }) => (
              <tr key={index} data-changed={(data.rows[index] && !data.rows[index]?.every((cell, at) => cell === row[at])) || index >= data.rows.length || undefined}>
                {!readOnly ? (
                  <td className="eqm-check-cell">
                    <input
                      type="checkbox"
                      aria-label={`${row[0]} ${row[1]} 고르기`}
                      checked={checked.has(index)}
                      onChange={() => {
                        const next = new Set(checked)
                        if (next.has(index)) next.delete(index)
                        else next.add(index)
                        setChecked(next)
                      }}
                    />
                  </td>
                ) : null}
                {([0, 1, 2, 3] as const).map((at) => {
                  const id = `${index}:${at}`
                  const value = row[at]
                  const text = at === 2 ? countText(value as number | null) : String(value ?? '')
                  return (
                    <td
                      key={at}
                      data-locked={readOnly ? 'grade' : undefined}
                      data-align={at === 2 ? 'right' : undefined}
                      title={readOnly ?? undefined}
                      onClick={() => (!readOnly ? setEditing(id) : undefined)}
                    >
                      {editing === id ? (
                        <input
                          // oxlint-disable-next-line jsx-a11y/no-autofocus -- 칸을 연 그 칸에 초점(편집표 칸 열기)
                          autoFocus
                          aria-label={data.columns[at] ?? ''}
                          type={at === 2 ? 'number' : 'text'}
                          min={at === 2 ? 0 : undefined}
                          step="any"
                          defaultValue={at === 2 ? (value === null ? '' : String(value)) : String(value ?? '')}
                          onBlur={(event) => {
                            const raw = event.currentTarget.value
                            setCell(index, at, at === 2 ? (raw.trim() === '' ? null : Number(raw)) : raw)
                            setEditing(null)
                          }}
                          onKeyDown={(event) => {
                            if (event.key === 'Enter') event.currentTarget.blur()
                            if (event.key === 'Escape') setEditing(null)
                          }}
                        />
                      ) : (
                        text
                      )}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
        {!readOnly ? (
          <button
            type="button"
            className="eqm-add-row"
            disabled={filtered}
            title={filtered ? '「표 보기」 필터가 걸린 동안은 줄을 더하거나 지울 수 없습니다 — 필터를 비우고 「보기 적용」 을 누릅니다' : '줄 더하기'}
            onClick={() => setRows([...shown.map((row) => [...row] as Row), ['', '', null, '']])}
          >
            <Icon name="add" /> 줄 더하기
          </button>
        ) : null}
      </div>
    </div>
  )
}
