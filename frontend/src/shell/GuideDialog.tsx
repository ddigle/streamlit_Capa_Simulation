// Purpose: Guide 대화상자 — 지금 화면의 Guide(guides/<화면>.md 를 서버가 푼 글 나무)를 받아 그리기만 한다.
// 한 번에 하나 · Esc · 가림막 누름으로 닫힘(공용 팝업 부품 — ui/kit/Dialog). 따라하기 가이드 옆 창의 「설정 사전」 이 누르는 숨은 단추
// (GuideSettingsTrigger)도 여기 둔다. 다시 열면 그 화면에서 마지막으로 굴린 자리부터 — 굴림 칸은 대화상자 자신(머리도 함께 구름 —
// popup-head (가))이고 화면마다 이 탭 저장소(sessionStorage)에 둔다, 못 읽으면 맨 위(개편 shell-20 · UI-STA-04).
import { useGuide } from '../api/queries.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import { GuideTree } from '../ui/GuideTree.tsx'
import { Dialog } from '../ui/kit/Dialog.tsx'
import { LoadingLine } from '../ui/kit/StateLine.tsx'

/** 화면별 Guide 굴린 자리(이 브라우저 탭). */
export const GUIDE_SCROLL_KEY = 'capa-guide-scroll-v1'

function readScrolls(): Record<string, number> {
  try {
    const raw = window.sessionStorage.getItem(GUIDE_SCROLL_KEY)
    const parsed: unknown = raw ? JSON.parse(raw) : {}
    return parsed && typeof parsed === 'object' ? (parsed as Record<string, number>) : {}
  } catch {
    return {}
  }
}

/** 그 화면 Guide 의 마지막 굴린 자리 — 없거나 저장소를 못 읽으면 0(맨 위). */
export function guideScroll(screen: string): number {
  const top = readScrolls()[screen]
  return typeof top === 'number' && Number.isFinite(top) && top > 0 ? top : 0
}

/** 그 화면 Guide 의 굴린 자리를 적는다 — 저장소가 막히면 적지 않는다(다시 열면 맨 위). */
export function noteGuideScroll(screen: string, top: number): void {
  try {
    window.sessionStorage.setItem(GUIDE_SCROLL_KEY, JSON.stringify({ ...readScrolls(), [screen]: Math.max(0, Math.round(top)) }))
  } catch {
    // 막힌 저장소 — 다음에 열면 맨 위.
  }
}

export function GuideDialog(props: { screen: string | null; onClose: () => void }) {
  const guide = useGuide(props.screen)
  return (
    <Dialog
      look="guide"
      open={Boolean(props.screen)}
      title={guide.data?.heading ?? SHELL_TEXT.guide}
      closeLabel={SHELL_TEXT.close}
      onClose={props.onClose}
      name="page_guide_body"
      scroll={{ id: props.screen, ready: Boolean(guide.data), read: guideScroll, note: noteGuideScroll }}
    >
      {guide.data ? <GuideTree blocks={guide.data.blocks} /> : guide.isError ? <p>{SHELL_TEXT.failed}</p> : props.screen ? <LoadingLine /> : null}
    </Dialog>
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
