// 신규 리비전 저장 — 지금 사이드바 시나리오 칸 → 팝업 「신규 리비전 저장」 구획(새 리비전명 · 변경 메모 · 적용 전 편집 확인 ·
// 저장 단추)을 이 화면의 편집본(ws)으로 저장한다. 사이드바 시나리오 팝업 전체(불러오기 · 편집 되돌리기)는 껍데기 몫이라, 이 갈래는
// 생산 계획 화면이 보일 때만 시나리오 칸 누름에 이 구획을 건다. 저장하면 그 리비전이 올라온다(앱 전체 리비전 값을 바꾼다).
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { appStore } from '../../state/app.ts'
import { claimCondition } from '../../state/conditionClaims.ts'
import { Icon } from '../../ui/Icon.tsx'
import { saveRevision, SCREEN, type Period, type ScreenTexts, type WsSummary } from './api.ts'
import { Modal } from './dialogs.tsx'
import { flashAlert } from './GridTab.tsx'

const FIELD_SELECTOR = '[data-key="sidebar_scenario_field"]'

/** 사이드바 시나리오 칸 누름을 듣는다 — effect 라 화면이 숨으면(<Activity hidden>) 걷힌다. */
export function useScenarioFieldPress(onPress: () => void): void {
  useEffect(() => {
    const listener = (event: MouseEvent) => {
      const target = event.target instanceof Element ? event.target.closest(FIELD_SELECTOR) : null
      if (target) onPress()
    }
    document.addEventListener('click', listener)
    // 보이는 동안 시나리오 칸을 맡는다 — 껍데기 시나리오 팝업과 두 장이 겹쳐 열리지 않게.
    const release = claimCondition('scenario')
    return () => {
      document.removeEventListener('click', listener)
      release()
    }
  }, [onPress])
}

export function RevisionSaveDialog(props: {
  open: boolean
  ws: WsSummary
  period: Period
  texts: ScreenTexts
  onClose: () => void
  onWs: (ws: WsSummary) => void
}) {
  const { ws, period, texts } = props
  const queryClient = useQueryClient()
  const [name, setName] = useState('')
  const [note, setNote] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [line, setLine] = useState<{ text: string; kind: 'info' | 'error' | 'warning' } | null>(null)
  if (!props.open) return null

  const submit = async () => {
    if (busy) return
    setBusy(true)
    setLine(null)
    try {
      const reply = await saveRevision(ws.ws, { name, note, discard_confirmed: confirmed, expected_epoch: ws.epoch }, period)
      if (reply.refusal) {
        // 확인 없이 누른 저장 · 계산 판정 거절 — 팝업 안 그 자리(지금 st.warning · st.error).
        setLine({ text: reply.refusal.text, kind: reply.refusal.code === 'pending' ? 'warning' : 'error' })
        return
      }
      if (!reply.saved && reply.notice) {
        // 바꾼 것 없는 저장 — 칸은 그대로 두고 팝업 안에서 알린다(지금 st.info).
        setLine({ text: reply.notice.text, kind: 'info' })
        return
      }
      if (reply.notice) flashAlert(reply.notice, texts.title)
      if (reply.warning) flashAlert(reply.warning, texts.title)
      setName('')
      setNote('')
      setConfirmed(false)
      // 저장한 리비전을 올린다 — 리비전이 키에 든 질의(껍데기 상태 · 화면 값)가 새 리비전으로 다시 받는다.
      if (reply.revision_id) {
        queryClient.setQueryData([SCREEN, 'ws', reply.revision_id], { ...reply.ws, texts })
        appStore.getState().resolve(reply.revision_id, period ?? [0, 0])
      }
      if (reply.ws) props.onWs(reply.ws)
      props.onClose()
    } catch (error) {
      setLine({ text: error instanceof Error ? error.message : String(error), kind: 'error' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal title={texts.saveTitle} size="medium" onClose={props.onClose} dataKey="sidebar_revision_save" closeLabel={texts.close}>
      {ws.pending.length ? (
        <>
          <p className="capa-st-caption">
            <span className="capa-badge" data-color="orange">
              {texts.savePendingBadge}
            </span>{' '}
            {ws.pending.join(', ')}
          </p>
          <label className="capa-st-checkbox" title={texts.saveDiscardHelp}>
            <input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} data-key="sidebar_save_discards_pending_edits" />
            <span>{texts.saveDiscardLabel}</span>
          </label>
        </>
      ) : null}
      <div className="capa-st-form">
        <label className="capa-st-field">
          <span className="capa-st-label">{texts.saveName}</span>
          <input className="capa-st-input" value={name} placeholder={texts.saveNamePlaceholder} onChange={(event) => setName(event.target.value)} data-key="sidebar_revision_name" />
        </label>
        <label className="capa-st-field">
          <span className="capa-st-label">{texts.saveNote}</span>
          <textarea className="capa-st-textarea" style={{ height: 80 }} value={note} onChange={(event) => setNote(event.target.value)} data-key="sidebar_revision_note" />
        </label>
        <button type="button" className="capa-button capa-button-primary" title={texts.saveHelp} disabled={busy} onClick={() => void submit()} data-key="sidebar_revision_save_submit">
          <Icon name={texts.saveButton.icon} />
          {texts.saveButton.label}
        </button>
      </div>
      {line ? (
        <div className="capa-st-alert" data-kind={line.kind} role={line.kind === 'error' ? 'alert' : 'status'}>
          <Icon name={line.kind === 'info' ? 'info' : line.kind === 'warning' ? 'warning' : 'error'} />
          <span>{line.text}</span>
        </div>
      ) : null}
    </Modal>
  )
}
