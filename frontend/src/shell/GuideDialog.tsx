// Purpose: Guide 대화상자 — 지금 화면의 Guide(guides/<화면>.md 를 서버가 푼 글 나무)를 받아 그리기만 한다.
// 한 번에 하나 · Esc · 가림막 누름으로 닫힘(공용 팝업 거동 — ui/modal.ts).
import { useGuide } from '../api/queries.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import { GuideTree } from '../ui/GuideTree.tsx'
import { Icon } from '../ui/Icon.tsx'
import { MODAL_PROPS, useModal } from '../ui/modal.ts'

export function GuideDialog(props: { screen: string | null; onClose: () => void }) {
  const guide = useGuide(props.screen)
  // 여닫기 · 초점 · 가림막 누름은 공용 팝업 거동(ui/modal.ts — 지금 st.dialog).
  const dialog = useModal(Boolean(props.screen))
  return (
    <dialog ref={dialog} className="capa-dialog capa-dialog-st capa-guide-dialog" data-key="page_guide_body" onClose={props.onClose} {...MODAL_PROPS}>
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
