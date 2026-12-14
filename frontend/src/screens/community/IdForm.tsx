// Purpose: 커뮤니티 아이디 폼 — 칸 하나 + 「들어가기」(Enter 로도) · 바꿀 때만 「취소」, 허브 거절 글은 입력 곁 한 줄(UI-NTF-03). 칸이 서면 초점을 둔다.
// 칸은 이름 줄 없이 안 안내 글이 이름과 예를 함께 말한다(자유 글 칸 한 꼴). 검사는 보낼 때 허브가 한다 — 한글 조합 중 글자는 거르지 않는다.
// Enter 는 폼 제출(브라우저 기본)이라 따로 키를 듣지 않는다.
import { useEffect, useRef, useState } from 'react'
import { Button } from '../../ui/controls.tsx'
import { Notice, TextInput } from '../../ui/stlike/stlike.tsx'
import { COMMUNITY_TEXT } from './texts.ts'

/** 칸 길이 상한 — 규칙(앞뒤 공백 뺀 2~12자)은 허브가 본다, 이것은 붙여넣기 넘침만 막는다. */
const INPUT_MAX = 32

export function IdForm(props: {
  initial: string
  /** 허브 거절 글(없으면 null). */
  refusal: string | null
  /** 보내고 답을 기다리는 중. */
  busy: boolean
  onSubmit: (name: string) => void
  /** 아이디 바꾸기에서만 — 처음 들어갈 때는 없다. */
  onCancel?: (() => void) | undefined
}) {
  const [value, setValue] = useState(props.initial)
  const box = useRef<HTMLDivElement>(null)
  const { refusal } = props
  // 칸이 서면 · 거절 글이 오면 그 칸에 초점(고쳐 다시 보내게).
  useEffect(() => {
    const input = box.current?.querySelector('input')
    input?.focus()
    if (refusal) input?.select()
  }, [refusal])
  const trimmed = value.trim()
  return (
    <form
      className="cm-form"
      data-key="community_name_form"
      onSubmit={(event) => {
        event.preventDefault()
        if (trimmed && !props.busy) props.onSubmit(trimmed)
      }}
    >
      <div className="cm-form-row">
        <div ref={box} className="cm-form-field">
          <TextInput
            label={COMMUNITY_TEXT.nameLabel}
            labelHidden
            placeholder={COMMUNITY_TEXT.namePlaceholder}
            value={value}
            maxLength={INPUT_MAX}
            name="community_name"
            onChange={setValue}
          />
        </div>
        <Button type="submit" kind="primary" label={COMMUNITY_TEXT.enter} busy={props.busy} disabled={!trimmed || props.busy} dataKey="community_enter" />
        {props.onCancel ? <Button kind="secondary" label={COMMUNITY_TEXT.cancel} dataKey="community_cancel" onClick={props.onCancel} /> : null}
      </div>
      {refusal ? <Notice kind="error">{refusal}</Notice> : null}
    </form>
  )
}
