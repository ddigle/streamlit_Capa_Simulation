// Purpose: FAB 전체 아래 층 목록 — 보기(사용 층 표 · 접힌 「비활성 층 n개」, 행을 누르면 그 층을 연다)와 「사용 편집」(저장 줄 · 호기가 남은 층을 끌 때의 확인창 · 알림 · 동 머리 · 30줄 편집표).
// 지금 화면 `components/space_floor_list.py` 와 같은 칸 · 같은 규칙이고 글은 서버가 짓는다.
// 편집 초안(층 → 사유)은 화면 값 칸에 둔다 — 화면이 살아 있어 다른 탭에 다녀와도 그대로다(지금은 위젯 밖 세션 칸).
import { useMemo, useState } from 'react'
import { ConfirmDialog } from '../../ui/kit/ConfirmDialog.tsx'
import type { FloorStateAnswer, FloorStateEditor, ScreenData } from './api.ts'
import { FloorTableView, HeadCell } from './FloorTable.tsx'
import { StButton, StCaption, StExpander, StNotice, StToggle } from './widgets.tsx'

export type FloorDraft = Readonly<Record<string, string>>

export { cellText } from './FloorTable.tsx'

/** 편집표 사유 칸의 글 → 저장할 사유(동 머리 글이면 그 코드) — 서버도 같은 규칙으로 다시 읽는다. */
function reasonCode(text: string, editor: FloorStateEditor): string | null {
  const trimmed = text.trim()
  if (!trimmed) return null
  const coded = editor.bulk.find((item) => item.label === trimmed && item.value !== 'ACTIVE')
  return coded ? coded.value : trimmed
}

function labelOf(reason: string, editor: FloorStateEditor): string {
  return editor.bulk.find((item) => item.value === reason)?.label ?? reason
}

export function savedDraft(editor: FloorStateEditor): Record<string, string> {
  const draft: Record<string, string> = {}
  for (const row of editor.rows) {
    if (!row.use) draft[row.floor] = reasonCode(row.reason ?? '', editor) ?? 'UNUSED'
  }
  return draft
}

export function changedCount(draft: FloorDraft, saved: FloorDraft, editor: FloorStateEditor): number {
  return editor.rows.filter((row) => (draft[row.floor] ?? null) !== (saved[row.floor] ?? null)).length
}

/** 동 머리 지금 값 — 6개 층 모두 사용이면 ACTIVE, 모두 같은 옛 코드면 그 코드, 섞였거나 직접 적은 사유면 null. */
export function buildingState(draft: FloorDraft, building: string, editor: FloorStateEditor): string | null {
  const reasons = new Set(editor.rows.filter((row) => row.동 === building).map((row) => draft[row.floor] ?? null))
  if (reasons.size !== 1) return null
  const [only] = [...reasons]
  if (only === null || only === undefined) return 'ACTIVE'
  return editor.bulk.some((item) => item.value === only && item.value !== 'ACTIVE') ? only : null
}

function ReasonCell(props: { value: string; max: number; onCommit: (text: string) => void; label: string }) {
  const [typed, setTyped] = useState<string | null>(null)
  const commit = () => {
    if (typed !== null && typed !== props.value) props.onCommit(typed)
    setTyped(null)
  }
  return (
    <input
      className="st-df-input"
      aria-label={props.label}
      maxLength={props.max}
      value={typed ?? props.value}
      onChange={(event) => setTyped(event.currentTarget.value)}
      onBlur={commit}
      onKeyDown={(event) => {
        if (event.key === 'Enter') commit()
        if (event.key === 'Escape') setTyped(null)
      }}
    />
  )
}

function FloorStateEditTable(props: {
  editor: FloorStateEditor
  draft: FloorDraft
  onDraft: (draft: FloorDraft) => void
}) {
  const { editor, draft } = props
  const setRow = (floor: string, reason: string | null) => {
    const next = { ...draft }
    if (reason === null) delete next[floor]
    else next[floor] = reason
    props.onDraft(next)
  }
  return (
    <div className="st-dataframe st-data-editor" data-testid="capa-space-floor-editor">
      <table>
        <thead>
          <tr>
            <th>동</th>
            <th>층</th>
            <HeadCell kind="checkbox" help={editor.help.use}>
              사용
            </HeadCell>
            <HeadCell help={editor.help.reason}>사유</HeadCell>
            <HeadCell kind="number" help={editor.help.units}>
              호기
            </HeadCell>
            <HeadCell kind="number" help={editor.help.placed}>
              배치대수
            </HeadCell>
            <HeadCell kind="number" help={editor.help.unplaced}>
              미배치대수
            </HeadCell>
          </tr>
        </thead>
        <tbody>
          {editor.rows.map((row) => {
            const reason = draft[row.floor]
            const active = reason === undefined
            return (
              <tr key={row.floor} data-floor={row.floor}>
                <td data-locked>{row.동}</td>
                <td data-locked>{row.층}</td>
                <td data-kind="checkbox">
                  <input
                    type="checkbox"
                    aria-label={`${row.동} ${row.층} 사용`}
                    checked={active}
                    onChange={(event) => setRow(row.floor, event.currentTarget.checked ? null : (reason ?? 'UNUSED'))}
                  />
                </td>
                <td>
                  <ReasonCell
                    label={`${row.동} ${row.층} 사유`}
                    max={editor.reasonMax}
                    value={active ? '' : labelOf(reason, editor)}
                    onCommit={(text) => {
                      const code = reasonCode(text, editor)
                      // 사용 층에 사유를 적으면 그 사유로 끈다 · 비활성 층의 사유를 지우면 「사용 안 함」(비활성에는 늘 사유가 있다).
                      if (code !== null) setRow(row.floor, code)
                      else if (!active) setRow(row.floor, 'UNUSED')
                    }}
                  />
                </td>
                <td data-kind="number" data-locked>{row.units}</td>
                <td data-kind="number" data-locked>{row.placed.toLocaleString('en-US', { maximumFractionDigits: 4 })}</td>
                <td data-kind="number" data-locked>{row.unplaced.toLocaleString('en-US', { maximumFractionDigits: 4 })}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function Buildings(props: { editor: FloorStateEditor; draft: FloorDraft; onDraft: (draft: FloorDraft) => void }) {
  const { editor, draft } = props
  const setBuilding = (building: string, value: string) => {
    const next: Record<string, string> = {}
    for (const [floor, reason] of Object.entries(draft)) {
      if (!editor.rows.some((row) => row.floor === floor && row.동 === building)) next[floor] = reason
    }
    if (value !== 'ACTIVE') {
      for (const row of editor.rows) if (row.동 === building) next[row.floor] = value
    }
    props.onDraft(next)
  }
  return (
    <div className="st-buildings" data-testid="capa-space-floor-buildings">
      {editor.buildings.map((building) => {
        const state = buildingState(draft, building, editor)
        const rows = editor.rows.filter((row) => row.동 === building)
        const label =
          state === null ? `${building} · 사용 ${rows.filter((row) => draft[row.floor] === undefined).length}/${rows.length}` : building
        return (
          <fieldset key={building} className="st-segmented">
            <legend className="st-widget-label">{label}</legend>
            <div className="st-segmented-options">
              {editor.bulk.map((item) => (
                <button
                  key={item.value}
                  type="button"
                  aria-pressed={state === item.value}
                  onClick={() => state !== item.value && setBuilding(building, item.value)}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </fieldset>
        )
      })}
    </div>
  )
}

export function FloorList(props: {
  data: ScreenData['floorList']
  editor: FloorStateEditor | undefined
  editing: boolean
  onEditing: (value: boolean) => void
  draft: FloorDraft | null
  onDraft: (draft: FloorDraft | null) => void
  onOpen: (floor: string) => void
  onSave: (confirmed: [string, number][] | null) => Promise<FloorStateAnswer | null>
  notice: { kind: 'warning' | 'error' | 'info'; text: string } | null
  confirm: FloorStateAnswer['confirm'] | null
  onCancelConfirm: () => void
  saving: boolean
}) {
  const { data, editor } = props
  const saved = useMemo(() => (editor ? savedDraft(editor) : {}), [editor])
  const draft = props.draft ?? saved
  const toggle = data.toggle
  const locked = toggle.lock !== null
  return (
    <section className="capa-space-floor-list" data-testid="capa-space-floor-list">
      <div className="capa-space-floor-head">
        <StCaption text={data.label} help={data.help} />
        <span className="capa-space-spacer" />
        {toggle.visible ? (
          <StToggle
            label={toggle.label}
            checked={props.editing && !locked}
            disabled={locked}
            help={toggle.lock ?? toggle.help}
            onChange={props.onEditing}
            testId="capa-space-floor-edit"
          />
        ) : null}
      </div>
      {props.editing && editor ? (
        <div className="capa-space-floor-edit">
          <div className="capa-space-row">
            <StButton
              label="저장"
              kind="primary"
              icon="save"
              help={editor.help.save}
              disabled={props.saving}
              onClick={() => void props.onSave(null)}
              testId="capa-space-floor-save"
            />
            <StButton label="되돌리기" icon="undo" onClick={() => props.onDraft(null)} testId="capa-space-floor-revert" />
            <StCaption text={`바뀐 층 ${changedCount(draft, saved, editor)}개`} />
          </div>
          {/* 호기가 남은 층을 끄는 저장은 한 번 묻는다 — 서버가 지은 줄(층 · 호기 수)과 가정 시나리오 배치에 걸리는 줄. */}
          <ConfirmDialog
            open={props.confirm !== null}
            title="층 끄기"
            confirmLabel="끄고 저장"
            help={props.confirm?.help}
            busy={props.saving}
            onConfirm={() => void props.onSave(props.confirm?.floors ?? null)}
            onClose={props.onCancelConfirm}
            returnTo={() => document.querySelector<HTMLElement>('[data-testid="capa-space-floor-save"]')}
            name="space_floor_off"
            testId="capa-space-floor-confirm"
            confirmTestId="capa-space-floor-confirm-save"
          >
            <p>{props.confirm?.line}</p>
            {props.confirm?.overlays.map((line) => (
              <p key={line}>{line}</p>
            ))}
          </ConfirmDialog>
          {props.notice ? <StNotice kind={props.notice.kind} text={props.notice.text} testId="capa-space-floor-notice" /> : null}
          <Buildings editor={editor} draft={draft} onDraft={props.onDraft} />
          <FloorStateEditTable editor={editor} draft={draft} onDraft={props.onDraft} />
        </div>
      ) : (
        <>
          {props.notice ? <StNotice kind={props.notice.kind} text={props.notice.text} testId="capa-space-floor-notice" /> : null}
          <FloorTableView table={data.active} onOpen={props.onOpen} testId="capa-space-floor-table" />
          {data.inactive && data.inactiveLabel ? (
            // 열림은 펼침이 쥔다 — 층을 열거나 「사용 편집」 을 켜 이 표가 걷히면 · 다른 화면에 다녀오면 접힌다(지금 키 단 st.expander).
            <StExpander label={data.inactiveLabel} testId="capa-space-floor-inactive">
              {/* 표 도구 막대 띄움 — 막대가 바로 위 펼침 머리를 덮지 않게(지금 toolbar_clearance 24px). */}
              <div className="capa-table-room" aria-hidden="true" />
              <FloorTableView table={data.inactive} onOpen={props.onOpen} testId="capa-space-floor-table-inactive" />
            </StExpander>
          ) : null}
        </>
      )}
    </section>
  )
}
