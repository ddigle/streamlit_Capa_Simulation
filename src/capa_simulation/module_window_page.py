# Purpose: 새 앱 모듈 창(R1) 안 Streamlit 스크립트 — 켜진 모듈 화면을 지금 앱 감싸기로 돌린다.

"""모듈 창 손님 스크립트(모듈 호스트 — 설계 근거 modules.md 7장).

새 서버(`api.host`)가 `/m` 아래에 붙인 Streamlit 앱(`module_window.guest_app`)의 주 스크립트다.
새 화면(React)은 모듈 탭에서 `/m/mod-<id>-<slug>?embed=true` 를 창(iframe)으로 띄운다 — 모듈마다
창 하나이고, 같은 모듈의 다른 화면 탭을 고르면 창 안에서 화면만 바꾼다.

지금 `app.py` 가 모듈 화면에 해 주던 것 가운데 모듈에 필요한 것만 한다(modules.md 7장 표).

- 넓은 꼴(`set_page_config(layout="wide")`) · 테마(창 주소의 `?theme=` — `theme.begin_run`) ·
  껍데기 스타일 · 서체 · 강조 단추 색 — 지금 모듈 화면과 같은 모습.
- 켜진 모듈 화면만 `position="hidden"` 으로 등록한다(사이드바 · 탭 줄은 새 화면이 그린다). 고른
  화면은 `module_runtime.run_module_page` 로 감싼다 — 오류 카드 · 콜백 카드 · 접두 없는 키
  알림(MO-02)이 지금과 같은 함수다. 등록하다 실패한 화면은 지금 `navigation._module_pages` 처럼
  재시작까지 뺀다.
- 알림은 지금처럼 문서 안 표지(`data-capa-alerts`)로 낸다 — 새 화면이 창 문서를 읽어 제 알림 칸에
  싣는다(같은 출처라 부모가 창 문서를 읽는다).
- **하지 않는 것**: 부트스트랩 · 자동 갱신 · 입장 화면 · 요약 · 최신 확인 · 설비 핀 · 둘째
  벽(통합인증 꺼짐 시험 빌드) — 코어 DB 를 열지 않는다.

맨 앞(기본 화면)은 빈 자리 화면(`EMPTY_TEXT`)이다 — `st.navigation` 의 기본 화면은 제 주소가
뿌리(`/m/`)로 바뀌어 `mod-…` 주소로는 찾지 못하므로 모듈 화면을 기본 화면으로 두지 않는다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

import streamlit as st

from capa_simulation import alerts, module_failures, settings
from capa_simulation.components.accent_button_style import render_accent_button_style
from capa_simulation.components.app_header import render_shell_style
from capa_simulation.components.typography import render_typography_style
from capa_simulation.design import theme
from capa_simulation.module_runtime import run_module_page
from capa_simulation.module_window import EMPTY_PATH, EMPTY_TEXT, WINDOW_STYLE, root_page_links
from capa_simulation.navigation import PageSpec, module_page_specs
from capa_simulation.page_tabs_state import tab_label


def _absolute(path: str) -> str:
    """`st.Page` 는 상대 경로를 주 스크립트 폴더 기준으로 푼다 — 이 스크립트는 저장소 뿌리가 아니라
    `src/capa_simulation/` 에 있으므로 저장소 상대 경로(`modules/<id>/…`)를 절대 경로로 바꾼다."""
    candidate = Path(path)
    return str(candidate if candidate.is_absolute() else settings.PROJECT_ROOT / candidate)


# 오류 카드 「담당자용 진단」 의 복사 단추(`components/diagnostic_copy.py` 의 선언 이름).
_COPY_COMPONENT: Final = "capa_diagnostic_copy"


def _empty_page() -> None:
    st.caption(EMPTY_TEXT)


def _register_components() -> None:
    """모듈 화면 길의 Components v2 를 이 손님 런타임 등록부에 다시 선언한다(없을 때만).

    선언(`st.components.v2.component`)은 import 하는 순간의 런타임 등록부에 들어간다. 새 서버는
    손님 런타임이 서기 전에 같은 모듈을 들일 수 있어(Admin 「모듈 상태」 · 멈춤 판 창구가
    `diagnostic_copy` 를 들인다) 그 선언은 런타임 없는 임시 등록부에 들어가고, 손님 회차의 오류
    카드 복사 단추는 「Component … is not registered」 로 카드째 넘어진다 — 지금 앱은 모든 import 가
    런타임 안 회차에서 일어나 이 일이 없다. 같은 글(HTML · CSS · JS)로 다시 선언한다 — 단추 함수는
    부를 때 이름으로 등록부를 찾으므로 먼저 들인 쪽도 그대로 쓴다. 글은 그 모듈의 밑줄 이름이다(새
    서버가 지금 모듈 안쪽을 들여 쓰는 꼴 — 공개 함수로 올리기는 통합 몫)."""
    from streamlit.components.v2.get_bidi_component_manager import get_bidi_component_manager

    from capa_simulation.components import diagnostic_copy

    if get_bidi_component_manager().get(_COPY_COMPONENT) is None:
        st.components.v2.component(
            _COPY_COMPONENT,
            html=diagnostic_copy._HTML,
            css=diagnostic_copy._CSS,
            js=diagnostic_copy._JS,
        )


def _pages() -> tuple[dict[str | None, PageSpec], list[st.Page]]:
    """켜진 모듈 화면의 `st.Page` — 만들다 실패한 화면은 재시작까지 빼고 실패로 적는다(그 화면만
    빠지고 창은 선다)."""
    specs: dict[str | None, PageSpec] = {}
    pages: list[st.Page] = []
    for spec in module_page_specs():
        try:
            pages.append(st.Page(_absolute(spec.path), title=spec.title, url_path=spec.url_path))
        except Exception as error:  # 한 모듈 화면의 등록 실패가 창을 깨지 않는다
            module_id = spec.module or ""
            slug = (spec.url_path or "").removeprefix(f"mod-{module_id}-")
            module_failures.exclude_page(module_id, slug, type(error).__name__)
            module_failures.record_failure(
                module_id, page=slug, kind=type(error).__name__, where="load"
            )
            continue
        specs[spec.url_path] = spec
    return specs, pages


# 파비콘은 앱 표지 그대로 — 주지 않으면 Streamlit 이 화면 아이콘(`:material/…:`)을 바깥 글꼴
# 서버에서 받아 파비콘으로 건다(사내 PC 는 못 나간다). 화면 등록에도 아이콘을 싣지 않는다.
st.set_page_config(
    page_title=settings.APP_NAME, page_icon=str(settings.FAVICON_PATH), layout="wide"
)
theme.begin_run()
_register_components()
root_page_links()
render_shell_style()
render_typography_style()
render_accent_button_style()
st.html(WINDOW_STYLE)

specs, pages = _pages()
empty = st.Page(_empty_page, title=EMPTY_TEXT, url_path=EMPTY_PATH, default=True)
navigation = st.navigation([empty, *pages], position="hidden")
current = specs.get(navigation.url_path)
if current is None:
    navigation.run()
else:
    # 알림 「화면」 · 「그 화면으로」 — 지금 `app.py` 와 같은 탭 이름 · 주소(새 화면 탭 열쇠 낱말).
    alerts.note_page(tab_label(current), current.url_path or "")
    run_module_page(navigation.run, current)
