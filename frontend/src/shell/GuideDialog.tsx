// Guide 대화상자 — 지금 화면의 Guide 원문(guides/<화면>.md)을 서버에서 받아 그린다. 한 번에 하나 · Esc 로 닫힘.
import { useEffect, useRef } from 'react'
import { useGuide } from '../api/queries.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import { Markdown } from '../ui/Markdown.tsx'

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
    <dialog ref={dialog} className="capa-dialog" data-key="page_guide_body" onClose={props.onClose}>
      <header className="capa-dialog-head">
        <h2>{guide.data?.title ?? SHELL_TEXT.guide}</h2>
        <button type="button" className="capa-button" onClick={props.onClose}>
          ×
        </button>
      </header>
      <div className="capa-dialog-body">
        {guide.data ? <Markdown text={guide.data.markdown} /> : guide.isError ? <p>{SHELL_TEXT.failed}</p> : null}
      </div>
    </dialog>
  )
}
