// Purpose: 오른쪽 「저장 전 변경」 과 그 아래 저장 구획 — 지금 grid.js drawChanges 와 _render_save_section 의 꼴.
// 수 넷(고친 칸 · 새 호기
// · 지울 호기 · 오류) → 「저장하기 전에 고칠 것」(누르면 그 호기 상세) → 호기별 변경(설비명 · 표지 · 「이 호기 되돌리기」, 칸마다
// 저장본 → 지금 값 · 칸 되돌리기) → 다른 표 한 줄 → 저장 구획(변경 메모 · 저장자 칸 안 안내 글 · 「한 단계 되돌리기」 ·
// 「모두 버리기」(확인 팝오버) · 「리비전 저장」(잠그지 않음 — 누른 뒤 서버가 고친 것 없음 · 오류를 판정)). 단추 아래에는 저장
// 결과 · 거절 한 줄(같은 글이 알림창 · Alarm 에도)과, 낡은 세션의 낡기 전 편집이 저장을 막는 동안 「최신 rN 불러오기(변경 버림)」.
// 「한 단계 되돌리기」 · 「리비전 저장」 풍선은 지금 st.button(help=) 의 Streamlit 풍선 — 공용 풍선(마크다운, title 아님). 칸 되돌리기
// 아이콘 이름은 지금 grid.js icon() 처럼 브라우저 title 그대로.
import { Icon } from '../../ui/Icon.tsx'
import { Tipped } from '../../ui/Tip.tsx'
import { Popover } from '../../ui/stlike/stlike.tsx'
import { MT, SCOPE_SHORT, type ChangesPayload, type FlashKind, type LoadLatest } from './masterTypes.ts'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'

type Ops = (ops: Record<string, unknown>[]) => unknown

// 「넣을 호기」 는 「이 시나리오에 넣기」 로 넣은 호기가 있을 때만 선다.
const COUNTS: [keyof ChangesPayload['counts'], string][] = [
  ['cells', '고친 칸'],
  ['new', '새 호기'],
  ['included', '넣을 호기'],
  ['deleted', '지울 호기'],
  ['errors', '오류'],
]
const UNDO_HELP =
  '표 · 상세의 마지막 고침부터 한 단계씩 되돌립니다. 표 고침을 다 되돌리면 기존 보유대수 · 비가동 일정의 일괄 삭제를 되살립니다 — 그 표의 적용하지 않은 편집은 먼저 편집본에 넣습니다.'
const NOTE_PLACEHOLDER = '변경 메모 · 예: 10월 신규 호기 반입일정 갱신'
const SAVED_BY_PLACEHOLDER = '저장자 · 예: 홍길동'
const DISCARD_NOTE = '편집본을 저장본으로 다시 세웁니다 — 되돌릴 수 없습니다.'

export function MasterChanges(props: {
  changes: ChangesPayload | null
  onOps: Ops
  onOpen: (id: string) => void
  canSave: boolean
  note: string
  setNote: (value: string) => void
  savedBy: string
  setSavedBy: (value: string) => void
  busy: boolean
  saveHelp: string
  onUndo: () => void
  onDiscard: () => void
  onSave: () => void
  result: { kind: FlashKind; text: string } | null
  /** 낡은 세션의 낡기 전 편집이 저장을 막을 때만 — 저장 단추 아래 「최신 rN 불러오기(변경 버림)」(지금 render_load_latest_button). */
  loadLatest?: LoadLatest | null
  onLoadLatest?: () => void
}) {
  const { changes, onOps } = props
  return (
    <div className="eqm-side" data-testid="equipment_master_side">
      {changes ? (
        <>
          <div className="eqm-sum" data-included={changes.counts.included ? true : undefined} data-testid="equipment_master_change_counts">
            {COUNTS.filter(([key]) => changes.counts[key] !== undefined).map(([key, label]) => (
              <div key={key} data-error={key === 'errors' || undefined}>
                <b>{(changes.counts[key] ?? 0).toLocaleString()}</b>
                <span className="eqm-muted">{label}</span>
              </div>
            ))}
          </div>
          {changes.errors.length ? (
            <div className="eqm-sec">
              <h4>저장하기 전에 고칠 것</h4>
              {changes.errors.map(([id, name, col, message], index) => (
                <button key={index} type="button" className="eqm-errline" disabled={!id} onClick={() => (id ? props.onOpen(id) : undefined)}>
                  {name ? <b>{name}</b> : null}
                  <span>
                    {name ? ' · ' : ''}
                    {col ? `${col} — ` : ''}
                    {message}
                  </span>
                </button>
              ))}
              {changes.moreErrors ? <span className="eqm-muted">외 {changes.moreErrors.toLocaleString()}개</span> : null}
            </div>
          ) : null}
          {!changes.units.length && !changes.others ? (
            <EmptyLine look="side">{changes.errors.length ? '고친 값은 없고 고칠 칸이 있습니다.' : '아직 고친 것이 없습니다.'}</EmptyLine>
          ) : (
            <div className="eqm-changes">
              {changes.units.map((unit) => (
                <div key={unit.id} className="eqm-unit">
                  <div className="eqm-unit-head">
                    <button type="button" className="eqm-link" onClick={() => props.onOpen(unit.id)}>
                      {unit.name || '(설비명 없음)'}
                    </button>
                    {unit.tag === 'new' ? <span className="eqm-tag" data-tag="new">새 호기</span> : null}
                    {unit.tag === 'deleted' ? <span className="eqm-tag" data-tag="deleted">지움</span> : null}
                    {unit.tag === 'included' ? <span className="eqm-tag" data-tag="included" title={MT.includedTip}>{MT.includedTag}</span> : null}
                    <span className="eqm-grow" />
                    <button type="button" className="eqm-link" onClick={() => onOps([{ op: 'revert', id: unit.id, col: null }])}>
                      이 호기 되돌리기
                    </button>
                  </div>
                  {unit.lines.map(([column, scope, before, after], index) => (
                    <div key={index} className="eqm-line">
                      <span className="eqm-muted">
                        {column}
                        {scope && SCOPE_SHORT[scope] ? (
                          <span className="eqm-scope" data-scope={scope}>
                            {SCOPE_SHORT[scope]}
                          </span>
                        ) : null}
                      </span>
                      <span className="eqm-value">
                        <span className="eqm-from">{before || '(빈칸)'}</span>
                        <span> → </span>
                        <b>{after || '(빈칸)'}</b>
                      </span>
                      <button type="button" className="eqm-icon" title={`${column} 되돌리기`} aria-label={`${column} 되돌리기`} onClick={() => onOps([{ op: 'revert', id: unit.id, col: column }])}>
                        <Icon name="undo" />
                      </button>
                    </div>
                  ))}
                </div>
              ))}
              {changes.moreLines ? <EmptyLine look="side">외 {changes.moreLines.toLocaleString()}칸</EmptyLine> : null}
              {changes.others ? <div className="eqm-sec">{changes.others}</div> : null}
            </div>
          )}
        </>
      ) : null}
      {props.canSave ? (
        <div className="eqm-save" data-key="equipment_master_save_section">
          <input
            className="eqm-input"
            aria-label="변경 메모"
            placeholder={NOTE_PLACEHOLDER}
            value={props.note}
            onChange={(event) => props.setNote(event.currentTarget.value)}
            data-testid="equipment_master_note"
          />
          <input
            className="eqm-input"
            aria-label="저장자(선택)"
            placeholder={SAVED_BY_PLACEHOLDER}
            maxLength={40}
            value={props.savedBy}
            onChange={(event) => props.setSavedBy(event.currentTarget.value)}
            data-testid="equipment_master_saved_by"
          />
          <div className="eqm-save-row">
            <Tipped text={UNDO_HELP} className="eqm-tipwrap" markdown dataKey="equipment_master_undo_tip">
              <button type="button" className="capa-button" onClick={props.onUndo} data-testid="equipment_master_undo_v1">
                <Icon name="undo" /> 한 단계 되돌리기
              </button>
            </Tipped>
            <Popover label="모두 버리기" icon="delete_sweep" name="equipment_master_discard_v1">
              {(close) => (
                <div className="eqm-menu">
                  <p className="capa-caption">{DISCARD_NOTE}</p>
                  <button
                    type="button"
                    className="capa-button capa-button-primary"
                    onClick={() => {
                      close()
                      props.onDiscard()
                    }}
                    data-testid="equipment_master_discard"
                  >
                    <Icon name="delete_forever" /> 모두 버리기 확인
                  </button>
                </div>
              )}
            </Popover>
            <Tipped text={props.saveHelp} className="eqm-tipwrap" markdown focusable={props.busy} dataKey="equipment_master_save_tip">
              <button type="button" className="capa-button capa-button-primary" disabled={props.busy} onClick={props.onSave} data-testid="equipment_master_save">
                <Icon name="save" /> 리비전 저장
              </button>
            </Tipped>
          </div>
          {/* 저장 결과는 알림창 몫이고 경고 · 오류만 단추 아래 칸에도 그린다(지금 flash.render_flash — 성공 · 안내는 알림창으로만, D3). */}
          {props.result && (props.result.kind === 'warning' || props.result.kind === 'error') ? (
            <output className="eq-flash" data-kind={props.result.kind} data-testid="equipment_master_flash">
              {props.result.text}
            </output>
          ) : null}
          {props.loadLatest ? (
            <span className="eqm-tipwrap" title={props.loadLatest.help}>
              <button
                type="button"
                className="capa-button"
                disabled={props.busy}
                onClick={props.onLoadLatest}
                data-testid="equipment_master_load_latest_v1"
              >
                <Icon name="download" /> {props.loadLatest.label}
              </button>
            </span>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}
