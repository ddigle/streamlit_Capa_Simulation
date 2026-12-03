// Purpose: Guide 대화상자 — 지금 화면의 Guide(guides/<화면>.md 를 서버가 푼 글 나무)를 받아 그리기만 한다.
// 한 번에 하나 · Esc 로 닫힘.
import { useEffect, useRef } from 'react'
import { useGuide } from '../api/queries.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import { GuideTree } from '../ui/GuideTree.tsx'
import { Icon } from '../ui/Icon.tsx'

export function GuideDialog(props: { screen: string | null; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const guide = useGuide(props.screen)
  useEffect(() => {
    const element = dialog.current
    if (!element) return
    if (props.screen && !element.open) element.showModal()
    if (!props.screen && element.open) element.close()
  }, [props.screen])
  return (
    <dialog ref={dialog} className="capa-dialog capa-dialog-st capa-guide-dialog" data-key="page_guide_body" onClose={props.onClose}>
      <header className="capa-dialog-head">
        <h2>{guide.data?.heading ?? SHELL_TEXT.guide}</h2>
        <button type="button" className="capa-dialog-close" aria-label={SHELL_TEXT.close} title={SHELL_TEXT.close} onClick={props.onClose}>
          <Icon name="close" />
        </button>
      </header>
      <div className="capa-dialog-body">
        {guide.data ? <GuideTree blocks={guide.data.blocks} /> : guide.isError ? <p>{SHELL_TEXT.failed}</p> : null}
      </div>
    </dialog>
  )
}
