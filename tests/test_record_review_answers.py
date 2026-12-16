# Purpose: 받은 답 표지 적기 스크립트가 합성 압축본 여러 판을 키마다 견주어 등록부에 stamp · 같음
# 표지만 적고, 접힌 줄을 앞 판 값으로 채우며, 남기기 표시와 닫을 후보 판정이 맞물리는지 본다.

"""`scripts/record_review_answers.py` — 합성 등록부와 합성 압축본(DEMO 값)으로 본다.

- 키 → 줄: `summary:` · `review:` 는 그 키 줄, `count:` 는 `7-8`, `screen:` 은 `A`, `admin:` 은
  `배포확인`, `review:판정` 은 stamp 로 시작하는 판정 줄. 줄이 없는 이름공간은 「줄 없음」.
- 물음 · 안전 항목만 적고(이번 변경 · 걷음 · 합침은 뺌), 앞 판에 줄이 없거나 답 없음이면 더 앞 판과
  견주고 그것도 없으면 적지 않음.
- 접힌 줄(`8장 =<stamp> 키 …` · `키 =<stamp>`)은 가리킨 판 값으로 채우고(stamp 없는 `키 =` 는
  바로 앞 판), 못 채우면 「못 가름」.
- 그 판의 등록부(태그 `deploy/<stamp>`)가 묻지 않은 항목은 줄이 있어도 적지 않고, 태그가 없으면
  모두 견준 것을 알린다.
- 적는 것은 stamp · same 뿐이고 같은 stamp 는 갈아 쓰며 끝 `same_in_a_row` 개만 남긴다.
- 세 번 이어 「같음」 이면 고르는 스크립트가 닫을 후보로 띄우고, `--keep` 뒤로는 다시 센다.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import record_review_answers as recorder  # noqa: E402
import select_review_lines as picker  # noqa: E402

S1, S2, S3, S4, S5 = (f"20260{n}010000" for n in range(1, 6))
VERDICT = "정례; 적용 ok; 관문 ok; 권한 ok; 모듈 없음; 발견 0; 사외요청 0; 식별값 없음 확인"


def _summary(stamp: str, *lines: str) -> str:
    return "\n".join(["```text", f"{stamp} {VERDICT}", *lines, "```", ""])


FIRST = _summary(
    S1,
    "배포확인 판 7; 모두정상",
    "A 36 = 기록 30 + 미기록 0 + 안함 6",
    "8-2L W 0.10% · D 0.20% · C 0.30% #11",
    "- 7-8 ok",
    "8-2P 종류 3 · 불일치 0 #22",
    "8-2W 0/12 #33",
)
SECOND = _summary(
    S2,
    "배포확인 판 8; 모두정상",
    "A 36 = 기록 30 + 미기록 0 + 안함 6",
    "8-2L W 0.10%  · D 0.20% · C 0.30% #11",
    "7-8 ok",
    "8장 =202601010000 8-2P 8-2W",
)
THIRD = _summary(
    S3,
    "배포확인 =202602010000",
    "A 36 = 기록 30 + 미기록 0 + 안함 6",
    "8-2L W 0.11% · D 0.20% · C 0.30% #14",
    "7-8 ok",
    "8장 =202601010000 8-2P",
)
FOURTH = THIRD.replace(S3, S4).replace("배포확인 =202602010000", "배포확인 판 8; 모두정상")
FIFTH = FOURTH.replace(S4, S5)


def _item(name: str, kind: str, keys: list[str], verdict: str = "남김-안전") -> dict[str, Any]:
    return {
        "id": name,
        "kind": kind,
        "keys": keys,
        "plain": f"합성 {name}",
        "audit": {"verdict": verdict, "state": "권장 · 보드 밖"},
        "answers": [],
    }


def _registry() -> dict[str, Any]:
    return {
        "schema": 1,
        "repeat_answer": {"enabled": True, "same_in_a_row": 3, "board": "repeat-answer"},
        "items": [
            _item("demo-verdict", "guard", ["review:판정"]),
            _item("demo-open", "open", ["summary:8-2L"], "남김-열린 물음"),
            _item("demo-ch8", "guard", ["summary:8-2P"]),
            _item("demo-count", "guard", ["count:migration", "line:counts", "review:7-8"]),
            _item("demo-screen", "guard", ["screen:symbol"]),
            _item("demo-admin", "guard", ["admin:판"]),
            _item("demo-cond", "conditional", ["summary:8-2W"], "조건부"),
            _item("demo-merged", "guard", ["summary:8-2B"], "합침"),
            _item("demo-dropped", "conditional", ["review:푸시"], "걷음"),
            _item("demo-absent", "guard", ["review:새줄"]),
            _item("demo-step", "guard", ["step:counts", "runbook:demo"]),
        ],
    }


def _answers(registry: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    return {item["id"]: item["answers"] for item in registry["items"] if item["answers"]}


def test_census_rows_read_as_the_registry_key() -> None:
    summary = recorder.parse_summary(
        _summary(S1, "8-10 C11 3 = 빈칸 2 + 다른표기 1 #40", "8장 =202512010000 8-10 C12 8-12")
    )
    assert summary.lines["8-10C11"] == ["3 = 빈칸 2 + 다른표기 1 #40"]
    assert summary.folds == {
        "8-10": "202512010000",
        "8-10C12": "202512010000",
        "8-12": "202512010000",
    }
    item = _item("demo-census", "guard", ["summary:8-10C11"])
    later = recorder.parse_summary(_summary(S2, f"8장 ={S1} 8-10"))
    assert recorder.look(item, later, {S1: summary}) == recorder.look(item, summary, {})
    assert recorder.look(item, summary, {}).value == (
        ("8-10C11", ("3 = 빈칸 2 + 다른표기 1 #40",)),
    )


def test_parse_summary_reads_keys_verdict_and_folds() -> None:
    first = recorder.parse_summary(FIRST)
    assert first.stamp == S1
    assert first.lines["판정"] == [VERDICT]
    assert first.lines["7-8"] == ["ok"]
    assert first.folds == {}
    second = recorder.parse_summary(SECOND)
    assert second.lines["8-2L"] == ["W 0.10% · D 0.20% · C 0.30% #11"]
    assert second.folds == {"8-2P": S1, "8-2W": S1}
    assert recorder.parse_summary(THIRD).folds == {"배포확인": S2, "8-2P": S1}


@pytest.mark.parametrize(
    ("key", "line"),
    [
        ("summary:8-4#M", "8-4"),
        ("review:6-3a#예외", "6-3a"),
        ("review:판정", "판정"),
        ("count:eq_scenario#so", "7-8"),
        ("line:bundles", "7-8"),
        ("screen:toolbar", "A"),
        ("admin:한도", "배포확인"),
        ("step:real", None),
        ("share:legacy", None),
        ("runbook:8-6접기", None),
        ("new:DEMO", None),
    ],
)
def test_line_key_maps_each_namespace(key: str, line: str | None) -> None:
    assert recorder.line_key(key) == line


def test_record_marks_same_and_different_without_values() -> None:
    registry = _registry()
    report = recorder.record(
        registry, S2, recorder.parse_summary(SECOND), recorder.parse_summary(FIRST)
    )
    assert _answers(registry) == {
        "demo-verdict": [{"stamp": S2, "same": True}],
        "demo-open": [{"stamp": S2, "same": True}],
        "demo-ch8": [{"stamp": S2, "same": True}],
        "demo-count": [{"stamp": S2, "same": True}],
        "demo-screen": [{"stamp": S2, "same": True}],
        "demo-admin": [{"stamp": S2, "same": False}],
    }
    assert report.line() == "답 표지 6(같음 5 · 다름 1) · 줄 없음 2 · 답 없음 0 · 못 가름 0"
    text = json.dumps(registry, ensure_ascii=False)
    assert "0.10%" not in text and "판 8" not in text and "모두정상" not in text


def test_items_the_version_did_not_ask_get_no_mark() -> None:
    """한 줄에 여러 항목이 실린다(`7-8`) — 그 판이 나간 뒤 세운 항목과 그때는 다른 줄을 가리키던
    항목은 줄이 있어도 답이 아니다(묻지 않은 답이 연속 셈에 들면 닫을 후보가 헛선다)."""
    registry = _registry()
    asked = {item["id"]: recorder.item_lines(item) for item in registry["items"]}
    registry["items"].append(_item("demo-later", "open", ["count:later"], "새 항목"))
    asked["demo-count"] = set()
    first, second = recorder.parse_summary(FIRST), recorder.parse_summary(SECOND)
    report = recorder.record(registry, S2, second, first, (), asked)
    assert not {"demo-later", "demo-count"} & set(_answers(registry))
    assert report.unasked == 2
    assert report.line().endswith("못 가름 0 · 그 판이 묻지 않음 2")
    assert _answers(registry)["demo-open"] == [{"stamp": S2, "same": True}]


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def test_the_asked_lines_come_from_the_registry_at_the_deploy_tag(tmp_path: Path) -> None:
    assert recorder.asked_lines(S2, tmp_path) is None
    _git(tmp_path, "init", "-q")
    for key, value in (("user.email", "demo@example.invalid"), ("user.name", "demo")):
        _git(tmp_path, "config", key, value)
    _git(tmp_path, "config", "commit.gpgsign", "false")
    path = tmp_path / picker.REGISTRY
    path.parent.mkdir(parents=True)
    recorder.write_registry(path, _registry())
    _git(tmp_path, "add", picker.REGISTRY.as_posix())
    _git(tmp_path, "commit", "-q", "-m", "견본")
    assert recorder.asked_lines(S2, tmp_path) is None
    _git(tmp_path, "tag", f"deploy/{S2}")
    recorder.write_registry(path, {"items": []})
    asked = recorder.asked_lines(S2, tmp_path)
    assert asked is not None
    assert (asked["demo-count"], asked["demo-step"]) == ({"7-8"}, set())


def test_folds_fill_from_the_pointed_summary_or_stay_unresolved() -> None:
    first, second, third = map(recorder.parse_summary, (FIRST, SECOND, THIRD))
    registry = _registry()
    report = recorder.record(registry, S3, third, second)
    assert report.unresolved == ["demo-ch8"]
    assert "demo-ch8" not in _answers(registry)
    assert _answers(registry)["demo-admin"] == [{"stamp": S3, "same": True}]
    assert _answers(registry)["demo-open"] == [{"stamp": S3, "same": False}]
    registry = _registry()
    report = recorder.record(registry, S3, third, second, [first])
    assert report.unresolved == []
    assert _answers(registry)["demo-ch8"] == [{"stamp": S3, "same": True}]


def test_folds_without_a_stamp_point_to_the_summary_just_before() -> None:
    """검산기(`--check-summary`)가 읽는 꼴 그대로 — stamp 없는 `<키> =` · `8-10 C11 =` 는 바로 앞
    판이고, `8장 = <stamp> …` 처럼 `=` 뒤를 띄어 써도 접힌 줄이다."""
    values = ("8-4s G0 · Y0 #12", "8-10 C11 3 = 빈칸 2 + 다른표기 1 #40", "8-12 걸림 0 #50")
    first = recorder.parse_summary(_summary(S1, *values))
    second = recorder.parse_summary(_summary(S2, "8-4s =", "8-10 C11 =", f"8장 = {S1} 8-12"))
    third = recorder.parse_summary(_summary(S3, *values))
    assert second.folds == {"8-4s": recorder.PRIOR, "8-10C11": recorder.PRIOR, "8-12": S1}
    assert recorder.parse_summary(_summary(S3, "8장 = 8-4s 8-12")).folds == {
        "8-4s": recorder.PRIOR,
        "8-12": recorder.PRIOR,
    }
    names = ("demo-one", "demo-census", "demo-many")
    keys = (["summary:8-4s"], ["summary:8-10C11"], ["summary:8-12"])
    registry: dict[str, Any] = {
        "repeat_answer": {"enabled": True, "same_in_a_row": 3},
        "items": [_item(name, "guard", key) for name, key in zip(names, keys, strict=True)],
    }
    assert recorder.record(registry, S2, second, first).line().startswith("답 표지 3(같음 3 ·")
    assert recorder.record(registry, S3, third, second).unresolved == list(names)
    assert recorder.record(registry, S3, third, second, [first]).unresolved == []
    assert _answers(registry) == {
        name: [{"stamp": S2, "same": True}, {"stamp": S3, "same": True}] for name in names
    }


def test_missing_line_in_the_previous_summary_is_no_answer_not_different() -> None:
    """앞 판에 줄이 없으면 「앞 판 답 없음」 — 답이 있는 더 앞 판이 없으면 표지를 더하지
    않는다(처음 실린 줄은 다음 판부터 센다). 「다름」 으로 적으면 뺀 줄이 연속 셈을 끊는다
    (12-12 사용자 원칙)."""
    registry = _registry()
    earlier = recorder.parse_summary(_summary(S1, "7-8 ok"))
    report = recorder.record(registry, S2, recorder.parse_summary(SECOND), earlier)
    assert "demo-open" not in _answers(registry)
    assert _answers(registry)["demo-count"] == [{"stamp": S2, "same": True}]
    assert report.silent >= 1
    older = recorder.parse_summary(
        _summary("202512010000", "8-2L W 0.10%  · D 0.20% · C 0.30% #11")
    )
    recorder.record(registry, S2, recorder.parse_summary(SECOND), earlier, [older])
    assert _answers(registry)["demo-open"] == [{"stamp": S2, "same": True}]


def test_same_stamp_is_rewritten_and_only_the_tail_is_kept() -> None:
    registry = _registry()
    item = registry["items"][0]
    item["answers"] = [{"stamp": f"2025{m:02d}010000", "same": True} for m in (1, 2, 3)]
    first, second = recorder.parse_summary(FIRST), recorder.parse_summary(SECOND)
    recorder.record(registry, S2, second, first)
    recorder.record(registry, S2, second, first)
    assert item["answers"] == [
        {"stamp": "202502010000", "same": True},
        {"stamp": "202503010000", "same": True},
        {"stamp": S2, "same": True},
    ]


def test_three_same_answers_raise_a_candidate_until_kept() -> None:
    texts = (FIRST, SECOND, THIRD, FOURTH, FIFTH)
    summaries = {
        s: recorder.parse_summary(t) for s, t in zip((S1, S2, S3, S4, S5), texts, strict=True)
    }
    earlier = [summaries[S1], summaries[S2]]
    registry = _registry()
    for before, now in ((S1, S2), (S2, S3), (S3, S4)):
        recorder.record(registry, now, summaries[now], summaries[before], earlier)
    items = {item["id"]: item for item in registry["items"]}
    assert picker.repeated(items["demo-verdict"], 3)
    assert picker.repeated(items["demo-count"], 3)
    assert not picker.repeated(items["demo-open"], 3)
    assert not picker.repeated(items["demo-admin"], 3)
    assert recorder.keep_items(registry, ["demo-verdict", "demo-cond", "demo-none"]) == [
        "demo-cond",
        "demo-none",
    ]
    assert items["demo-verdict"]["repeat_kept"] == S4
    assert not picker.repeated(items["demo-verdict"], 3)
    recorder.record(registry, S5, summaries[S5], summaries[S4], earlier)
    assert not picker.repeated(items["demo-verdict"], 3)
    assert picker.repeated(items["demo-count"], 3)


def _files(tmp_path: Path, registry: dict[str, Any]) -> dict[str, Path]:
    paths = {
        "registry": tmp_path / "registry.json",
        "first": tmp_path / "first.md",
        "second": tmp_path / "second.md",
    }
    recorder.write_registry(paths["registry"], registry)
    paths["first"].write_text(FIRST, encoding="utf-8")
    paths["second"].write_text(SECOND, encoding="utf-8")
    return paths


def test_main_records_keeps_and_refuses_bad_arguments(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = _files(tmp_path, _registry())
    base = ["--registry", str(files["registry"])]
    record = [*base, "--summary", str(files["second"]), "--prev-summary", str(files["first"])]
    before = files["registry"].read_text(encoding="utf-8")
    assert recorder.main(base) == 2
    assert recorder.main(record) == 2
    assert recorder.main([*record, "--stamp", "2026"]) == 2
    assert recorder.main([*record, "--stamp", S3]) == 2
    assert "--stamp 와 다르다" in capsys.readouterr().err
    assert recorder.main([*record, "--stamp", S2, "--keep", "demo-none"]) == 2
    assert files["registry"].read_text(encoding="utf-8") == before
    assert recorder.main([*record, "--stamp", S2]) == 0
    out = capsys.readouterr().out
    assert out.startswith("답 표지 6(같음 5 · 다름 1)")
    assert f"태그 deploy/{S2} 의 등록부를 읽지 못했다" in out
    written = json.loads(files["registry"].read_text(encoding="utf-8"))
    assert _answers(written)["demo-verdict"] == [{"stamp": S2, "same": True}]
    assert recorder.main([*base, "--keep", "demo-verdict"]) == 0
    kept = json.loads(files["registry"].read_text(encoding="utf-8"))
    assert kept["items"][0]["repeat_kept"] == S2
    assert files["registry"].read_text(encoding="utf-8").endswith("}\n")


def test_registry_round_trip_keeps_the_repository_form(tmp_path: Path) -> None:
    source = PROJECT_ROOT / picker.REGISTRY
    registry = copy.deepcopy(picker.load_registry(source))
    target = tmp_path / "registry.json"
    recorder.write_registry(target, registry)
    assert target.read_bytes() == source.read_bytes()


def test_registry_keeps_lf_where_text_mode_would_write_crlf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Windows 글 모드는 `newline` 을 주지 않으면 `\\n` 을 `\\r\\n` 으로 써 저장소 꼴(LF)과
    바이트가 어긋난다. 그 꼴을 흉내 낸 `Path.write_text` 위에서도 등록부가 LF 그대로다."""

    def windows_write_text(
        self: Path,
        data: str,
        encoding: str | None = None,
        errors: str | None = None,
        newline: str | None = None,
    ) -> int:
        text = data.replace("\n", "\r\n") if newline is None else data
        with self.open("w", encoding=encoding, errors=errors, newline=newline or "") as handle:
            return handle.write(text)

    source = PROJECT_ROOT / picker.REGISTRY
    registry = copy.deepcopy(picker.load_registry(source))
    target = tmp_path / "registry.json"
    monkeypatch.setattr(Path, "write_text", windows_write_text)
    recorder.write_registry(target, registry)
    assert b"\r\n" not in target.read_bytes()
    assert target.read_bytes() == source.read_bytes()


def test_no_answer_lines_neither_mark_nor_break_the_run() -> None:
    """리뷰에서 뺀 줄(`na …` · `생략` · `안함 …` · `모름`)은 「이번 판 답 없음」 이다
    (12-12 사용자 — 뺀 줄은 제외 뜻이 아니다). 그 판에는 표지를 더하지 않고, 앞 판이
    답 없음이면 답이 있는 더 앞 판과 견준다."""
    open_item = _item("demo-open", "open", ["summary:8-2L"], "남김-열린 물음")
    size = _item("demo-size", "open", ["review:크기"], "남김-열린 물음")
    registry = {
        "schema": 1,
        "repeat_answer": {"enabled": True, "same_in_a_row": 3, "board": "repeat-answer"},
        "items": [open_item, size],
    }
    first = recorder.parse_summary(_summary(S1, "8-2L W 0.10% #11", "크기 DEMO 12MB"))
    second = recorder.parse_summary(_summary(S2, "8-2L na 사용자안함", "크기 생략"))
    third = recorder.parse_summary(_summary(S3, "8-2L W 0.10% #11", "크기 모름"))

    report = recorder.record(registry, S2, second, first)
    assert (report.silent, open_item["answers"], size["answers"]) == (2, [], [])
    report = recorder.record(registry, S3, third, second, [first])
    assert open_item["answers"] == [{"stamp": S3, "same": True}]
    assert (report.silent, size["answers"]) == (1, [])
    assert "답 없음 1" in report.line()
    silent = ("na", "안함 최대단축", "스킵", "1) na 사용자안함", "계획) 생략")
    assert all(recorder.no_answer((("k", (text,)),)) for text in silent)
    assert not recorder.no_answer((("k", ("나머지 na",)),))
