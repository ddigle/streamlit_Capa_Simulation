// Purpose: Space 저장 줄 — 「배치 편집」 켜기 · 건수 · 「변경 내용」 팝오버(메모 · 저장자 · 바뀐 호기 · 이름 바꿈) · 「적용」 · 「배치 저장」 · 「버리기 ▾」 한 줄.
// 줄은 배치 편집 중이거나 저장할 배치 변경이 있을 때 선다(켜기는 줄 왼쪽 끝). 배치 편집 중에 저장할 변경이
// 없으면 같은 줄을 잠근 채 세우고 켜기 뒤 글 자리는 비운다(첫 적용에 도면이 밀리지 않게 — UI-PRF-03, 빈 자리 — D7-LINES ③ 가). 「적용」 · 「편집 취소」 는 편집기(섬)의 숨은 두 단추를 누르고
// 잠김은 섬이 알린 적용 전 상태(`edits`)를 따른다. 칠한 단추는 다음 걸음 하나(적용 전 변경이 있으면 「적용」, 아니면 「배치 저장」).
// 글은 서버(`api.space_draft.summary`)와 섬이 짓는다. 지금 화면 `_render_unsaved_layout_panel` · `_render_idle_save_row`.
import { useEffect, useRef, useState, type ReactNode } from 'react'
import type { IslandEdits } from '../../space/bridge.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { Icon } from '../../ui/Icon.tsx'
import type { DraftSummary } from './api.ts'
import { FloorTableView } from './FloorTable.tsx'
import { StButton, StCaption, StExpander, StPopover } from './widgets.tsx'

const SCREEN = 'space_status'

export function UnsavedPanel(props: {
  summary: DraftSummary | null
  /** 줄 왼쪽 끝 「배치 편집」 켜기. */
  toggle: ReactNode
  /** 배치 편집 중인가 — 「적용」 · 메뉴 「적용 전」 묶음이 선다. */
  editing: boolean
  /** 섬이 알린 적용 전 상태(그린 편집기 · epoch 의 것 — 아직 없으면 null). */
  edits: IslandEdits | null
  saving: boolean
  onSave: (note: string, savedBy: string) => void
  onDiscard: (scope: 'all' | 'fab' | 'layout' | 'layout_latest') => void
  onApply: () => void
  onCancel: () => void
  /** 도면(섬)에 초점을 둔다 — 메뉴가 걷혀 초점이 갈 곳을 잃었고 「버리기 ▾」 도 잠길 때. */
  onFocusDrawing: () => void
}) {
  const { summary, editing, edits } = props
  const pending = Boolean(summary?.pending)
  const [note, setNote] = useScreenValue(SCREEN, 'unsaved.note', '')
  // 저장자는 다음 저장에 그대로 선다(같은 사람이 이어 저장한다 — 지금 저장자 칸).
  const [savedBy, setSavedBy] = useScreenValue(SCREEN, 'unsaved.savedBy', '')
  // 「바뀐 호기 n건」 · 「이름 바꿈」 펼침 열림 — 지금 키 단 st.expander(바뀐 호기)는 팝오버를 닫아도(팝오버 안은 회차마다 그려진다) 연 채
  // 남고, 그 표가 걷히는 회차(바뀐 것이 없음 · 상자 걷힘)나 다른 화면에 다녀오면 접힌 채 다시 선다(같은 화면 「비활성 층」 펼침 장면과 같은
  // 결). 키 없는 펼침(이름 바꿈 — render_name_changes)은 팝오버를 닫으면 접힌다(두 앱 장면 w12-space popover-s6 — 단추 · Esc 로 닫고
  // 다시 열기). 그래서 팝오버 밖(이 줄)이 쥐고, 표가 걷히면 · 화면이 숨으면 접고, 「이름 바꿈」 은 팝오버를 닫을 때도 접는다.
  const [changesOpen, setChangesOpen] = useState(false)
  const [namesOpen, setNamesOpen] = useState(false)
  // 「버리기 ▾」 메뉴 — 메뉴 안 단추를 누르면 닫는다(줄은 그대로 서 있다).
  const [discardOpen, setDiscardOpen] = useState(false)
  // 「버리기 ▾」 를 누르는 동안(누름 ~ 눌림). 그 누름이 연 「호기 정보」 칸을 확정해 버릴 것이 없어져도 누름이 끝날 때까지 단추를 잠그지
  // 않는다 — 누른 길이와 관계없이 메뉴가 열린다(C2-1 가). 메뉴가 열린 동안도 잠그지 않는다(같은 단추로 닫는다).
  const [pressing, setPressing] = useState(false)
  useEffect(() => {
    if (!pressing) return
    let timer = 0
    const release = () => {
      timer = window.setTimeout(() => setPressing(false), 0)
    }
    window.addEventListener('pointerup', release, true)
    window.addEventListener('pointercancel', release, true)
    return () => {
      window.removeEventListener('pointerup', release, true)
      window.removeEventListener('pointercancel', release, true)
      window.clearTimeout(timer)
    }
  }, [pressing])
  const rowRef = useRef<HTMLDivElement>(null)
  const hasChanges = Boolean(pending && summary?.changes && summary.changesLabel)
  const hasNames = Boolean(pending && summary?.names && summary.namesLabel)
  if (!hasChanges && changesOpen) setChangesOpen(false)
  if (!hasNames && namesOpen) setNamesOpen(false)
  useEffect(
    () => () => {
      setChangesOpen(false)
      setNamesOpen(false)
      setDiscardOpen(false)
    },
    [],
  )
  const live = editing ? edits : null
  // 다음 걸음 — 적용 전 변경이 있으면 「적용」 만 칠한다(「배치 저장」 은 그 뒤).
  const applyNext = Boolean(live && live.changed > 0)
  // 「버리기 ▾」 는 버릴 것이 있거나(적용 전 · 저장 전) 「호기 정보」 칸이 열려 있으면 선다 — 그 누름이 칸을 확정하고 메뉴를 연다(섬
  // 칸은 초점이 빠지면 확정된다).
  const discardable = pending || Boolean(live && (live.changed > 0 || live.cell))
  // 「적용」 도 칸이 열려 있으면 선다 — 누름이 칸을 확정하고(섬 칸은 초점이 빠지면 확정된다) 그 칸까지 적용한다(확정 뒤 섬 단추가 잠겨
  // 있으면 섬이 받지 않는다).
  const applyLock = live ? (live.cell ? '' : live.applyLock) : null
  const idle = summary?.idle
  const discardLocked = !discardable && !discardOpen && !pressing
  // 초점이 갈 곳을 잃었으면(문서 몸 · 잠긴 단추) 되돌린다 — 「버리기 ▾」 가 서 있으면 그 단추로, 아니면 도면으로(줄 왼쪽 끝 켜기는
  // 아니다 — 거기서 Space 를 누르면 배치 편집이 꺼진다).
  const refocus = (toDiscard: boolean) => {
    requestAnimationFrame(() => {
      const active = document.activeElement
      if (active && active !== document.body && !(active instanceof HTMLButtonElement && active.disabled)) return
      const discard = rowRef.current?.querySelector<HTMLButtonElement>('[data-testid="capa-space-discard"]')
      if (toDiscard && discard && !discard.disabled) discard.focus({ preventScroll: true })
      else props.onFocusDrawing()
    })
  }
  const pick = (run: () => void) => {
    setDiscardOpen(false)
    run()
  }
  return (
    // 「화면 고정」 맞춤 자리 표지(`data-space-lock-frame`) — 고정 중에도 이 줄이 도구 줄 · 도면과 한 틀로 남는다(섬 editor.js `lockAnchor`
    // — 2026-12-13 보드 D6-BULK ① 가).
    <div className="capa-space-unsaved" data-testid="capa-space-unsaved" data-pending={pending || undefined} data-space-lock-frame="">
      <div
        ref={rowRef}
        className="capa-space-row capa-space-saverow"
        onPointerDownCapture={(event) => {
          if (discardable && event.target instanceof Element && event.target.closest('[data-testid="capa-space-discard"]')) setPressing(true)
        }}
      >
        {props.toggle}
        {pending && summary ? (
          <p className="capa-space-unsaved-title" data-testid="capa-space-unsaved-title">
            <Icon name="edit_note" />
            <span className="capa-space-unsaved-text">
              <strong>{summary.title}</strong> — {(summary.parts ?? []).join(' · ')}
            </span>
          </p>
        ) : (
          // 저장할 것이 없으면 그 자리는 비운다 — 「저장할 배치 변경 없음」 글을 세우지 않는다(보드 D7-LINES ③ 가). 잠긴 단추의 까닭은 각
          // 단추 풍선(서버 쉬는 글)이 말한다.
          <span className="capa-space-spacer" />
        )}
        <StPopover
          label="변경 내용"
          icon="notes"
          disabled={!pending || summary?.fabOnly}
          help={pending ? summary?.detailsHelp : idle?.detailsHelp}
          width={640}
          testId="capa-space-details"
          onOpenChange={(open) => {
            if (!open) setNamesOpen(false)
          }}
        >
          {pending && summary && !summary.fabOnly ? (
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
          ) : null}
          {pending && summary?.changes && summary.changesLabel ? (
            <StExpander label={summary.changesLabel} open={changesOpen} onToggle={setChangesOpen}>
              {/* 지금 펼침 안 표 앞 띄움(toolbar_clearance 24px). */}
              <div className="capa-table-room" aria-hidden="true" />
              {/* 지금 st.dataframe 막대 — 팝오버 안이라 전체 화면은 없다. */}
              <FloorTableView table={summary.changes} label={summary.changesLabel} fullscreen={false} testId="capa-space-changes-table" />
            </StExpander>
          ) : null}
          {pending && summary?.names && summary.namesLabel ? (
            <StExpander label={summary.namesLabel} open={namesOpen} onToggle={setNamesOpen}>
              <div className="capa-table-room" aria-hidden="true" />
              <FloorTableView table={summary.names} label={summary.namesLabel} fullscreen={false} testId="capa-space-names-table" />
              {summary.namesNote ? <StCaption icon={summary.namesNote.icon} text={summary.namesNote.text} help={summary.namesNote.help} /> : null}
            </StExpander>
          ) : null}
        </StPopover>
        {editing ? (
          <StButton
            label="적용"
            kind={applyNext ? 'primary' : 'secondary'}
            icon="check"
            disabled={applyLock !== ''}
            help={applyLock || null}
            onClick={props.onApply}
            testId="capa-space-apply"
          />
        ) : null}
        <StButton
          label="배치 저장"
          kind={applyNext ? 'secondary' : 'primary'}
          icon="save"
          disabled={!pending || props.saving || Boolean(summary?.saveDisabled)}
          help={pending ? summary?.saveHelp : idle?.saveHelp}
          onClick={() => {
            props.onSave(note, savedBy)
          }}
          testId="capa-space-save"
        />
        <StPopover
          label="버리기"
          icon="undo"
          disabled={discardLocked}
          help={discardable ? null : idle?.discardHelp}
          open={discardOpen}
          onOpenChange={(open) => {
            setDiscardOpen(open)
            // 버릴 것 없이 열렸던 메뉴를 닫으면 단추가 잠긴다 — 초점은 도면으로.
            if (!open && !discardable) refocus(false)
          }}
          testId="capa-space-discard"
        >
          <div className="capa-space-stack capa-space-menu">
            {editing ? (
              <>
                <p className="capa-space-menu-head">적용 전</p>
                <StButton
                  label="편집 취소"
                  disabled={!live || Boolean(live.resetLock)}
                  help={live?.resetLock || summary?.cancelHelp}
                  onClick={() =>
                    pick(() => {
                      props.onCancel()
                      // 메뉴가 걷혀 초점이 갈 곳을 잃는다 — 저장 전 변경이 남아 「버리기 ▾」 가 그대로 서면 그 단추로, 아니면 도면으로.
                      refocus(pending)
                    })
                  }
                  testId="capa-space-cancel"
                />
                <p className="capa-space-menu-head">저장 전</p>
              </>
            ) : null}
            <StButton
              label="모두 버리기"
              disabled={!pending}
              help={pending ? summary?.discardAllHelp : idle?.discardHelp}
              onClick={() => pick(() => props.onDiscard('all'))}
              testId="capa-space-discard-all"
            />
            {pending && summary?.discardFab ? (
              <StButton label="FAB 배치만 버리기" help={summary.discardFabHelp} onClick={() => pick(() => props.onDiscard('fab'))} />
            ) : null}
          </div>
        </StPopover>
      </div>
      {pending && summary?.layoutLocked ? (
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
