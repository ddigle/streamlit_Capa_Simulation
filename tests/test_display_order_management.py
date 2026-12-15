# Purpose: display order management 관련 정상·예외·회귀 동작을 검증한다.

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from alert_marks import active_state, infos, place_errors, successes
from streamlit.proto.Block_pb2 import Block as BlockProto
from streamlit.testing.v1 import AppTest

import capa_simulation.components.write_guard as write_guard
from capa_simulation.components.display_order_management import (
    DISPLAY_ORDER_EDITOR_KEY,
    DISPLAY_ORDER_NOTE_KEY,
)
from capa_simulation.components.table_toolbar import TABLE_TOOLBAR_ROOM
from capa_simulation.persistence.repository import DuckDBScenarioRepository


def test_display_order_management_renders_global_profile(tmp_path: Path) -> None:
    database_path = tmp_path / "display-order.duckdb"
    script = f'''
from pathlib import Path

import pandas as pd

from capa_simulation.components.display_order_management import render_display_order_management
from capa_simulation.persistence.repository import DuckDBScenarioRepository

repository = DuckDBScenarioRepository(Path(r"{database_path}"))
repository.initialize()
repository.initialize_global_display_order(
    pd.DataFrame(
        {{
            "페이지 구분": ["생산 계획", "생산 계획"],
            "탭 구분": ["환산", "환산"],
            "정렬우선순위": [1, 1],
            "분류컬럼": ["양산구분", "양산구분"],
            "정렬방식": ["사용자지정", "사용자지정"],
            "분류값": ["양산", "ER"],
            "값표시순서": [1, 2],
            "활성여부": ["Y", "Y"],
        }}
    )
)
render_display_order_management(repository)
'''

    app = AppTest.from_string(script).run(timeout=30)

    assert not app.exception
    assert len(app.get("download_button")) == 1
    assert len(app.get("file_uploader")) == 0
    # 붙여넣기는 작업 줄의 팝업이다.
    assert not any(widget.label == "표시순서 표 붙여넣기" for widget in app.text_area)
    app.button(key="display_order_open_paste").click().run(timeout=30)
    assert not app.exception
    assert any(widget.label == "표시순서 표 붙여넣기" for widget in app.text_area)
    assert len(app.dataframe) == 1
    assert any("공용 버전 v1" in caption.value for caption in app.caption)


def _label_script(database_path: Path, column: str = "거래선") -> str:
    """분류컬럼에 `column` 을 적은 프로필. 기본은 표시명(`거래선`)이라 저장하면 표시명 경고 한 줄이
    남는다 — 원본 컬럼명(`Customer`)을 주면 경고가 없는 같은 꼴이다."""
    return f'''
from pathlib import Path

import pandas as pd

from capa_simulation.components.display_order_management import render_display_order_management
from capa_simulation.persistence.repository import DuckDBScenarioRepository

repository = DuckDBScenarioRepository(Path(r"{database_path}"))
repository.initialize()
repository.initialize_global_display_order(
    pd.DataFrame(
        {{
            "페이지 구분": ["생산 계획"],
            "탭 구분": ["환산"],
            "정렬우선순위": [1],
            "분류컬럼": ["{column}"],
            "정렬방식": ["사용자지정"],
            "분류값": ["X"],
            "값표시순서": [1],
            "활성여부": ["Y"],
        }}
    )
)
render_display_order_management(repository)
'''


def _edit_first_order(app: AppTest, tab: str = "환산") -> None:
    """「생산 계획 › `tab`」 직접 편집 표 첫 줄의 값표시순서를 고친 것처럼 채운다(다음 회차가 그
    편집을 보낸다) — 고친 칸 없는 저장은 쓰지 않으므로(2026-11-01 개선 I5 넓힘) 저장 길을 지나게
    한다."""
    app.session_state[f"{DISPLAY_ORDER_EDITOR_KEY}::생산 계획::{tab}"] = {
        "edited_rows": {0: {"값표시순서": 2}},
        "added_rows": [],
        "deleted_rows": [],
    }


def _path_of(app: AppTest, matches: Callable[[Any], bool]) -> tuple[int, ...]:
    """`matches` 에 맞는 노드 하나의 델타 경로(본문 기준 자식 번호 차례)."""
    found: list[tuple[int, ...]] = []

    def walk(node: Any, path: tuple[int, ...]) -> None:
        if matches(node):
            found.append(path)
        for index, child in getattr(node, "children", {}).items():
            walk(child, (*path, index))

    walk(app.main, ())
    assert len(found) == 1, found
    return found[0]


def test_the_scope_pickers_stand_on_the_heading_line(tmp_path: Path) -> None:
    """범위 고르기 둘은 「직접 편집」 제목 줄 곁이다 — 전폭 두 줄로 표를 밀지 않는다(설계 규칙
    UI-LAY-11). 줄이 좁으면 flex 줄바꿈으로 내려앉는다."""
    app = AppTest.from_string(_label_script(tmp_path / "display-order-scope.duckdb"))
    app.run(timeout=30)
    assert not app.exception

    heading = _path_of(
        app,
        lambda node: (
            getattr(node, "type", "") == "markdown"
            and "직접 편집" in str(getattr(node, "value", ""))
        ),
    )
    page = _path_of(app, lambda node: getattr(node, "key", "") == "display_order_page")
    tab = _path_of(app, lambda node: getattr(node, "key", "") == "display_order_tab")

    # 제목은 공용 버전 줄과 한 칸(`render_profile_heading`)이고, 그 칸을 감싼 제 폭 칸이 고르기
    # 둘의 형제다(전폭이면 고르기가 줄 오른쪽 끝으로 밀린다).
    assert heading[:-3] == page[:-1] == tab[:-1]
    assert heading[-3] < page[-1] < tab[-1]
    line: Any = app.main
    for index in heading[:-3]:
        line = line.children[index]
    holder = line.children[heading[-3]]
    assert holder.proto.width_config.WhichOneof("width_spec") == "use_content"
    assert line.proto.flex_container.direction == BlockProto.FlexContainer.Direction.HORIZONTAL
    assert line.proto.flex_container.wrap


def test_a_long_change_memo_folds_the_version_line_instead_of_pushing_the_pickers(
    tmp_path: Path,
) -> None:
    """버전 줄은 사람이 적은 변경 메모(출처)를 싣는다. 메모가 길어도 고르기 둘이 다음 줄로 밀려 표
    위가 석 줄이 되지 않게, 서식이 제목 칸을 줄 폭에서 고르기 둘 몫을 뺀 폭까지만 넓히고 버전 줄을
    제목 곁에서 접는다. 줄이 고르기 둘과 제목 칸 바닥을 담지 못하면 제목 칸이 줄을 다 쓰고 고르기가
    내려앉는다(설계 규칙 UI-LAY-11 · UI-ACC-02). 실제 줄 수는 브라우저 배치라 서식의 꼴만 본다."""
    from capa_simulation.components import display_order_management as dom
    from capa_simulation.components.profile_caption import HEADING_KEY_PREFIX

    app = AppTest.from_string(_label_script(tmp_path / "display-order-fold.duckdb"))
    app.run(timeout=30)
    assert not app.exception

    line = _path_of(app, lambda node: getattr(node, "key", "") == dom.HEADING_ROW_KEY)
    holder = _path_of(app, lambda node: getattr(node, "key", "") == dom.HEADING_BOX_KEY)
    page = _path_of(app, lambda node: getattr(node, "key", "") == "display_order_page")
    heading = _path_of(
        app,
        lambda node: getattr(node, "key", "") == f"{HEADING_KEY_PREFIX}{dom.HEADING_PROFILE_KEY}",
    )
    assert holder[:-1] == line == page[:-1] and heading[: len(holder)] == holder

    css = dom.HEADING_ROW_CSS
    assert css in dom.DIRECT_EDITOR_STYLE
    assert dom.DIRECT_EDITOR_STYLE in [str(element.proto.body) for element in app.get("html")]
    assert dom.SCOPE_PICKERS_ROOM >= 2 * dom.SCOPE_PICKER_WIDTH + 2 * 14
    assert f"max-width: calc(100% - {dom.SCOPE_PICKERS_ROOM}px);" in css
    assert f"@container (max-width: {dom.SCOPE_PICKERS_ROOM + dom.HEADING_MIN_WIDTH}px)" in css
    assert f".st-key-{dom.HEADING_ROW_KEY} {{ container-type: inline-size; }}" in css
    assert f".st-key-{HEADING_KEY_PREFIX}{dom.HEADING_PROFILE_KEY} {{ flex-wrap: nowrap; }}" in css
    assert "flex-shrink: 1; min-width: 0;" in css
    assert "word-break: keep-all;" in css


def _block_of(app: AppTest, path: tuple[int, ...]) -> Any:
    node: Any = app.main
    for index in path:
        node = node.children[index]
    return node


def test_the_version_line_stands_beside_the_heading(tmp_path: Path) -> None:
    """공용 버전 줄은 「직접 편집」 제목 바로 옆 한 칸이다(2026-11-08 사용자 그림 메모 g18 — 표 위
    따로 서던 줄을 걷는다)."""
    app = AppTest.from_string(_label_script(tmp_path / "display-order-heading.duckdb"))
    app.run(timeout=30)
    assert not app.exception

    heading = _path_of(
        app,
        lambda node: (
            getattr(node, "type", "") == "markdown"
            and "직접 편집" in str(getattr(node, "value", ""))
        ),
    )
    version = _path_of(
        app,
        lambda node: (
            getattr(node, "type", "") == "caption"
            and "공용 버전 v1" in str(getattr(node, "value", ""))
        ),
    )
    assert heading[:-1] == version[:-1] and heading[-1] < version[-1]
    assert _block_of(app, heading[:-1]).proto.flex_container.direction == (
        BlockProto.FlexContainer.Direction.HORIZONTAL
    )


def test_the_scope_pickers_and_the_note_carry_their_names_without_label_rows(
    tmp_path: Path,
) -> None:
    """범위 고르기 둘과 변경 메모 칸은 이름 줄을 숨기고(접근성 이름은 남는다) 뜻은 다른 자리가
    말한다 — 고르기 둘은 「직접 편집」 제목 풍선(`SCOPE_HELP`), 메모 칸은 칸 안 안내
    글(`NOTE_PLACEHOLDER`)이 말한다. 옮긴 곳이 빠지면 그 뜻이 화면 어디에도 남지 않는다(설계
    규칙 UI-TXT-02). 범위 풍선은 두 칸의 자리를 「오른쪽」 이라 하지 않는다 — 줄 폭이 좁으면
    고르기가 제목 아래로 내려앉는다."""
    from capa_simulation.components import display_order_management as dom

    app = AppTest.from_string(_label_script(tmp_path / "display-order-names.duckdb"))
    app.run(timeout=30)
    assert not app.exception

    for key, label in (("display_order_page", "페이지 구분"), ("display_order_tab", "탭 구분")):
        picker = app.selectbox(key=key)
        assert picker.label == label
        assert picker.proto.label_visibility.value == picker.proto.label_visibility.COLLAPSED
    note = app.text_input(key=DISPLAY_ORDER_NOTE_KEY)
    assert note.label == "변경 메모"
    assert note.proto.label_visibility.value == note.proto.label_visibility.COLLAPSED
    assert note.placeholder == dom.NOTE_PLACEHOLDER
    assert dom.NOTE_PLACEHOLDER.startswith("변경 메모 · 예: ")
    [heading] = [item for item in app.markdown if "직접 편집" in str(item.value)]
    assert heading.proto.help == dom.SCOPE_HELP
    assert "페이지 구분" in dom.SCOPE_HELP and "탭 구분" in dom.SCOPE_HELP
    assert "오른쪽" not in dom.SCOPE_HELP and "왼쪽" not in dom.SCOPE_HELP


def test_the_csv_and_paste_buttons_share_the_save_row(tmp_path: Path) -> None:
    """표 위는 두 줄이다 — CSV 다운로드 · Excel 붙여넣기는 따로 줄을 세우지 않고 저장 · 메모 줄
    오른쪽 끝에 선다(2026-11-08 사용자 답 d7). 둘은 폼에 둘 수 없는 위젯이라 폼 바로 앞 칸이고(폼
    뒤면 표 안 Tab 이 칸마다 옮겨 가 둘이 표의 모든 칸 뒤로 밀린다), 서식이 그 칸을 저장 줄 높이에
    얹고 저장 줄은 그 폭만큼 비운다. 줄 맨 끝은 표 도구 막대 자리라 도구 칸도 그만큼 왼쪽에
    선다(2026-11-10 사용자 그림 메모 admin-order)."""
    from capa_simulation.components import display_order_management as dom

    app = AppTest.from_string(_label_script(tmp_path / "display-order-row.duckdb"))
    app.run(timeout=30)
    assert not app.exception

    box = _path_of(app, lambda node: getattr(node, "key", "") == dom.EDIT_BOX_KEY)
    tools = _path_of(app, lambda node: getattr(node, "key", "") == dom.EDIT_TOOLS_KEY)
    save_row = _path_of(app, lambda node: getattr(node, "key", "") == dom.SAVE_ROW_KEY)
    download = _path_of(app, lambda node: getattr(node, "key", "") == "display_order_download")
    paste = _path_of(app, lambda node: getattr(node, "key", "") == "display_order_open_paste")
    save = _path_of(
        app,
        lambda node: (
            getattr(node, "type", "") == "button"
            and getattr(node, "label", "") == "공용 표시순서 저장"
        ),
    )
    assert tools[:-1] == box and download[:-1] == paste[:-1] == tools
    assert save[: len(save_row)] == save_row and save_row[: len(box)] == box
    assert tools[-1] + 1 == save_row[len(box)], "도구 칸은 폼 바로 앞이다"
    styles = [str(element.proto.body) for element in app.get("html")]
    assert dom.DIRECT_EDITOR_STYLE in styles
    assert dom.ACTION_ROW_CSS in dom.DIRECT_EDITOR_STYLE
    room = f"{TABLE_TOOLBAR_ROOM}px"
    reserve = f"padding-right: calc({dom.ACTION_ROW_RESERVE_REM}rem + {room});"
    assert f".st-key-{dom.SAVE_ROW_KEY} {{\n  {reserve}" in dom.ACTION_ROW_CSS
    assert f"right: calc(1rem + {room});" in dom.ACTION_ROW_CSS
    assert "position: absolute;" in dom.ACTION_ROW_CSS
    # CSV · Excel 만 선 따로 줄이 없다 — 내려받기 단추는 이 문서에 하나이고 도구 칸 안이다.
    assert len(app.get("download_button")) == 1


def test_display_label_warning_survives_the_rerun_after_saving(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """저장 성공은 곧바로 `st.rerun()` 한다. 그 회차에 그린 경고는 화면에 닿지 않으므로
    다음 회차에 성공 문구와 함께 한 번 그리고, 그다음 회차에는 지운다. 성공 문구는 느린 둘째 누름의
    창(`TRAILING_PRESS_SECONDS`) 안이면 다시 서므로 그 창은 시험이 0 으로 정한다."""
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    app = AppTest.from_string(_label_script(tmp_path / "display-order-label.duckdb"))
    app.run(timeout=30)
    assert not app.exception
    assert not app.warning

    save = [button for button in app.button if button.label == "공용 표시순서 저장"]
    assert len(save) == 1
    _edit_first_order(app)
    save[0].click().run(timeout=30)

    assert not app.exception
    assert [element.value for element in successes(app)] == [
        "표시순서를 모든 시나리오의 공용 설정으로 저장했습니다."
    ]
    warnings = [element for element in app.warning if "화면 표시명을 적었습니다" in element.value]
    assert len(warnings) == 1
    assert "`거래선`" in warnings[0].value
    assert "`거래선` → `Customer`" in warnings[0].value
    assert warnings[0].icon == ":material/help:"

    app.run(timeout=30)
    assert not app.exception
    assert not successes(app)
    assert not any("화면 표시명을 적었습니다" in element.value for element in app.warning)


def test_a_slow_second_press_keeps_the_label_warning_of_the_save(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """느린 두 번 누름(둘째 누름이 첫 저장 뒤 새로 그린 같은 표에 닿는다)은 바뀐 것이 없어 쓰지
    않고 방금 성공을 다시 낸다(2026-11-01 개선 I5 넓힘). 그 저장의 표시명 경고도 같은 칸에 그대로
    남는다 — 앞 회차가 꺼내 그린 경고가 이 회차에 빠지면 성공만 남아 정렬이 조용히 걸리지 않는다."""
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 3600.0)
    database_path = tmp_path / "display-order-label-slow.duckdb"
    app = AppTest.from_string(_label_script(database_path))
    app.run(timeout=30)
    assert not app.exception
    _edit_first_order(app)
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=30)
    assert not app.exception
    assert DuckDBScenarioRepository(database_path).load_global_display_order().version == 2

    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=30)

    assert not app.exception
    assert not infos(app), [element.value for element in infos(app)]
    assert [element.value for element in successes(app)] == [
        "표시순서를 모든 시나리오의 공용 설정으로 저장했습니다."
    ]
    warnings = [element for element in app.warning if "화면 표시명을 적었습니다" in element.value]
    assert len(warnings) == 1
    assert "`거래선` → `Customer`" in warnings[0].value
    assert DuckDBScenarioRepository(database_path).load_global_display_order().version == 2


_UNCHANGED_PREFIX = "바뀐 것이 없습니다"


def _alert_path(app: AppTest, kind: str, text: str) -> tuple[int, ...]:
    """`kind`(info·warning) 알림 하나(`text` 를 담은)의 델타 경로."""
    return _path_of(
        app,
        lambda node: getattr(node, "type", "") == kind and text in str(getattr(node, "value", "")),
    )


def _editor_path(app: AppTest) -> tuple[int, ...]:
    """직접 편집 표(key 있는 편집표)의 델타 경로."""
    return _path_of(
        app,
        lambda node: str(getattr(node, "key", "") or "").startswith(
            f"{DISPLAY_ORDER_EDITOR_KEY}::"
        ),
    )


def _holder(editor: tuple[int, ...]) -> tuple[int, ...]:
    """편집표의 폼 안 자리 — 저장 줄 · 알림 칸의 형제다(표 앞 띄움 칸이 없다 — 표 도구 막대는 저장
    줄 오른쪽 끝 막대 자리 위에 선다)."""
    return editor


def test_an_unchanged_press_after_the_window_shows_the_label_warning_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """표시명(`거래선`)을 적어 저장한 뒤 창(`TRAILING_PRESS_SECONDS`)이 지나 같은 표로 다시
    누르면 쓰지 않고 「바뀐 것이 없습니다」 를 알린다. 저장 회차와 같은 표시명 경고도 저장 회차와
    같은 머리 칸에 선다(2026-11-02 결정 A3 「다시 보인다」 — 막지 않고 알리기만). 전에는 「바뀐 것이
    없습니다」 만 서서 표에 남은 표시명이 정렬에 걸리지 않는 것을 알 길이 없었다. 다음 회차(누르지
    않음)에는 둘 다 빠지고 아래 직접 편집의 자리는 그대로다."""
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    database_path = tmp_path / "display-order-label-after-window.duckdb"
    app = AppTest.from_string(_label_script(database_path))
    app.run(timeout=30)
    assert not app.exception
    editor_path = _editor_path(app)
    _edit_first_order(app)
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=30)
    assert not app.exception
    assert len([w for w in app.warning if "화면 표시명을 적었습니다" in w.value]) == 1
    assert DuckDBScenarioRepository(database_path).load_global_display_order().version == 2
    app.run(timeout=30)
    assert not any("화면 표시명을 적었습니다" in element.value for element in app.warning)

    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=30)

    assert not app.exception, [item.message for item in app.exception]
    assert not successes(app), [element.value for element in successes(app)]
    informed = [element.value for element in infos(app)]
    assert len(informed) == 1 and informed[0].startswith(_UNCHANGED_PREFIX), informed
    warnings = [element for element in app.warning if "화면 표시명을 적었습니다" in element.value]
    assert len(warnings) == 1
    assert "`거래선` → `Customer`" in warnings[0].value
    assert warnings[0].icon == ":material/help:"
    # 경고와 「바뀐 것이 없습니다」 는 같은 칸 — 폼 안 저장 줄 바로 아래다(2026-11-08 사용자 답
    # d5). 어느 쪽도 아래 직접 편집의 순번을 밀지 않는다.
    info_path = _alert_path(app, "info", _UNCHANGED_PREFIX)
    warning_path = _alert_path(app, "warning", "화면 표시명을 적었습니다")
    assert warning_path[:-1] == info_path[:-1] and info_path[-1] < warning_path[-1]
    holder = _holder(editor_path)
    assert info_path[: len(holder) - 1] == holder[: len(holder) - 1]
    assert _editor_path(app) == editor_path
    assert DuckDBScenarioRepository(database_path).load_global_display_order().version == 2

    app.run(timeout=30)
    assert not app.exception
    assert not infos(app), [element.value for element in infos(app)]
    assert not any("화면 표시명을 적었습니다" in element.value for element in app.warning)


@pytest.mark.parametrize(
    ("column", "expected_warnings"),
    [("거래선", ["`거래선` → `Customer`"]), ("Customer", [])],
)
def test_an_unchanged_press_warns_only_about_a_display_label_left_in_the_table(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    column: str,
    expected_warnings: list[str],
) -> None:
    """이 화면에서 저장한 적 없이(붙여넣기·옛 저장본) 표에 남은 분류컬럼도 바뀐 것 없는 누름이 같은
    판정(`display_label_mistakes`)으로 본다 — 표시명이면 「바뀐 것이 없습니다」 아래 경고 한 줄,
    원본 컬럼명이면 경고 없이 그 알림만. 어느 쪽도 쓰지 않는다(막지 않고 알리기만)."""
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    database_path = tmp_path / f"display-order-unchanged-{column}.duckdb"
    app = AppTest.from_string(_label_script(database_path, column))
    app.run(timeout=30)
    assert not app.exception
    assert not app.warning

    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=30)

    assert not app.exception, [item.message for item in app.exception]
    assert not successes(app), [element.value for element in successes(app)]
    informed = [element.value for element in infos(app)]
    assert len(informed) == 1 and informed[0].startswith(_UNCHANGED_PREFIX), informed
    warnings = [element.value for element in app.warning]
    assert len(warnings) == len(expected_warnings), warnings
    for text, expected in zip(warnings, expected_warnings, strict=True):
        assert "화면 표시명을 적었습니다" in text and expected in text
    assert DuckDBScenarioRepository(database_path).load_global_display_order().version == 1


def test_the_label_warning_stands_under_the_save_row_and_moves_no_editor(tmp_path: Path) -> None:
    """표시명 경고는 「바뀐 것이 없습니다」 와 같은 칸 — 폼 안 저장 줄 바로 아래다(2026-11-08 사용자
    답 d5 — 전에는 머리 칸에 서서 저장 단추를 밀었다). 경고가 생기고 빠져도 아래 직접 편집의 자리가
    그대로다.

    저장 회차는 `st.rerun()` 으로 끊기고 다음 회차에 경고가 생긴다. 그 사이 key 있는 편집표·저장
    단추가 경고 수만큼 밀리면 브라우저에 옛 자리의 흐린 사본이 남는다(AGENTS 9장 「조건부 알림」).
    회색 사본은 여기서 볼 수 없으므로 그 원인인 **자리 밀림**을 잰다.
    """
    app = AppTest.from_string(_label_script(tmp_path / "display-order-slot.duckdb"))
    app.run(timeout=30)
    assert not app.exception

    def places() -> tuple[tuple[int, ...], tuple[int, ...]]:
        return (
            _path_of(
                app,
                lambda node: (
                    getattr(node, "type", "") == "button"
                    and getattr(node, "label", "") == "공용 표시순서 저장"
                ),
            ),
            _path_of(
                app,
                lambda node: str(getattr(node, "key", "") or "").startswith(
                    f"{DISPLAY_ORDER_EDITOR_KEY}::"
                ),
            ),
        )

    before = places()
    _edit_first_order(app)
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=30)
    assert not app.exception
    assert any("화면 표시명을 적었습니다" in element.value for element in app.warning)
    assert places() == before
    warning = _alert_path(app, "warning", "화면 표시명을 적었습니다")
    save, editor = before[0], _holder(before[1])
    depth = len(editor) - 1
    assert warning[:depth] == editor[:depth], "저장 폼 안이다"
    assert save[depth] < warning[depth] < editor[depth], "저장 줄과 표 사이다"

    app.run(timeout=30)
    assert not any("화면 표시명을 적었습니다" in element.value for element in app.warning)
    assert places() == before


def test_the_unchanged_note_stands_right_under_the_save_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """「바뀐 것이 없습니다」 는 폼 안 저장 줄 바로 아래 칸이다 — 머리 칸에 서면 누른 단추와 표를
    밀어냈다(g8-16, 샘플 관측 65px). 칸은 늘 서 있어 글이 생기고 빠져도 단추 · 표의 순번이
    그대로다 — 순번이 밀리면 끊긴 회차의 옛 자리에 흐린 사본이 남는다(AGENTS 9장 「조건부
    알림」)."""
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    app = AppTest.from_string(_label_script(tmp_path / "unchanged-slot.duckdb", "Customer"))
    app.run(timeout=30)
    assert not app.exception

    def save_path() -> tuple[int, ...]:
        return _path_of(
            app,
            lambda node: (
                getattr(node, "type", "") == "button"
                and getattr(node, "label", "") == "공용 표시순서 저장"
            ),
        )

    before = (save_path(), _editor_path(app))
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=30)

    assert not app.exception
    note = _alert_path(app, "info", _UNCHANGED_PREFIX)
    assert (save_path(), _editor_path(app)) == before
    holder = _holder(before[1])
    depth = len(holder) - 1
    assert note[:depth] == holder[:depth], "저장 폼 안이다"
    assert before[0][depth] < note[depth] < holder[depth], "저장 줄과 표 사이다"

    app.run(timeout=30)
    assert not app.exception
    assert not infos(app)
    assert (save_path(), _editor_path(app)) == before


def test_a_rejected_save_is_reported_above_the_editor(tmp_path: Path) -> None:
    """거절된 저장의 오류는 표 **위**, 저장 버튼 바로 위에 선다.

    460px 표 아래에 그리면 화면 밖이라 저장을 눌러도 아무 일이 없는 것처럼 보였다(2026-10-05 E2E).
    """
    from capa_simulation.components import display_order_management

    database_path = tmp_path / "display-order-error.duckdb"
    script = f'''
from pathlib import Path

import pandas as pd

from capa_simulation.components import display_order_management
from capa_simulation.persistence.repository import DuckDBScenarioRepository

repository = DuckDBScenarioRepository(Path(r"{database_path}"))
repository.initialize()
repository.initialize_global_display_order(
    pd.DataFrame(
        {{
            "페이지 구분": ["생산 계획"],
            "탭 구분": ["환산"],
            "정렬우선순위": [1],
            "분류컬럼": ["제품정보"],
            "정렬방식": ["사용자지정"],
            "분류값": ["X"],
            "값표시순서": [1],
            "활성여부": ["Y"],
        }}
    )
)

def _reject(*_args, **_kwargs):
    raise ValueError("거절된 저장")

# 모듈 속성을 바꾸므로 그린 뒤 되돌린다 — 되돌리지 않으면 같은 프로세스의 다음 테스트 저장까지
# 이 함수가 막는다.
saving = display_order_management._save_global_display_order
display_order_management._save_global_display_order = _reject
try:
    display_order_management.render_display_order_management(repository)
finally:
    display_order_management._save_global_display_order = saving
'''
    app = AppTest.from_string(script).run(timeout=30)
    assert not app.exception
    _edit_first_order(app)
    next(button for button in app.button if button.label == "공용 표시순서 저장").click().run(
        timeout=30
    )

    assert not app.exception
    assert [element.value for element in app.error] == ["거절된 저장"]
    order = [
        "error" if type(node).__name__ == "Error" else "editor"
        for node in app.main
        if type(node).__name__ == "Error"
        or str(getattr(node, "key", None) or "").startswith(
            display_order_management.DISPLAY_ORDER_EDITOR_KEY
        )
    ]
    assert order.index("error") < order.index("editor"), order


def test_a_stored_case_clash_opens_the_tab_with_a_warning(tmp_path: Path) -> None:
    """검사 전에 저장된 `Top`·`TOP` 이 있어도 탭이 열리고, 겹친 값을 상태 알림(`AD-05` — 알림창 ·
    Alarm, 자리에 그리지 않는다)으로 알린다.

    탭이 저장 검증으로 열리지 않으면 그 값을 고칠 화면이 없다. 내려받기도 그대로 선다.
    """
    database_path = tmp_path / "display-order-clash.duckdb"
    script = f'''
from pathlib import Path

import pandas as pd

from capa_simulation.components.display_order_management import render_display_order_management
from capa_simulation.persistence import display_order_store
from capa_simulation.persistence._sql_helpers import connect
from capa_simulation.persistence.repository import DuckDBScenarioRepository

database = Path(r"{database_path}")
repository = DuckDBScenarioRepository(database)
repository.initialize()
if not database.with_suffix(".seeded").exists():
    with connect(database) as connection:
        display_order_store.insert_global_display_order(
            connection,
            pd.DataFrame(
                {{
                    "페이지 구분": ["부하량", "부하량"],
                    "탭 구분": ["환산", "환산"],
                    "정렬우선순위": [1, 1],
                    "분류컬럼": ["WF 구분", "WF 구분"],
                    "정렬방식": ["사용자지정", "사용자지정"],
                    "분류값": ["Top", "TOP"],
                    "값표시순서": [1, 2],
                    "활성여부": ["Y", "Y"],
                }}
            ),
            version=1,
            source="검사 전 저장본",
        )
    database.with_suffix(".seeded").write_text("1")
render_display_order_management(repository)
'''
    app = AppTest.from_string(script).run(timeout=30)

    assert not app.exception, [item.message for item in app.exception]
    assert len(app.get("download_button")) == 1
    assert not app.warning
    assert "부하량 › 환산 › WF 구분: Top · TOP" in _clash(app)

    # 그대로 저장하면 막히고 겹친 값을 알린다.
    next(button for button in app.button if button.label == "공용 표시순서 저장").click().run(
        timeout=30
    )
    assert not app.exception
    assert any("`Top` · `TOP`" in element.value for element in app.error)


def test_the_direct_editor_fixes_one_clashing_scope_while_another_remains(tmp_path: Path) -> None:
    """두 범위에 예전 겹침이 있을 때 직접 편집으로 한 범위를 고쳐 저장하면 저장된다(리뷰 재현).

    화면의 저장 사슬(`_save_global_display_order` → Repository)이 다른 범위의 겹침을 넘기지 않으면
    어느 범위를 고쳐도 막혔다. AppTest 는 편집표 칸을 고칠 수 없어, 이 스크립트 안에서만
    `st.data_editor` 가 「고친 표」(고른 범위의 첫 줄만 남긴 것)를 돌려주게 한다.
    """
    database_path = tmp_path / "display-order-two-clashes.duckdb"
    script = f'''
from pathlib import Path

import pandas as pd
import streamlit as st

from capa_simulation.components.display_order_management import render_display_order_management
from capa_simulation.persistence import display_order_store
from capa_simulation.persistence._sql_helpers import connect
from capa_simulation.persistence.repository import DuckDBScenarioRepository

database = Path(r"{database_path}")
repository = DuckDBScenarioRepository(database)
repository.initialize()
if not database.with_suffix(".seeded").exists():
    rows = []
    for tab in ("계획", "환산"):
        for order, value in enumerate(("Top", "TOP"), start=1):
            rows.append(
                {{
                    "페이지 구분": "부하량",
                    "탭 구분": tab,
                    "정렬우선순위": 1,
                    "분류컬럼": "WF 구분",
                    "정렬방식": "사용자지정",
                    "분류값": value,
                    "값표시순서": order,
                    "활성여부": "Y",
                }}
            )
    with connect(database) as connection:
        display_order_store.insert_global_display_order(
            connection, pd.DataFrame(rows), version=1, source="검사 전 저장본"
        )
    database.with_suffix(".seeded").write_text("1")

original_editor = st.data_editor


def _fixed_editor(frame, **kwargs):
    original_editor(frame, **kwargs)
    return frame.iloc[[0]].reset_index(drop=True)


st.data_editor = _fixed_editor
try:
    render_display_order_management(repository)
finally:
    st.data_editor = original_editor
'''
    app = AppTest.from_string(script).run(timeout=30)
    assert not app.exception, [item.message for item in app.exception]
    warning = _clash(app)
    assert "부하량 › 계획" in warning and "부하량 › 환산" in warning
    assert "범위마다 따로 고칠 수 있습니다" in warning
    assert app.selectbox(key="display_order_tab").value == "계획"

    next(button for button in app.button if button.label == "공용 표시순서 저장").click().run(
        timeout=30
    )

    assert not app.exception, [item.message for item in app.exception]
    assert not place_errors(app), [element.value for element in app.error]
    assert any("공용 설정으로 저장했습니다" in element.value for element in successes(app))
    # 고친 범위는 사라지고 남은 범위만 알린다.
    warning = _clash(app)
    assert "부하량 › 환산" in warning and "부하량 › 계획" not in warning


def test_fixing_the_last_clash_moves_no_editor(tmp_path: Path) -> None:
    """겹침은 상태 알림(`AD-05`)이라 본문에 칸을 두지 않는다 — 직접 편집으로 마지막 겹침을 고쳐
    저장하면 다음 회차에 알림이 해소돼도 아래 저장 단추·편집표의 자리가 그대로다.

    저장 회차는 `st.rerun()` 으로 끊기고 다음 회차에 경고가 빠진다. 그 사이 key 있는 편집표가 한 칸
    당겨지면 브라우저에 옛 자리의 흐린 사본이 남는다(AGENTS 9장 「조건부 알림」). 편집표 칸은
    AppTest 가 고칠 수 없어 이 스크립트 안에서만 `st.data_editor` 가 고른 범위의 첫 줄만 남긴 표를
    돌려준다.
    """
    database_path = tmp_path / "display-order-last-clash.duckdb"
    script = f'''
from pathlib import Path

import pandas as pd
import streamlit as st

from capa_simulation.components.display_order_management import render_display_order_management
from capa_simulation.persistence import display_order_store
from capa_simulation.persistence._sql_helpers import connect
from capa_simulation.persistence.repository import DuckDBScenarioRepository

database = Path(r"{database_path}")
repository = DuckDBScenarioRepository(database)
repository.initialize()
if not database.with_suffix(".seeded").exists():
    with connect(database) as connection:
        display_order_store.insert_global_display_order(
            connection,
            pd.DataFrame(
                {{
                    "페이지 구분": ["부하량", "부하량"],
                    "탭 구분": ["계획", "계획"],
                    "정렬우선순위": [1, 1],
                    "분류컬럼": ["WF 구분", "WF 구분"],
                    "정렬방식": ["사용자지정", "사용자지정"],
                    "분류값": ["Top", "TOP"],
                    "값표시순서": [1, 2],
                    "활성여부": ["Y", "Y"],
                }}
            ),
            version=1,
            source="검사 전 저장본",
        )
    database.with_suffix(".seeded").write_text("1")

original_editor = st.data_editor


def _fixed_editor(frame, **kwargs):
    original_editor(frame, **kwargs)
    return frame.iloc[[0]].reset_index(drop=True)


st.data_editor = _fixed_editor
try:
    render_display_order_management(repository)
finally:
    st.data_editor = original_editor
'''
    app = AppTest.from_string(script).run(timeout=30)
    assert not app.exception, [item.message for item in app.exception]
    assert app.selectbox(key="display_order_tab").value == "계획"
    assert "범위마다 따로 고칠 수 있습니다" in _clash(app)

    def places() -> tuple[tuple[int, ...], tuple[int, ...]]:
        return (
            _path_of(
                app,
                lambda node: (
                    getattr(node, "type", "") == "button"
                    and getattr(node, "label", "") == "공용 표시순서 저장"
                ),
            ),
            _path_of(
                app,
                lambda node: str(getattr(node, "key", "") or "").startswith(
                    f"{DISPLAY_ORDER_EDITOR_KEY}::"
                ),
            ),
        )

    before = places()
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=30)

    assert not app.exception, [item.message for item in app.exception]
    assert not place_errors(app), [element.value for element in app.error]
    assert any("공용 설정으로 저장했습니다" in element.value for element in successes(app))
    assert active_state(app, "AD-05") is None
    assert places() == before


def _version_check_script(database_path: Path) -> str:
    """표시순서 탭 한 장을 그리고, 저장본을 다시 읽어 마지막 줄에 적는다.

    마지막 줄은 「v<version>|분류값=값표시순서;…」 다.

    AppTest 는 편집표 칸을 고칠 수 없어 `st.data_editor` 가 「B 줄의 값표시순서를 99 로 고친 표」를
    돌려주게 한다. 저장 성공은 `st.rerun()` 으로 끝나 success 만으로는 저장 여부를 가릴 수 없다.
    """
    return f'''
from pathlib import Path

import pandas as pd
import streamlit as st

from capa_simulation.components.display_order_management import render_display_order_management
from capa_simulation.persistence.cache import load_global_display_order
from capa_simulation.persistence.repository import DuckDBScenarioRepository

database = Path(r"{database_path}")
repository = DuckDBScenarioRepository(database)
repository.initialize()
repository.initialize_global_display_order(
    pd.DataFrame(
        {{
            "페이지 구분": ["생산 계획"] * 3,
            "탭 구분": ["수율"] * 3,
            "정렬우선순위": [1, 1, 1],
            "분류컬럼": ["제품정보"] * 3,
            "정렬방식": ["사용자지정"] * 3,
            "분류값": ["A", "B", "C"],
            "값표시순서": [1, 2, 3],
            "활성여부": ["Y", "Y", "Y"],
        }}
    )
)

original_editor = st.data_editor


def _edited_editor(frame, **kwargs):
    original_editor(frame, **kwargs)
    edited = frame.copy()
    edited.loc[edited["분류값"].eq("B"), "값표시순서"] = 99
    return edited


st.data_editor = _edited_editor
try:
    render_display_order_management(repository)
finally:
    st.data_editor = original_editor
profile = load_global_display_order(str(database))
scope = profile.rules.loc[profile.rules["탭 구분"].eq("수율")]
st.text(
    "v%d|%s"
    % (
        profile.version,
        ";".join(
            "%s=%d" % (value, order) for value, order in zip(scope["분류값"], scope["값표시순서"])
        ),
    )
)
'''


def _delete_row_as_another_session(database_path: Path, value: str) -> None:
    """다른 세션이 같은 범위의 줄 하나를 지우고 먼저 저장한다(화면과 같은 저장소 길)."""
    from capa_simulation.persistence.cache import clear_global_display_order_cache
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    repository = DuckDBScenarioRepository(database_path)
    current = repository.load_global_display_order().rules
    repository.replace_global_display_order(
        current.loc[current["분류값"].ne(value)].reset_index(drop=True),
        source="다른 세션의 저장",
    )
    clear_global_display_order_cache()


def test_direct_edit_save_refuses_to_overwrite_a_newer_shared_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A 가 직접 편집 표를 연 뒤 B 가 같은 범위의 줄을 지우고 저장했다. A 의 저장은 막히고 B 의
    저장본이 남는다(Proc Rename 과 같은 버전 대조). 대조가 없으면 남의 저장으로 바뀐 줄 때문에
    편집표가 새로 서며 A 의 편집을 버린 채 version 만 올리고 「저장했습니다」를 띄웠다
    (2026-10-26 E2E). 그 회차가 그린 최신 저장본에서 다시 누르면 저장된다."""
    from capa_simulation.persistence.cache import clear_global_display_order_cache

    database_path = tmp_path / "display-order-conflict.duckdb"
    clear_global_display_order_cache()
    app = AppTest.from_string(_version_check_script(database_path)).run(timeout=60)
    assert not app.exception, [item.message for item in app.exception]
    assert app.text[-1].value == "v1|A=1;B=2;C=3"

    _delete_row_as_another_session(database_path, "C")
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=60)

    assert not app.exception, [item.message for item in app.exception]
    errors = [str(error.value) for error in app.error]
    assert any("다른 사용자가 먼저 표시순서를 저장해" in text for text in errors), errors
    assert not successes(app), [element.value for element in successes(app)]
    assert app.text[-1].value == "v2|A=1;B=2"

    # 새 화면을 보고 다시 누른 저장이다 — 거부 직후 둘째 누름의 창(`TRAILING_PRESS_SECONDS`)이
    # 지났다. AppTest 의 회차 사이는 그 창보다 짧아 창은 시험이 정한다.
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=60)
    assert not app.exception, [item.message for item in app.exception]
    assert not place_errors(app), [str(error.value) for error in app.error]
    assert app.text[-1].value == "v3|A=1;B=99"
    clear_global_display_order_cache()


def test_a_double_press_after_a_newer_shared_profile_keeps_the_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """B 가 먼저 저장한 뒤 A 가 옛 화면에서 「공용 표시순서 저장」을 빠르게 두 번 누른다(Proc Rename
    과 같은 꼴). 첫 누름은 거부되고 그 회차가 출발점을 지운다. 둘째 누름은 옛 화면의 편집을 든 채
    최신 version 으로 대조를 지나 B 의 저장을 덮을 수 있었다. 거부 직후의 둘째 누름은 저장하지 않고
    그 거부를 다시 알린다. AppTest 는 두 요청을 겹칠 수 없어 누른 화면의 위젯 값을 한 번 더 보낸다.
    """
    from capa_simulation.persistence.cache import clear_global_display_order_cache
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    # 부하가 크면 두 회차 사이가 창보다 길어진다 — 창은 시험이 정한다.
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 3600.0)
    database_path = tmp_path / "display-order-conflict-double.duckdb"
    clear_global_display_order_cache()
    app = AppTest.from_string(_version_check_script(database_path)).run(timeout=60)
    assert app.text[-1].value == "v1|A=1;B=2;C=3"

    _delete_row_as_another_session(database_path, "C")
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    pressed = app._tree.get_widget_states()
    app.run(timeout=60)
    assert any("다른 사용자가 먼저 표시순서를 저장해" in str(error.value) for error in app.error)

    app._run(widget_state=pressed)

    assert not app.exception, [item.message for item in app.exception]
    errors = [str(error.value) for error in app.error]
    assert len(errors) == 1 and "다른 사용자가 먼저 표시순서를 저장해" in errors[0], errors
    assert not successes(app), [element.value for element in successes(app)]
    assert app.text[-1].value == "v2|A=1;B=2"
    stored = DuckDBScenarioRepository(database_path).load_global_display_order()
    assert stored.source == "다른 세션의 저장"
    clear_global_display_order_cache()


def test_a_single_press_after_a_held_double_press_saves_the_display_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """남의 저장 뒤 옛 화면 두 번 누름이 둘 다 거부된 다음, 최신 화면을 보고 한 번 누른 저장은
    저장된다(Proc Rename 과 같은 2026-10-27 E2E). 둘째 누름이 거부 뒤 회차를 끊고 거부 표지에 걸려
    끝나도 그 회차가 그린 최신 version 을 본 값으로 적는다. 끊긴 회차는 본 version 을 옛 값으로
    되살려 흉내 낸다."""
    from capa_simulation.persistence.cache import clear_global_display_order_cache
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 3600.0)
    database_path = tmp_path / "display-order-conflict-held.duckdb"
    clear_global_display_order_cache()
    app = AppTest.from_string(_version_check_script(database_path)).run(timeout=60)
    assert app.text[-1].value == "v1|A=1;B=2;C=3"

    _delete_row_as_another_session(database_path, "C")
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    pressed = app._tree.get_widget_states()
    app.run(timeout=60)
    assert any("다른 사용자가 먼저 표시순서를 저장해" in str(error.value) for error in app.error)

    app.session_state["display_order_base_version"] = 1
    app._run(widget_state=pressed)
    assert any("다른 사용자가 먼저 표시순서를 저장해" in str(error.value) for error in app.error)
    assert DuckDBScenarioRepository(database_path).load_global_display_order().version == 2

    # 거부 표지의 창이 지났다 — 최신 화면을 보고 다시 누른 저장이다.
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=60)

    assert not app.exception, [item.message for item in app.exception]
    assert not place_errors(app), [str(error.value) for error in app.error]
    assert app.text[-1].value == "v3|A=1;B=99"
    clear_global_display_order_cache()


def _memo(app: AppTest) -> Any:
    """변경 메모 칸 — 저장에 성공해도 key 가 그대로다."""
    return app.text_input(key=DISPLAY_ORDER_NOTE_KEY)


def test_a_refused_direct_edit_save_keeps_the_typed_note(tmp_path: Path) -> None:
    """남의 저장에 거부된 저장은 적은 메모를 지우지 않는다."""
    from capa_simulation.persistence.cache import clear_global_display_order_cache

    database_path = tmp_path / "display-order-note-refused.duckdb"
    clear_global_display_order_cache()
    app = AppTest.from_string(_version_check_script(database_path)).run(timeout=60)

    _delete_row_as_another_session(database_path, "C")
    _memo(app).set_value("거부될 메모")
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=60)

    assert not app.exception, [item.message for item in app.exception]
    assert any("다른 사용자가 먼저" in str(error.value) for error in app.error)
    assert _memo(app).value == "거부될 메모"
    clear_global_display_order_cache()


def test_a_double_press_that_cut_the_first_run_still_empties_the_direct_edit_note(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """둘째 누름이 첫 저장의 뒷정리를 끊으면 칸을 비울 표지가 없다 — 제 저장임을 알아본 둘째 회차가
    칸을 비운다. AppTest 는 두 요청을 겹칠 수 없어 누른 화면의 위젯 값과 끊긴 회차가 남긴 본
    version 을 되살려 한 번 더 보낸다."""
    from capa_simulation.persistence.cache import clear_global_display_order_cache
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    database_path = tmp_path / "display-order-note-double.duckdb"
    clear_global_display_order_cache()
    app = AppTest.from_string(_version_check_script(database_path)).run(timeout=60)
    _memo(app).set_value("첫 메모")
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    pressed = app._tree.get_widget_states()
    app.run(timeout=60)
    assert app.text[-1].value == "v2|A=1;C=3;B=99"

    app.session_state["display_order_base_version"] = 1
    app._run(widget_state=pressed)

    assert not app.exception, [item.message for item in app.exception]
    assert not place_errors(app), [str(error.value) for error in app.error]
    assert any("공용 설정으로 저장했습니다" in element.value for element in successes(app))
    assert _memo(app).value == ""
    stored = DuckDBScenarioRepository(database_path).load_global_display_order()
    assert (stored.version, stored.source) == (2, "첫 메모")
    clear_global_display_order_cache()


def test_a_second_press_of_the_direct_edit_save_keeps_the_note_it_did_not_save(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """앞 회차가 끝나기 전에 온 다른 메모의 둘째 누름은 제 저장으로 판정되어 쓰이지 않는다 — 그
    메모는 칸에 남긴다(판정 기준과 같은 꼴)."""
    from capa_simulation.persistence.cache import clear_global_display_order_cache
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    database_path = tmp_path / "display-order-note-second.duckdb"
    clear_global_display_order_cache()
    app = AppTest.from_string(_version_check_script(database_path)).run(timeout=60)
    _memo(app).set_value("첫 메모")
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=60)
    assert _memo(app).value == ""

    app.session_state["display_order_base_version"] = 1
    _memo(app).set_value("둘째 메모")
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    app.run(timeout=60)

    assert not app.exception, [item.message for item in app.exception]
    assert any("공용 설정으로 저장했습니다" in element.value for element in successes(app))
    assert _memo(app).value == "둘째 메모"
    stored = DuckDBScenarioRepository(database_path).load_global_display_order()
    assert (stored.version, stored.source) == (2, "첫 메모")
    clear_global_display_order_cache()


def test_a_double_press_of_the_display_order_save_reports_no_conflict(tmp_path: Path) -> None:
    """「공용 표시순서 저장」 빠른 두 번 누름 — 둘째 누름이 첫 저장 전의 편집 시작 version 을 들고
    와도 방금 한 제 저장을 「다른 사용자가 먼저 저장」이라 알리지 않는다(Proc Rename 과 같은
    표지)."""
    from capa_simulation.persistence.cache import clear_global_display_order_cache

    database_path = tmp_path / "display-order-double.duckdb"
    clear_global_display_order_cache()
    app = AppTest.from_string(_version_check_script(database_path)).run(timeout=60)
    assert app.text[-1].value == "v1|A=1;B=2;C=3"
    next(button for button in app.button if button.label == "공용 표시순서 저장").click()
    pressed = app._tree.get_widget_states()
    app.run(timeout=60)
    assert app.text[-1].value == "v2|A=1;C=3;B=99"

    app.session_state["display_order_base_version"] = 1
    app._run(widget_state=pressed)

    assert not app.exception, [item.message for item in app.exception]
    assert not place_errors(app), [str(error.value) for error in app.error]
    assert any("공용 설정으로 저장했습니다" in element.value for element in successes(app))
    assert app.text[-1].value == "v2|A=1;C=3;B=99"
    clear_global_display_order_cache()


def _clash(app: AppTest) -> str:
    """겹친 분류값 상태 알림(`AD-05`)의 전문 — 없으면 빈 글."""
    note = active_state(app, "AD-05")
    return "" if note is None else str(note["full"])
