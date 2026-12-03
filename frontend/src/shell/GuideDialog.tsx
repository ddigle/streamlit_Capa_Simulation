// Purpose: Guide 대화상자 — 지금 화면의 Guide(guides/<화면>.md 를 서버가 푼 글 나무)를 받아 그리기만 한다.
// 한 번에 하나 · Esc · 가림막 누름으로 닫힘(공용 팝업 거동 — ui/modal.ts). 따라하기 가이드 옆 창의 「설정 사전」 이 누르는 숨은 단추
// (GuideSettingsTrigger)도 여기 둔다.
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

/** 따라하기 가이드 옆 창(정적 가이드 HTML)의 「설정 사전」 이 앱 창에서 찾아 누르는 숨은 단추 — 누르면 이 화면의 md 대화상자.
 *  그 창은 `.st-key-page_guide_trigger button`(지금 page_guide.TRIGGER_SELECTOR 의 사본 — 가이드 틀 template.html)을 찾으므로
 *  같은 선택자로 선다. Guide 가 서는 화면에만 둔다(지금 render_page_guide 가 숨은 버튼을 그리는 화면). 보이는 Guide 단추와
 *  data-key 가 겹치지 않게 data-key 를 달지 않는다. */
export function GuideSettingsTrigger(props: { onOpen: () => void }) {
  return (
    <div className="st-key-page_guide_trigger" hidden>
      <button type="button" tabIndex={-1} onClick={props.onOpen}>
        {SHELL_TEXT.guide}
      </button>
    </div>
  )
}
