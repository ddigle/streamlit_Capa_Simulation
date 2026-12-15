// Purpose: 「가용설비 붙여넣기」(공용 붙여넣기 창 — 제목 옆 「붙여넣기 적용」 · 양식 내려받기 · 붙여넣기 글 칸) · 「입력 지우기」(작은 창 — 확인 체크) 팝업.
// 여는 회차의 알림(PA-01)과 결과 · 거절 알림(FL-01 · FL-04)은 서버가 지어 보낸다(결정 4) — 창 안에는 글을 두지
// 않는다(UI-NTF-09). 쓰기마다 멱등 키를 싣는다(같은 창의 두 번 누름 = 한 번 쓰기 — 지금 세대 칸의 짝).
import { useState } from 'react'
import { Icon } from '../../ui/Icon.tsx'
import { Dialog } from '../../ui/kit/Dialog.tsx'
import { PasteWindow } from '../../ui/kit/PasteWindow.tsx'
import type { Texts } from './api.ts'
import { Checkbox, WithReason } from './widgets.tsx'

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
  const empty = text.trim() === ''
  const close = () => {
    // 닫기(X · 바깥 · Esc)는 글 칸을 비운다 — 다시 열면 여는 알림이 다시 선다(지금 호스트가 글 칸 값을 지우는 것과 같다).
    setText('')
    props.onClose()
  }
  if (props.refused) {
    // 거절한 빈 틀에는 손잡이가 없다(지금 본문이 손잡이를 세우기 전에 돌아감).
    return <Dialog look="stc" size="lg" title={props.texts.paste_title} open={props.open} onClose={close} testId="stc-paste-dialog" />
  }
  // 공용 붙여넣기 창(ui/kit/PasteWindow — 옛 겉 stc): 제목 옆 작업 줄 왼쪽 「붙여넣기 적용」 · 그 오른쪽 「양식 다운로드」(보드 답 D2-POPUP P1),
  // 창 크기 손잡이 · 크기 기억은 다섯 붙여넣기 창 한 꼴.
  return (
    <PasteWindow
      look="stc"
      title={props.texts.paste_title}
      open={props.open}
      onClose={close}
      testId="stc-paste-dialog"
      actions={
        <>
          <WithReason reason={empty ? props.texts.paste_empty_why : null}>
            <button
              type="button"
              className="stc-button stc-button-primary stc-button-row"
              disabled={empty || props.busy}
              onClick={() => props.onApply(text)}
              data-testid="stc-paste-apply"
            >
              <Icon name="content_paste" />
              <span>{props.texts.paste_apply}</span>
            </button>
          </WithReason>
          <a className="stc-button stc-button-row" href={props.templateHref} download={props.templateName} data-testid="stc-template">
            <Icon name="download" />
            <span>{props.texts.template}</span>
          </a>
        </>
      }
    >
      <textarea
        className="stc-paste-text"
        aria-label={props.texts.paste_text_label}
        value={text}
        onChange={(event) => setText(event.target.value)}
        data-testid="stc-paste-text"
      />
    </PasteWindow>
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
    <Dialog look="stc" size="sm" title={props.texts.clear_title} open={props.open} onClose={close} testId="stc-clear-dialog">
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
