# Purpose: 따라하기 가이드 뼈대(원고 · 계획 · 형식 · 틀 · ID 장부)가 서로와 앱 글자에 맞는지 잰다.

"""따라하기 가이드 뼈대 — `src/capa_simulation/guides/howto/`.

뼈대는 사외 정본이고, 사내는 그 위에 글 덮어쓰기(`review/guide/overrides.json`)와 매개값
(`review/guide/params.json`)만 얹는다. 사내가 고칠 수 없는 것은 여기서 사외가 막는다.

- 형식: 원고 · 계획이 `schema/*.json`(JSON Schema 2020-12)에 맞고, 사내 두 파일 형식도 잰다.
- ID: 겹치지 않고, 단계가 가리키는 상태 · 표적이 계획에 있다(`from` 으로 빌린 자리 포함).
- 낱말: 동작 · 표적은 정해진 낱말만 쓴다 — 생성기가 구현하는 목록과 계획 형식의 목록이 같다.
- 앱 글자: 원고의 [[버튼]] · ((메뉴)) · {{배지}} · 「인용」과 계획의 표적 글자가 앱 소스에 있다.
  앱 글자를 바꾸면 여기서 깨진다 — 원고나 계획을 같은 변경에서 고친다. 새 화면을 찍는 가이드
  (계획 `surface: web`)는 새 화면 소스와 서버가 싣는 글만 본다 — 지금 화면에만 남은 이름은 깨진다.
- 장부: 한 번 쓴 ID 는 사라지지 않는다(사내 덮어쓰기가 그 ID 에 붙는다). 빼려면 `retired` 로 옮긴다.
- 틀: 찾기 칸 보기 낱말은 원고의 찾기 낱말 가운데 목록을 가장 좁히는 것이다(틀 「찾기」 구획을
  node 로 원고 위에서 돌린다). 지도 할 일 · 저장 사다리는 틀이 HOME 문장을 박아 그려 lob 만 쓴다.

일반 시험은 뼈대가 있는 가이드 폴더(`howto/<가이드>/content.json`)마다 돈다. HOME `lob` 에만
묶인 시험(네 쓰기 등급 · 사내 1단계가 찍는 상태 · 예시 자리 · 줄 고르기 · 공식 확인 · 저장
사다리 표)은 lob 만 본다.

`jsonschema` 는 `altair`(직접 의존)가 끌고 오는 전이 의존이라 개발 · 사내 가상환경에 늘 있다.
py.typed 가 없어 mypy 에는 타입 없는 모듈로 들인다.
"""

from __future__ import annotations

import ast
import functools
import json
import re
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import jsonschema  # type: ignore[import-untyped]
import pytest
from js_runner import run_js_json

from capa_simulation import settings
from capa_simulation.api.react_words import react_words

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import page_guide_core as core  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HOWTO = PROJECT_ROOT / "src" / "capa_simulation" / "guides" / "howto"
SCHEMA_DIR = HOWTO / "schema"
LOB = HOWTO / "lob"
GUIDES = tuple(sorted(path.name for path in HOWTO.iterdir() if (path / "content.json").is_file()))
SCHEMAS = ("content", "plan", "overrides", "params", "accepted")

WRITES = core.WRITE_GRADES
# 동작 · 표적 낱말의 정본은 생성기(`scripts/page_guide_core.py`)다 — 계획 형식이 같은지 본다.
OPS = core.OPS
TARGET_KINDS = core.TARGET_KINDS
NAMED_TARGETS = core.NAMED_TARGETS
# 사내 1단계(`db` · `shared` 상태는 건너뛴다)가 찍을 수 있는 상태.
INTERNAL_FIRST_PASS = frozenset(
    {
        "01_home_main",
        "02_home_lower",
        "03_process_detail",
        "03b_process_detail_lower",
        "04_procfilter_open",
        "05_lobcond_open",
        "05b_lob_diff",
        "06_home_pref",
        "07_sidebar_static_open",
        "08_ref_avail",
        "09_ref_edited",
        "10_ref_applied",
        "11_home_after_apply",
        "12_loadconv_pkgplan",
        "13_scenario_popup_save",
        "15_scenmgmt_list",
        "16_scenmgmt_selected",
        "17_official_dialog",
        "19_scenario_popup_load",
    }
)
# 사내판에서도 합성 예시 그림으로 남는 자리. `set_official.nav` 는 HOME 첫 화면으로 옮겨 사내 화면이
# 된다.
EXAMPLE_ONLY = frozenset(
    {
        "step:save_revision.badge",
        "step:set_official.check",
        "step:gap.pick_compare",
        "thumb:gap",
    }
)

# 「인용」 안의 자리표시 — 앱이 실제 값(번호 · 이름 · 조사)으로 채우는 곳.
PLACEHOLDER = re.compile(
    r"…|\.\.\.|을\(를\)|[XY]%|시나리오명|공식버전명|(?<![A-Za-z/])[rv]?[NMn](?![A-Za-z/])"
)
# 앱이 여러 글 조각을 이어 만드는 인용 — 조각마다 앱 소스에 있어야 한다(가이드별).
SPANS: dict[str, dict[str, tuple[str, ...]]] = {
    "lob": {
        "가용대수 편집값을 활성 시나리오에 적용했습니다.": (
            "가용대수",
            "편집값을",
            " 활성 시나리오에 적용했습니다.",
        ),
    },
}
# 같은 표 — 새 화면 가이드에만 쓴다(지금 화면 글 모음은 설명글까지 담아 이어진 꼴이 그대로 있다).
WEB_SPANS: dict[str, dict[str, tuple[str, ...]]] = {
    "available_equipment_status": {
        "사용기준 HBM·EDP 밖": ("사용기준 ", "HBM", "EDP", " 밖 "),
    },
}
# 표적 · 동작 글자 가운데 앱 글자와 **똑같아야** 하는 것(나머지는 아이콘 · 꾸밈이 붙어 포함만 본다).
EXACT_WORDS = frozenset(
    {"button", "nav", "fill", "section", "WIDGET", "FORM_OF", "GRID_COLUMN", "MAIN_LINK", "column"}
)


def _load(path: Path) -> Any:
    """JSON 을 읽는다. 같은 키가 두 번 나오면 실패한다 — `json` 은 뒤 값으로 조용히 덮는다."""

    def no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        keys = [key for key, _ in pairs]
        repeated = sorted({key for key in keys if keys.count(key) > 1})
        if repeated:
            raise ValueError(f"{path.name}: 같은 키가 두 번 나옵니다 — {repeated}")
        return dict(pairs)

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=no_duplicates)


def _content(guide: str = "lob") -> Any:
    return _load(HOWTO / guide / "content.json")


def _plan(guide: str = "lob") -> Any:
    return _load(HOWTO / guide / "plan.json")


def _schema_errors(document: Any, schema_name: str) -> list[str]:
    schema = _load(SCHEMA_DIR / f"{schema_name}.schema.json")
    validator = jsonschema.Draft202012Validator(schema)
    return sorted(
        f"{'/'.join(str(part) for part in error.absolute_path) or '(뿌리)'}: {error.message}"
        for error in validator.iter_errors(document)
    )


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _target_words(value: Any) -> Iterator[str]:
    if isinstance(value, list):
        yield from value
    else:
        yield value


def _plan_target_words(plan: Any) -> Iterator[tuple[str, str]]:
    """(자리, 표적 낱말) — 상태의 표적 · 동작이 가리키는 표적 · 가림."""
    for word in plan["mask"]:
        yield "mask", word
    for state in plan["states"]:
        for name, value in state["targets"].items():
            for word in _target_words(value):
                yield f"{name}@{state['id']}", word
        for index, op in enumerate(state["ops"]):
            for field in ("target", "grid"):
                if field in op:
                    for word in _target_words(op[field]):
                        yield f"{state['id']}.ops.{index}.{field}", word


def _split_target(word: str) -> tuple[str, str, str | None]:
    """`종류:글자` → (종류, 이름 또는 글자, 괄호 안 글자)."""
    kind, _, rest = word.partition(":")
    if kind != "named":
        return kind, rest, None
    matched = re.fullmatch(r"(?P<name>[A-Z][A-Z0-9_]*)(?:\((?P<arg>.+)\))?", rest)
    assert matched, f"named 표적 꼴이 아닙니다: {word}"
    return kind, matched["name"], matched["arg"]


def _param_refs(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        if "param" in value:
            yield value
        else:
            for item in value.values():
                yield from _param_refs(item)
    elif isinstance(value, list):
        for item in value:
            yield from _param_refs(item)


def _chains(plan: Any) -> dict[str, list[str]]:
    """상태 → 뿌리부터 그 상태까지의 사슬."""
    by_id = {state["id"]: state for state in plan["states"]}
    chains: dict[str, list[str]] = {}
    for state_id in by_id:
        chain = [state_id]
        while "from" in by_id[chain[0]]:
            chain.insert(0, by_id[chain[0]]["from"])
        chains[state_id] = chain
    return chains


def _internally_capturable(plan: Any) -> set[str]:
    writes = {state["id"]: state["writes"] for state in plan["states"]}
    return {
        state_id
        for state_id, chain in _chains(plan).items()
        if all(writes[link] in ("none", "session") for link in chain)
    }


def _content_state_refs(content: Any) -> Iterator[tuple[str, str, str]]:
    """(자리, 상태, 표적) — 원고가 그림 · 상자로 가리키는 모든 곳. `from` 은 빌려 온 상태로 낸다."""
    for task in content["tasks"]:
        thumb = task["thumb"]
        for target in thumb["targets"]:
            yield f"thumb:{task['id']}", thumb["state"], target
        if "map" in task:
            board = task["map"]
            for target in board["frame"]:
                yield f"map:{task['id']}", board["state"], target
            for spot in board["spots"]:
                yield f"map:{task['id']}", board["state"], spot["t"]
        for step in task.get("steps", []):
            for focus in step["focus"]:
                yield (
                    f"step:{task['id']}.{step['id']}",
                    focus.get("from", step["state"]),
                    focus["t"],
                )
    for concept in content["concepts"]:
        for spot in concept.get("spots", []):
            yield f"concept:{concept['id']}", spot["state"], spot["t"]


def _current_ids(content: Any, plan: Any) -> list[str]:
    ids = [f"group:{group[0]}" for group in content["groups"]]
    for task in content["tasks"]:
        ids.append(f"task:{task['id']}")
        ids += [f"step:{task['id']}.{step['id']}" for step in task.get("steps", [])]
        ids += [
            f"spot:{task['id']}.spot.{spot['t']}" for spot in task.get("map", {}).get("spots", [])
        ]
    ids += [f"concept:{concept['id']}" for concept in content["concepts"]]
    for state in plan["states"]:
        ids.append(f"state:{state['id']}")
        ids += [f"target:{name}@{state['id']}" for name in state["targets"]]
    ids += [f"param:{name}" for name in plan["params"]]
    return ids


# 새 화면이 서버에서 받아 그대로 보이는 글 가운데 지금 화면 부품 파일에 남은 상수 — 이 파일들만 새
# 화면 글로 친다(부품 폴더를 통째로 넣으면 지금 화면에만 남은 옛 이름이 새 화면 글로 지나간다).
WEB_TEXT_COMPONENTS = (
    "data_error_mark.py",
    "equipment_data_workspace.py",
    "equipment_master_tab.py",
    "equipment_scenario_status.py",
    "home_lob_figures.py",
    "home_preference.py",
    "month_editor.py",
    "process_capa_canvas.py",
    "process_capa_view.py",
    "profile_caption.py",
    "reference_grid.py",
    "required_shortening_panel.py",
    "scenario_management.py",
    "scenario_status.py",
    "shortening_board.py",
)
# 합성 표본의 층 이름(「C2 3F」) — 앱 글자가 아니라 표본 값이라 소스에 없다.
FLOOR_NAME = re.compile(r"C\d \dF")
# 새 화면 소스의 글자 — 따옴표 글 셋, 주석(버린다). 남는 자리의 `>글<` 이 화면 글(JSX)이다.
_TS_TOKEN = re.compile(
    r"""(?P<text>'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`)|//[^\n]*|/\*.*?\*/""",
    re.DOTALL,
)


def _python_strings(paths: Iterable[Path], *, docstrings: bool = True) -> set[str]:
    """파이썬 소스의 모든 문자열 상수(f-string 조각 포함). 설명글(docstring)은 뺄 수 있다."""
    found: set[str] = set()
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        skipped = {
            id(node.value)
            for node in ast.walk(tree)
            if not docstrings
            and isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Constant)
        }
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and id(node) not in skipped
            ):
                found.add(node.value)
    return found


def _typescript_strings(paths: Iterable[Path]) -> set[str]:
    found: set[str] = set()
    for path in paths:
        source = path.read_text(encoding="utf-8")
        for token in _TS_TOKEN.finditer(source):
            text = token["text"]
            if text:
                found |= {piece for piece in re.split(r"\$\{[^{}]*\}", text[1:-1]) if piece}
        rest = _TS_TOKEN.sub(lambda token: "''" if token["text"] else "", source)
        found |= {piece.strip() for piece in re.findall(r">([^<>{}]+)<", rest) if piece.strip()}
    return found


def _on_web(guide: str) -> bool:
    """그 가이드가 새 화면(React)을 찍는가 — 계획의 `surface`."""
    return bool(_plan(guide).get("surface") == "web")


@functools.cache
def _app_strings(web: bool = False) -> frozenset[str]:
    """찍는 화면의 글자 — 지금 화면은 앱 소스(app.py · app_pages · src/capa_simulation)의 모든
    문자열 상수, 새 화면은 화면 소스(frontend/src · 도면 부품)와 서버가 싣는 글이다."""
    package = PROJECT_ROOT / "src" / "capa_simulation"
    if not web:
        sources = [
            PROJECT_ROOT / "app.py",
            *sorted((PROJECT_ROOT / "app_pages").glob("*.py")),
            *sorted(package.rglob("*.py")),
        ]
        return frozenset(_python_strings(sources))
    screens = [
        path
        for path in sorted((PROJECT_ROOT / "frontend" / "src").rglob("*.ts*"))
        if ".test." not in path.name and "dev" not in path.parts
    ]
    parts = sorted((package / "components" / "space_layout_editor_assets").glob("*.js"))
    server = [
        path
        for path in sorted(package.rglob("*.py"))
        if "components" not in path.parts or path.name in WEB_TEXT_COMPONENTS
    ]
    found = _typescript_strings([*screens, *parts]) | _python_strings(server, docstrings=False)
    for generated in sorted((package / "api" / "gen").glob("*.json")):
        found |= set(_strings(_load(generated)))
    # 서버가 「이름 · 값」 으로 이어 보낸 머리 글은 화면이 이름만 떼어 단추에 쓰기도 한다.
    return frozenset(found | {piece for text in found for piece in text.split(" · ")})


@functools.cache
def _app_text_blob(web: bool = False) -> str:
    return "\x00".join(sorted(_app_strings(web)))


def _in_app(text: str, web: bool = False) -> bool:
    """`text` 가 앱 문자열 상수 **하나** 안에 들어 있다. 새 화면 가이드는 새 화면이 바꾼 단추
    이름(`react_words.RENAMED`)의 옛 이름도 받지 않는다."""
    return text in _app_text_blob(web) and not (web and react_words(text) != text)


def _key_in_app(key: str, web: bool = False) -> bool:
    """`st-key` 이름 — 상수 그대로이거나 상수 둘을 이은 것(`f"condition_field_{name}"`). 새 화면
    가이드의 `key:` 는 `data-key` 이고, 조회 조건 칸 · HOME 그림 이름은 촬영기가 새 화면 자리로
    옮긴다(`page_guide_helpers_web.js`)."""
    if web:
        key = key.removeprefix("condition_field_")
        if re.fullmatch(
            r"(production_lob|plan_detail|key_process_heatmap|bottleneck_detail)_(labels|months)",
            key,
        ):
            return True
    strings = _app_strings(True) | _app_strings() if web else _app_strings()
    if web and any(
        key[:at] in strings and key[at + 1 :] in strings
        for at, letter in enumerate(key)
        if letter == "_"
    ):
        return True  # 읽기 표의 이름은 `화면_표` 로 잇는다(`ui/DataTable.tsx`)
    return key in strings or any(
        key[:cut] in strings and key[cut:] in strings for cut in range(1, len(key))
    )


# ------------------------------------------------------------------ 형식


@pytest.mark.parametrize("name", SCHEMAS)
def test_every_skeleton_schema_is_a_valid_json_schema(name: str) -> None:
    schema = _load(SCHEMA_DIR / f"{name}.schema.json")

    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    jsonschema.Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize("guide", GUIDES)
def test_content_matches_its_schema(guide: str) -> None:
    assert _schema_errors(_content(guide), "content") == []


@pytest.mark.parametrize("guide", GUIDES)
def test_plan_matches_its_schema(guide: str) -> None:
    assert _schema_errors(_plan(guide), "plan") == []


@pytest.mark.parametrize("guide", GUIDES)
def test_content_and_plan_carry_one_skeleton_version(guide: str) -> None:
    content, plan = _content(guide), _plan(guide)

    assert content["version"] == plan["version"]
    assert re.fullmatch(rf"{guide}@\d{{4}}-\d{{2}}-\d{{2}}", content["version"])
    assert content["page"] == plan["page"]


@pytest.mark.parametrize("guide", GUIDES)
def test_plan_hides_the_sidebar_footer_before_anything_else(guide: str) -> None:
    """사이드바 꼬리말(담당 조직 · 문의처)은 모든 가이드가 맨 먼저 가린다 — 생성기가 그 글을 따로
    찾아 감춘 뒤에도 보이면 그 상태를 실패로 둔다."""
    assert _plan(guide)["mask"][:1] == ["named:SIDEBAR_FOOTER"]


def test_every_guide_folder_is_found() -> None:
    assert "lob" in GUIDES and len(GUIDES) > 1


HANDOFF_OVERRIDES: dict[str, Any] = {
    "skeleton": "lob@2026-10-22",
    "text": {
        "change_avail.edit_cell.do": "사내 표에서는 칸을 고르고 바로 숫자를 칩니다.",
        "change_avail.apply.stuck.0": "적용 버튼이 흐리면 먼저 칸에서 Enter 를 누르세요.",
        "lob_map.spot.lob_wafer_capa.what": "Wafer 계획 × B/N 공정 확보율",
        "concept.read_state.title": "상태는 네 자리에서 읽습니다",
    },
    "add": {"change_avail.apply.stuck": ["사내에서 자주 묻는 것 — 확보율 < 100 이면 빨강"]},
    "hide": ["change_plan.apply.stuck.1"],
}


def test_override_schema_accepts_the_handoff_shape() -> None:
    assert _schema_errors(HANDOFF_OVERRIDES, "overrides") == []


@pytest.mark.parametrize(
    "change",
    [
        {"text": {"change_avail.apply.do": "<b>굵게</b> 누릅니다"}},
        {"text": {"change_avail.apply.do": "<img src=x onerror=alert(1)>"}},
        {"text": {"change_avail.apply.ok": "JavaScript:alert(1)"}},
        {"text": {"change_avail.apply.state": "09_ref_edited"}},
        {"text": {"change_avail.apply.focus.0.n": "3"}},
        {"text": {"change_avail.id": "other"}},
        {"text": {"change_avail.apply.do": ""}},
        {"add": {"change_avail.apply.do": ["덧붙임"]}},
        {"hide": ["change_avail.apply"]},
        {"steps": []},
        {"skeleton": "lob-2026-10-22"},
    ],
)
def test_override_schema_rejects_markup_structure_and_ids(change: dict[str, Any]) -> None:
    document = {**HANDOFF_OVERRIDES, **change}

    assert _schema_errors(document, "overrides")


def test_param_schema_accepts_plain_names_and_numbers() -> None:
    document = {
        "skeleton": "lob@2026-10-22",
        "values": {"edit_process": "Pre B/D", "edit_month": "202612", "edit_delta": 2},
    }

    assert _schema_errors(document, "params") == []


@pytest.mark.parametrize(
    "value",
    [{"expr": "1+1"}, ["a", "b"], 1.5, True, "", "두 줄\n글", "<script>", "${env}", "`id`"],
)
def test_param_schema_rejects_code_lists_and_markup(value: Any) -> None:
    document = {"skeleton": "lob@2026-10-22", "values": {"edit_process": value}}

    assert _schema_errors(document, "params")


# 바뀐 자리 검수의 사내 기준 파일(`review/guide/accepted.json`) — 명세 2-1 의 보기 꼴.
ACCEPTED_SHAPE: dict[str, Any] = {
    "form": 1,
    "rules": 1,
    "skeleton": "lob@2026-10-23",
    "mode": "internal",
    "date": "2026-10-25",
    "viewport": [1440, 900],
    "scale": 2,
    "seal": "9c41d0e2a7b3",
    "places": {
        "step:change_avail.badge": {
            "f": [[0, 311, 460, 250], None],
            "t": {"sidebar_scenario@10_ref_applied": [38, 355, 223, 51], "ref_success@10_x": None},
            "sk": "3f9a1c2b7d10",
            "tx": "3f9a1c2b7d10",
            "pl": "a1b2c3d4e5f6",
        }
    },
}


def test_accepted_schema_accepts_the_spec_shape() -> None:
    assert _schema_errors(ACCEPTED_SHAPE, "accepted") == []
    assert (
        core.ACCEPTED_FORM
        == _load(SCHEMA_DIR / "accepted.schema.json")["properties"]["form"]["const"]
    )


def _with_place(**change: Any) -> dict[str, Any]:
    place = {**ACCEPTED_SHAPE["places"]["step:change_avail.badge"], **change}
    return {**ACCEPTED_SHAPE, "places": {"step:change_avail.badge": place}}


@pytest.mark.parametrize(
    "document",
    [
        {**ACCEPTED_SHAPE, "text": "사내 화면 글"},
        {**ACCEPTED_SHAPE, "form": 2},
        {**ACCEPTED_SHAPE, "rules": 0},
        {**ACCEPTED_SHAPE, "mode": "both"},
        {**ACCEPTED_SHAPE, "seal": "9C41D0E2A7B3"},
        {**ACCEPTED_SHAPE, "date": "26-10-25"},
        {**ACCEPTED_SHAPE, "viewport": [1440]},
        {**ACCEPTED_SHAPE, "viewport": [1440, 900, 2]},
        {**ACCEPTED_SHAPE, "skeleton": "lob-2026-10-23"},
        {
            **ACCEPTED_SHAPE,
            "places": {"task:change_avail": ACCEPTED_SHAPE["places"]["step:change_avail.badge"]},
        },
        _with_place(text="화면에서 읽은 글"),
        _with_place(f=[[0.5, 311, 460, 250]]),
        _with_place(f=[[0, 311, 460]]),
        _with_place(t={"sidebar_scenario@10_ref_applied": "38,355,223,51"}),
        _with_place(t={"사이드바@10_ref_applied": [38, 355, 223, 51]}),
        _with_place(sk="사내"),
    ],
)
def test_accepted_schema_has_no_room_for_screen_text_or_fractions(document: dict[str, Any]) -> None:
    assert _schema_errors(document, "accepted")


def test_accepted_schema_has_no_free_text_field() -> None:
    """기준 파일의 글자 칸은 꼴(pattern) · 고르기(enum)뿐이다 — 화면 글자가 들어갈 칸이 없다."""
    schema = _load(SCHEMA_DIR / "accepted.schema.json")

    def strings(node: Any) -> Iterator[Any]:
        if isinstance(node, dict):
            if node.get("type") == "string":
                yield node
            for value in node.values():
                yield from strings(value)
        elif isinstance(node, list):
            for value in node:
                yield from strings(value)

    nodes = list(strings({key: value for key, value in schema.items() if key != "description"}))
    assert nodes and all("pattern" in node or "enum" in node for node in nodes)


# ------------------------------------------------------------------ ID 와 참조


@pytest.mark.parametrize("guide", GUIDES)
def test_skeleton_ids_do_not_repeat(guide: str) -> None:
    content, plan = _content(guide), _plan(guide)
    task_ids = [task["id"] for task in content["tasks"]]
    group_ids = [group[0] for group in content["groups"]]
    concept_ids = [concept["id"] for concept in content["concepts"]]
    state_ids = [state["id"] for state in plan["states"]]

    for label, ids in (
        ("과업", task_ids),
        ("묶음", group_ids),
        ("개념", concept_ids),
        ("상태", state_ids),
    ):
        assert len(ids) == len(set(ids)), f"{label} ID 가 겹칩니다: {ids}"
    for task in content["tasks"]:
        step_ids = [step["id"] for step in task.get("steps", [])]
        assert len(step_ids) == len(set(step_ids)), f"{task['id']} 의 단계 ID 가 겹칩니다"
        # 덮어쓰기 주소 `과업.spot.<표적>.칸` · `과업.단계.stuck.<번호>` 와 헷갈리지 않게
        assert not {"spot", "stuck"} & set(step_ids), task["id"]
    # 덮어쓰기 주소 `concept.<id>.…` 와 헷갈리지 않게
    assert "concept" not in task_ids


@pytest.mark.parametrize("guide", GUIDES)
def test_every_picture_reference_points_at_a_planned_state_and_target(guide: str) -> None:
    content, plan = _content(guide), _plan(guide)
    planned = {state["id"]: set(state["targets"]) for state in plan["states"]}

    missing = [
        f"{where} → {target}@{state}"
        for where, state, target in _content_state_refs(content)
        if target not in planned.get(state, set())
    ]
    step_states = [
        f"step:{task['id']}.{step['id']} → {step['state']}"
        for task in content["tasks"]
        for step in task.get("steps", [])
        if step["state"] not in planned
    ]

    assert not missing, "계획에 없는 표적을 가리킵니다:\n" + "\n".join(missing)
    assert not step_states, "계획에 없는 상태를 가리킵니다:\n" + "\n".join(step_states)


@pytest.mark.parametrize("guide", GUIDES)
def test_every_task_link_points_at_an_existing_task_or_group(guide: str) -> None:
    content = _content(guide)
    task_ids = {task["id"] for task in content["tasks"]}
    group_ids = {group[0] for group in content["groups"]}

    links = [pick["go"] for pick in content["state_pick"]]
    for task in content["tasks"]:
        assert task["group"] in group_ids, task["id"]
        links += task.get("next", [])
        if "map" in task:
            links += [spot["go"] for spot in task["map"]["spots"]]
            links.append(task["map"]["color"]["go"])
    for targets in content["synonyms"].values():
        links += targets

    assert set(links) <= task_ids, sorted(set(links) - task_ids)


@pytest.mark.parametrize("guide", [guide for guide in GUIDES if guide != "lob"])
def test_only_lob_uses_the_map_task_and_the_save_ladder(guide: str) -> None:
    """지도 할 일(`kind: map`)과 저장 사다리 개념(`rows`)은 틀이 HOME 문장(「LOB 의 줄 이름을…」 ·
    「HOME 설정 › 판정 기준…」 · 「「확정」은 두 번…」)을 박아 그린다 — 다른 가이드가 쓰면 그 화면과
    맞지 않는 글이 선다. 새 가이드는 단계 할 일과 `spots` 개념만 쓴다."""
    content = _content(guide)
    maps = [task["id"] for task in content["tasks"] if "kind" in task or "map" in task]
    ladders = [concept["id"] for concept in content["concepts"] if "rows" in concept]

    assert not maps, f"지도 할 일은 HOME(lob) 전용입니다: {maps}"
    assert not ladders, f"저장 사다리 개념은 HOME(lob) 전용입니다: {ladders}"


@pytest.mark.parametrize("guide", GUIDES)
def test_state_writes_use_only_the_four_grades(guide: str) -> None:
    grades = [state["writes"] for state in _plan(guide)["states"]]

    assert set(grades) <= set(WRITES), grades


def test_lob_states_use_all_four_grades() -> None:
    assert {"none", "session", "db", "shared"} == {state["writes"] for state in _plan()["states"]}


@pytest.mark.parametrize("guide", GUIDES)
def test_states_form_a_tree_from_one_entry(guide: str) -> None:
    states = _plan(guide)["states"]
    seen: list[str] = []

    for index, state in enumerate(states):
        uses_entry = any(op["op"] == "enter_app" for op in state["ops"])
        if index == 0:
            assert "from" not in state and state["ops"][0]["op"] == "enter_app"
        else:
            # 앞 상태는 계획에서 먼저 나온다 — 생성기가 계획 차례대로 돌며 사슬을 다시 열 수 있게
            assert state.get("from") in seen, state["id"]
            assert not uses_entry, state["id"]
        seen.append(state["id"])


def test_internal_first_pass_reaches_the_read_only_states() -> None:
    """사내 1단계는 `db` · `shared` 를 건너뛴다 — 그 앞을 지나는 상태는 사내 화면이 될 수 없다."""
    plan = _plan()

    assert _internally_capturable(plan) == INTERNAL_FIRST_PASS


def test_only_the_agreed_spots_stay_as_example_pictures() -> None:
    content, plan = _content(), _plan()
    capturable = _internally_capturable(plan)

    example_only = {
        where for where, state, _target in _content_state_refs(content) if state not in capturable
    }
    example_only |= {
        f"step:{task['id']}.{step['id']}"
        for task in content["tasks"]
        for step in task.get("steps", [])
        if step["state"] not in capturable
    }

    assert example_only == EXAMPLE_ONLY


@pytest.mark.parametrize("guide", GUIDES)
def test_params_are_declared_used_and_keep_one_default(guide: str) -> None:
    plan = _plan(guide)
    declared = plan["params"]
    refs = list(_param_refs(plan["states"]))

    for ref in refs:
        name = ref["param"]
        assert name in declared, f"선언하지 않은 매개값: {name}"
        assert ref["default"] == declared[name]["default"], name
    for name, spec in declared.items():
        expected = int if spec["type"] == "int" else str
        assert type(spec["default"]) is expected, name
        if spec["type"] == "choice":
            assert spec["default"] in spec["choices"], name
    assert {ref["param"] for ref in refs} == set(declared)


# ------------------------------------------------------------------ 정해진 낱말


@pytest.mark.parametrize("guide", GUIDES)
def test_ops_and_targets_use_only_the_fixed_words(guide: str) -> None:
    plan = _plan(guide)

    used_ops = {op["op"] for state in plan["states"] for op in state["ops"]}
    assert used_ops <= OPS, sorted(used_ops - OPS)

    wrong = []
    for where, word in _plan_target_words(plan):
        kind, name, arg = _split_target(word)
        if kind not in TARGET_KINDS:
            wrong.append(f"{where}: 모르는 종류 {word}")
        elif kind == "named" and name not in NAMED_TARGETS:
            wrong.append(f"{where}: 모르는 이름 {word}")
        elif kind == "named" and NAMED_TARGETS[name] != (arg is not None):
            wrong.append(f"{where}: 괄호 글자 {'빠짐' if arg is None else '남음'} {word}")
    assert not wrong, "\n".join(wrong)


def test_the_row_pick_step_does_not_point_at_the_name_cell() -> None:
    """이미 연 줄의 이름을 누르면 편집이 열린다 — 줄을 여는 단계의 표시는 값 칸 머리다(대상은 보통
    올라와 있는 시나리오, 곧 이미 연 줄이다)."""
    task = next(item for item in _content()["tasks"] if item["id"] == "set_official")
    step = next(item for item in task["steps"] if item["id"] == "pick_row")
    marks = {mark["t"] for mark in step["focus"]}
    state = next(item for item in _plan()["states"] if item["id"] == step["state"])
    assert "scen_latest_col" in marks
    assert state["targets"]["scen_latest_col"] == "named:LIST_HEAD(최신)"
    assert "named:LIST_HEAD(시나리오명)" not in state["targets"].values()
    assert "이름 말고" in step["do"]


def test_the_official_check_step_points_at_what_the_screen_shows() -> None:
    """공식 지정 결과는 오른쪽 아래 알림창과 목록 표 「공식버전」 칸이다. 화면 맨 위 줄은 저장소
    상태와 함께 걷혔고, 사이드바는 고른 시나리오가 올라와 있는 리비전이 아니면 공식 배지가 서지
    않는다."""
    task = next(item for item in _content()["tasks"] if item["id"] == "set_official")
    step = next(item for item in task["steps"] if item["id"] == "check")
    assert [item["t"] for item in step["focus"]] == ["official_cell"]
    for word in ("오른쪽 아래 알림창", "[[공식버전]]", "vN · rM · 최신"):
        assert word in step["do"], word
    for word in ("맨 위", "사이드바", "초록"):
        assert word not in step["do"], word

    state = next(item for item in _plan()["states"] if item["id"] == step["state"])
    assert state["targets"]["official_cell"] == "named:LIST_OPEN_CELL(공식버전)"
    assert "off_success" not in state["targets"]
    assert "맨 위" not in state["note"]
    assert "알림창" in state["note"] and "공식버전" in state["note"]
    # 예시판도 그 칸을 찾아 찍었다(찾지 못한 표적이 아니다).
    shots = _load(LOB / "example" / "shots.json")
    shot = next(item for item in shots["states"] if item["id"] == step["state"])
    assert "official_cell" in shot["targets"]
    assert "official_cell" not in shot.get("missing", [])


def test_plan_schema_lists_the_same_words_as_the_generator_table() -> None:
    """계획 형식의 낱말 목록과 이 시험의 목록이 같다 — 한쪽만 늘리면 점검과 생성기가 갈라진다."""
    schema = _load(SCHEMA_DIR / "plan.schema.json")
    defs = schema["$defs"]

    schema_ops = {variant["properties"]["op"]["const"] for variant in defs["op"]["oneOf"]}
    pattern = defs["target_word"]["pattern"]
    plain, with_arg = re.findall(r"named:\(\?:([A-Z0-9_|]+)\)", pattern)

    assert schema_ops == OPS
    assert set(plain.split("|")) == {name for name, arg in NAMED_TARGETS.items() if not arg}
    assert set(with_arg.split("|")) == {name for name, arg in NAMED_TARGETS.items() if arg}
    assert f"named:(?:{with_arg})\\(.+\\)" in pattern


# ------------------------------------------------------------------ 앱 글자


@pytest.mark.parametrize("guide", GUIDES)
def test_button_labels_in_the_script_are_app_labels(guide: str) -> None:
    """[[버튼 · 탭 · 입력칸 이름]] 은 앱 소스의 글자 그대로다."""
    labels = {
        label for text in _strings(_content(guide)) for label in re.findall(r"\[\[(.+?)\]\]", text)
    }

    web = _on_web(guide)
    assert labels
    assert (
        sorted(
            label for label in labels if label not in _app_strings(web) or not _in_app(label, web)
        )
        == []
    )


def test_the_save_reach_table_names_buttons_the_app_still_has() -> None:
    """「저장 버튼마다 닿는 곳이 다릅니다」 표(`five_saves`)의 단추 이름은 앱 글자 안에 있다 — 표
    칸은 [[ ]] 로 감싸지 않아 위 시험이 보지 않는다. 걷은 단추(옛 설비 마스터 폼의 「확인 후 리비전
    저장」 — 개편 D)를 가리키면 여기서 깨진다(개편 D 리뷰 rs-d)."""
    (concept,) = [item for item in _content()["concepts"] if item["id"] == "five_saves"]
    names = [
        name.strip()
        for row in concept["rows"]
        for name in row["btn"].removesuffix(" 등").split(" · ")
    ]

    assert len(names) >= len(concept["rows"])
    assert sorted(name for name in names if not _in_app(name, _on_web("lob"))) == []


@pytest.mark.parametrize("guide", GUIDES)
def test_menu_and_badge_chips_in_the_script_appear_in_the_app(guide: str) -> None:
    """((메뉴)) · {{배지}} 는 앱 글자 안에 있다(아이콘이 붙은 탭 이름 · 번호 자리표시는 뺀다)."""
    chips = set()
    for text in _strings(_content(guide)):
        chips |= set(re.findall(r"\(\((.+?)\)\)", text))
        chips |= {
            fragment.strip()
            for badge in re.findall(r"\{\{(.+?)\}\}", text)
            for fragment in PLACEHOLDER.split(badge)
            if fragment.strip()
        }

    assert chips
    assert sorted(chip for chip in chips if not _in_app(chip, _on_web(guide))) == []


@pytest.mark.parametrize("guide", GUIDES)
def test_quoted_app_phrases_in_the_script_appear_in_the_app(guide: str) -> None:
    """「인용」은 앱이 띄우는 글이다 — 성공 · 오류 문구나 칸 이름이 앱에서 바뀌면 여기서 깨진다.

    가이드 자기 이름(과업 묶음 · 과업 제목)을 가리키는 인용은 앱 글자가 아니라서 뺀다.
    """
    content = _content(guide)
    spans = SPANS.get(guide, {}) | (WEB_SPANS.get(guide, {}) if _on_web(guide) else {})
    own_names = {group[1] for group in content["groups"]} | {
        task["title"] for task in content["tasks"]
    }
    web = _on_web(guide)
    missing = []
    used_spans = set()
    for text in _strings(content):
        for quote in re.findall(r"「(.+?)」", text):
            for fragment in (part.strip() for part in PLACEHOLDER.split(quote)):
                if len(fragment) < 2 or fragment in own_names or _in_app(fragment, web):
                    continue
                if fragment in spans:
                    used_spans.add(fragment)
                    missing += [
                        f"{quote} ← {piece!r}"
                        for piece in spans[fragment]
                        if not _in_app(piece, web)
                    ]
                else:
                    missing.append(f"{quote} ← {fragment!r}")

    assert not missing, "앱에 없는 인용입니다:\n" + "\n".join(missing)
    assert used_spans == set(spans), "쓰이지 않는 SPANS 항목은 지웁니다"


@pytest.mark.parametrize("guide", GUIDES)
def test_plan_target_and_action_words_are_app_words(guide: str) -> None:
    plan = _plan(guide)
    words: list[tuple[str, str]] = []
    for _where, word in _plan_target_words(plan):
        kind, name, arg = _split_target(word)
        if kind == "named":
            if arg is not None:
                words.append((name, arg))
        else:
            words.append((kind, name))
    for state in plan["states"]:
        for op in state["ops"]:
            if op["op"] in ("nav", "tab"):
                words.append((op["op"], op["text"]))
            elif op["op"] == "fill":
                words.append(("fill", op["label"]))
            elif op["op"] == "open_popup" and "section" in op:
                words.append(("section", op["section"]))
            elif op["op"] == "grid_edit":
                words += [
                    (field, op[field])
                    for field in ("column", "row_column")
                    if isinstance(op.get(field), str)
                ]

    web = _on_web(guide)
    missing = []
    for kind, text in sorted(set(words)):
        if kind in ("key", "EXPANDER", "KEY_BUTTON"):
            found = _key_in_app(text, web)
        elif kind in EXACT_WORDS:
            found = text in _app_strings(web)
        else:
            found = _in_app(text, web) or (web and FLOOR_NAME.fullmatch(text) is not None)
        if not found:
            missing.append(f"{kind}:{text}")

    assert not missing, "앱에 없는 표적 · 동작 글자입니다:\n" + "\n".join(missing)


# ------------------------------------------------------------------ 장부 · 틀 · 위생


@pytest.mark.parametrize("guide", GUIDES)
def test_stable_ids_never_disappear(guide: str) -> None:
    """한 번 쓴 ID 는 장부에서 지우지 않는다. 더하면 `active` 에, 빼면 `retired` 로 옮긴다."""
    ledger = _load(HOWTO / guide / "ids.json")
    active, retired = ledger["active"], ledger["retired"]
    current = _current_ids(_content(guide), _plan(guide))

    assert len(current) == len(set(current))
    assert active == sorted(set(active)), "장부 active 는 겹침 없이 정렬해 둡니다"
    gone = sorted(set(active) - set(current))
    new = sorted(set(current) - set(active))
    reused = sorted(set(current) & set(retired))
    assert not gone, "원고 · 계획에서 사라진 ID 입니다(빼려면 retired 로 옮깁니다):\n" + "\n".join(
        gone
    )
    assert not new, "장부에 없는 새 ID 입니다(active 에 더합니다):\n" + "\n".join(new)
    assert not reused, "물러난 ID 를 다시 썼습니다:\n" + "\n".join(reused)
    assert not set(active) & set(retired)


# 틀의 「찾기」 구획 — 다음 구획 머리 줄 앞까지.
SEARCH_SECTION = re.compile(r"^  // -+ 찾기:[^\n]*\n(?P<body>.*?)^  // -+ ", re.S | re.M)

# 원고의 할 일 · 찾기 낱말 위에서 「찾기」 구획을 돌려, 보기 낱말마다 남는 할 일과 한 할 일로
# 좁혀지는 찾기 낱말이 있는지를 낸다.
_HINT_RUNNER = r"""
const fs = require("fs");
const input = JSON.parse(fs.readFileSync(0, "utf8"));
const out = {};
for (const [guide, DATA] of Object.entries(input.guides)) {
  out[guide] = new Function("DATA", input.body + `
    const left = (w) => DATA.tasks.filter((t) => matches(t, w)).map((t) => t.id);
    const single = Object.keys(SYN).some((w) => left(w).length === 1);
    return { hints: HINT.map(left), single };`)(DATA);
}
process.stdout.write(JSON.stringify(out));
"""


def test_search_hints_are_the_words_that_narrow_the_list_most() -> None:
    """찾기 칸 보기 낱말(「(예: …)」)은 쳤을 때 할 일이 가장 적게 남는 찾기 낱말부터다 — 한 할 일로
    좁혀지는 낱말이 있으면 첫 보기가 그것이고, 어느 보기도 목록 전부를 남기지 않으며, 보기마다 앞
    보기가 남기지 않은 할 일을 하나 이상 남긴다. 원고의 찾기 낱말 차례대로 셋을 골랐을 때
    「공정」(7/7) · 「층」(8/9) 처럼 쳐도 목록이 거의 줄지 않는 보기가 섰다."""
    match = SEARCH_SECTION.search((HOWTO / "template.html").read_text(encoding="utf-8"))
    assert match, "틀에 「찾기」 구획이 없습니다"
    guides = {
        guide: {"tasks": _content(guide)["tasks"], "synonyms": _content(guide)["synonyms"]}
        for guide in GUIDES
    }
    result = run_js_json(
        _HINT_RUNNER,
        what="가이드 찾기 칸 보기 낱말",
        stdin=json.dumps({"body": match.group("body"), "guides": guides}, ensure_ascii=False),
    )

    for guide, found in result.items():
        hints, total = found["hints"], len(guides[guide]["tasks"])
        assert hints, guide
        assert all(0 < len(left) < total for left in hints), (guide, hints)
        if found["single"]:
            assert len(hints[0]) == 1, (guide, hints)
        for number, left in enumerate(hints):
            before = {task for earlier in hints[:number] for task in earlier}
            assert set(left) - before, (guide, hints)


def test_template_has_one_data_slot_and_no_outside_references() -> None:
    html = (HOWTO / "template.html").read_text(encoding="utf-8")

    assert html.count("/*__DATA__*/null") == 1
    assert "\r" not in html
    assert not re.findall(r"""(?:src|href)\s*=\s*["']?\s*(?:https?:)?//""", html)
    assert not re.findall(r"""url\(\s*["']?\s*(?:https?:)?//""", html)
    assert not re.findall(r"""@import""", html)


def test_skeleton_carries_no_owner_or_contact_values() -> None:
    """뼈대는 공개 저장소에 실린다 — 담당 조직 · 문의처는 생성기가 settings 에서 읽어 가린다."""
    files = [*sorted(HOWTO.rglob("*.json")), HOWTO / "template.html"]
    texts = {path.name: path.read_text(encoding="utf-8") for path in files}

    for name, text in texts.items():
        assert settings.APP_OWNER_TEAM not in text, name
        # 문의처 메일은 저장소에 없다(환경변수) — 메일 꼴 글이 하나도 없는지 본다.
        assert not re.findall(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}", text), name


@pytest.mark.parametrize(("look", "ok"), [(1, True), (3, True), (0, False), ("2", False)])
def test_plan_states_may_carry_a_look_number(look: Any, ok: bool) -> None:
    """`look` — 사외가 그 화면을 바꿔 사내가 다시 보게 할 때 올리는 정수(바뀐 자리 검수)."""
    plan = _plan()
    plan["states"][0]["look"] = look

    assert (_schema_errors(plan, "plan") == []) is ok
