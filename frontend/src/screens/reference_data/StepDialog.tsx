// Purpose: 「STEP 추가·삭제」 팝업(large) — 지금 _step_dialog 꼴.
// 버려질 편집 값 줄 → 작업 고르기(STEP 추가 · STEP 삭제) → 경로 고르기 →
// 수요 변형 수 값 줄 → (추가: 신규 MCP_SEQ · 신규 STEP_SEQ / 삭제: 확인 체크) → 일괄 단추. 거부는 창 안 오류 상자(지금 st.error).
// 값은 경로 키이고 글자만 표시명이다(서버가 지은 고를 목록 그대로).
import { useId, useState, type ReactNode } from 'react'
import type { Source } from '../../api/queries.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { Icon } from '../../ui/Icon.tsx'
import { MODAL_PROPS, useModal } from '../../ui/modal.ts'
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
  // 연 동안만 서는 팝업 — 여닫기 · 초점 · 가림막 누름은 공용 팝업 거동(ui/modal.ts — 지금 st.dialog). 걷히면 연 자리로 초점.
  const dialog = useModal(true)
  // 팝업 이름은 보이는 제목(h2)에서 읽는다(aria-labelledby — 팝업 이름 한 길).
  const titleId = useId()
  const [mode, setMode] = useState<'add' | 'delete'>('add')
  const [routeId, setRouteId] = useState(routes[0]?.id ?? '')
  const [mcp, setMcp] = useState('')
  const [step, setStep] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [refusal, setRefusal] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const route = routes.find((item) => item.id === routeId) ?? routes[0]
  const droppedCells = props.dropped.reduce((sum, item) => sum + item.cells, 0)
  const dropHelp = droppedCells ? texts.dropHelp : undefined

  const submit = async () => {
    if (!route || busy) return
    setBusy(true)
    setRefusal(null)
    try {
      const reply = await changeStep(
        mode === 'add'
          ? { action: 'clone', route_id: route.id, new_mcp: mcp, new_step: step }
          : { action: 'delete', route_id: route.id, confirmed },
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
    <dialog ref={dialog} className="capa-dialog capa-dialog-large" data-key="capacity_step_dialog" aria-labelledby={titleId} onClose={props.onClose} {...MODAL_PROPS}>
      <header className="capa-dialog-head">
        <h2 id={titleId}>{texts.title}</h2>
        <button type="button" className="capa-button" aria-label="닫기" onClick={props.onClose}>
          <Icon name="close" />
        </button>
      </header>
      <div className="capa-dialog-body capa-step-body">
        {droppedCells ? (
          <p className="capa-caption">
            {(texts.dropped ?? '').replace('{n}', droppedCells.toLocaleString('en-US')).replace('{tables}', props.dropped.map((item) => item.label).join(' · '))}
          </p>
        ) : null}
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
        ) : (
          <label className="capa-check">
            <input type="checkbox" data-key="capacity_step_delete_confirm" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} />
            {texts.confirm}
          </label>
        )}
        <div className="capa-action-row">
          <SubmitTip text={dropHelp}>
            <button type="button" className="capa-button capa-button-primary" data-key="capacity_step_submit" disabled={busy} onClick={() => void submit()}>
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
      </div>
    </dialog>
  )
}
