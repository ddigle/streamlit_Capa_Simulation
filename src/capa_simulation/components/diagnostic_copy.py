# Purpose: Admin 진단 펼침 · 팝오버의 글 전체를 한 번에 복사하는 「복사」 · 「한 줄 복사」 단추와
# 글 도우미를 둔다.

"""진단 글 복사(설계 규칙 UI-NTF-10 — 확인 보드 AMB-19 (가)).

C-DEP 서버에는 셸도 로그도 없어 Admin 펼침(서버 시작 점검 · 통합인증 점검 · DB 동기화)과 모듈
상태 팝오버의 글을 사람이 리뷰로 옮긴다. Alarm 「로그」 의 「복사」 와 같은 꼴로 펼침 · 팝오버 맨
위에 단추 하나를 두어 표 · 값 줄을 통째로 글로 가져간다. Alarm 쪽 부품
(`alert_center_assets/alert_center.js`)은 그 판의 줄에 묶여 있어 같은 규약을 이 컴포넌트가 따로
든다 —

- 클립보드에 넣으면 「복사했습니다」 를 잠깐 보인다(`navigator.clipboard`).
- 막히면(보안 연결이 아님 · DRM) 글을 고른 채 읽기 전용 칸으로 펴고 Ctrl+C 를 청한다.
  `execCommand('copy')` 는 쓰지 않는다 — 막힌 클립보드에서도 참을 돌려 「복사했습니다」 가 거짓이
  된다.

단추 글이 곧 설명이라 보이는 문장을 더 두지 않는다. 누르는 일은 브라우저 안에서 끝나 서버로 보내지
않는다(회차가 돌지 않는다 — AGENTS 9장 「Components v2 의 브라우저 전용 보기 상태」).

복사 글은 평문이다 — 마크다운 꾸밈을 걷고(`plain_lines`), 표는 탭으로 나눈 줄이다(`table_lines` —
그대로 붙이면 Excel 칸에 들어간다). **복사 글은 밖으로 나가는 글이다** — 부르는 쪽은 리뷰에 옮기지
말아야 할 값을 싣지 않는다(통합인증 점검의 포털 등록값 셋 — `sso_status.status_text`, 서버 시작
점검의 pip 출력 주소 — `container_start_check.report_text`).

「한 줄 복사」(`render_line_copy`)는 리뷰 압축본에 그대로 옮길 한 줄(Admin 「배포 확인」 —
`deploy_check`)을 읽기 전용 칸에 보이고 옆 단추로 가져가는 꼴이다(운영 탐침의 「한 줄 복사」 와 같은
꼴). 클립보드 판정 구획(`// <diagnostic-copy>`)은 「복사」 와 함께 쓴다.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Final

import pandas as pd
import streamlit as st

from capa_simulation import alerts

COPY_LABEL: Final = "복사"
# 접힌 진단 펼침의 이름. 앱 안 — 코어 화면 오류 카드(`page_failure_card`) · 앱 시작 실패
# 판(`boot_stop`) · 문지기 없이 뜬 앱 판(`sso_identity`) — 은 개발자 몫
# (`admin_view.developer_notes_visible`)에만 세우고 서버 경로 · 원문 · 실행 명령을 싣는다. 로그인 전
# 시작 임시 화면(`scripts/container_stage.py`)은 누구나 펼치되 이름 · 수만 싣는다(보드 d9 (가)) —
# Streamlit 을 부르지 않아 로그인 화면 틀의 같은 글(`auth/page_frame.DIAGNOSTIC_LABEL`)을 쓰고
# 시험이 맞댄다.
ADMIN_DIAGNOSTIC_LABEL: Final = "개발자용 진단"
COPY_TITLE: Final = "이 펼침의 글을 통째로 복사"
COPIED_MESSAGE: Final = "복사했습니다"
MANUAL_MESSAGE: Final = "Ctrl+C 로 복사하세요"
COMPONENT_KEY_PREFIX: Final = "capa_diagnostic_copy_"
# 「복사했습니다」 가 머무는 시간 — Alarm 「로그」 의 복사와 같다.
_COPIED_MS: Final = 1800

_HTML: Final = f"""
<div class="capa-diag-copy">
  <button type="button" class="capa-diag-copy-button" title="{COPY_TITLE}">{COPY_LABEL}</button>
  <span class="capa-diag-copy-state" role="status"></span>
  <textarea class="capa-diag-copy-area" rows="8" readonly hidden aria-label="복사할 글"></textarea>
</div>
"""

# 색은 적지 않는다 — 테마 변수만 쓴다(`st.components.v2.component` 는 등록 때의 CSS 를 그대로 쓴다).
# 치수는 `st.button` 과 같다(높이 2.5rem · 글자 1rem · 안쪽 0.25rem 0.75rem). 글꼴은 물려받는다.
_CSS: Final = """
.capa-diag-copy {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.25rem 0.6rem;
  font-size: 1rem;
  color: var(--st-text-color);
}
.capa-diag-copy-button {
  min-height: 2.5rem;
  padding: 0.25rem 0.75rem;
  border: 1px solid var(--st-border-color);
  border-radius: var(--st-button-radius);
  background: var(--st-secondary-background-color);
  color: inherit;
  font: inherit;
  cursor: pointer;
}
.capa-diag-copy-button:hover {
  border-color: var(--st-primary-color);
  color: var(--st-primary-color);
}
.capa-diag-copy-button:focus-visible,
.capa-diag-copy-area:focus-visible {
  outline: 2px solid var(--st-primary-color);
  outline-offset: 1px;
}
.capa-diag-copy-state:empty {
  display: none;
}
.capa-diag-copy-area {
  flex: 1 0 100%;
  box-sizing: border-box;
  padding: 0.35rem 0.45rem;
  border: 1px solid var(--st-border-color);
  border-radius: var(--st-base-radius);
  background: var(--st-secondary-background-color);
  color: inherit;
  font-family: var(--st-code-font);
  font-size: 0.875rem;
  line-height: 1.4;
  resize: vertical;
}
"""

_CONSTANTS_JS: Final = f"""
const COPIED_MESSAGE = {COPIED_MESSAGE!r}
const MANUAL_MESSAGE = {MANUAL_MESSAGE!r}
const COPIED_MS = {_COPIED_MS}
"""

_COPY_TEXT_JS: Final = """
// <diagnostic-copy>
function copyText(win, nav, content, done, manual) {
  let clip = null
  try {
    const usable = win.isSecureContext && nav.clipboard
    clip = usable && typeof nav.clipboard.writeText === 'function' ? nav.clipboard : null
  } catch (error) {
    clip = null
  }
  if (!clip) {
    manual()
    return
  }
  try {
    clip.writeText(content).then(done, manual)
  } catch (error) {
    manual()
  }
}
// </diagnostic-copy>
"""

_JS: Final = (
    _CONSTANTS_JS
    + _COPY_TEXT_JS
    + """
export default function ({ parentElement, data }) {
  const button = parentElement.querySelector('.capa-diag-copy-button')
  const state = parentElement.querySelector('.capa-diag-copy-state')
  const area = parentElement.querySelector('.capa-diag-copy-area')
  const content = (data && data.text) || ''
  if (!area.hidden) area.value = content
  const done = () => {
    area.hidden = true
    state.textContent = COPIED_MESSAGE
    clearTimeout(state.__capaCopied)
    state.__capaCopied = setTimeout(() => {
      if (state.textContent === COPIED_MESSAGE) state.textContent = ''
    }, COPIED_MS)
  }
  const manual = () => {
    area.value = content
    area.hidden = false
    state.textContent = MANUAL_MESSAGE
    area.focus({ preventScroll: true })
    area.select()
  }
  button.onclick = () => copyText(window, navigator, content, done, manual)
}
"""
)

_COPY = st.components.v2.component("capa_diagnostic_copy", html=_HTML, css=_CSS, js=_JS)

LINE_COPY_LABEL: Final = "한 줄 복사"
LINE_COPY_TITLE: Final = "리뷰 압축본에 옮길 한 줄을 복사합니다."
LINE_TEXT_LABEL: Final = "알려 줄 한 줄"
LINE_COMPONENT_KEY_PREFIX: Final = "capa_line_copy_"

_LINE_HTML: Final = f"""
<div class="capa-line-copy">
  <textarea class="capa-line-copy-text" rows="2" readonly aria-label="{LINE_TEXT_LABEL}"></textarea>
  <button type="button" class="capa-line-copy-button" title="{LINE_COPY_TITLE}">
    {LINE_COPY_LABEL}
  </button>
  <span class="capa-line-copy-state" role="status"></span>
</div>
"""

# 칸은 줄을 꺾어 한 줄 전체가 보이게 한다(`field-sizing` 이 되는 브라우저는 글 높이만큼 — 아니면 두
# 줄 높이에 세로 굴림). 단추 치수는 「복사」 와 같다.
_LINE_CSS: Final = """
.capa-line-copy {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: 0.4rem 0.6rem;
  font-size: 1rem;
  color: var(--st-text-color);
}
.capa-line-copy-text {
  flex: 1 1 24rem;
  min-height: 2.5rem;
  box-sizing: border-box;
  padding: 0.35rem 0.5rem;
  border: 1px solid var(--st-border-color);
  border-radius: var(--st-base-radius);
  background: var(--st-secondary-background-color);
  color: inherit;
  font-family: var(--st-code-font);
  font-size: 0.875rem;
  line-height: 1.4;
  resize: vertical;
  field-sizing: content;
}
.capa-line-copy-button {
  min-height: 2.5rem;
  padding: 0.25rem 0.75rem;
  border: 1px solid var(--st-border-color);
  border-radius: var(--st-button-radius);
  background: var(--st-secondary-background-color);
  color: inherit;
  font: inherit;
  cursor: pointer;
}
.capa-line-copy-button:hover {
  border-color: var(--st-primary-color);
  color: var(--st-primary-color);
}
.capa-line-copy-button:focus-visible,
.capa-line-copy-text:focus-visible {
  outline: 2px solid var(--st-primary-color);
  outline-offset: 1px;
}
.capa-line-copy-state {
  align-self: center;
}
.capa-line-copy-state:empty {
  display: none;
}
"""

_LINE_JS: Final = (
    _CONSTANTS_JS
    + _COPY_TEXT_JS
    + """
export default function ({ parentElement, data }) {
  const text = parentElement.querySelector('.capa-line-copy-text')
  const button = parentElement.querySelector('.capa-line-copy-button')
  const state = parentElement.querySelector('.capa-line-copy-state')
  const content = (data && data.text) || ''
  text.value = content
  const done = () => {
    state.textContent = COPIED_MESSAGE
    clearTimeout(state.__capaCopied)
    state.__capaCopied = setTimeout(() => {
      if (state.textContent === COPIED_MESSAGE) state.textContent = ''
    }, COPIED_MS)
  }
  const manual = () => {
    state.textContent = MANUAL_MESSAGE
    text.focus({ preventScroll: true })
    text.select()
  }
  button.onclick = () => copyText(window, navigator, content, done, manual)
}
"""
)

_LINE_COPY = st.components.v2.component(
    "capa_line_copy", html=_LINE_HTML, css=_LINE_CSS, js=_LINE_JS
)


def plain_lines(lines: Iterable[str]) -> list[str]:
    """마크다운 줄 → 평문 줄(아이콘 · 코드 · 굵게 표지와 구두점 막음을 걷는다)."""
    return [alerts.plain_text(line) for line in lines]


def table_lines(frame: pd.DataFrame) -> list[str]:
    """표 → 탭으로 나눈 줄(머리 먼저). 빈 칸은 빈 글이다 — 「None」 글자를 쓰지 않는다."""
    cells = frame.astype(object).where(frame.notna(), "")
    rows = cells.itertuples(index=False, name=None)
    return ["\t".join(str(name) for name in frame.columns)] + [
        "\t".join(str(value) for value in row) for row in rows
    ]


def diagnostic_text(title: str, *blocks: Sequence[str]) -> str:
    """복사할 글 — 제목 줄 뒤에 묶음들을 빈 줄로 나눈다. 빈 묶음은 뺀다."""
    return "\n\n".join([title, *("\n".join(block) for block in blocks if block)])


def render_diagnostic_copy(text: str, *, key: str) -> None:
    """「복사」 단추. 복사가 막힌 환경의 글 칸도 이 자리에 펴진다. `key` 는 펼침마다 다르다."""
    _COPY(key=f"{COMPONENT_KEY_PREFIX}{key}", data={"text": text})


def render_line_copy(line: str, *, key: str) -> None:
    """읽기 전용 한 줄 칸과 「한 줄 복사」 단추. 막히면 칸의 글을 고른 채 Ctrl+C 를 청한다."""
    _LINE_COPY(key=f"{LINE_COMPONENT_KEY_PREFIX}{key}", data={"text": line})
