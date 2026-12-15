# Purpose: Space 문 · 반입구 연결 층(모양 값 link)의 검증 · 편집기 data · 저장 · 가정 차이를 본다.

"""문 · 반입구의 「연결 층」 — 3D 보기에서 그 문 · 반입구로 들어서면 옮겨 가는 층.

- 값은 요소 모양 값(`look` — 설비 `0033` `look_json` 한 칸)의 키 `link` 다. 종류가 늘어도 이 칸
  하나로 담는 설계라 마이그레이션이 없다. 처음 값은 빈 글(연결 없음)이고 그때는 키가 없다 — 연결
  없는 문 · 반입구의 모양 · 지문은 그대로다.
- 꼴은 층 이름 「<동> <층>」(24자까지)이고 앞뒤 공백 · 「-」 를 빈칸 하나로 맞춘다. 층 목록과 견주지
  않는다(가리킨 층이 비활성이 되어도 저장된다 — 3D 보기가 잠긴 통로로 그린다). 틀린 꼴은 층 전체를
  거부한다(층 단위 전체 교체라 버리지 않는다).
- 편집기 data 에는 `look.link` 그대로와 바깥 `link` 로 펼쳐 실린다(3D 보기가 읽는 칸). 적용 ·
  저장으로 돌아와 읽히는 것은 `look` 쪽이다. 층 편집기는 고를 층 `linkTargets`(「다른 층으로
  보내기」 와 같은 목록에서 그 층을 뺀 것)를 받는다.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

import duckdb
import pytest
from test_equipment_availability import _baseline, _downtime, _equipment
from test_equipment_layout_overlay_repository import FLOOR, _floor_base, _hypothetical, _seeded
from test_equipment_scenario_repository import _request, _session

from capa_simulation.components import space_layout_editor
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.fab_layout import prepare_fab_layout_marks
from capa_simulation.services.floor_layout_mark import (
    LINK_NAME_MAX,
    LOOK_DEFAULTS,
    LOOK_KEYS,
    FloorLayoutMark,
    floor_layout_fingerprint,
    link_name,
    mark_look,
    marks_fingerprint,
    prepare_floor_layout_marks,
)
from capa_simulation.services.layout_overlay import MarkChange, mark_changes
from capa_simulation.services.space_layout_edit import EditorInputs

CANVAS = (100.0, 60.0)


def _door(mark_id: str = "D1", **values: Any) -> dict[str, Any]:
    return {"id": mark_id, "kind": "door", "x": 96, "y": 20, "w": 4, "h": 4, "rot": 270, **values}


def _shutter(mark_id: str = "S1", **values: Any) -> dict[str, Any]:
    return {
        "id": mark_id,
        "kind": "shutter",
        "x": 40,
        "y": 56,
        "w": 8,
        "h": 4,
        "rot": 180,
        **values,
    }


# ------------------------------------------------------------------------------- 꼴


def test_doors_and_shutters_carry_one_link_key_off_by_default() -> None:
    assert LOOK_KEYS["door"] == ("link",) and LOOK_KEYS["shutter"] == ("link",)
    assert LOOK_DEFAULTS["door"] == {"link": ""} and LOOK_DEFAULTS["shutter"] == {"link": ""}
    assert LINK_NAME_MAX == 24


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("C1 2F", "C1 2F"),
        (" C1-2F ", "C1 2F"),
        ("C1 -  2F", "C1 2F"),
        ("C2--1F", "C2 1F"),
        ("동관 지하1", "동관 지하1"),
        (None, ""),
        ("", ""),
        ("  - ", ""),
        ("C1", None),
        ("C1 2F 3", None),
        ("C1 2F!", None),
        ("C1_2F", None),
        ("A" * 11 + " " + "B" * 12, "A" * 11 + " " + "B" * 12),
        ("A" * 12 + " " + "B" * 12, None),
        (5, None),
        (True, None),
        (["C1", "2F"], None),
    ],
)
def test_a_link_is_a_floor_name_with_spaces_and_dashes_folded(raw: object, expected: str) -> None:
    assert link_name(raw) == expected


@pytest.mark.parametrize("kind", ["door", "shutter"])
@pytest.mark.parametrize(
    ("look", "expected"),
    [
        ({"link": "C1 2F"}, '{"link":"C1 2F"}'),
        ({"link": " C1-2F "}, '{"link":"C1 2F"}'),
        ('{"link":"C2-1F"}', '{"link":"C2 1F"}'),
        ({"link": ""}, ""),
        ({"link": None}, ""),
        ({}, ""),
        (None, ""),
    ],
)
def test_a_link_is_stored_as_the_canonical_look(kind: str, look: Any, expected: str) -> None:
    raw = (_door if kind == "door" else _shutter)(look=look)
    assert mark_look(raw, kind, "M1") == expected
    (mark,) = prepare_floor_layout_marks([raw], CANVAS)
    assert mark.look == expected


@pytest.mark.parametrize(
    ("look", "message"),
    [
        ({"link": "C1"}, "연결 층은 「C1 2F」 꼴의 층 이름\\(24자까지\\)"),
        ({"link": "A" * 12 + " " + "B" * 12}, "연결 층은 「C1 2F」 꼴"),
        ({"link": 12}, "연결 층은 「C1 2F」 꼴"),
        ({"link": "C1 2F", "head": "LL"}, "없는 모양 값입니다"),
        ({"flip": True}, "없는 모양 값입니다"),
        ("{not json", "모양 값을 읽지 못했습니다"),
    ],
)
def test_a_bad_link_rejects_the_whole_floor(look: Any, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        prepare_floor_layout_marks([_shutter(), _door(look=look)], CANVAS)


def test_the_outer_link_field_is_not_read_and_other_kinds_take_no_link() -> None:
    """저장 경로는 모양 값만 본다 — 바깥 `link`(편집기 data 로 펼친 칸)만 보낸 문은 연결이 없다.
    동선 · 도형은 `link` 키를 거부하고, 모양 값이 없는 종류(영역 · 기둥 · 글자)는 보낸 값을 보지
    않는다. FAB 의 영역도 같다(FAB 에는 문 · 반입구가 없다)."""
    (door,) = prepare_floor_layout_marks([_door(link="C1 2F")], CANVAS)
    assert door.look == ""
    with pytest.raises(ValueError, match="없는 모양 값입니다"):
        prepare_floor_layout_marks(
            [
                {
                    "id": "A1",
                    "kind": "arrow",
                    "x": 1,
                    "y": 1,
                    "w": 16,
                    "h": 3,
                    "look": {"link": "C1 2F"},
                }
            ],
            CANVAS,
        )
    for kind in ("zone", "column", "text"):
        raw = {"id": "M1", "kind": kind, "x": 1, "y": 1, "w": 4, "h": 4, "look": {"link": "C1 2F"}}
        (mark,) = prepare_floor_layout_marks([raw], CANVAS)
        assert mark.look == "" and "link" not in mark.editor_payload()
    (zone,) = prepare_fab_layout_marks(
        [{"id": "Z1", "kind": "zone", "x": 1, "y": 1, "w": 4, "h": 4, "look": {"link": "C1 2F"}}],
        (101.0, 62.0),
    )
    assert zone.look == ""


# ------------------------------------------------------------------------------- 편집기 data · 지문


def test_the_editor_payload_spreads_the_link_and_a_resend_keeps_it() -> None:
    """연결 층은 `look.link` 그대로 두고 바깥 `link` 로도 펼친다. 편집기가 돌려보내는 모양 그대로
    다시 검사하면 같은 값 · 같은 지문이다(저장 경로는 `editor_payload` 를 다시 `prepare` 에
    넣는다)."""
    marks = prepare_floor_layout_marks(
        [
            _shutter(look={"link": "C1-2F"}, label="반입구 북"),
            _door(look={"link": "C9 1F"}),
            _door("D2", y=40),
        ],
        CANVAS,
    )
    linked, door, bare = (mark.editor_payload() for mark in marks)
    assert (linked["look"], linked["link"]) == ({"link": "C1 2F"}, "C1 2F")
    assert (door["look"], door["link"]) == ({"link": "C9 1F"}, "C9 1F")
    assert "look" not in bare and "link" not in bare
    again = prepare_floor_layout_marks([mark.editor_payload() for mark in marks], CANVAS)
    assert again == marks
    assert marks_fingerprint(again) == marks_fingerprint(marks)


def test_a_door_without_a_link_keeps_its_payload_and_fingerprint() -> None:
    """연결 없는 문 · 반입구의 편집기 모양은 연결 층을 넣기 전과 같은 키다 — 층 지문 · 편집기 epoch
    이 배포로 흔들리지 않는다. 기대값은 연결 층을 넣기 전 코드(`b2aed731`)로 잰 것이다."""
    marks = prepare_floor_layout_marks([_door(), _shutter(label="반입구")], CANVAS)
    assert set(marks[0].editor_payload()) == {
        "id",
        "kind",
        "x",
        "y",
        "w",
        "h",
        "rot",
        "label",
        "color",
        "hatch",
        "keepOut",
        "fontSize",
        "fontColor",
        "borderStyle",
        "labelAlign",
    }
    assert marks_fingerprint(marks) == (
        "0f95026403c7901651961468dcc02ac6af150cec654cedd78eb3f601e89ed3b0"
    )


def test_a_link_only_change_moves_the_fingerprint_and_is_a_set_difference() -> None:
    (plain,) = prepare_floor_layout_marks([_door()], CANVAS)
    linked = FloorLayoutMark(**{**asdict(plain), "look": '{"link":"C1 2F"}'})
    assert marks_fingerprint((linked,)) != marks_fingerprint((plain,))
    assert floor_layout_fingerprint((linked,), {}) != floor_layout_fingerprint((plain,), {})
    assert mark_changes((linked,), (plain,)) == (MarkChange("D1", "set", linked),)
    assert mark_changes((plain,), (plain,)) == ()


def test_the_floor_editor_offers_the_send_to_floors_but_its_own_as_link_targets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """층 편집기 data `linkTargets` = 「다른 층으로 보내기」 와 같은 `floors` 에서 그 층을 뺀
    것(차례 그대로). 지금 화면과 새 창구가 같은 함수로 지어 둘이
    같다(`tests/test_web_space_editor.py`)."""
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(
        space_layout_editor, "_EDITOR", lambda **kwargs: calls.append(kwargs["data"])
    )
    (linked,) = prepare_floor_layout_marks([_shutter(look={"link": "C1 2F"})], CANVAS)
    space_layout_editor.render_space_layout_editor(
        key="link_edit",
        epoch="e1",
        title="C1 1F",
        inputs=EditorInputs(
            items=(), reserved_extent=(0.0, 0.0), default_size=(12.0, 7.0), unplaced_floorless=0
        ),
        canvas=CANVAS,
        floor=("C1", "1F"),
        floors=[("C1", "1F"), ("C1", "2F"), ("C2", "1F")],
        marks=[linked],
        new_unit={},
        as_of=date(2026, 12, 14),
    )
    (data,) = calls
    assert data["linkTargets"] == ["C1 2F", "C2 1F"]
    assert data["floors"] == ["C1 1F", "C1 2F", "C2 1F"]
    (mark,) = data["marks"]
    assert (mark["look"], mark["link"]) == ({"link": "C1 2F"}, "C1 2F")


# ------------------------------------------------------------------------------- 저장


def _repository(path: Path) -> DuckDBEquipmentRepository:
    repository = DuckDBEquipmentRepository(path)
    repository.initialize()
    return repository


def test_a_link_round_trips_in_look_json_and_a_resave_changes_nothing(tmp_path: Path) -> None:
    database = tmp_path / "equipment.duckdb"
    repository = _repository(database)
    repository.save_snapshot(_baseline(), _equipment(), _downtime())

    stored = repository.replace_floor_layout_marks(
        "C1",
        "1F",
        [_shutter(look={"link": "C1-2F"}), _door(look={"link": "C2 1F"}), _door("D2", y=40)],
    )

    assert [(mark.kind, mark.look) for mark in stored] == [
        ("shutter", '{"link":"C1 2F"}'),
        ("door", '{"link":"C2 1F"}'),
        ("door", ""),
    ]
    assert repository.load_floor_layout_marks("C1", "1F") == stored
    with duckdb.connect(str(database)) as connection:
        raw = connection.execute(
            "SELECT mark_id, look_json FROM equipment_ops.floor_layout_mark ORDER BY source_row_no"
        ).fetchall()
    assert raw == [("S1", '{"link":"C1 2F"}'), ("D1", '{"link":"C2 1F"}'), ("D2", None)]
    before = len(repository.list_revisions())
    assert (
        repository.save_space_layout(
            _baseline(),
            _equipment(),
            _downtime(),
            floor_marks={("C1", "1F"): [mark.editor_payload() for mark in stored]},
        )
        is None
    )
    assert len(repository.list_revisions()) == before


def test_a_link_only_change_in_a_hypothetical_scenario_is_one_mark_difference(
    tmp_path: Path,
) -> None:
    """가정 설비 시나리오에서 공식 반입구의 연결 층만 바꿔 저장하면 그 요소 하나가 차이(`set`)로
    들고 차이 표 `look_json` 에 실리며 공식 요소는 그대로다."""
    repository = _seeded(tmp_path)
    repository.replace_floor_layout_marks(*FLOOR, [_shutter("MK-S", label="반입구")])
    (stored,) = repository.load_floor_layout_marks(*FLOOR)
    scenario_id = _hypothetical(repository)
    session = _session(repository, scenario_id)
    assert session.schedule is not None
    linked = {**stored.editor_payload(), "look": {"link": "C1 2F"}}

    result = repository.save_equipment(
        _request(
            session,
            scenario_id,
            floor_marks={FLOOR: [linked]},
            floor_layout_bases={
                FLOOR: _floor_base(repository, session.schedule.schedule_revision_id)
            },
        )
    )

    assert result.schedule is not None and result.layout_overlay_written
    assert (result.layout_overlay_units, result.layout_overlay_marks) == (0, 1)
    overlay = repository.load_layout_overlay(result.schedule.schedule_revision_id)
    (change,) = overlay.marks_for(FLOOR)
    assert change.kind == "set" and change.mark is not None
    assert (change.mark.mark_id, change.mark.look) == ("MK-S", '{"link":"C1 2F"}')
    assert json.loads(change.mark.look) == {"link": "C1 2F"}
    assert repository.load_floor_layout_marks(*FLOOR) == (stored,)
    with duckdb.connect(str(repository.database_path), read_only=True) as connection:
        rows = connection.execute(
            "SELECT mark_id, change_kind, look_json "
            "FROM equipment_ops.equipment_schedule_layout_mark"
        ).fetchall()
    assert rows == [("MK-S", "set", '{"link":"C1 2F"}')]
