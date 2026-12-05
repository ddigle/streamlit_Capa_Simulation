// Purpose: 「가용설비 붙여넣기」(큰 창 — 양식 내려받기 · 붙여넣기 글 칸 · 「붙여넣기 적용」) · 「입력 초기화」(작은 창 — 확인 체크) 팝업.
// 여는 회차의 알림(PA-01)과 결과 · 거절 알림(FL-01 · FL-04)은 서버가 지어 보낸다(결정 4) — 창 안에는 글을 두지
// 않는다(UI-NTF-09). 쓰기마다 멱등 키를 싣는다(같은 창의 두 번 누름 = 한 번 쓰기 — 지금 세대 칸의 짝).
import { useRef, useState } from 'react'
import { Icon } from '../../ui/Icon.tsx'
import { usePasteWindow } from '../reference_data/pasteWindow.tsx'
import type { Texts } from './api.ts'
import { Checkbox, Dialog, WithReason } from './widgets.tsx'

export function PasteDialog(props: {
  open: boolean
  /** 창 열기가 저장값을 다시 읽지 못해 거절된 창 — 제목 줄만 선다(지금 `_paste_dialog` 가 거절하고 돌아간 빈 st.dialog). */
  refused?: boolean
  texts: Texts
  templateHref: string
  templateName: string
  busy: boolean
  onApply: (text: string) => void
  onClose: () => void
}) {
  const [text, setText] = useState('')
  const area = useRef<HTMLTextAreaElement>(null)
  // 창 크기 손잡이 · 크기 기억(지금 render_paste_window — 창 오른쪽 · 아래 변과 모서리, 그 브라우저가 기억). 거절한 빈 틀에는 없다(지금 본문이
  // 손잡이를 세우기 전에 돌아감).
  const sizer = usePasteWindow(area, undefined, props.open && !props.refused)
  const empty = text.trim() === ''
  const close = () => {
    // 닫기(X · 바깥 · Esc)는 글 칸을 비운다 — 다시 열면 여는 알림이 다시 선다(지금 호스트가 글 칸 값을 지우는 것과 같다).
    setText('')
    props.onClose()
  }
  if (props.refused) {
    return <Dialog title={props.texts.paste_title} size="large" open={props.open} onClose={close} testId="stc-paste-dialog" />
  }
  return (
    <Dialog
      title={props.texts.paste_title}
      size="large"
      open={props.open}
      onClose={close}
      testId="stc-paste-dialog"
      style={sizer.dialogStyle}
      tail={sizer.handles}
      head={
        <a className="stc-button stc-button-row" href={props.templateHref} download={props.templateName} data-testid="stc-template">
          <Icon name="download" />
          <span>{props.texts.template}</span>
        </a>
      }
    >
      <textarea
        ref={area}
        style={sizer.textStyle}
        className="stc-paste-text"
        aria-label={props.texts.paste_text_label}
        value={text}
        onChange={(event) => setText(event.target.value)}
        data-testid="stc-paste-text"
      />
      <div className="stc-dialog-foot">
        <WithReason reason={empty ? props.texts.paste_empty_why : null}>
          <button
            type="button"
            className="stc-button stc-button-primary"
            disabled={empty || props.busy}
            onClick={() => props.onApply(text)}
            data-testid="stc-paste-apply"
          >
            {props.texts.paste_apply}
          </button>
        </WithReason>
      </div>
    </Dialog>
  )
}

export function ClearDialog(props: {
  open: boolean
  texts: Texts
  busy: boolean
  onClear: () => void
  onClose: () => void
}) {
  const [confirmed, setConfirmed] = useState(false)
  const close = () => {
    setConfirmed(false)
    props.onClose()
  }
  return (
    <Dialog title={props.texts.clear_title} size="small" open={props.open} onClose={close} testId="stc-clear-dialog">
      <Checkbox label={props.texts.clear_confirm} checked={confirmed} onChange={setConfirmed} testId="stc-clear-confirm" />
      <div className="stc-dialog-foot">
        <WithReason reason={confirmed ? null : props.texts.clear_confirm_help}>
          <button
            type="button"
            className="stc-button stc-button-primary"
            disabled={!confirmed || props.busy}
            onClick={() => {
              props.onClear()
              setConfirmed(false)
            }}
            data-testid="stc-clear-apply"
          >
            <Icon name="delete" />
            <span>{props.texts.clear_title}</span>
          </button>
        </WithReason>
      </div>
    </Dialog>
  )
}
