// Purpose: 공용 확인창(규격 K1 confirm) — 잃을 것이 있을 때 한 번만 묻는 작은 팝업. 결과를 말하는 주 단추(위험이면 위험 칠) · 취소를 아래 줄에 두고, Enter 로는 확정하지 않는다.
import type { ReactNode } from 'react'
import { Button } from './Button.tsx'
import { Dialog, type DialogLook } from './Dialog.tsx'

export function ConfirmDialog(props: {
  open: boolean
  title: string
  /** 누르면 무엇이 되는지(되돌릴 수 없는 결과는 누르기 전에 보인다). */
  children: ReactNode
  /** 결과를 말하는 단추 글(「삭제」 · 「보내기」 — 예 · 아니오 · OK 는 쓰지 않음). */
  confirmLabel: string
  confirmIcon?: string | undefined
  cancelLabel?: string | undefined
  danger?: boolean | undefined
  busy?: boolean | undefined
  onConfirm: () => void
  onClose: () => void
  name?: string | undefined
  look?: DialogLook | undefined
}) {
  return (
    <Dialog
      open={props.open}
      title={props.title}
      size="sm"
      kind="confirm"
      onClose={props.onClose}
      name={props.name}
      look={props.look}
      footer={
        <>
          <Button
            label={props.confirmLabel}
            icon={props.confirmIcon}
            kind={props.danger ? 'danger' : 'primary'}
            busy={props.busy}
            onClick={props.onConfirm}
            name={props.name ? `${props.name}_confirm` : undefined}
          />
          <Button label={props.cancelLabel ?? '취소'} onClick={props.onClose} name={props.name ? `${props.name}_cancel` : undefined} />
        </>
      }
    >
      {props.children}
    </Dialog>
  )
}
