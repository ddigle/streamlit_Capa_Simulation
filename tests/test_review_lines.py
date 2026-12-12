# Purpose: 리뷰 확인 줄 등록부가 스크립트 · 런북이 찍는 키를 모두 싣고, 열린 TODO ·
# 조건 꼴 · 걷음 확정 줄 · 접기 · 받은 답 표지 꼴과 맞는지 본다.

"""런북 5장 「리뷰 확인 줄은 꼭 필요한 것만」 — 등록부 `docs/reference/review_lines.json`
이 정본이다.

- (꼴) 항목마다 id · 쉬운 말 · 출처 · 키 · 갈래 · 닫히는 조건 · 감사 판정 · 손 · 접기 · 받은 답.
  접기(`fold`)는 `value`(판정 · 열린 물음 줄 — 늘 값) · `same`(앞 압축본에 값으로 있던 것과 같으면
  `=<stamp>`) 둘이고 물음(open) · 판정 줄은 늘 `value` 다(보드 fold-rule) — 5장 차례 6 「늘
  옮기는 8장 줄」 은 `value` 인 8장 요약 키와 같다. 받은 답(`answers`)은 stamp 와 같음/다름
  표지뿐이다 — 값은 두지 않는다(보드 repeat-answer). 보드 칸 id 는 등록부 `boards` 에 있다.
- (가) 사내 리뷰에 실릴 수 있는 줄의 키 — 8장 요약 키 · 7-8 칸 · 화면 항목 id · 묶음 단계 ·
  사용자 몫 · Admin 배포 확인 칸 · 런북 5장 압축본 차례 키 · 지금 7장의 압축본 키 — 가 모두
  등록부에 있다. 새 줄을 더하면 등록부 항목(갈래 · 닫히는 조건)부터 세운다.
- (나) 물음(open) 항목의 기다리는 글이 `docs/TODO.md` 의 열린 항목 하나 안에만 그대로 있다 —
  물음을 닫으면 여기가 실패해 등록부 항목도 함께 고치게 한다(dual_env 4장).
- (다) 조건(conditional) 항목의 조건이 비지 않았고 꼴이 맞다 — 경로 glob 은 지금 파일을
  하나는 잡고, 표 이름은 마이그레이션이 만든 표다.
- (라) 「걷음 확정」 항목의 키가 정례 목록(묶음 기본 단계와 그 스크립트 · 5장 압축본 차례 · 늘
  옮기는 8장 줄 · 8장 스크립트 기본 전송용 요약 키)에 남지 않았다.
"""

from __future__ import annotations

import ast
import fnmatch
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from capa_simulation import deploy_check

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import run_deploy_checks as bundle  # noqa: E402
import select_review_lines as picker  # noqa: E402

SCRIPTS = PROJECT_ROOT / "scripts"
RUNBOOK = PROJECT_ROOT / "docs" / "internal_update_runbook.md"
REGISTRY = picker.load_registry(PROJECT_ROOT / picker.REGISTRY)
ITEMS: list[dict[str, Any]] = REGISTRY["items"]
ID_FORM = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
KEY_FORM = re.compile(r"(?P<space>[a-z]+):(?P<base>[^#\s]+)(?:#(?P<sub>\S+))?")
STAMP_FORM = re.compile(r"\d{12}")
DATE_FORM = re.compile(r"\d{4}-\d{2}-\d{2}")
# 판정 줄 — 리뷰 판정 줄과 그 칸 · 발견. 물음(open) 항목과 함께 늘 값으로 옮긴다(보드 fold-rule).
JUDGMENT_LINES = ("verdict-line", "verdict-cells", "findings")


def _bases(space: str) -> set[str]:
    return {
        match["base"]
        for item in ITEMS
        for key in item["keys"]
        if (match := KEY_FORM.fullmatch(key)) and match["space"] == space
    }


def _chapter(number: str) -> str:
    text = RUNBOOK.read_text(encoding="utf-8")
    start = text.index(f"\n## {number}. ")
    end = text.index("\n## ", start + 1)
    while text[end + 4 : end + 4 + len(number) + 1] == f"{number}-":
        end = text.index("\n## ", end + 1)
    return text[start:end]


def _ch5_order_keys() -> dict[int, list[str]]:
    """5장 「압축본 줄 — 이 차례로」 번호 목록의 줄 앞 백틱 키(차례마다)."""
    body = _chapter("5").split("**압축본 줄 — 이 차례로**", 1)[1]
    out: dict[int, list[str]] = {}
    for line in body.splitlines()[1:]:
        match = re.match(r"(\d+)\. (.*)", line)
        if not match:
            if out and line.strip() and not line.startswith(" "):
                break
            continue
        lead = re.split(r" — | \*\*", match[2], maxsplit=1)[0]
        out[int(match[1])] = re.findall(r"`([^`]+)`", lead)
    assert sorted(out) == list(range(1, len(out) + 1)) and len(out) >= 10, out
    return out


def _ch7_review_keys() -> set[str]:
    """지금 7장이 「압축본 `키`」 로 부르는 키 — 경로 꼴 · 자리표는 뺀다."""
    found = re.findall(r"압축본(?:에는|의|은|에|)?\s*`([^`]+)`", _chapter("7"))
    heads = {key.split()[0] for key in found if key.strip()}
    return {head for head in heads if not re.search(r"[/<>\\.]", head)}


def _always_copied() -> list[str]:
    """런북 8-6 「늘 옮기는 줄」 글머리의 8장 키(머리 글이 바뀌어도 그 낱말로 찾는다)."""
    text = RUNBOOK.read_text(encoding="utf-8")
    start = text.index("- **늘 옮기는 줄")
    paragraph = text[start : text.index("\n- ", start + 1)]
    return re.findall(r"`(8-[^`]+)`", paragraph)


def _literal(node: ast.Call, index: int) -> str | None:
    """부름의 `index` 번째 위치 인자가 글자 상수면 그 글자."""
    if len(node.args) <= index:
        return None
    arg = node.args[index]
    return arg.value if isinstance(arg, ast.Constant) and isinstance(arg.value, str) else None


# 요약 키를 받는 부름 → 키의 위치 인자 자리.
_KEY_ARGUMENT = {"_note": 0, "_noted": 1}


def _note_keys() -> set[str]:
    """`inspect_real_data_checks.py` 의 기본 전송용 요약 키 — `_note("<키>", …)` · `_noted(…,
    "<키>", …)` 의 글자 키와 8-10 센서스 줄 키. 센서스는 `CENSUS_SUMMARY_KEY` 가 있으면 그 줄
    하나, 없으면 `CensusItem` 열두 줄 모두다."""
    tree = ast.parse((SCRIPTS / "inspect_real_data_checks.py").read_text(encoding="utf-8"))
    keys: set[str] = set()
    census: set[str] = set()
    summary_census: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "CENSUS_SUMMARY_KEY"
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            summary_census.add(f"8-10{node.value.value}")
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)):
            continue
        name = node.func.id
        if name in _KEY_ARGUMENT:
            key = _literal(node, _KEY_ARGUMENT[name])
            if key is not None and key.startswith("8-"):
                keys.add(key)
        elif name == "CensusItem" and (item := _literal(node, 0)) is not None:
            census.add(f"8-10{item}")
    return keys | (summary_census or census)


def _count_columns() -> set[str]:
    """`inspect_db_counts.count_line` 의 칸 이름(`parts` 의 짝수 자리 글자)."""
    tree = ast.parse((SCRIPTS / "inspect_db_counts.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "parts"
            and isinstance(node.value, ast.List)
        ):
            return {
                str(part.value)
                for part in node.value.elts[::2]
                if isinstance(part, ast.Constant) and isinstance(part.value, str)
            }
    raise AssertionError("count_line 의 parts 를 못 찾았다")


def _module_tuple(script: str, name: str) -> list[str]:
    tree = ast.parse((SCRIPTS / script).read_text(encoding="utf-8"))
    for node in tree.body:
        if not isinstance(node, ast.AnnAssign):
            continue
        target = node.target
        if isinstance(target, ast.Name) and target.id == name and node.value is not None:
            value = node.value
            assert isinstance(value, ast.Tuple), name
            out: list[str] = []
            for element in value.elts:
                if isinstance(element, ast.Constant):
                    out.append(str(element.value))
                elif isinstance(element, ast.Starred):
                    continue
                else:
                    assert isinstance(element, ast.Call) and isinstance(
                        element.args[0], ast.Constant
                    )
                    out.append(str(element.args[0].value))
            return out
    raise AssertionError(f"{script} 의 {name} 를 못 찾았다")


def _tracked_files() -> list[str]:
    done = subprocess.run(
        ["git", "-C", str(PROJECT_ROOT), "ls-files"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return done.stdout.split()


def _created_tables() -> set[str]:
    out: set[str] = set()
    for place in picker.MIGRATION_DIRS.values():
        for sql in sorted((PROJECT_ROOT / place).glob("*.sql")):
            out |= {
                name.rsplit(".", 1)[-1].lower()
                for name in re.findall(
                    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.]+)",
                    sql.read_text(encoding="utf-8"),
                    re.IGNORECASE,
                )
            }
    return out


def _confirmed_drops() -> Iterator[dict[str, Any]]:
    return (i for i in ITEMS if i["audit"]["verdict"] == "걷음" and i["audit"]["state"] == "확정")


# ---------------------------------------------------------------------------------- (꼴)


def _board_cards() -> set[str]:
    return {card for board in REGISTRY["boards"] for card in board["cards"]}


def test_registry_has_the_fields_and_forms() -> None:
    assert REGISTRY["schema"] == 1
    assert set(REGISTRY["repeat_answer"]) == {"enabled", "same_in_a_row", "board"}
    assert REGISTRY["repeat_answer"]["enabled"] is True, "보드 repeat-answer (나)"
    assert set(REGISTRY["fold"]) == {*picker.FOLDS, "board"}
    for board in REGISTRY["boards"]:
        assert set(board) == {"date", "name", "answer", "cards"}, board
        assert DATE_FORM.fullmatch(board["date"]) and board["answer"].strip(), board
        assert board["cards"] and len(board["cards"]) == len(set(board["cards"])), board
    cards = _board_cards()
    assert {REGISTRY["fold"]["board"], REGISTRY["repeat_answer"]["board"]} <= cards
    assert len(ITEMS) >= 150
    ids = [item["id"] for item in ITEMS]
    assert len(ids) == len(set(ids)), "겹친 id"
    keys = [key for item in ITEMS for key in item["keys"]]
    assert len(keys) == len(set(keys)), "겹친 키 — 한 줄은 한 항목에만 둔다"
    for item in ITEMS:
        name = item["id"]
        assert ID_FORM.fullmatch(name), name
        for field in ("plain", "area", "source", "closes"):
            assert isinstance(item[field], str) and item[field].strip(), (name, field)
        assert item["area"] in {"8장", "7-8", "화면", "상시"}, name
        assert item["keys"], name
        for key in item["keys"]:
            match = KEY_FORM.fullmatch(key)
            assert match and match["space"] in picker.NAMESPACES, (name, key)
        assert item["kind"] in picker.KINDS, name
        if item["kind"] == "open":
            assert item["waits"].strip(), name
        elif item["kind"] == "guard":
            assert item["catches"].strip(), name
        else:
            assert isinstance(item["when"], dict), name
        assert isinstance(item["hand"], int) and item["hand"] >= 0, name
        assert item.get("now", "실음") in {"실음", "없음"}, name
        audit = item["audit"]
        assert audit["verdict"] in picker.VERDICTS and audit["state"] in picker.STATES, name
        if audit["state"] == picker.PENDING:
            assert audit.get("board"), f"{name} — 보드 대기면 어느 보드 칸인지 적는다"
        if "board" in audit:
            assert audit["board"] in cards, f"{name} — {audit['board']} 는 등록부 boards 에 없다"
        if audit["verdict"] == "합침":
            assert audit.get("into") in ids and audit["into"] != name, name


def _fold_problems(items: list[dict[str, Any]]) -> list[str]:
    """항목마다 접기 칸이 있고 꼴이 맞나 — 물음 · 판정 줄은 늘 값이다."""
    problems: list[str] = []
    for item in items:
        name = item["id"]
        if item.get("fold") not in picker.FOLDS:
            problems.append(f"{name} fold 없음 · 모름")
        elif (item["kind"] == "open" or name in JUDGMENT_LINES) and item["fold"] != "value":
            problems.append(f"{name} 물음 · 판정 줄은 value")
    return problems


def test_every_item_says_how_it_folds_and_questions_stay_values() -> None:
    assert _fold_problems(ITEMS) == []
    assert {"real-8-2l", "real-8-2k", *JUDGMENT_LINES} <= {
        i["id"] for i in ITEMS if i["fold"] == "value"
    }
    demo = [
        {"id": "demo-a", "kind": "guard"},
        {"id": "demo-b", "kind": "open", "fold": "same"},
        {"id": "verdict-line", "kind": "guard", "fold": "same"},
        {"id": "demo-c", "kind": "guard", "fold": "="},
        {"id": "demo-d", "kind": "conditional", "fold": "same"},
    ]
    assert _fold_problems(demo) == [
        "demo-a fold 없음 · 모름",
        "demo-b 물음 · 판정 줄은 value",
        "verdict-line 물음 · 판정 줄은 value",
        "demo-c fold 없음 · 모름",
    ]


def _answer_problems(item: dict[str, Any], keep: int) -> list[str]:
    """받은 답 표지는 stamp · 같음 둘뿐이고, stamp 차례대로 끝 `keep` 개다 — 값을 두지 않는다."""
    name, answers = item["id"], item.get("answers")
    if not isinstance(answers, list):
        return [f"{name} answers 없음"]
    problems: list[str] = []
    for answer in answers:
        if set(answer) != {"stamp", "same"}:
            problems.append(f"{name} 칸 {sorted(answer)}")
        elif not STAMP_FORM.fullmatch(str(answer["stamp"])) or not isinstance(answer["same"], bool):
            problems.append(f"{name} 꼴 {answer}")
    stamps = [str(answer.get("stamp")) for answer in answers]
    if stamps != sorted(set(stamps)) or len(stamps) > keep:
        problems.append(f"{name} 차례 · 수")
    kept = item.get("repeat_kept")
    if kept is not None and not STAMP_FORM.fullmatch(str(kept)):
        problems.append(f"{name} repeat_kept 꼴")
    return problems


def test_answers_hold_only_stamps_and_same_marks() -> None:
    keep = int(REGISTRY["repeat_answer"]["same_in_a_row"])
    assert [p for item in ITEMS for p in _answer_problems(item, keep)] == []
    demo = {
        "id": "demo",
        "answers": [
            {"stamp": "202601010000", "same": True, "note": "8-2L W 0.1%"},
            {"stamp": "202601", "same": True},
            {"stamp": "202603010000", "same": "같음"},
        ],
        "repeat_kept": "어제",
    }
    assert _answer_problems(demo, 3) == [
        "demo 칸 ['note', 'same', 'stamp']",
        "demo 꼴 {'stamp': '202601', 'same': True}",
        "demo 꼴 {'stamp': '202603010000', 'same': '같음'}",
        "demo 차례 · 수",
        "demo repeat_kept 꼴",
    ]


def test_registry_holds_no_percent_point_and_no_line_numbers_of_other_docs() -> None:
    text = (PROJECT_ROOT / picker.REGISTRY).read_text(encoding="utf-8")
    assert "%p" not in text
    found = re.findall(r"(?:TODO|\d장) \d{3,4}\b(?!-\d{2}\b)|\.py:\d+", text)
    assert found == [], "TODO · 파일의 행 번호는 바뀐다 — 글로 가리킨다"


# ---------------------------------------------------------------------------------- (가)


def test_every_summary_key_the_real_data_script_prints_is_registered() -> None:
    printed = _note_keys()
    assert {"8-1", "8-2L", "8-4", "8-10C11", "8-12"} <= printed
    assert sorted(printed - _bases("summary")) == []


def test_every_count_column_and_line_is_registered() -> None:
    columns = _count_columns()
    assert {"migration", "equipment_migration", "progress_snapshot"} <= columns
    assert sorted(columns - _bases("count")) == []
    lines = _module_tuple("inspect_db_counts.py", "LINES")
    lines += _module_tuple("inspect_db_counts.py", "NAMED_ONLY_LINES")
    assert sorted(set(lines) - _bases("line")) == []


def test_every_screen_item_is_registered() -> None:
    items = _module_tuple("check_deploy_screens.py", "ITEMS")
    items += _module_tuple("check_deploy_screens.py", "WEB_ITEMS")
    assert len(items) >= 36
    assert sorted(set(items) - _bases("screen")) == []


def test_every_bundle_step_share_and_admin_cell_is_registered() -> None:
    assert sorted({step.key for step in bundle.STEPS} - _bases("step")) == []
    assert sorted({share.key for share in bundle.USER_SHARES} - _bases("share")) == []
    assert sorted(set(deploy_check.CELL_KEYS) - _bases("admin")) == []
    assert picker.STEP_ORDER == tuple(step.key for step in bundle.STEPS)


def test_every_compressed_line_key_of_chapter_5_and_7_is_registered() -> None:
    order = _ch5_order_keys()
    keys = {key for row in order.values() for key in row if "<" not in key}
    assert {"적용", "B", "A", "8-2L", "7-8", "데이터변화", "남김"} <= keys
    seven = _ch7_review_keys()
    assert {"A", "7-8", "C-DEP", "6-3a"} <= seven
    known = _bases("review") | _bases("summary")
    assert sorted((keys | seven) - known) == []


# ---------------------------------------------------------------------------------- (나)


def test_every_open_item_waits_on_an_open_todo() -> None:
    blocks = picker.open_todo_blocks((PROJECT_ROOT / picker.TODO).read_text(encoding="utf-8"))
    closed = [
        i["id"] for i in ITEMS if i["kind"] == "open" and not picker.waits_open(i["waits"], blocks)
    ]
    assert closed == [], "물음이 닫혔으면 등록부 항목을 걷거나 고친다(런북 5장)"
    shared = [
        i["id"]
        for i in ITEMS
        if i["kind"] == "open" and sum(picker.waits_open(i["waits"], [b]) for b in blocks) > 1
    ]
    assert shared == [], "기다리는 글은 열린 TODO 항목 하나에만 있어야 그 항목을 닫을 때 걸린다"


def test_closing_the_todo_makes_the_open_item_fail() -> None:
    text = "\n".join(
        [
            "## 2. 구현 사항",
            "- [ ] **합성 물음 DEMO_Q** — 기다리는 글 DEMO_WAIT 가 여기 있다",
            "  둘째 줄 DEMO_TAIL",
            "- [~] **반쯤 DEMO_HALF**",
            "## 4. 현재 권장 진행 순서",
            "- 값이 나오면 다시 볼 것 — DEMO_LATER",
            "- ~~닫은 것 DEMO_GONE~~ — 닫음",
        ]
    )
    blocks = picker.open_todo_blocks(text)
    for waits in ("DEMO_WAIT 가 여기", "있다 둘째 줄 DEMO_TAIL", "DEMO_HALF", "DEMO_LATER"):
        assert picker.waits_open(waits, blocks), waits
    assert not picker.waits_open("DEMO_GONE", blocks)
    for closing in (
        text.replace("- [ ] **합성 물음", "- ~~**합성 물음"),
        text.replace("- [ ] **합성 물음 DEMO_Q** — 기다리는 글 DEMO_WAIT 가 여기 있다\n", ""),
    ):
        assert not picker.waits_open("DEMO_WAIT 가 여기", picker.open_todo_blocks(closing))


# ---------------------------------------------------------------------------------- (다)


def test_every_condition_is_filled_and_well_formed() -> None:
    files = _tracked_files()
    tables = _created_tables()
    groups: dict[str, list[str]] = REGISTRY["path_groups"]
    ids = {item["id"] for item in ITEMS}
    conditional = [item for item in ITEMS if item["kind"] == "conditional"]
    assert len(conditional) >= 40
    for pattern in [p for group in groups.values() for p in group]:
        assert any(fnmatch.fnmatch(f, pattern) for f in files), pattern
    for item in conditional:
        name, when = item["id"], item["when"]
        assert when and set(when) <= set(picker.CONDITIONS), (name, when)
        for pattern in when.get("paths", []):
            if pattern.startswith("@"):
                assert pattern[1:] in groups, (name, pattern)
                continue
            assert any(fnmatch.fnmatch(f, pattern) for f in files), (name, pattern)
        for db, span in when.get("migrations", {}).items():
            assert db in picker.MIGRATION_DIRS, (name, db)
            assert span is True or (
                isinstance(span, list) and len(span) == 2 and 0 < span[0] <= span[1]
            ), (name, span)
        for table in when.get("tables", []):
            assert table in tables, f"{name} — {table} 는 어느 마이그레이션도 만들지 않는다"
        for other in when.get("with", []):
            assert other in ids and other != name, (name, other)
        for word in ("value", "manual"):
            if word in when:
                assert isinstance(when[word], str) and when[word].strip(), (name, word)


@pytest.mark.parametrize(
    "item",
    [i for i in ITEMS if i["keys"][0].startswith("count:")],
    ids=lambda item: str(item["id"]),
)
def test_count_items_with_table_conditions_name_tables_the_script_counts(
    item: dict[str, Any],
) -> None:
    source = (SCRIPTS / "inspect_db_counts.py").read_text(encoding="utf-8")
    for table in item.get("when", {}).get("tables", []):
        assert f'"{table}"' in source or f".{table}" in source, (item["id"], table)


# ---------------------------------------------------------------------------------- (라)


def test_confirmed_drops_are_not_left_in_the_regular_lists() -> None:
    default_steps, _ = bundle.select_steps(None)
    assert default_steps is not None
    steps = {step.key for step in default_steps}
    step_scripts = {step.script for step in default_steps}
    order = _ch5_order_keys()
    regular_review = {key for row in order.values() for key in row}
    always = set(order[6]) | set(_always_copied())
    printed = _note_keys()
    left: list[str] = []
    for item in _confirmed_drops():
        for key in item["keys"]:
            match = KEY_FORM.fullmatch(key)
            assert match
            if match["sub"]:
                continue
            space, base = match["space"], match["base"]
            if (
                (space == "step" and base in steps)
                or (space == "review" and base in regular_review)
                or (space == "summary" and (base in always or base in printed))
                or (space == "runbook" and base in step_scripts)
            ):
                left.append(f"{item['id']} {key}")
    assert left == []


def test_the_always_copied_list_is_the_same_in_chapter_5_and_8_6() -> None:
    assert set(_ch5_order_keys()[6]) == set(_always_copied())


def test_the_always_copied_8_lines_are_the_value_folded_ones() -> None:
    """5장 차례 6 「늘 옮기는 8장 줄」 = 등록부에서 `fold` 가 value 인 8장 요약 키(판정 · 열린
    물음 — 보드 fold-rule). 물음이 닫혀 항목이 바뀌면 이 목록도 함께 바뀐다."""
    value = {
        match["base"]
        for item in ITEMS
        if item["fold"] == "value"
        for key in item["keys"]
        if (match := KEY_FORM.fullmatch(key)) and match["space"] == "summary"
    }
    assert {"8-2L", "8-2K"} <= value
    assert set(_ch5_order_keys()[6]) == value
