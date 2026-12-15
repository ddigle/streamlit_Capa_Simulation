# Purpose: HOME 「Capa 요약」 글 표지 자리(home/summary_note.spans)의 낱말 찾기 · 이을 칸을 지킨다.

"""「Capa 요약」 글 표지 자리(`api.home_touch.summary_spans` — 새 덩이 `home/summary_note.spans`).

요약 글은 사람이 HOME 설정에서 쓴 공용 자유 글이라 내장 시드에는 없다 — 장면(손질 시험
장면 `home_touch_support.home_scene`)의 사본 저장소에 글을 저장해야 덩이가 선다. 장면에는
주요공정 프리셋 하나(첫 응답 Top 5 의 첫 공정)와 Proc Rename 한 줄(상세 B/N 칸이 있는 셋째
공정 → 「<둘째 공정> 2」 — 긴 이름 먼저를 보려고 글에 쓴 다른 공정 이름으로 시작하게 지음),
첫 계산 달 앞 달의 과거 실적을 더 심는다. 공정 · 달은 모두 응답(marks · 축)에서 뽑는다 —
표본 고유 이름을 박지 않는다.

- 링크: 「YY.MM + 빈칸 + 공정 이름」(표시명 · 원래 이름, 긴 이름 먼저). 이 회차 계산 달만 —
  과거 실적 · 연 합계 · 축 밖 달 · 「26년 12월」 꼴 · 오타 · 없는 공정은 잇지 않는다.
- 이을 칸 차례: 주요공정 → 상세 B/N → 생산계획 LOB(marks 에서 처음 있는 곳). 풍선 값은 그 칸 그대로.
- 자리는 시작 차례로 겹치지 않고, 링크 글은 쓴 글 그대로(「달 + 빈칸 + 이름」)다.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import pandas as pd
import pytest
from home_touch_support import HomeScene, home_blocks, home_scene

from capa_simulation.api import home_touch
from capa_simulation.api.home_touch import Extra, TouchContext

BLOCK = "home/summary_note.spans"


@dataclass(frozen=True)
class Note:
    """심은 요약 글과 그 글을 지을 때 고른 공정 · 달."""

    text: str
    key: str
    bn: str
    renamed: str
    shown: str
    prefix: str
    months: tuple[str, str, str]
    past: str
    far: str


@dataclass(frozen=True)
class Seeded:
    scene: HomeScene
    note: Note
    past_query: str


def _rows(made: Mapping[str, Any], name: str) -> list[dict[str, Any]]:
    cols = list(made["cols"])
    return [dict(zip(cols, row, strict=False)) for row in made[name]]


def _save_note(scene: HomeScene, text: str) -> None:
    from capa_simulation.persistence.cache import clear_global_summary_note_cache
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    DuckDBScenarioRepository(scene.database).replace_global_summary_note(text, source="시험")
    clear_global_summary_note_cache()


def _pick(rows: Sequence[Mapping[str, Any]], taken: set[str]) -> dict[str, Any]:
    """판정 있는 칸 가운데 아직 고르지 않은 공정의 첫 칸."""
    return next(
        dict(row) for row in rows if row["verdict"] is not None and row["process"] not in taken
    )


@pytest.fixture(scope="module")
def seeded(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Seeded]:
    from capa_simulation.persistence.cache import (
        clear_global_key_process_cache,
        clear_global_past_data_cache,
        clear_global_process_rename_cache,
        clear_global_summary_note_cache,
    )
    from capa_simulation.persistence.repository import DuckDBScenarioRepository
    from capa_simulation.services.past_data import (
        PAST_DETAIL_COLUMNS,
        PAST_SECUREMENT_COLUMNS,
        empty_past_table,
    )

    with home_scene(tmp_path_factory.mktemp("home-summary")) as scene:
        first = home_blocks(scene.app)
        links = [item["link"] for item in first["home/top5.keys"]["items"]]
        months = sorted({int(link[1]) for link in links})
        key = str(links[0][0])
        repository = DuckDBScenarioRepository(scene.database)
        repository.replace_global_key_process_presets([("시험 그룹", (key,))], source="시험")
        clear_global_key_process_cache()
        bn_rows = _rows(home_blocks(scene.app)["home/marks"], "bn")
        bn = _pick(bn_rows, {key})
        renamed = _pick(bn_rows, {key, bn["process"]})
        prefix = str(bn["process"])
        shown = f"{prefix} 2"
        repository.replace_global_process_rename(
            pd.DataFrame({"공정": [renamed["process"]], "표시명": [shown]}), source="시험"
        )
        clear_global_process_rename_cache()
        first_month = months[0]
        past = first_month - 1 if first_month % 100 > 1 else first_month - 89
        repository.replace_global_past_data(
            {
                "월별": pd.DataFrame(
                    {"생산계획년월": [past], "Density": [9.0], "Wafer Total": [120_000.0]}
                ),
                "계획": empty_past_table(PAST_DETAIL_COLUMNS),
                "확보율": pd.DataFrame(
                    [(past, str(bn["process"]), 1.1)], columns=list(PAST_SECUREMENT_COLUMNS)
                ),
            },
            source="시험",
        )
        clear_global_past_data_cache()
        labels = first["home/axis"]["month_labels"]
        key_month = labels[_label_index(labels, int(links[0][1]))]
        bn_month = labels[int(bn["m"])]
        renamed_month = labels[int(renamed["m"])]
        past_label = f"{past // 100 % 100:02d}.{past % 100:02d}"
        far = f"{(first_month // 100 + 30) % 100:02d}.{first_month % 100:02d}"
        year = f"{first_month // 100 % 100:02d}년"
        typo = f"{bn['process']}q7"
        written = (
            f"{key_month} {key} 점검 · {bn_month} {bn['process']} 추이\n"
            f"{renamed_month} {shown} 표시명 · {renamed_month} {renamed['process']} 원래 이름\n"
            f"{year} 12월 {bn['process']} · {year} {bn['process']} · {past_label} {bn['process']}"
            f" · {far} {bn['process']} · {bn_month} {typo} · {bn_month} 없는공정"
        )
        _save_note(scene, written)
        note = Note(
            written,
            key,
            str(bn["process"]),
            str(renamed["process"]),
            shown,
            prefix,
            (key_month, bn_month, renamed_month),
            past_label,
            far,
        )
        yield Seeded(scene, note, f"from={past}&to={months[-1]}&past=1")
    clear_global_summary_note_cache()
    clear_global_process_rename_cache()
    clear_global_key_process_cache()
    clear_global_past_data_cache()


def _label_index(labels: Sequence[str], month: int) -> int:
    return list(labels).index(f"{month // 100 % 100:02d}.{month % 100:02d}")


def _links(blocks: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [item for item in blocks[BLOCK]["items"] if item["kind"] == "link"]


def _piece(text: str, item: Mapping[str, Any]) -> str:
    return text[int(item["start"]) : int(item["end"])]


def _hold_context(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Any, TouchContext]]:
    held: list[tuple[Any, TouchContext]] = []

    def keep(specs: Any, ctx: TouchContext) -> None:
        held.append((specs, ctx))
        return None

    monkeypatch.setattr(
        home_touch, "EXTRA_BLOCKS", (*home_touch.EXTRA_BLOCKS, Extra("hc-test", "test.hold", keep))
    )
    return held


# --------------------------------------------------------------------------- 링크 낱말
def test_links_find_the_month_and_process_words_of_the_note(seeded: Seeded) -> None:
    blocks = home_blocks(seeded.scene.app)
    note = seeded.note
    links = _links(blocks)
    pieces = [_piece(note.text, item) for item in links]
    key_month, bn_month, renamed_month = note.months
    assert pieces == [
        f"{key_month} {note.key}",
        f"{bn_month} {note.bn}",
        f"{renamed_month} {note.shown}",
        f"{renamed_month} {note.renamed}",
    ]
    labels = blocks["home/axis"]["month_labels"]
    for item, piece in zip(links, pieces, strict=True):
        assert labels[item["m"]] == item["month"] == piece.split(" ", 1)[0]


def test_longer_names_win_and_both_rename_names_link_the_same_cell(seeded: Seeded) -> None:
    note = seeded.note
    links = _links(home_blocks(seeded.scene.app))
    shown, original = links[2], links[3]
    # 「<다른 공정> 2」 는 그 다른 공정(앞 조각)이 아니라 표시명을 가진 공정이다.
    assert shown["process"] == original["process"] == note.shown
    assert _piece(note.text, shown).endswith(note.shown) and note.shown.startswith(note.prefix)
    assert (shown["section"], shown["m"], shown["tip"]) == (
        original["section"],
        original["m"],
        original["tip"],
    )


def test_other_month_shapes_past_far_typo_and_unknown_words_stay_plain(seeded: Seeded) -> None:
    note = seeded.note
    tail = note.text.rsplit("\n", 1)[1]
    start = len(note.text) - len(tail)
    for look in ("", seeded.past_query):
        blocks = home_blocks(seeded.scene.app, look)
        assert not [item for item in _links(blocks) if item["start"] >= start]
    # 과거 판에는 과거 달이 축에 있어도(계산 달 아님) 잇지 않는다 — 앞 두 줄은 그대로 잇는다.
    past = home_blocks(seeded.scene.app, seeded.past_query)
    assert note.past in past["home/axis"]["month_labels"]
    assert [_piece(note.text, item) for item in _links(past)] == [
        _piece(note.text, item) for item in _links(home_blocks(seeded.scene.app))
    ]


def test_links_go_to_the_first_section_that_has_the_cell(seeded: Seeded) -> None:
    blocks = home_blocks(seeded.scene.app)
    sections = [item["section"] for item in _links(blocks)]
    # 주요공정 프리셋 공정은 주요공정 줄, 그 밖은 상세 B/N 칸.
    assert sections == ["key_process", "bottleneck", "bottleneck", "bottleneck"]


def test_bottleneck_links_carry_the_rank_of_their_cell(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """보드 「Capa 다음 판 물음」 NB-HOME-LINK 나 — 상세 B/N 칸 링크는 그 칸 순위(marks `bn` 줄
    끝)를 싣고(화면이 접힌 순위면 펼쳐 그 줄까지), 다른 구획 링크는 None 이다. 순위는 이을 칸
    하나의 것이다 — 같은 공정이라도 다른 달 칸 순위가 아니다."""
    held = _hold_context(monkeypatch)
    blocks = home_blocks(seeded.scene.app)
    [(specs, ctx)] = held
    marks = blocks["home/marks"]
    cols = list(marks["cols"])
    at_m, at_process, at_rate = (cols.index(name) for name in ("m", "process", "rate"))
    links = _links(blocks)
    assert [item["rank"] is None for item in links] == [True, False, False, False]
    for item in links[1:]:
        [rank] = [
            row[len(cols)]
            for row in marks["bn"]
            if row[at_m] == item["m"]
            and str(ctx.done.labels.label(row[at_process])) == item["process"]
            and row[at_rate] is not None
        ]
        assert item["rank"] == rank and isinstance(rank, int)
    # 아래 순위 칸 — 접는 순위(10) 밖 칸으로 잇는 글도 그 순위를 싣는다.
    deep = max((row for row in marks["bn"] if row[at_rate] is not None), key=lambda row: row[-1])
    month = blocks["home/axis"]["month_labels"][deep[at_m]]
    [link] = _held_links(specs, ctx, {**marks, "key": []}, f"{month} {deep[at_process]}")
    assert (link["section"], link["rank"]) == ("bottleneck", deep[len(cols)])


def test_link_order_falls_back_to_bn_then_lob_then_plain(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    held = _hold_context(monkeypatch)
    blocks = home_blocks(seeded.scene.app)
    [(specs, ctx)] = held
    marks = blocks["home/marks"]
    lob = _rows(marks, "lob")
    target = next(row for row in lob if row["verdict"] is not None)
    month = blocks["home/axis"]["month_labels"][target["m"]]
    text = f"{month} {target['process']}"

    def spans(**drop: bool) -> list[dict[str, Any]]:
        kept = {**marks, **{name: [] for name, gone in drop.items() if gone}}
        made = home_touch.summary_spans(specs, _with_note(ctx, kept, text))
        assert made is not None
        return [item for item in made["items"] if item["kind"] == "link"]

    in_key = any(
        row["m"] == target["m"] and row["process"] == target["process"]
        for row in _rows(marks, "key")
    )
    assert [item["section"] for item in spans()] == ["key_process" if in_key else "bottleneck"]
    assert [item["section"] for item in spans(key=True)] == ["bottleneck"]
    assert [item["section"] for item in spans(key=True, bn=True)] == ["lob"]
    assert spans(key=True, bn=True, lob=True) == []


def _with_note(
    ctx: TouchContext, marks: Mapping[str, Any], text: str, labels: Any = None
) -> TouchContext:
    """같은 계산 결과에 다른 marks · 요약 글(· 공정 표시명)을 얹은 맥락(시험 판 — 계산은 다시
    하지 않음)."""
    done = dataclasses.replace(ctx.done, **({} if labels is None else {"labels": labels}))
    done.values = {
        **ctx.done.values,
        "summary_profile": dataclasses.replace(ctx.done.summary_profile, note=text),
    }
    return dataclasses.replace(ctx, done=done, notes={"marks": dict(marks)})


def _held_links(
    specs: Any, ctx: TouchContext, marks: Mapping[str, Any], text: str, labels: Any = None
) -> list[dict[str, Any]]:
    made = home_touch.summary_spans(specs, _with_note(ctx, marks, text, labels))
    assert made is not None
    return [item for item in made["items"] if item["kind"] == "link"]


def test_a_cell_without_a_rate_is_skipped_for_the_next_section(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 공정 · 같은 달이라도 확보율이 빈 칸은 건너 다음 구획 칸으로 잇는다(빈 값 풍선을 세우지
    않음)."""
    held = _hold_context(monkeypatch)
    blocks = home_blocks(seeded.scene.app)
    [(specs, ctx)] = held
    marks = blocks["home/marks"]
    cols = list(marks["cols"])
    at_m, at_process, at_rate = (cols.index(name) for name in ("m", "process", "rate"))
    target = next(row for row in marks["bn"] if row[at_rate] is not None)
    blank = [*target[:at_rate], None, *target[at_rate + 1 :]]
    cell = (target[at_m], target[at_process])
    others = [row for row in marks["key"] if (row[at_m], row[at_process]) != cell]
    planted = {**marks, "key": [blank, *others]}
    month = blocks["home/axis"]["month_labels"][target[at_m]]
    [link] = _held_links(specs, ctx, planted, f"{month} {target[at_process]}")
    assert (link["section"], link["m"], link["tip"]["rate"]) == (
        "bottleneck",
        target[at_m],
        target[at_rate],
    )


def test_a_no_break_space_between_month_and_name_links_too(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """달과 이름 사이 빈칸은 줄 바꿈 없는 빈칸(NBSP)이어도 · 여럿이어도 잇는다 — 링크 글은 쓴 글
    그대로."""
    held = _hold_context(monkeypatch)
    blocks = home_blocks(seeded.scene.app)
    [(specs, ctx)] = held
    note = seeded.note
    month = note.months[1]
    text = f"{month} {note.bn} 점검 · {month}  {note.bn}"
    links = _held_links(specs, ctx, blocks["home/marks"], text)
    assert [_piece(text, item) for item in links] == [
        f"{month} {note.bn}",
        f"{month}  {note.bn}",
    ]


def test_hangul_right_after_a_name_links_only_as_a_particle(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """이름 바로 뒤 한글은 조사 · 어미 덩이일 때만 그 이름이다 — 한글로 끝나는 이름 뒤에 「기」 처럼
    다른 낱말이 붙으면 잇지 않고, 「는」 · 「의」 · 「에서는」 은 잇는다."""
    from capa_simulation.components.process_labels import ProcessLabels

    held = _hold_context(monkeypatch)
    blocks = home_blocks(seeded.scene.app)
    [(specs, ctx)] = held
    note = seeded.note
    month = note.months[1]
    shown = "시험검사"
    text = (
        f"{month} {shown}기 교체 · {month} {shown}는 · {month} {shown}의 · {month} {shown} 교체"
        f" · {month} {note.bn}에서는"
    )
    labels = ProcessLabels(labels={note.bn: shown})
    links = _held_links(specs, ctx, blocks["home/marks"], text, labels)
    assert [_piece(text, item) for item in links] == [
        *[f"{month} {shown}"] * 3,
        f"{month} {note.bn}",
    ]
    assert {item["process"] for item in links} == {shown}


def test_a_display_name_equal_to_another_original_name_links_the_renamed_process(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """표시명이 표시명 없는 다른 공정의 원래 이름과 같으면(검증은 통과하고 경고만 — 저장됨) 그 글은
    표시명을 가진 공정의 칸으로 잇는다 — 도는 차례(해시 씨앗)와 상관없이 늘 같다."""
    from capa_simulation.components.process_labels import ProcessLabels

    held = _hold_context(monkeypatch)
    blocks = home_blocks(seeded.scene.app)
    [(specs, ctx)] = held
    marks = blocks["home/marks"]
    labels = blocks["home/axis"]["month_labels"]
    by_month: dict[int, list[str]] = {}
    for row in _rows(marks, "bn"):
        if row["rate"] is not None and row["process"] not in by_month.setdefault(row["m"], []):
            by_month[row["m"]].append(str(row["process"]))
    plain = ProcessLabels()
    picked = None
    for m, names in sorted(by_month.items()):
        for renamed, other in zip(names, names[1:], strict=False):
            text = f"{labels[m]} {renamed} · {labels[m]} {other}"
            own, its = _held_links(specs, ctx, marks, text, plain)
            if (own["section"], own["tip"]) != (its["section"], its["tip"]):
                picked = (m, renamed, other, own)
                break
        if picked:
            break
    assert picked, "같은 달에 값이 다른 상세 B/N 칸 두 공정이 표본에 없다"
    m, renamed, other, own = picked
    clash = ProcessLabels(labels={renamed: other})
    [link] = _held_links(specs, ctx, marks, f"{labels[m]} {other}", clash)
    assert link["process"] == other
    assert (link["section"], link["m"], link["tip"]) == (own["section"], own["m"], own["tip"])


def test_tips_carry_the_cell_values_of_the_linked_cell(seeded: Seeded) -> None:
    from capa_simulation.components.home_figure_common import _format_equipment_count

    blocks = home_blocks(seeded.scene.app)
    marks = blocks["home/marks"]
    rows = {"key_process": _rows(marks, "key"), "bottleneck": _rows(marks, "bn")}
    labels = home_touch.SUMMARY_VERDICT_WORDS
    for item in _links(blocks):
        cell = next(
            row
            for row in rows[item["section"]]
            if row["m"] == item["m"] and row["rate"] is not None and _same(row, item, seeded)
        )
        assert item["tip"] == {
            "rate": cell["rate"],
            "verdict": cell["verdict"],
            "word": labels[cell["verdict"]],
            "avail": _format_equipment_count(cell["link"][4]),
            "need": _format_equipment_count(cell["link"][5]),
        }
        assert item["tip"]["avail"].endswith("대")


def _same(row: Mapping[str, Any], item: Mapping[str, Any], seeded: Seeded) -> bool:
    shown = {seeded.note.renamed: seeded.note.shown}
    return bool(shown.get(str(row["process"]), str(row["process"])) == item["process"])


# --------------------------------------------------------------------------- 자리
def test_spans_are_sorted_in_bounds_and_join_back_to_the_note(seeded: Seeded) -> None:
    text = seeded.note.text
    items = home_blocks(seeded.scene.app)[BLOCK]["items"]
    at = 0
    pieces = []
    for item in items:
        assert at <= item["start"] < item["end"] <= len(text), item
        pieces += [text[at : item["start"]], text[item["start"] : item["end"]]]
        at = item["end"]
    assert "".join([*pieces, text[at:]]) == text


def test_no_note_no_block_and_a_note_without_words_answers_no_items(seeded: Seeded) -> None:
    try:
        _save_note(seeded.scene, "  ")
        blocks = home_blocks(seeded.scene.app)
        assert "home/summary_note" not in blocks and BLOCK not in blocks
        _save_note(seeded.scene, "이번 주 공지 없음")
        assert home_blocks(seeded.scene.app)[BLOCK] == {"items": []}
    finally:
        _save_note(seeded.scene, seeded.note.text)


# --------------------------------------------------------------------------- 굵게 · 판정 낱말
def _marks_of(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch, text: str
) -> list[tuple[str, str, str | None]]:
    """같은 계산 결과 · marks 에 다른 글을 얹어 짓은 자리 — (갈래, 글, 판정 이름)."""
    held = _hold_context(monkeypatch)
    blocks = home_blocks(seeded.scene.app)
    [(specs, ctx)] = held
    made = home_touch.summary_spans(specs, _with_note(ctx, blocks["home/marks"], text))
    assert made is not None
    return [(item["kind"], _piece(text, item), item.get("tone")) for item in made["items"]]


def test_months_percents_and_words_are_marked_with_word_bounds(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    note = seeded.note
    key_month, bn_month, _ = note.months
    text = (
        f"{key_month} {note.key} 확보율 96%로 부족으로 봄 · 부족분 2대 · 확보율 보정 · 미확보\n"
        f"{bn_month} 경고 · 설비 확보 예정 · 부족이 크다 · 부족한 달 · 과부족 · -3.5% 차이\n"
        "부족요인 정리 · 확보라인 점검 · 부족과다 · 부족하여 · 부족함\n"
        "부족이지만 · 부족인데 · 부족이므로 · 확보라서 · 경고였다"
    )
    shortage = ("verdict", "부족", "shortage")
    assert _marks_of(seeded, monkeypatch, text) == [
        ("link", f"{key_month} {note.key}", None),
        ("bold", "96%", None),
        shortage,
        ("bold", bn_month, None),
        ("bold", "경고", None),
        ("bold", "확보", None),
        shortage,
        shortage,
        ("bold", "-3.5%", None),
        shortage,
        shortage,
        *[shortage] * 3,
        ("bold", "확보", None),
        ("bold", "경고", None),
    ]


def test_shortage_also_marks_its_do_forms_but_not_a_negation_or_other_words(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """보드 「Capa 다음 판 물음」 NB-HOME-WORD 나 — 판정 낱말 「부족」 은 하다 꼴(「부족하여 ·
    부족한 · 부족합니다」 등)에도 「부족」 두 글자에 판정 글자가 붙는다. 닫힌 목록이라 뒤에 부정이
    오는 「부족하지 않다」 · 다른 낱말이 붙은 「부족하다면서도」 같은 덩이는 글 그대로다. 굵게
    낱말(「확보」 · 「경고」)과 링크 이름은 하다 꼴을 받지 않는다(「확보한」 · 「경고했다」 는
    낱말 밖)."""
    note = seeded.note
    key_month = note.months[0]
    marked = (
        "설비가 부족하여 대여를 검토합니다 — 부족한 달은 부족합니다 · 부족했다 · 부족해서 · "
        "부족할 · 부족함 · 부족하지만 · 부족해졌다"
    )
    shortage = ("verdict", "부족", "shortage")
    assert _marks_of(seeded, monkeypatch, marked) == [shortage] * 9
    # 같은 줄기의 이웃 꼴도 고루 — 해지다 맺음 · 이음 · 묻는 꼴 · 지난 일 · 이름 꼴.
    paradigm = (
        "부족해집니다 · 부족하거나 · 부족하면서 · 부족한지 · 부족했으므로 · 부족할지도 · "
        "부족했었다 · 부족하네 · 부족한가 · 부족해지며 · 부족했다면 · 부족하도록 · 부족함에도 · "
        "부족해지지만 · 부족하겠으므로"
    )
    assert _marks_of(seeded, monkeypatch, paradigm) == [shortage] * 15
    plain = (
        "부족하지 않다 · 부족하진 않음 · 부족하다면서도 · 과부족해 · 확보한 · 경고했다 · "
        "부족해지지 않게 · 부족해지진 않음 · 부족하지도 · 부족하지는"
    )
    assert _marks_of(seeded, monkeypatch, plain) == []
    linked = f"{key_month} {note.key}한 달"
    assert [kind for kind, _piece, _tone in _marks_of(seeded, monkeypatch, linked)] == ["bold"]


def test_only_shortage_takes_the_verdict_shape(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = "경고 · 확보 · 부족 · 경고는 · 확보도 · 부족이며"
    kinds = {(piece, kind) for kind, piece, _tone in _marks_of(seeded, monkeypatch, text)}
    assert kinds == {("경고", "bold"), ("확보", "bold"), ("부족", "verdict")}


def test_decimal_counts_with_a_unit_are_not_months(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """YY.MM 꼴이어도 뒤에 단위 글자(대 · % · 개 · 배)가 붙은 소수 값은 달로 굵게 하지 않는다 —
    「YY.MM대비」 는 달이다."""
    month = seeded.note.months[1]
    text = f"가용 12.05대 · 소요 32.10대 · 12.10개 · 12.05배 · {month} 계획 · {month}대비 +6%"
    assert _marks_of(seeded, monkeypatch, text) == [
        ("bold", month, None),
        ("bold", month, None),
        ("bold", "+6%", None),
    ]


def test_dates_around_a_month_are_neither_linked_nor_marked(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """앞뒤에 숫자 · 점이 이어진 날짜(「2026.12」 · 「26.12.31」)는 계산 달 · 공정이 뒤따라도 잇지도
    굵게 하지도 않는다."""
    note = seeded.note
    month = note.months[1]
    text = f"20{month} {note.bn} 계획 · {month}.31 {note.bn} 마감"
    assert _marks_of(seeded, monkeypatch, text) == []


def test_items_come_in_start_order_when_a_mark_precedes_a_link(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """굵게 · 판정 자리가 링크보다 앞에 와도 덩이 items 는 글 차례(start)다 — 화면이 다시 정렬하지
    않아도 된다."""
    note = seeded.note
    key_month = note.months[0]
    text = f"96% 부족 · {key_month} {note.key} 점검"
    assert _marks_of(seeded, monkeypatch, text) == [
        ("bold", "96%", None),
        ("verdict", "부족", "shortage"),
        ("link", f"{key_month} {note.key}", None),
    ]


def test_months_inside_links_are_not_marked_again(seeded: Seeded) -> None:
    items = home_blocks(seeded.scene.app)[BLOCK]["items"]
    links = [(item["start"], item["end"]) for item in items if item["kind"] == "link"]
    others = [item for item in items if item["kind"] != "link"]
    assert others, "표본 글에 굵게 자리가 하나도 없다"
    for item in others:
        assert not any(start < item["end"] and item["start"] < end for start, end in links)
    # 잇지 않은 달(과거 · 축 밖)은 굵게만 선다.
    pieces = [_piece(seeded.note.text, item) for item in others]
    assert seeded.note.past in pieces and seeded.note.far in pieces
