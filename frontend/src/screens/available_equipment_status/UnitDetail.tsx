// Purpose: 오른쪽 「호기 상세」 — 지금 grid.js drawDetail 의 꼴.
// 머리(설비명 · 공정 · Model · 동 층 · 일정 확인, 지울 목록/새 호기 표지) →
// 상세 묶음 다섯(묶음 이름 · 저장 갈래 꼬리표, 칸마다 이름 · 칩/글 칸 · 오류 · 확인) → 공식 자리 한 줄과 「공식 자리로 되돌리기」
// (가정 설비 시나리오) → 그 호기의 비가동 일정 작은 표 · 「비가동 일정 표에서 고치기」 → 「이 호기 지우기」 · 「이 호기로 새
// 호기 만들기」(지운 호기는 「되살리기」). 꾸러미는 서버 detail_data 그대로이고 편집본 판(rev)이 바뀔 때마다 다시 받는다.
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { choiceOptions } from '../../grid/core/equip/choice.ts'
import { send } from './api.ts'
import { lockOf } from './MasterGrid.tsx'
import { DATE_PLACEHOLDER, DELETE_TIP, MT, SCOPE_LABELS, type DetailPayload, type DetailUnit, type MasterColumn } from './masterTypes.ts'
import './card.css'

type Ops = (ops: Record<string, unknown>[]) => unknown

export function UnitDetail(props: {
  draftId: string
  rev: number
  rowId: string | null
  onOps: Ops
  onCopy: (id: string) => void
  onGoto: (unit: string) => void
}) {
  const { draftId, rev, rowId } = props
  const query = useQuery({
    queryKey: ['available_equipment_status', 'unit', draftId, rowId, rev],
    queryFn: () => send<DetailPayload>('GET', `/equipment/drafts/${draftId}/units/${encodeURIComponent(rowId ?? '')}`),
    enabled: Boolean(rowId),
    placeholderData: (previous) => previous,
    staleTime: Infinity,
  })
  const data = query.data
  const unit = rowId && data?.unit && data.unit.id === rowId ? data.unit : rowId ? (data?.unit ?? null) : null
  if (!rowId || (data && !data.unit)) {
    return (
      <div className="eqm-side-card" data-testid="equipment_detail_empty_card">
        <p className="eqm-side-empty" title={MT.noUnitTip} data-testid="equipment_detail_empty">
          {MT.noUnit}
        </p>
      </div>
    )
  }
  if (!data || !unit) return <p className="eqm-side-empty">…</p>
  return <DetailBody key={unit.id} data={data} unit={unit} onOps={props.onOps} onCopy={props.onCopy} onGoto={props.onGoto} />
}

function DetailBody(props: { data: DetailPayload; unit: DetailUnit; onOps: Ops; onCopy: (id: string) => void; onGoto: (unit: string) => void }) {
  const { data, unit, onOps } = props
  const columns = data.columns
  const nameCol = columns.findIndex((column) => column.kind === 'name')
  const readOnly = Boolean(data.readOnly)
  const name = unit.values[nameCol] ?? ''
  return (
    <div className="eqm-side eqm-card" data-testid="equipment_detail">
      <div className="eqm-side-head">
        <div className="eqm-side-name">{name || '(설비명 없음)'}</div>
        {unit.meta ? <div className="eqm-muted">{unit.meta}</div> : null}
        {unit.tag === 'deleted' ? <span className="eqm-tag" data-tag="deleted">{MT.deletedTag}</span> : null}
        {unit.tag === 'new' ? <span className="eqm-tag" data-tag="new">{MT.newTag}</span> : null}
        {unit.schedule === 'none' ? <span className="eqm-tag" data-tag="unscheduled" title={MT.noScheduleTip}>{MT.noScheduleTag}</span> : null}
        {unit.schedule === 'included' ? <span className="eqm-tag" data-tag="included" title={MT.includedTip}>{MT.includedTag}</span> : null}
      </div>
      {data.groups.map((group) => (
        <section key={group[0]} className="eqm-group">
          <h4 title={group[3] || undefined}>
            <span>{group[1]}</span>
            <span className="eqm-scope" data-scope={SCOPE_LABELS[group[2]] ? group[2] : undefined}>
              {SCOPE_LABELS[group[2]] ?? '공통'}
            </span>
          </h4>
          <div className="eqm-fields">
            {group[4].map((k) =>
              columns[k] ? <DetailField key={k} data={data} unit={unit} column={columns[k] as MasterColumn} k={k} readOnly={readOnly} onOps={onOps} /> : null,
            )}
          </div>
          {group[0] === 'schedule' && unit.include && !unit.include.done && !readOnly ? (
            <div className="eqm-official">
              <button
                type="button"
                className="eqm-link"
                disabled={Boolean(unit.include.lock)}
                title={unit.include.lock || unit.include.tip}
                onClick={() => onOps([{ op: 'include', ids: [unit.id] }])}
                data-testid="equipment_detail_include"
              >
                {MT.include}
              </button>
            </div>
          ) : null}
          {group[0] === 'place' && unit.official && unit.tag !== 'deleted' ? (
            <div className="eqm-official">
              <span className="eqm-muted">{unit.official.text}</span>
              <button type="button" className="eqm-link" title={MT.officialBackTip} onClick={() => onOps([{ op: 'official', id: unit.id }])}>
                {MT.officialBack}
                {unit.official.count > 1 ? ` (묶음 ${unit.official.count}대)` : ''}
              </button>
            </div>
          ) : null}
        </section>
      ))}
      <section className="eqm-group">
        <h4>
          <span>{MT.unitDowntime}</span>
          <span className="eqm-scope" data-scope="scenario">
            시나리오
          </span>
        </h4>
        {unit.downtime.length ? (
          <table className="eqm-mini">
            <thead>
              <tr>
                {['유형', '시작일', '종료일', '상세사유'].map((label) => (
                  <th key={label}>{label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {unit.downtime.map((line, index) => (
                <tr key={index}>
                  {line.map((value, at) => (
                    <td key={at}>{value}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <span className="eqm-muted">{MT.none}</span>
        )}
        {unit.tag !== 'deleted' ? (
          <button type="button" className="eqm-link" onClick={() => props.onGoto(name)}>
            {MT.fixDowntime}
          </button>
        ) : null}
      </section>
      <div className="eqm-side-actions">
        {unit.tag === 'deleted' ? (
          <button type="button" className="capa-button" onClick={() => onOps([{ op: 'restore', ids: [unit.id] }])}>
            {MT.restore}
          </button>
        ) : (
          <>
            <button
              type="button"
              className="capa-button"
              data-danger="true"
              disabled={!unit.deletable}
              title={unit.deleteLock || (unit.tag === 'new' ? undefined : DELETE_TIP)}
              onClick={() => onOps([{ op: 'delete', ids: [unit.id] }])}
            >
              {MT.remove}
            </button>
            <button type="button" className="capa-button" disabled={data.newRowsLocked || readOnly} title={MT.copyNewTip} onClick={() => props.onCopy(unit.id)}>
              {MT.copyNew}
            </button>
          </>
        )}
      </div>
    </div>
  )
}

function DetailField(props: { data: DetailPayload; unit: DetailUnit; column: MasterColumn; k: number; readOnly: boolean; onOps: Ops }) {
  const { data, unit, column, k } = props
  const key = String(k)
  const lock = props.readOnly ? 'grade' : lockOf(unit, k, data.lockSets)
  const shown = unit.values[k] ?? ''
  const [draft, setDraft] = useState<string | null>(null)
  const error = unit.errors?.[key]
  const warn = unit.warns?.[key]
  const changed = unit.changed?.[key]
  const tips = [lock ? (data.lockReasons[lock] ?? (props.readOnly ? (data.readOnly ?? '') : '')) : '', changed !== undefined ? `저장본: ${changed || '(빈칸)'}` : '', column.help]
  const commit = (text: string, confirmed = false) => {
    setDraft(null)
    if (text === shown && !(confirmed && error !== undefined)) return
    props.onOps([{ op: 'cell', id: unit.id, col: column.name, text }])
  }
  const id = `eqm-f-${k}`
  return (
    <div
      className="eqm-field"
      data-wide={column.kind === 'memo' || undefined}
      data-changed={changed !== undefined || undefined}
      data-error={error !== undefined || undefined}
      title={tips.filter(Boolean).join('\n')}
    >
      <label htmlFor={id}>
        <span>{column.name}</span>
        {unit.group && data.sharedCols.includes(k) ? (
          <span className="eqm-group-tag" title={`같은 Main 설비(${unit.group.name}) 모듈 ${unit.group.count.toLocaleString()}줄에 함께`}>
            {MT.groupTag}
          </span>
        ) : null}
      </label>
      {column.kind === 'choice' && !lock ? (
        // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 고르는 칸 낱말 칩 묶음
        <div className="eqm-chips" role="group" aria-label={column.name} id={id}>
          {choiceOptions(data.columns, column, (j) => unit.values[j], shown).map((value) => (
            <button key={value || '(비움)'} type="button" className="eqm-chip" aria-pressed={value === shown} onClick={() => commit(value, true)}>
              {value || '(비움)'}
            </button>
          ))}
        </div>
      ) : (
        <input
          id={id}
          className="eqm-input"
          value={draft ?? shown}
          disabled={Boolean(lock)}
          placeholder={column.kind === 'date' ? DATE_PLACEHOLDER : undefined}
          onChange={(event) => setDraft(event.currentTarget.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault()
              commit(event.currentTarget.value, true)
            } else if (event.key === 'Escape') {
              event.preventDefault()
              setDraft(null)
            }
          }}
          onBlur={() => {
            if (draft !== null) commit(draft)
          }}
        />
      )}
      {error !== undefined ? <span className="eqm-field-error">{error}</span> : null}
      {warn !== undefined ? <span className="eqm-field-warn">{warn}</span> : null}
    </div>
  )
}
