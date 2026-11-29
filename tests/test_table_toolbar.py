# Purpose: CSV·엑셀 단추·내려받기 메뉴·표 제목 줄·도구 막대 띄움 · 자리를 한 곳에서 짓는지 지킨다.

"""내보내기 버튼 표기가 갈라지지 않게 막는다.

예전에는 13곳이 각자 `st.download_button` 을 불렀고 표기가 두 갈래였다. 라벨에
`:material/download:` 를 적은 것과 `icon=` 인자를 쓴 것이라 아이콘 간격이 달랐고,
`mime` 도 `text/csv` 와 `text/csv;charset=utf-8` 이 섞여 있었으며, 일부는
`on_click="ignore"` 가 빠져 내려받을 때마다 페이지가 통째로 다시 계산됐다.
"""

import ast
import functools
import re
from pathlib import Path

from capa_simulation.components import home_preference
from capa_simulation.components.table_toolbar import (
    CSV_MIME,
    DOWNLOAD_ICON,
    DOWNLOAD_MENU_HEIGHT_PX,
    DOWNLOAD_MENU_KEY_PREFIX,
    DOWNLOAD_MENU_STYLE,
    TABLE_HEADING_ROW_HEIGHT_PX,
    TABLE_HEADING_ROW_KEY_PREFIX,
    TABLE_HEADING_ROW_STYLE,
    TABLE_TOOLBAR_CLEARANCE,
    TABLE_TOOLBAR_ROOM,
    download_menu_key,
    file_name_part,
    table_heading_row_key,
    toolbar_room_css,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

OWNER = PROJECT_ROOT / "src/capa_simulation/components/table_toolbar.py"


def _sources() -> list[Path]:
    return [
        path
        for path in [
            *(PROJECT_ROOT / "app_pages").glob("*.py"),
            *(PROJECT_ROOT / "src/capa_simulation").rglob("*.py"),
        ]
        if path != OWNER
    ]


def test_download_button_is_created_in_one_place() -> None:
    offenders = [
        path.relative_to(PROJECT_ROOT).as_posix()
        for path in _sources()
        if "st.download_button(" in path.read_text(encoding="utf-8")
    ]

    assert not offenders, f"table_toolbar.render_csv_download 를 쓰세요: {offenders}"


def test_download_icon_is_not_inlined_in_labels() -> None:
    """라벨 문자열에 아이콘을 섞으면 `icon=` 을 쓴 버튼과 간격이 달라진다."""
    offenders = [
        path.relative_to(PROJECT_ROOT).as_posix()
        for path in _sources()
        if f"{DOWNLOAD_ICON} " in path.read_text(encoding="utf-8")
    ]

    assert not offenders, f"라벨 대신 render_csv_download 의 label 을 쓰세요: {offenders}"


def test_csv_mime_declares_the_charset() -> None:
    """내보내는 바이트는 전부 `utf-8-sig` 다. charset 을 빼면 Excel 밖에서 한글이 깨진다."""
    assert CSV_MIME == "text/csv;charset=utf-8"


BUTTON_LABEL_ICON = re.compile(
    r"st\.(?:button|form_submit_button)\(\s*\"?:material/",
    re.MULTILINE,
)


def test_button_icons_use_the_icon_argument() -> None:
    """버튼 라벨에 아이콘을 섞으면 `icon=` 을 쓴 버튼과 간격·크기가 달라진다.

    라벨에 넣은 것은 본문 글자와 같은 흐름으로 그려지고, `icon=` 은 별도 아이콘 자리에
    놓인다. 두 표기가 섞여 있어 같은 화면의 버튼끼리 아이콘 위치가 어긋났다.
    `st.tabs` 처럼 `icon=` 이 없는 위젯은 라벨에 넣는 수밖에 없으므로 검사하지 않는다.
    """
    offenders = [
        path.relative_to(PROJECT_ROOT).as_posix()
        for path in [*_sources(), OWNER]
        if BUTTON_LABEL_ICON.search(path.read_text(encoding="utf-8"))
    ]

    assert not offenders, f"라벨 대신 st.button(icon=...) 을 쓰세요: {offenders}"


# 표 바로 위 형제가 품으면 도구 막대가 덮을 수 있는 것 — 입력·단추·팝오버·토글·날짜 칸(오른쪽 끝의
# 지우기 ✕ 와 펼침 화살표 포함).
PRESSABLE = frozenset(
    {
        "button",
        "checkbox",
        "date_field",
        "date_input",
        "date_range_field",
        "download_button",
        "form_submit_button",
        "multiselect",
        "number_input",
        "optional_date_field",
        "optional_date_range_field",
        "pills",
        "popover",
        "radio",
        "render_csv_download",
        "render_download_menu",
        "render_download_pair",
        "render_sheet_download",
        "render_xlsx_download",
        "render_zip_download",
        "segmented_control",
        "selectbox",
        "text_area",
        "text_input",
        "time_input",
        "toggle",
    }
)
TABLES = frozenset({"dataframe", "data_editor"})
# 위 형제가 누를 것을 품어도 띄움 없이 두는 표 (파일, 함수) → 까닭.
CLEARANCE_ALLOWED: dict[tuple[str, str], str] = {
    ("src/capa_simulation/components/availability_gap_panel.py", "_render_unit_list"): (
        "위 형제 `with controls:` 는 다른 자리(조건 카드)에 그려 둔 칸이다 — 표 바로 위 줄이 아니다"
    ),
}

# 펼침 블록의 첫 표인데 띄움이 없는 다른 영역 자리 (파일, 함수) → 까닭. 그물을 펼침 머리까지 넓힌 날
# (2026-10-27 E2E 6회차 Space)에 이미 있던 자리다 — 같은 결함(머리 오른쪽 끝을 막대가 덮어 접기
# 누름이 내려받기에 먹힘)이지만 그 영역의 고침에서 띄움을 두고 여기서 지운다(docs/TODO.md). 새
# 자리는 받지 않는다.
EXPANDER_CLEARANCE_PENDING: dict[tuple[str, str], str] = {
    (path, function): "펼침 첫 표 — 그 영역 고침 대기(2026-10-27 그물 넓힘)"
    for path, function in (
        ("app_pages/standard_target_capa.py", "_render_standard_target_exceptions"),
        ("src/capa_simulation/components/equipment_data_workspace.py", "_render_history"),
        ("src/capa_simulation/components/scenario_year_shift.py", "_render_shift"),
        ("src/capa_simulation/components/scenario_transform.py", "render_derived_save"),
        ("src/capa_simulation/components/auto_official_update_tab.py", "_render_run_history"),
        ("src/capa_simulation/components/past_data_management.py", "_render_table_editor"),
        ("src/capa_simulation/components/scenario_month_merge.py", "_render_merge"),
    )
}


def _called_names(node: ast.AST) -> set[str]:
    names: set[str] = set()
    for item in ast.walk(node):
        if isinstance(item, ast.Call):
            if isinstance(item.func, ast.Attribute):
                names.add(item.func.attr)
            elif isinstance(item.func, ast.Name):
                names.add(item.func.id)
    return names


def _draws(node: ast.AST) -> bool:
    """`st.…` 를 부르는가 — 부르지 않는 대입은 화면에서 표와 위 형제 사이에 서지 않는다."""
    return any(
        isinstance(item, ast.Call)
        and isinstance(item.func, ast.Attribute)
        and isinstance(item.func.value, ast.Name)
        and item.func.value.id == "st"
        for item in ast.walk(node)
    )


def _is_table(stmt: ast.stmt) -> bool:
    value = stmt.value if isinstance(stmt, (ast.Expr, ast.Assign, ast.AnnAssign)) else None
    return (
        isinstance(value, ast.Call)
        and isinstance(value.func, ast.Attribute)
        and value.func.attr in TABLES
    )


def _is_clearance(stmt: ast.stmt) -> bool:
    if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)):
        return False
    call = stmt.value
    called = ast.unparse(call.func)
    if called.endswith("toolbar_clearance"):
        return True
    return called == "st.space" and any(
        "TOOLBAR_CLEARANCE" in ast.unparse(arg) for arg in call.args
    )


SOURCE_ROOT = PROJECT_ROOT / "src"
_Function = ast.FunctionDef | ast.AsyncFunctionDef


@functools.cache
def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


@functools.cache
def _definitions(path: Path) -> dict[str, list[_Function]]:
    """파일 안의 함수 정의(이름 → 정의들) — 안쪽 함수까지."""
    found: dict[str, list[_Function]] = {}
    for node in ast.walk(_tree(path)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found.setdefault(node.name, []).append(node)
    return found


def _module_path(module: str) -> Path | None:
    base = SOURCE_ROOT.joinpath(*module.split("."))
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.exists():
            return candidate
    return None


@functools.cache
def _imported(path: Path) -> dict[str, tuple[Path, str]]:
    """`from capa_simulation… import 이름` 으로 들여온 이름 → (정의한 파일, 원래 이름)."""
    found: dict[str, tuple[Path, str]] = {}
    for node in ast.walk(_tree(path)):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("capa_simulation"):
            source = _module_path(str(node.module))
            if source is not None:
                for alias in node.names:
                    found[alias.asname or alias.name] = (source, alias.name)
    return found


def _bare_calls(node: ast.AST) -> set[str]:
    """`이름(…)` 꼴로 부르는 이름 — 도우미 함수를 따라갈 후보다(`x.이름(…)` 은 따라가지 않는다)."""
    return {
        item.func.id
        for item in ast.walk(node)
        if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
    }


def _is_dialog(function: _Function) -> bool:
    """`@st.dialog` 함수는 대화상자 안에 그린다 — 표 위 줄에 서지 않는다."""
    return any(
        ast.unparse(decorator).startswith("st.dialog") for decorator in function.decorator_list
    )


def _reach(path: Path, stmt: ast.stmt) -> tuple[set[str], bool]:
    """문장이 부르는 이름과 `st.…` 를 부르는지 — 같은 파일의 도우미 함수와 `capa_simulation` 에서
    들여온 도우미 함수 안까지 따라간다(2026-10-26 E2E — 보드 표 위 줄 `_render_controls()` 가 품은
    숫자 칸을 그물이 못 봤다)."""
    names = _called_names(stmt)
    draws = _draws(stmt)
    pending = [(path, name) for name in _bare_calls(stmt)]
    seen: set[tuple[Path, str]] = set()
    while pending:
        where, name = pending.pop()
        if (where, name) in seen:
            continue
        seen.add((where, name))
        local = _definitions(where).get(name)
        if local is None:
            target = _imported(where).get(name)
            if target is not None:
                pending.append(target)
            continue
        for function in local:
            if _is_dialog(function):
                continue
            for inner in function.body:
                names |= _called_names(inner)
                draws = draws or _draws(inner)
                pending.extend((where, called) for called in _bare_calls(inner))
    return names, draws


def _opens_expander(node: ast.AST) -> bool:
    """`with st.expander(…):` 블록인가 — 펼침 머리(누르면 접힌다)가 블록 첫 표 바로 위 줄이다."""
    return isinstance(node, ast.With) and any(
        isinstance(item.context_expr, ast.Call)
        and isinstance(item.context_expr.func, ast.Attribute)
        and item.context_expr.func.attr == "expander"
        for item in node.items
    )


def _tables_after_pressables() -> tuple[list[tuple[str, str, int]], int]:
    """(위 형제가 누를 것을 품는데 띄움이 없는 표 (파일, 함수, 줄)), 띄움을 둔 표의 수.

    위 형제는 그리지 않는 대입을 건너뛴 바로 앞 문장이고, 표가 `if` 의 첫 문장이면 그 `if` 앞
    문장이다. 형제가 부르는 도우미 함수 안까지 본다(`_reach`). 표가 `with st.expander(…):` 의 첫
    문장이면 위 줄은 펼침 머리다 — 머리 오른쪽 끝(펼침 화살표 자리)을 막대가 덮어 접기 누름이
    「Download as CSV」 에 먹혔다(2026-10-27 E2E — Space 「바뀐 호기 n건」).
    """
    missing: list[tuple[str, str, int]] = []
    cleared = 0
    for path in [*_sources(), OWNER]:
        tree = _tree(path)
        owners: dict[int, str] = {}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for inner in ast.walk(node):
                    owners.setdefault(id(inner), node.name)
        # 문장 → (그 문장을 품은 노드, 그 노드의 문장 목록, 목록 안 자리).
        places: dict[int, tuple[ast.AST, list[ast.stmt], int]] = {}
        for node in ast.walk(tree):
            for field in ("body", "orelse", "finalbody"):
                body = getattr(node, field, None)
                if isinstance(body, list):
                    for index, stmt in enumerate(body):
                        if isinstance(stmt, ast.stmt):
                            places[id(stmt)] = (node, body, index)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.stmt) and _is_table(node)):
                continue
            previous = _previous_sibling(path, node, places)
            if previous is None:
                if _first_in_expander(path, node, places):
                    missing.append(
                        (
                            path.relative_to(PROJECT_ROOT).as_posix(),
                            owners.get(id(node), ""),
                            node.lineno,
                        )
                    )
                continue
            if _is_clearance(previous):
                cleared += 1
            elif _reach(path, previous)[0] & PRESSABLE:
                missing.append(
                    (
                        path.relative_to(PROJECT_ROOT).as_posix(),
                        owners.get(id(node), ""),
                        node.lineno,
                    )
                )
    return missing, cleared


def _previous_sibling(
    path: Path,
    stmt: ast.stmt,
    places: dict[int, tuple[ast.AST, list[ast.stmt], int]],
) -> ast.stmt | None:
    """화면에서 표 바로 위에 서는 문장 — 그리지 않는 대입은 건너뛰고, `if` 의 첫 문장이면 그 앞."""
    current: ast.stmt = stmt
    while id(current) in places:
        owner, body, index = places[id(current)]
        before = index - 1
        while (
            before >= 0
            and isinstance(body[before], (ast.Assign, ast.AnnAssign, ast.AugAssign))
            and not _reach(path, body[before])[1]
        ):
            before -= 1
        if before >= 0:
            return body[before]
        if not isinstance(owner, ast.If):
            return None
        current = owner
    return None


def _first_in_expander(
    path: Path,
    stmt: ast.stmt,
    places: dict[int, tuple[ast.AST, list[ast.stmt], int]],
) -> bool:
    """표 앞에 그리는 형제가 없고 그 블록(`if` 를 지나 올라간)이 `with st.expander(…):` 인가."""
    current: ast.stmt = stmt
    while id(current) in places:
        owner, body, index = places[id(current)]
        if any(_reach(path, earlier)[1] for earlier in body[:index]):
            return False
        if _opens_expander(owner):
            return True
        if not isinstance(owner, ast.If):
            return False
        current = owner
    return False


def test_a_table_under_a_pressable_row_keeps_the_toolbar_clearance() -> None:
    """표 도구 막대(열 보기·내려받기·찾기·전체 화면)는 표 머리 위 37px 까지 솟는다(AGENTS 9장).

    표 바로 위 형제가 입력·단추·팝오버·토글·날짜 칸을 품거나 표가 펼침 블록의 첫 요소면(머리가 바로
    위 줄) 그 사이에 `toolbar_clearance()` 를
    둔다 — 없으면 막대가 위 줄 오른쪽 끝의 단추·지우기(✕)를 덮어 표에서 그리로 옮긴 누름을
    가로챈다(2026-10-25·26 E2E — 설비 시나리오 리비전 표·Qual 마감 계산기 월 편집표·Space).
    """
    missing, cleared = _tables_after_pressables()
    offenders = [
        f"{path}:{line} ({function})"
        for path, function, line in missing
        if (path, function) not in CLEARANCE_ALLOWED
        and (path, function) not in EXPANDER_CLEARANCE_PENDING
    ]

    assert not offenders, (
        "표 바로 위 형제에 누를 것이 있습니다 — 표 앞에 `table_toolbar.toolbar_clearance()` 를 "
        "두세요(띄움이 필요 없으면 CLEARANCE_ALLOWED 에 까닭과 함께):\n" + "\n".join(offenders)
    )
    # 그물이 표를 보고 있는지 — 띄움을 둔 표가 하나도 안 잡히면 탐색이 망가진 것이다.
    assert cleared >= 6


def test_every_allowed_table_still_needs_its_exception() -> None:
    missing, _ = _tables_after_pressables()
    listed = {*CLEARANCE_ALLOWED, *EXPANDER_CLEARANCE_PENDING}
    stale = sorted(listed - {(path, function) for path, function, _ in missing})

    assert not stale, f"사라진 자리입니다 — CLEARANCE_ALLOWED 에서 지우세요: {stale}"


CLEARANCE_DEFINITION = re.compile(r"^\s*([A-Z_]*TOOLBAR_CLEARANCE[A-Z_]*)\s*(?::[^=]+)?=\s*(.+)$")


def test_the_toolbar_clearance_number_lives_in_table_toolbar_only() -> None:
    """띄움 숫자가 셋으로 갈라졌었다(공용 값·설비 시나리오 리비전 표·Qual 계산기 별칭). 다른 이름은
    공용 값을 가리키는 별칭이어야 한 곳을 고치면 모든 표가 따라간다."""
    numbers: list[str] = []
    for path in [*_sources(), OWNER]:
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            matched = CLEARANCE_DEFINITION.match(line)
            if matched and re.fullmatch(r"[\d.]+", matched.group(2).strip()):
                numbers.append(f"{path.relative_to(PROJECT_ROOT).as_posix()}:{line_no}")

    assert numbers == ["src/capa_simulation/components/table_toolbar.py:" + _owner_line()]
    assert TABLE_TOOLBAR_CLEARANCE >= 20


def _owner_line() -> str:
    for line_no, line in enumerate(OWNER.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith("TABLE_TOOLBAR_CLEARANCE ="):
            return str(line_no)
    raise AssertionError("table_toolbar.py 에 TABLE_TOOLBAR_CLEARANCE 정의가 없다")


# 저장 줄 오른쪽 끝을 표 도구 막대 자리로 비우고 표 앞 띄움을 걷은 폼(2026-11-10 사용자 그림
# 메모 「저장 버튼과 시트 사이 여백 조정」 — Admin Proc Rename · 표시순서, 가용설비 Preference,
# 공정 그룹 카드) → 그 저장 줄 key 이름. 같은 꼴의 HOME 설정 메모 폼은 함수 단위로 따로
# 본다(`HOME_ROOM_FORMS`).
ROOM_ROWS: dict[str, str] = {
    "src/capa_simulation/components/process_rename_management.py": "SAVE_ROW_KEY",
    "src/capa_simulation/components/display_order_management.py": "SAVE_ROW_KEY",
    "src/capa_simulation/components/manual_downtime_tab.py": "MANUAL_SAVE_ROW_KEY",
    "src/capa_simulation/components/process_group_editor.py": "PROCESS_GROUP_SAVE_ROW_KEY",
}
HOME_PREFERENCE = PROJECT_ROOT / "src/capa_simulation/components/home_preference.py"
# HOME 설정의 저장 줄 ↔ 표 폼 — 선행 B/O 와 선행 입고(공용 편집기 하나) · 확보율 보정은 막대 자리 꼴
# (2차 보드 Q2-2 「셋과 같게 줄인다」), 판정 기준은 표 바로 위가 기본 두 숫자 칸 줄이라 띄움이다.
HOME_ROOM_FORMS = ("_render_monthly_amount_editor", "_render_execution_editor")
HOME_CLEARED_FORMS = ("render_threshold_editor",)
# 막대 자리 꼴 HOME 저장 줄 key 이름 — 선행 B/O · 선행 입고 · 확보율 보정(한 팝업에 함께 서므로 셋이
# 다르다).
HOME_ROOM_ROW_KEYS = (
    "ADVANCE_SAVE_ROW_KEY",
    "ADVANCE_SHIPMENT_SAVE_ROW_KEY",
    "EXECUTION_SAVE_ROW_KEY",
)


def test_the_memo_rows_that_hold_the_toolbar_room_drop_the_clearance() -> None:
    """세 폼은 표 앞 띄움 없이 저장 줄 오른쪽 끝을 막대 자리로 비운다 — 띄움을 되살리면 저장 줄 →
    표가 다시 38px 이고, 막대 자리를 빼면 막대가 메모 칸 끝 · CSV · Excel 을 덮는다."""
    for relative, row_key in ROOM_ROWS.items():
        text = (PROJECT_ROOT / relative).read_text(encoding="utf-8")
        assert "toolbar_clearance" not in text, relative
        assert f"key={row_key}" in text, relative
        if relative.endswith("display_order_management.py"):
            # CSV · Excel 이 저장 줄 높이에 얹힌 화면 — 도구 칸과 저장 줄이 함께 막대 자리를 비운다.
            assert text.count("{TABLE_TOOLBAR_ROOM}px") == 2, relative
        else:
            assert f"toolbar_room_css({row_key})" in text, relative


def _home_functions() -> dict[str, str]:
    return {
        node.name: ast.unparse(node)
        for node in ast.walk(_tree(HOME_PREFERENCE))
        if isinstance(node, ast.FunctionDef)
        and node.name in {*HOME_ROOM_FORMS, *HOME_CLEARED_FORMS}
    }


def test_the_home_memo_forms_hold_the_toolbar_room() -> None:
    """HOME 설정의 선행 B/O · 선행 입고 · 확보율 보정은 Proc Rename · 표시순서 · Preference 와
    같은 꼴이다(2차 보드 Q2-2) — 표 앞 띄움 없이 저장 줄(key 있는 칸)의 오른쪽 끝을 막대 자리로
    비운다. 서식은 팝업 본문이라 제목 줄 캡션에 싣는다(`render_profile_heading(style=)` — 스타일만
    든 `st.html` 은 이벤트 칸으로 간다). 띄움을 되살리면 저장 줄 → 표가 다시 38px 이고, 막대 자리를
    빼면 막대가 메모 칸 끝을 덮는다."""
    found = _home_functions()
    for name in HOME_ROOM_FORMS:
        body = found[name]
        assert "toolbar_clearance()" not in body, name
        assert "style=toolbar_room_css(" in body, name
        assert "horizontal=True" in body, name
    assert "key=editor.save_row_key" in found["_render_monthly_amount_editor"]
    assert "style=toolbar_room_css(editor.save_row_key)" in found["_render_monthly_amount_editor"]
    assert "key=EXECUTION_SAVE_ROW_KEY" in found["_render_execution_editor"]
    assert "style=toolbar_room_css(EXECUTION_SAVE_ROW_KEY)" in found["_render_execution_editor"]
    keys = [getattr(home_preference, name) for name in HOME_ROOM_ROW_KEYS]
    assert len(set(keys)) == len(keys)
    assert {
        home_preference._ADVANCE_LOAD_EDITOR.save_row_key,
        home_preference._ADVANCE_SHIPMENT_EDITOR.save_row_key,
    } == {home_preference.ADVANCE_SAVE_ROW_KEY, home_preference.ADVANCE_SHIPMENT_SAVE_ROW_KEY}


def test_the_home_threshold_form_keeps_the_toolbar_clearance() -> None:
    """판정 기준은 표 바로 위가 기본 확보 · 경고 두 숫자 칸 줄이라 막대 자리 꼴이 아니다 — 표 앞
    띄움을 그대로 둔다(2차 보드 Q2-2 「판정 기준은 이 꼴이 아님」)."""
    found = _home_functions()
    for name in HOME_CLEARED_FORMS:
        assert found[name].count("toolbar_clearance()") == 1, name
        assert "toolbar_room_css" not in found[name], name
    assert TABLE_TOOLBAR_CLEARANCE == 24


def test_the_toolbar_room_covers_the_widest_toolbar() -> None:
    """막대 자리는 가장 넓은 막대(행을 더하고 지우는 표 — 1600 · 1283 창 112px, 샘플 관측)보다 넓고,
    서식은 그 수 하나로 줄 오른쪽을 비운다."""
    assert TABLE_TOOLBAR_ROOM >= 112 + 8
    assert toolbar_room_css("row") == f".st-key-row {{ padding-right: {TABLE_TOOLBAR_ROOM}px; }}"


# 엑셀 단추(「시트 엑셀」 · 「진척 보고」)를 짓는 자리(파일 → `SheetFile(` 수) — 늘 「내려받기 ▾」
# 메뉴(`render_download_pair` · `render_download_menu`)로 선다. 새 자리는 여기 한 줄을 더한다.
SHEET_SITES = {
    "app_pages/calculation_result.py": 2,
    "app_pages/home.py": 1,
    "src/capa_simulation/components/availability_gap_panel.py": 2,
    "src/capa_simulation/components/process_capa_view.py": 1,
    "src/capa_simulation/components/required_shortening_panel.py": 1,
}


def test_the_sheet_button_is_drawn_by_the_pair_helper_only() -> None:
    """엑셀 단추는 `render_download_menu`(· 쌍 `render_download_pair`) · `render_sheet_download` 가
    그린다 — CSV 와 「내려받기 ▾」 메뉴 하나로 묶는 꼴(2026-11-10 답 Q2-7)은 그 한 곳에서 정한다."""
    sources = {path.relative_to(PROJECT_ROOT).as_posix(): path for path in _sources()}
    direct = [
        relative
        for relative, path in sources.items()
        if "render_xlsx_download(" in path.read_text(encoding="utf-8")
    ]
    assert not direct, f"render_download_menu · render_sheet_download 를 쓰세요: {direct}"
    sites = {
        relative: count
        for relative, path in sources.items()
        if (count := path.read_text(encoding="utf-8").count("SheetFile("))
    }
    assert sites == SHEET_SITES


def _pair_page(with_csv: bool, deferred: bool) -> None:
    import streamlit as st

    from capa_simulation.components.table_toolbar import (
        CsvFile,
        SheetFile,
        render_download_pair,
        render_sheet_download,
    )

    sheet = SheetFile(data=b"xlsx", file_name="t.xlsx", key="pair_sheet")
    with st.container(horizontal=True, key="pair_row"):
        slot = render_download_pair(
            csv=CsvFile(data=b"csv", file_name="t.csv", key="pair_csv") if with_csv else None,
            sheet=None if deferred else sheet,
            menu_key="download_menu_pair",
        )
        st.caption("곁 칸")
    st.caption("줄 아래")
    if deferred:
        render_sheet_download(slot, sheet)


def _layout(block: object) -> list[object]:
    """요소 트리를 (종류, key) 와 묶음(list)으로 — 화면 차례 그대로. 메뉴(팝오버)는 (「popover」,
    글, 안의 묶음) 이다."""
    out: list[object] = []
    for child in getattr(block, "children", {}).values():
        if getattr(child, "type", None) == "popover":
            out.append(("popover", str(child.proto.popover.label), _layout(child)))
        elif hasattr(child, "children") and child.type != "download_button":
            out.append(_layout(child))
        else:
            out.append((child.type, getattr(child, "key", None)))
    return out


def test_the_pair_is_one_download_menu_on_the_callers_row() -> None:
    """한 쌍의 꼴 — 부르는 쪽 줄에 「내려받기 ▾」 메뉴 하나, 그 안에 CSV 단추 → 「시트 엑셀」 칸
    (2026-11-10 답 Q2-7). 시트를 나중에 채워도(공정 Capa 상세 — 제품 행 표를 받은 뒤) 같은 자리 ·
    꼴이고, CSV 가 없으면 묶을 것이 없어 메뉴 없이 엑셀 칸만 줄에 선다."""
    from streamlit.testing.v1 import AppTest

    from capa_simulation.components.table_toolbar import (
        CSV_DOWNLOAD_LABEL,
        DOWNLOAD_MENU_LABEL,
        SHEET_XLSX_LABEL,
    )

    shapes = {}
    for with_csv in (True, False):
        for deferred in (False, True):
            app = AppTest.from_function(
                _pair_page, kwargs={"with_csv": with_csv, "deferred": deferred}
            ).run()
            assert not app.exception
            shapes[(with_csv, deferred)] = _layout(app.main)
            labels = {str(button.key): str(button.label) for button in app.download_button}
            assert labels.get("pair_sheet") == SHEET_XLSX_LABEL
            assert labels.get("pair_csv") == (CSV_DOWNLOAD_LABEL if with_csv else None)
    sheet_slot = [("download_button", "pair_sheet")]
    menu = ("popover", DOWNLOAD_MENU_LABEL, [("download_button", "pair_csv"), sheet_slot])
    assert shapes[(True, False)] == [[menu, ("caption", None)], ("caption", None)]
    assert shapes[(True, True)] == shapes[(True, False)]
    assert shapes[(False, False)] == [[sheet_slot, ("caption", None)], ("caption", None)]
    assert shapes[(False, True)] == shapes[(False, False)]


def _menu_page(with_csv: bool, compact: bool) -> None:
    import streamlit as st

    from capa_simulation.components.table_toolbar import (
        CsvFile,
        SheetFile,
        render_download_menu,
    )

    csvs = (
        tuple(
            CsvFile(data=b"csv", file_name=f"{name}.csv", key=f"menu_{name}", label=name)
            for name in ("a", "b", "c")
        )
        if with_csv
        else ()
    )
    with st.container(horizontal=True, key="menu_row"):
        render_download_menu(
            csvs=csvs,
            sheets=(SheetFile(data=b"xlsx", file_name="r.xlsx", key="menu_report", label="보고"),),
            menu_key="download_menu_many" if compact else "plain_downloads",
            compact=compact,
        )
        st.caption("곁 칸")


def test_the_menu_holds_many_csvs_then_the_excel_slot() -> None:
    """「내려받기 ▾」 메뉴 하나에 CSV 여럿(넘긴 차례) → 엑셀 칸(필요 단축 일정 CSV 줄 — CSV 셋 ·
    진척 비교 CSV 와 「진척 보고」, 2026-11-29 사용자 답). 기본 높이 메뉴(`compact=False` — 이웃이
    기본 높이 팝오버인 줄, 설계 규칙 UI-CON-01)도 같은 꼴이고 CSV 가 없으면 엑셀 칸만 선다."""
    from streamlit.testing.v1 import AppTest

    from capa_simulation.components.table_toolbar import DOWNLOAD_MENU_LABEL

    shapes = {}
    for with_csv in (True, False):
        for compact in (True, False):
            app = AppTest.from_function(
                _menu_page, kwargs={"with_csv": with_csv, "compact": compact}
            ).run()
            assert not app.exception
            shapes[(with_csv, compact)] = _layout(app.main)
            labels = {str(button.key): str(button.label) for button in app.download_button}
            assert labels.get("menu_report") == "보고"
            assert [labels.get(f"menu_{name}") for name in "abc"] == (
                ["a", "b", "c"] if with_csv else [None, None, None]
            )
    slot = [("download_button", "menu_report")]
    menu = (
        "popover",
        DOWNLOAD_MENU_LABEL,
        [
            ("download_button", "menu_a"),
            ("download_button", "menu_b"),
            ("download_button", "menu_c"),
            slot,
        ],
    )
    assert shapes[(True, True)] == [[menu, ("caption", None)]]
    assert shapes[(True, False)] == shapes[(True, True)]
    assert shapes[(False, True)] == [[slot, ("caption", None)]]
    assert shapes[(False, False)] == shapes[(False, True)]


def _bad_menu_key_page(compact: bool) -> None:
    from capa_simulation.components.table_toolbar import CsvFile, render_download_menu

    render_download_menu(
        csvs=(CsvFile(data=b"csv", file_name="a.csv", key="a"),),
        menu_key="plain_downloads" if compact else "download_menu_plain",
        compact=compact,
    )


def test_the_menu_key_follows_its_height() -> None:
    """28px 메뉴(`compact`)는 접두어로 시작하는 key 만, 기본 높이 메뉴는 접두어가 든 key 를 받지
    않는다 — 높이 서식(`DOWNLOAD_MENU_STYLE`)이 key 글자로 걸리기 때문이다."""
    from streamlit.testing.v1 import AppTest

    for compact in (True, False):
        app = AppTest.from_function(_bad_menu_key_page, kwargs={"compact": compact}).run()
        assert app.exception and DOWNLOAD_MENU_KEY_PREFIX in str(app.exception[0].message)


def _pair_menu_key_page() -> None:
    import streamlit as st

    from capa_simulation.components.table_toolbar import SheetFile, render_download_pair

    with st.container(horizontal=True):
        render_download_pair(
            csv=None,
            sheet=SheetFile(data=b"xlsx", file_name="t.xlsx", key="pair_sheet"),
            menu_key="download_menu_pair",
        )


def test_the_pair_menu_height_is_one_value_from_the_pair_helper() -> None:
    """줄에 선 「내려받기 ▾」 메뉴(또는 CSV 가 없어 메뉴 없이 선 「시트 엑셀」 칸)의 높이는 네
    자리(공정 Capa 상세 · 산출 결과 · Static 대비 일정 · 호기 목록) 모두 28px 하나다 — 높이는
    `render_download_pair` 가 메뉴 · 칸에 다는 key 접두어로 걸고, 서식은 `app.py` 가 매 회차
    보내는 앱 전체 서식에 한 번 싣는다(2026-11-11 남은 물음 보드 C9). 부르는 자리는 제 높이
    서식을 두지 않는다."""
    from streamlit.testing.v1 import AppTest

    assert DOWNLOAD_MENU_HEIGHT_PX == 28
    assert DOWNLOAD_MENU_STYLE.startswith(
        f'<style>[class*="st-key-{DOWNLOAD_MENU_KEY_PREFIX}"] button'
    )
    assert f"height: {DOWNLOAD_MENU_HEIGHT_PX}px;" in DOWNLOAD_MENU_STYLE
    assert (
        download_menu_key("download_unit_capacity_csv")
        == "download_menu_download_unit_capacity_csv"
    )
    # 앱 전체 서식 한 `st.html` 에 싣는다(새 이벤트 칸을 세우지 않는다).
    entry = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
    assert entry.count("+ DOWNLOAD_MENU_STYLE") == 1
    # 메뉴 key 를 넘기는 자리는 모두 접두어로 시작하는 이름 · 도우미를 쓴다.
    from capa_simulation.components import (
        availability_sheet_keys,
        home_preference,
        process_capa_view,
    )

    for key in (
        process_capa_view.DOWNLOAD_MENU_KEY,
        home_preference.HOME_SUMMARY_MENU_KEY,
        availability_sheet_keys.GAP_SHEET_MENU_KEY,
        availability_sheet_keys.GAP_UNIT_LIST_MENU_KEY,
    ):
        assert key.startswith(DOWNLOAD_MENU_KEY_PREFIX), key
    # 접두어로 시작하는 글자 상수는 메뉴 key 자리(`availability_sheet_keys`)에만 선다 — 다른 key 가
    # 그 글자로 시작해 높이 서식에 걸리지 않게.
    literal = re.compile(rf"""["']{re.escape(DOWNLOAD_MENU_KEY_PREFIX)}""")
    stray = [
        path.relative_to(PROJECT_ROOT).as_posix()
        for path in _sources()
        if literal.search(path.read_text(encoding="utf-8"))
        and path.name != "availability_sheet_keys.py"
    ]
    assert stray == [], stray
    # 부르는 자리가 제 높이 서식을 두지 않는다 — 옛 꼴(칸 · 메뉴 key 에 건 28px)이 없다.
    for path in _sources():
        text = path.read_text(encoding="utf-8")
        assert "SHEET_CSV_STYLE" not in text, path
        if "render_download_pair(" in text:
            assert "min-height: 28px; height: 28px" not in text, path
    # 메뉴 없이 선 「시트 엑셀」 칸도 그 key 를 받는다 — 접두어 밖 key 는 받지 않는다.
    app = AppTest.from_function(_pair_menu_key_page).run()
    assert not app.exception
    keyed = [
        block
        for block in app.main.children.values()
        for child in getattr(block, "children", {}).values()
        if getattr(child, "key", None) == "download_menu_pair"
    ]
    assert len(keyed) == 1


def _outside_prefix_page() -> None:
    from capa_simulation.components.table_toolbar import SheetFile, render_download_pair

    render_download_pair(
        csv=None,
        sheet=SheetFile(data=b"xlsx", file_name="t.xlsx", key="pair_sheet"),
        menu_key="pair_menu",
    )


def test_the_pair_refuses_a_menu_key_outside_the_prefix() -> None:
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_function(_outside_prefix_page).run()
    assert app.exception and DOWNLOAD_MENU_KEY_PREFIX in str(app.exception[0].message)


def _heading_rows_page() -> None:
    import streamlit as st

    from capa_simulation.components.table_toolbar import (
        SheetFile,
        render_table_heading,
        table_heading_row,
    )

    render_table_heading("맨 CSV", csv=b"csv", file_name="a.csv", key="plain_csv")
    with table_heading_row(
        "메뉴",
        csv=b"csv",
        file_name="b.csv",
        key="menu_csv",
        sheet=SheetFile(data=b"xlsx", file_name="b.xlsx", key="menu_sheet"),
    ):
        st.container(width="content")


def test_the_heading_row_is_one_height_whatever_stands_beside() -> None:
    """표 제목 줄(`table_heading_row`)은 곁에 맨 CSV 단추(35px) · 「내려받기 ▾」 메뉴(28px) · 「표시
    범위」 칸 무엇이 서든 35px 하나다 — 산출 결과 탭을 오가거나 소요대수 「상세」 를 켜고 끌 때 표
    윗선이 그대로다(2026-11-11 다음 배포 물음 보드 C9 뒤 (나)). 높이는 줄 key 접두어로 걸고 서식은
    메뉴 높이와 같은 앱 전체 서식 한 `st.html` 에 한 번 싣는다. 메뉴는 28px 그대로다."""
    from streamlit.testing.v1 import AppTest

    assert TABLE_HEADING_ROW_HEIGHT_PX == 35
    assert DOWNLOAD_MENU_HEIGHT_PX == 28
    assert TABLE_HEADING_ROW_STYLE == (
        f'<style>[class*="st-key-{TABLE_HEADING_ROW_KEY_PREFIX}"] '
        f"{{ min-height: {TABLE_HEADING_ROW_HEIGHT_PX}px; }}</style>"
    )
    # 줄 key 는 메뉴 높이 서식(`[class*="st-key-download_menu_"] button`)에 걸리지 않는다 — 걸리면
    # 줄 안 맨 CSV 단추까지 28px 이 된다.
    for key in ("download_securement_rate_csv", "download_menu_x"):
        assert f"st-key-{DOWNLOAD_MENU_KEY_PREFIX}" not in f"st-key-{table_heading_row_key(key)}"
    entry = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
    assert entry.count("+ TABLE_HEADING_ROW_STYLE") == 1
    # 맨 CSV 줄 · 메뉴 줄 모두 그 key 를 받는다.
    app = AppTest.from_function(_heading_rows_page).run()
    assert not app.exception
    keys = [getattr(block, "key", None) for block in app.main.children.values()]
    assert keys == [table_heading_row_key("plain_csv"), table_heading_row_key("menu_csv")]


def _caption_help_page() -> None:
    from capa_simulation.components.table_toolbar import render_table_heading

    render_table_heading(
        "풍선", caption="단위: 매 · 기준", caption_help="뜻", csv=b"c", file_name="a.csv", key="a"
    )
    render_table_heading("맨 글", caption="단위: 매", csv=b"c", file_name="b.csv", key="b")
    render_table_heading("글 없음", caption_help="버려짐", csv=b"c", file_name="c.csv", key="c")


def test_the_heading_caption_carries_its_balloon_only_when_given() -> None:
    """부가 설명 글의 풍선(`caption_help`)은 준 줄에만 선다 — 부가 설명이 없으면 풍선도 서지
    않는다(자리 글은 값 · 표지만이고 그 뜻은 풍선 — 설계 규칙 UI-TXT-04)."""
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_function(_caption_help_page).run()
    assert not app.exception
    captions = [(str(item.value), str(item.proto.help)) for item in app.caption]
    assert captions == [("단위: 매 · 기준", "뜻"), ("단위: 매", "")]


def test_the_file_name_part_drops_path_and_reserved_characters() -> None:
    """파일 이름 한 토막(설비 「현재 데이터」 의 시나리오 이름 · 공정 Capa 상세 두 파일의 공정
    이름 — 2026-11-11 남은 물음 보드 B3)."""
    assert file_name_part("셋업 실무", fallback="scenario") == "셋업_실무"
    assert file_name_part(' WF  입고/검사:*?"<>| ', fallback="x") == "WF_입고_검사"
    assert file_name_part(" / ", fallback="process") == "process"
