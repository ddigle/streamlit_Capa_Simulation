// Purpose: 「Space 도면」 상자의 세션 줄 — 층 배치 편집이 잠긴 회차의 표지 한 마디(+ 「최신 rM 불러오기」) · 배치 빨리 감기 표지 · 가정 설비 시나리오 FAB 의 「공식으로 바꾸기」(지금 app_pages/space_status.py `_render_edit_lock_line` · `_render_switch_popover`).
// 잃을 것이
// 없으면 묻지 않고 바로 옮기고, 저장하지 않은 설비 편집이 있으면 팝오버 안 「변경을 버리고 불러오기」 체크 뒤다. 옮기기는 시나리오
// 관리 「설비 시나리오」 불러오기와 같은 길(설비 시나리오 활성화 창구 → 고른 쌍을 모든 창구 요청에 싣고 질의를 낡힘)이다.
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { discardEquipmentEdits, fetchEquipmentActivation, useEquipmentEdits } from '../../api/scenarioMgmt.ts'
import { appStore } from '../../state/app.ts'
import type { SessionLine, SessionMove } from './api.ts'
import { StButton, StCaption, StCheckbox, StPopover } from './widgets.tsx'

const STABLE_KEYS = new Set(['me', 'guide'])

function Move(props: {
  move: SessionMove
  gated: boolean
  discard: SessionLine['discard']
  testId: string
  onDone: (text: string) => void
  onFail: (text: string) => void
}) {
  const { move } = props
  const queries = useQueryClient()
  const [discard, setDiscard] = useState(false)
  const [busy, setBusy] = useState(false)
  const target = move.target
  const go = async () => {
    if (!target || (props.gated && !discard)) return
    setBusy(true)
    try {
      const done = await fetchEquipmentActivation(target.scenario, target.revision)
      if (props.gated) {
        await discardEquipmentEdits(done.scenario_id)
        appStore.getState().bumpEdits()
      }
      appStore.getState().setEquipment({ scenario: done.scenario_id, revision: done.schedule_revision_id })
      await queries.invalidateQueries({ predicate: (query) => !STABLE_KEYS.has(String(query.queryKey[0])) })
      props.onDone(move.done)
    } catch (error) {
      props.onFail(`설비 시나리오를 바꾸지 못했습니다: ${error instanceof Error ? error.message : String(error)}`)
    } finally {
      setBusy(false)
      setDiscard(false)
    }
  }
  if (!props.gated) {
    return (
      <StButton label={move.label} icon="swap_horiz" help={move.help} disabled={!target || busy} onClick={() => void go()} testId={props.testId} />
    )
  }
  return (
    <StPopover label={move.label} icon="swap_horiz" testId={`${props.testId}-popover`}>
      <div className="capa-space-stack">
        <StCheckbox label={props.discard.label} checked={discard} onChange={setDiscard} />
        <StButton
          label={move.label}
          kind="primary"
          help={discard ? move.help : `${props.discard.help} ${move.help}`}
          disabled={!discard || !target || busy}
          onClick={() => void go()}
          testId={props.testId}
        />
      </div>
    </StPopover>
  )
}

export function SessionLineView(props: { line: SessionLine; onDone: (text: string) => void; onFail: (text: string) => void }) {
  const { line } = props
  const moving = Boolean(line.action || line.official)
  const edits = useEquipmentEdits(moving)
  const gated = Boolean(edits.data?.unsaved)
  if (!line.mark && !moving) return null
  return (
    <div className="capa-space-stack" data-testid="capa-space-session-line">
      {line.official ? <Move move={line.official} gated={gated} discard={line.discard} testId="capa-space-switch-official" onDone={props.onDone} onFail={props.onFail} /> : null}
      {line.mark || line.action ? (
        <div className="capa-space-row">
          {line.mark ? <StCaption icon={line.mark.icon} text={line.mark.text} help={line.mark.help} testId="capa-space-session-mark" /> : null}
          {line.action ? <Move move={line.action} gated={gated} discard={line.discard} testId="capa-space-load-latest" onDone={props.onDone} onFail={props.onFail} /> : null}
        </div>
      ) : null}
    </div>
  )
}
