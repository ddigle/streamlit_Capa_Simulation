// Purpose: 「가용설비 설정」 팝업 — 공정별 Cut-off(그 공정 이후 TAT 누적 합 — 사람이 적는 원장).
// 지금 cutoff_management 와 같은 꼴: 제목 →
// (빠진 공정 경고) → 표(공정 · Cutoff일수 · 비고 — 줄 더하기 · 지우기) → 「Cut-off 저장」 · 「설비 공정으로 채우기」. 저장은 표 통째
// 갈아 끼우기 + 연 때 지문 대조(서버). 초안은 팝업이 열린 동안만 산다(지금과 같음 — 닫으면 버림). 가정 설비 시나리오는 잠긴 읽기
// 표(「Cut-off 잠김」 + 풍선), 저장 등급 밖이면 잠김 표지 없이 값만.
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../../api/client.ts'
import { Icon } from '../../ui/Icon.tsx'
import { saveCutoff, SCREEN, useCutoff, type CutoffRow } from './api.ts'
import { headingParts } from './controls.tsx'
import { TEXT } from './text.ts'
import { invalidateSharedData } from '../../api/queries.ts'

type Flash = { kind: 'success' | 'info' | 'warning' | 'error'; text: string }
/** 고치는 줄 — 일수는 적는 동안의 글(「21.」)을 그대로 쥐고 수는 따로 읽는다. */
type EditRow = CutoffRow & { text?: string }

function parseDays(text: string): number | null {
  const value = text.trim().replace(/,/g, '')
  if (!value) return null
  const number = Number(value)
  return Number.isFinite(number) ? number : Number.NaN
}

export function CutoffDialog(props: { open: boolean; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const queryClient = useQueryClient()
  const cutoff = useCutoff(props.open)
  // 고친 표(null = 손대지 않음 — 저장본 그대로 보인다). 처음 고칠 때 그때 본 지문을 붙든다(저장 대조 재료).
  const [edited, setEdited] = useState<EditRow[] | null>(null)
  const [base, setBase] = useState<string>('')
  const [flash, setFlash] = useState<Flash | null>(null)
  const [busy, setBusy] = useState(false)
  const data = cutoff.data
  const rows: EditRow[] | null = edited ?? (data ? data.rows : null)
  const setRows = (next: EditRow[] | null) => {
    if (next !== null && edited === null && data) setBase(data.fingerprint)
    setEdited(next)
  }

  useEffect(() => {
    const element = dialog.current
    if (!element) return
    if (props.open && !element.open) element.showModal()
    if (!props.open && element.open) element.close()
  }, [props.open])

  // 닫으면 초안을 버린다 — 다시 열면 최신 저장본에서 선다(지금 forget_cutoff_draft).
  const close = () => {
    setEdited(null)
    setFlash(null)
    props.onClose()
  }

  const editable = Boolean(data && !data.locked && data.can_save)
  const heading = headingParts(data?.heading ?? '')

  const update = (index: number, patch: Partial<EditRow>) => {
    setRows((rows ?? []).map((row, position) => (position === index ? { ...row, ...patch } : row)))
  }

  const fill = () => {
    if (!data || !rows) return
    const present = new Set(rows.map((row) => row.공정.trim()))
    const added = data.processes.filter((name) => !present.has(name))
    if (!added.length) {
      setFlash({ kind: 'info', text: TEXT.cutoffNoFill })
      return
    }
    setRows([...rows, ...added.map((name) => ({ 공정: name, Cutoff일수: null, 비고: '' }))])
    setFlash({ kind: 'info', text: TEXT.cutoffFilled(added.length) })
  }

  const save = async () => {
    if (!rows || busy) return
    setBusy(true)
    try {
      const plain = rows.map(({ text: _text, ...row }) => row)
      const answer = await saveCutoff(plain, edited === null && data ? data.fingerprint : base)
      setFlash({ kind: answer.saved ? 'success' : 'info', text: answer.message })
      // Cut-off 은 필요 단축 일정 · 공정 Capa 상세도 읽는다 — 저장했으면 모두 다시 받게.
      await (answer.saved ? invalidateSharedData(queryClient) : queryClient.invalidateQueries({ queryKey: [SCREEN] }))
      if (answer.saved) setRows(null)
    } catch (error) {
      const text = error instanceof ApiError ? (error.detail ?? TEXT.failed) : TEXT.failed
      setFlash({ kind: error instanceof ApiError && error.code === 'conflict' ? 'warning' : 'error', text })
      if (error instanceof ApiError && error.code === 'conflict') {
        // 최신 저장본으로 다시 연다 — 옛 초안을 남기면 다음 저장도 같은 충돌이다(지금 _reset_draft).
        setRows(null)
        await queryClient.invalidateQueries({ queryKey: [SCREEN] })
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <dialog ref={dialog} className="capa-dialog eq-dialog" data-key="equipment_settings_dialog" onClose={close}>
      <header className="capa-dialog-head">
        <h2>
          <Icon name="settings" /> {data?.title ?? TEXT.settings}
        </h2>
        <button type="button" className="capa-button" aria-label={TEXT.close} onClick={close}>
          ×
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
        {editable && data?.missing_text ? <div className="eq-flash" data-kind="warning">{data.missing_text}</div> : null}
        {editable ? (
          <div className="eq-save-row">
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
                {TEXT.cutoffColumns.map((name) => (
                  <th key={name} scope="col">
                    {name}
                    {data?.column_help?.[name] ? (
                      <span className="capa-th-help" title={data.column_help[name]} data-help={data.column_help[name]}>
                        <Icon name="help" />
                      </span>
                    ) : null}
                  </th>
                ))}
                {editable ? <th scope="col" aria-label={TEXT.cutoffRemove} /> : null}
              </tr>
            </thead>
            <tbody>
              {(rows ?? []).map((row, index) => (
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
                        value={row.text ?? (row.Cutoff일수 === null || Number.isNaN(row.Cutoff일수) ? '' : String(row.Cutoff일수))}
                        onChange={(event) => update(index, { text: event.currentTarget.value, Cutoff일수: parseDays(event.currentTarget.value) })}
                      />
                    ) : row.Cutoff일수 === null ? (
                      ''
                    ) : (
                      String(row.Cutoff일수)
                    )}
                  </td>
                  <td>
                    {editable ? (
                      <input aria-label={`${TEXT.cutoffColumns[2]} ${index + 1}`} value={row.비고} onChange={(event) => update(index, { 비고: event.currentTarget.value })} />
                    ) : (
                      row.비고
                    )}
                  </td>
                  {editable ? (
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
          <button type="button" className="capa-button eq-add-row" onClick={() => setRows([...(rows ?? []), { 공정: '', Cutoff일수: null, 비고: '' }])}>
            <Icon name="add" /> {TEXT.cutoffAdd}
          </button>
        ) : null}
      </div>
    </dialog>
  )
}
