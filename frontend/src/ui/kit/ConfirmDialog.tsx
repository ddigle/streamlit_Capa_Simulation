// Purpose: 공용 확인창(규격 K1 confirm) — 잃을 것이 있을 때 한 번만 묻는 작은 팝업. 결과를 말하는 주 단추(위험이면 위험 칠) · 취소를 아래 줄에 두고, Enter 로는 확정하지 않는다.
// 확인 전에 할 일이 남은 확인창(확인 체크 등)은 `locked` 에 까닭을 주면 주 단추가 잠기고 풍선이 그 까닭을 말한다(UI-INP-07). 답을 기다리지 않는다 —
// 묻는 쪽이 물음을 상태로 쥐고, 확인 · 취소 · Esc · 가림막 · × 가 그 상태를 걷는다.
import { useEffect, useRef, type ReactNode } from 'react'
import { focusLost } from '../modal.ts'
import { Button } from './Button.tsx'
import { Dialog } from './Dialog.tsx'

export function ConfirmDialog(props: {
  open: boolean
  title: string
  /** 누르면 무엇이 되는지(되돌릴 수 없는 결과는 누르기 전에 보인다). */
  children: ReactNode
  /** 결과를 말하는 단추 글(「삭제」 · 「보내기」 — 예 · 아니오 · OK 는 쓰지 않음). */
  confirmLabel: string
  confirmIcon?: string | undefined
  /** 주 단추 풍선 — 누르면 무엇이 되는지 더 말할 것이 있을 때. */
  help?: string | null | undefined
  /** 아직 확정할 수 없는 까닭(확인 체크 전 등) — 주 단추를 잠그고 풍선으로 말한다. */
  locked?: string | null | undefined
  cancelLabel?: string | undefined
  danger?: boolean | undefined
  busy?: boolean | undefined
  onConfirm: () => void
  onClose: () => void
  /** 닫은 뒤 초점 자리 — 연 자리가 초점을 잃은 물음만(묻기 전 서버 답을 기다리며 잠긴 단추 · 고른 뒤 놓는 찾기 칸). 보통은 연 자리로 저절로 돌아간다. */
  returnTo?: (() => HTMLElement | null) | undefined
  /** 이름표 — 단추는 `<name>_confirm` · `<name>_cancel`. */
  name?: string | undefined
  testId?: string | undefined
  confirmTestId?: string | undefined
}) {
  const { open, returnTo } = props
  const shown = useRef(false)
  // 공용 팝업이 닫고 연 자리를 찾은 뒤(안쪽 효과가 먼저)에 본다.
  useEffect(() => {
    if (shown.current && !open && focusLost()) returnTo?.()?.focus({ preventScroll: true })
    shown.current = open
  }, [open, returnTo])
  return (
    <Dialog
      open={props.open}
      title={props.title}
      size="sm"
      kind="confirm"
      onClose={props.onClose}
      name={props.name}
      testId={props.testId}
      footer={
        <>
          <Button
            label={props.confirmLabel}
            icon={props.confirmIcon}
            kind={props.danger ? 'danger' : 'primary'}
            busy={props.busy}
            disabled={Boolean(props.locked)}
            why={props.locked}
            help={props.help}
            onClick={props.onConfirm}
            name={props.name ? `${props.name}_confirm` : undefined}
            testId={props.confirmTestId}
          />
          <Button label={props.cancelLabel ?? '취소'} onClick={props.onClose} name={props.name ? `${props.name}_cancel` : undefined} />
        </>
      }
    >
      {props.children}
    </Dialog>
  )
}
