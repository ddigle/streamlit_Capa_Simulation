// Purpose: 저장 안 한 배치 상자 — 머리 줄 하나(건수 · 「변경 내용」 팝오버(메모 · 저장자 · 바뀐 호기 · 이름 바꿈) · 「배치 저장」 · 「버리기」 팝오버).
// 배치 편집 중에 저장할 변경이 없으면 같은 줄을 잠근 채 세운다(첫 적용에 도면이 밀리지 않게 — UI-PRF-03).
// 글은 모두 서버(`api.space_draft.summary`)가 짓는다. 지금 화면 `_render_unsaved_layout_panel` · `_render_idle_save_row`.
import { useEffect, useState } from 'react'
import { useScreenValue } from '../../state/screenValues.ts'
import { Icon } from '../../ui/Icon.tsx'
import type { DraftSummary, TableRows } from './api.ts'
import { StButton, StCaption, StExpander, StPopover } from './widgets.tsx'

const SCREEN = 'space_status'

function RowsTable(props: { rows: TableRows }) {
  return (
    <div className="st-dataframe">
      <table>
        <thead>
          <tr>
            {props.rows.columns.map((name) => (
              <th key={name}>{name}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {props.rows.rows.map((row, index) => (
            <tr key={index}>
              {row.map((cell, at) => (
                <td key={at}>{cell === null || cell === undefined ? '' : String(cell)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function UnsavedPanel(props: {
  summary: DraftSummary
  reserve: boolean
  saving: boolean
  onSave: (note: string, savedBy: string) => void
  onDiscard: (scope: 'all' | 'fab' | 'layout' | 'layout_latest') => void
}) {
  const { summary } = props
  const [note, setNote] = useScreenValue(SCREEN, 'unsaved.note', '')
  // 저장자는 다음 저장에 그대로 선다(같은 사람이 이어 저장한다 — 지금 저장자 칸).
  const [savedBy, setSavedBy] = useScreenValue(SCREEN, 'unsaved.savedBy', '')
  // 「바뀐 호기 n건」 · 「이름 바꿈」 펼침 열림 — 지금 키 단 st.expander(바뀐 호기)는 팝오버를 닫아도(팝오버 안은 회차마다 그려진다) 연 채
  // 남고, 그 표가 걷히는 회차(바뀐 것이 없음 · 상자 걷힘)나 다른 화면에 다녀오면 접힌 채 다시 선다(같은 화면 「비활성 층」 펼침 장면과 같은
  // 결). 키 없는 펼침(이름 바꿈 — render_name_changes)은 팝오버를 닫으면 접힌다(두 앱 장면 w12-space popover-s6 — 단추 · Esc 로 닫고
  // 다시 열기). 그래서 팝오버 밖(이 상자)이 쥐고, 표가 걷히면 · 화면이 숨으면 접고, 「이름 바꿈」 은 팝오버를 닫을 때도 접는다.
  const [changesOpen, setChangesOpen] = useState(false)
  const [namesOpen, setNamesOpen] = useState(false)
  const hasChanges = Boolean(summary.pending && summary.changes && summary.changesLabel)
  const hasNames = Boolean(summary.pending && summary.names && summary.namesLabel)
  if (!hasChanges && changesOpen) setChangesOpen(false)
  if (!hasNames && namesOpen) setNamesOpen(false)
  useEffect(
    () => () => {
      setChangesOpen(false)
      setNamesOpen(false)
    },
    [],
  )
  if (!summary.pending) {
    if (!props.reserve) return null
    return (
      <div className="st-bordered capa-space-unsaved" data-testid="capa-space-unsaved">
        <div className="capa-space-row">
          <StCaption icon="edit_note" text={summary.idle.mark} />
          <span className="capa-space-spacer" />
          <StPopover label="변경 내용" icon="notes" disabled help={summary.idle.detailsHelp}>
            {null}
          </StPopover>
          <StButton label="배치 저장" kind="primary" icon="save" disabled help={summary.idle.saveHelp} testId="capa-space-save" />
          <StPopover label="버리기" icon="undo" disabled help={summary.idle.discardHelp}>
            {null}
          </StPopover>
        </div>
      </div>
    )
  }
  return (
    <div className="st-bordered capa-space-unsaved" data-testid="capa-space-unsaved" data-pending>
      <div className="capa-space-row">
        <p className="capa-space-unsaved-title" data-testid="capa-space-unsaved-title">
          <Icon name="edit_note" />
          <strong>{summary.title}</strong> — {(summary.parts ?? []).join(' · ')}
        </p>
        <StPopover
          label="변경 내용"
          icon="notes"
          disabled={summary.fabOnly}
          help={summary.detailsHelp}
          width={640}
          testId="capa-space-details"
          onOpenChange={(open) => {
            if (!open) setNamesOpen(false)
          }}
        >
          {summary.fabOnly ? null : (
            <div className="capa-space-row capa-space-fields">
              <input
                className="st-text-input"
                aria-label={summary.noteLabel}
                placeholder={summary.notePlaceholder}
                value={note}
                onChange={(event) => setNote(event.currentTarget.value)}
                data-testid="capa-space-note"
              />
              <input
                className="st-text-input st-text-input-narrow"
                aria-label={summary.savedByLabel}
                placeholder={summary.savedByPlaceholder}
                maxLength={40}
                value={savedBy}
                onChange={(event) => setSavedBy(event.currentTarget.value)}
              />
            </div>
          )}
          {summary.changes && summary.changesLabel ? (
            <StExpander label={summary.changesLabel} open={changesOpen} onToggle={setChangesOpen}>
              {/* 지금 펼침 안 표 앞 띄움(toolbar_clearance 24px). */}
              <div className="capa-table-room" aria-hidden="true" />
              <RowsTable rows={summary.changes} />
            </StExpander>
          ) : null}
          {summary.names && summary.namesLabel ? (
            <StExpander label={summary.namesLabel} open={namesOpen} onToggle={setNamesOpen}>
              <div className="capa-table-room" aria-hidden="true" />
              <RowsTable rows={summary.names} />
            </StExpander>
          ) : null}
        </StPopover>
        <StButton
          label="배치 저장"
          kind="primary"
          icon="save"
          disabled={props.saving || summary.saveDisabled}
          help={summary.saveHelp}
          onClick={() => {
            props.onSave(note, savedBy)
          }}
          testId="capa-space-save"
        />
        <StPopover label="버리기" icon="undo" testId="capa-space-discard">
          <div className="capa-space-stack">
            <StButton label="모두 버리기" help={summary.discardAllHelp} onClick={() => props.onDiscard('all')} testId="capa-space-discard-all" />
            {summary.discardFab ? (
              <StButton label="FAB 배치만 버리기" help={summary.discardFabHelp} onClick={() => props.onDiscard('fab')} />
            ) : null}
          </div>
        </StPopover>
      </div>
      {summary.layoutLocked ? (
        <>
          {summary.lockedMark ? (
            <StCaption icon={summary.lockedMark.icon} text={summary.lockedMark.text} help={summary.lockedMark.help} testId="capa-space-save-locked" />
          ) : null}
          <div className="capa-space-row">
            <StButton
              label="배치 변경만 버리기"
              icon="layers_clear"
              help={summary.discardLayoutHelp}
              onClick={() => props.onDiscard('layout')}
              testId="capa-space-discard-layout"
            />
            {summary.loadLatest ? (
              <StButton
                label={summary.loadLatest.label}
                icon="swap_horiz"
                help={summary.loadLatest.help}
                disabled={props.saving}
                onClick={() => props.onDiscard('layout_latest')}
                testId="capa-space-discard-load-latest"
              />
            ) : null}
          </div>
        </>
      ) : null}
    </div>
  )
}
