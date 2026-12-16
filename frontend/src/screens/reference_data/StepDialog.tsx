// Purpose: 「STEP 추가·삭제」 팝업(large) — 지금 _step_dialog 꼴.
// 버려질 편집 값 줄 → 작업 고르기(STEP 추가 · STEP 삭제) → 경로 고르기 →
// 수요 변형 수 값 줄 → (추가: 신규 MCP_SEQ · 신규 STEP_SEQ) → 일괄 단추. 삭제는 일괄 단추가 공용 확인창을 이 팝업 위에 세워 한 번 묻는다(지울
// 경로 · 결과 · 함께 버려지는 편집 줄). 거부는 창 안 오류 상자(지금 st.error).
// 값은 경로 키이고 글자만 표시명이다(서버가 지은 고를 목록 그대로).
import { useState, type ReactNode } from 'react'
import type { Source } from '../../api/queries.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { Icon } from '../../ui/Icon.tsx'
import { ConfirmDialog } from '../../ui/kit/ConfirmDialog.tsx'
import { Dialog } from '../../ui/kit/Dialog.tsx'
import { Tipped } from '../../ui/Tip.tsx'
import { changeStep, errorText, type RouteChoice, type WriteReply } from './api.ts'


/** 제출 단추 풍선 — 적용 안 한 편집을 버리는 회차의 까닭(지금 st.form_submit_button(help=) 의 Streamlit 풍선)을 공용 풍선 부품으로. 글이 없으면 단추 그대로. */
function SubmitTip(props: { text: string | undefined; children: ReactNode }) {
  if (!props.text) return <>{props.children}</>
  return (
    <Tipped text={props.text} className="capa-step-submit-tip">
      {props.children}
    </Tipped>
  )
}

export function StepDialog(props: {
  texts: Record<string, string>
  routes: RouteChoice[]
  source: Source
  dropped: { name: string; label: string; cells: number }[]
  onClose: () => void
  onDone: (reply: WriteReply) => void
}) {
  const { texts, routes } = props
  const [mode, setMode] = useState<'add' | 'delete'>('add')
  const [routeId, setRouteId] = useState(routes[0]?.id ?? '')
  const [mcp, setMcp] = useState('')
  const [step, setStep] = useState('')
  const [asking, setAsking] = useState(false)
  const [refusal, setRefusal] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const route = routes.find((item) => item.id === routeId) ?? routes[0]
  const droppedCells = props.dropped.reduce((sum, item) => sum + item.cells, 0)
  const dropHelp = droppedCells ? texts.dropHelp : undefined
  // 함께 버려지는 적용 안 한 편집 — 팝업 첫 줄과 확인창에 같은 줄을 둔다(좁은 창에서는 확인창이 팝업의 줄을 덮는다).
  const droppedLine = droppedCells
    ? (texts.dropped ?? '').replace('{n}', droppedCells.toLocaleString('en-US')).replace('{tables}', props.dropped.map((item) => item.label).join(' · '))
    : null

  const submit = async () => {
    if (!route || busy) return
    setAsking(false)
    setBusy(true)
    setRefusal(null)
    try {
      const reply = await changeStep(
        mode === 'add'
          ? { action: 'clone', route_id: route.id, new_mcp: mcp, new_step: step }
          : { action: 'delete', route_id: route.id, confirmed: true },
        props.source,
      )
      props.onDone(reply)
    } catch (error) {
      setRefusal(errorText(error, SHELL_TEXT.failed))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Dialog look="ref" size="lg" open title={texts.title} onClose={props.onClose} name="capacity_step_dialog">
        {droppedLine ? <p className="capa-caption">{droppedLine}</p> : null}
        <span className="capa-field-label">{texts.mode}</span>
        <div className="capa-segments" role="radiogroup" aria-label={texts.mode} data-key="capacity_step_mode">
          {(['add', 'delete'] as const).map((value) => (
            <button
              key={value}
              type="button"
              // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
              role="radio"
              aria-checked={mode === value}
              className="capa-segment"
              data-active={mode === value || undefined}
              onClick={() => setMode(value)}
            >
              {value === 'add' ? texts.add : texts.delete}
            </button>
          ))}
        </div>
        <label className="capa-field">
          <span className="capa-field-label">{texts.route}</span>
          <select className="capa-select" data-key="capacity_step_route" value={route?.id ?? ''} onChange={(event) => setRouteId(event.target.value)}>
            {routes.map((item) => (
              <option key={item.id} value={item.id}>
                {item.text}
              </option>
            ))}
          </select>
        </label>
        {route ? <p className="capa-caption">{(texts.variants ?? '').replace('{n}', route.variants.toLocaleString('en-US'))}</p> : null}
        {mode === 'add' ? (
          <>
            <label className="capa-field">
              <span className="capa-field-label">{texts.newMcp}</span>
              <input className="capa-input" data-key="capacity_step_new_mcp" placeholder={texts.newMcpHint} value={mcp} onChange={(event) => setMcp(event.target.value)} />
            </label>
            <label className="capa-field">
              <span className="capa-field-label">{texts.newStep}</span>
              <input className="capa-input" data-key="capacity_step_new_step" placeholder={texts.newStepHint} value={step} onChange={(event) => setStep(event.target.value)} />
            </label>
          </>
        ) : null}
        <div className="capa-action-row">
          <SubmitTip text={dropHelp}>
            <button type="button" className="capa-button capa-button-primary" data-key="capacity_step_submit" disabled={busy} onClick={() => (mode === 'add' ? void submit() : setAsking(true))}>
              <Icon name={mode === 'add' ? 'add' : 'delete'} />
              {mode === 'add' ? texts.submitAdd : texts.submitDelete}
            </button>
          </SubmitTip>
        </div>
        {refusal ? (
          <div className="capa-notice" data-kind="error" role="alert">
            <Icon name="error" />
            <span>{refusal}</span>
          </div>
        ) : null}
      </Dialog>
      <ConfirmDialog
        open={asking}
        title={texts.delete ?? ''}
        confirmLabel={texts.submitDelete ?? ''}
        confirmIcon="delete"
        danger
        onConfirm={() => void submit()}
        onClose={() => setAsking(false)}
        name="capacity_step_delete"
      >
        <p>{texts.confirm}</p>
        <p>{route?.text}</p>
        {droppedLine ? <p>{droppedLine}</p> : null}
      </ConfirmDialog>
    </>
  )
}
