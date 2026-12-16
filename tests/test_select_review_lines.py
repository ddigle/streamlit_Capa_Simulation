# Purpose: 리뷰 확인 줄 고르기 스크립트가 합성 저장소의 바뀐 경로 · 새 마이그레이션 ·
# 열린 TODO 로 실을 줄을 가르는지 본다.

"""`scripts/select_review_lines.py` — 합성 git 저장소(앞 배포 태그 · 커밋 하나)와 합성
등록부로 본다.

- 바뀐 경로 glob · 새 마이그레이션 번호 · 새 마이그레이션 SQL 이 건드린 표 · 함께 실리는
  항목이 조건을 세운다.
- 물음은 TODO 가 열린 동안만 실리고, 닫히면 「물음이 닫힌 줄」 로 간다.
- 보드 대기 항목은 지금대로 싣고(새 줄은 빼고), 머리 괄호 끝 「보드 대기 d」 는 그런 항목이 있을
  때만 선다.
- 머리 한 줄은 7-0 꼴, 묶음 단계는 `run_deploy_checks` 단계 차례로 낸다.
- 받은 답 표지 판정은 등록부 `repeat_answer.enabled` 가 켜져 있을 때만, 실린 물음 · 안전 줄에서
  「닫을 후보」 를 낸다(`repeat_kept` 뒤 표지만 센다).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import select_review_lines as picker  # noqa: E402

SIM = "src/capa_simulation/persistence/migrations"
EQ = "src/capa_simulation/persistence/equipment_migrations"
TODO_TEXT = "\n".join(
    [
        "# TODO",
        "## 2. 구현 사항",
        "- [ ] **DEMO 물음 하나** — DEMO_OPEN_WAIT 를 기다린다",
        "## 4. 현재 권장 진행 순서",
        "- 값이 나오면 다시 볼 것 — DEMO_LATER_WAIT",
        "",
    ]
)


def _audit(
    verdict: str = "남김-안전", state: str = "권장 · 보드 밖", **more: str
) -> dict[str, str]:
    return {"verdict": verdict, "state": state, **more}


def _item(name: str, kind: str, keys: list[str], hand: int = 0, **more: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": name,
        "plain": f"합성 {name}",
        "area": "상시",
        "source": "합성",
        "keys": keys,
        "kind": kind,
        "closes": "합성",
        "hand": hand,
        "fold": "value" if kind == "open" else "same",
        "answers": [],
        "audit": _audit(),
    }
    base.update(more)
    return base


def _registry(enabled: bool = False) -> dict[str, Any]:
    return {
        "schema": 1,
        "repeat_answer": {"enabled": enabled, "same_in_a_row": 3, "board": "repeat-answer"},
        "path_groups": {"shell": ["app.py"]},
        "items": [
            _item("demo-guard", "guard", ["count:migration"], catches="합성"),
            _item("demo-self", "guard", ["review:발견"], catches="합성", self=True),
            _item(
                "demo-open",
                "open",
                ["summary:8-2L"],
                hand=5,
                waits="DEMO_OPEN_WAIT",
                audit=_audit("남김-열린 물음"),
            ),
            _item("demo-later", "open", ["review:크기"], waits="DEMO_LATER_WAIT"),
            _item("demo-closed", "open", ["review:가벼운길"], waits="DEMO_GONE_WAIT"),
            _item(
                "demo-path",
                "conditional",
                ["screen:toolbar"],
                when={"paths": ["src/demo/toolbar*"]},
                audit=_audit("조건부", "확정"),
            ),
            _item(
                "demo-shell",
                "conditional",
                ["screen:alarm_button"],
                when={"paths": ["@shell"]},
                audit=_audit("조건부", "확정"),
            ),
            _item(
                "demo-migration",
                "conditional",
                ["review:데이터변화#백업"],
                hand=2,
                when={"migrations": {"equipment": [2, 9]}},
                audit=_audit("조건부", "확정"),
            ),
            _item(
                "demo-old-migration",
                "conditional",
                ["summary:8-1#SE"],
                when={"migrations": {"simulation": [50, 60]}},
                audit=_audit("조건부", "확정"),
            ),
            _item(
                "demo-table",
                "conditional",
                ["count:fab"],
                when={"tables": ["demo_fab_mark"]},
                audit=_audit("조건부", "확정"),
            ),
            _item(
                "demo-with",
                "conditional",
                ["review:B"],
                when={"with": ["demo-migration"], "manual": "합성"},
                audit=_audit("조건부", "확정"),
            ),
            _item(
                "demo-manual",
                "conditional",
                ["review:표칸"],
                when={"manual": "합성 사람 판정"},
                audit=_audit("조건부", "확정"),
            ),
            _item(
                "demo-value",
                "conditional",
                ["summary:8-2D"],
                when={"value": "건너뛸 때만"},
                audit=_audit("조건부", "확정"),
            ),
            _item(
                "demo-dropped",
                "conditional",
                ["summary:8-3"],
                when={"manual": "다시 꺼낼 때"},
                audit=_audit("걷음", "확정"),
            ),
            _item(
                "demo-pending-drop",
                "conditional",
                ["summary:8-4#Q"],
                hand=1,
                when={"manual": "다시 꺼낼 때"},
                audit=_audit("걷음", "권장 · 보드 대기", board="drop-ch8"),
            ),
            _item(
                "demo-pending-new",
                "conditional",
                ["new:DEMO"],
                now="없음",
                when={"manual": "한 번"},
                audit=_audit("조건부", "권장 · 보드 대기", board="cond-ch8"),
            ),
            _item(
                "demo-merged",
                "guard",
                ["review:ZIP조각"],
                catches="합성",
                audit=_audit("합침", "확정", into="demo-guard"),
            ),
        ],
    }


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=demo",
            "-c",
            "user.email=demo@example.invalid",
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return done.stdout


def _write(repo: Path, path: str, text: str) -> None:
    place = repo / path
    place.parent.mkdir(parents=True, exist_ok=True)
    place.write_text(text, encoding="utf-8")


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """앞 배포(`deploy/202601010000`) 뒤에 툴바 파일 · 설비 마이그레이션 0002 를 더한
    합성 저장소."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _write(root, "app.py", "# Purpose: 합성\n")
    _write(root, "docs/TODO.md", TODO_TEXT)
    _write(root, f"{SIM}/0001_base.sql", "CREATE TABLE app_meta.demo_base (a INT);\n")
    _write(root, f"{EQ}/0001_base.sql", "CREATE TABLE equipment_ops.demo_eq (a INT);\n")
    _git(root, "add", "app.py", "docs/TODO.md", SIM, EQ)
    _git(root, "commit", "-q", "-m", "앞 배포")
    _git(root, "tag", "deploy/202512010000")
    _git(root, "tag", "deploy/202601010000")
    _write(root, "src/demo/toolbar_view.py", "# Purpose: 합성\n")
    _write(
        root,
        f"{EQ}/0002_demo.sql",
        "-- ALTER TABLE equipment_ops.demo_comment 은 주석이라 세지 않는다\n"
        "CREATE TABLE IF NOT EXISTS equipment_ops.demo_fab_mark (a INT);\n"
        "INSERT INTO equipment_ops.demo_eq VALUES (1);\n",
    )
    _git(root, "add", "src/demo/toolbar_view.py", f"{EQ}/0002_demo.sql")
    _git(root, "commit", "-q", "-m", "이번 배포")
    return root


def _ids(items: list[dict[str, Any]]) -> list[str]:
    return [item["id"] for item in items]


def test_changes_read_paths_new_migrations_and_tables(repo: Path) -> None:
    assert picker.latest_deploy_tag(repo) == "deploy/202601010000"
    changes = picker.collect_changes(repo, "deploy/202601010000")
    assert changes.paths == (f"{EQ}/0002_demo.sql", "src/demo/toolbar_view.py")
    assert changes.migrations == {"simulation": (), "equipment": (2,)}
    assert changes.tables == {"demo_fab_mark", "demo_eq"}


def test_select_sorts_items_by_kind_condition_and_board_state(repo: Path) -> None:
    changes = picker.collect_changes(repo, "deploy/202601010000")
    chosen = picker.select(_registry(), changes, TODO_TEXT)
    assert _ids(chosen.ask) == ["demo-open", "demo-later"]
    assert _ids(chosen.closed) == ["demo-closed"]
    assert _ids(chosen.safety) == ["demo-guard"]
    assert [(item["id"], reasons) for item, reasons in chosen.change] == [
        ("demo-path", ["경로 src/demo/toolbar_view.py"]),
        ("demo-migration", ["equipment 마이그레이션 0002"]),
        ("demo-table", ["표 demo_fab_mark"]),
        ("demo-with", ["함께 demo-migration"]),
    ]
    assert _ids(chosen.pending) == ["demo-pending-drop"]
    assert _ids(chosen.left_out) == ["demo-shell", "demo-old-migration", "demo-pending-new"]
    assert _ids(chosen.on_value) == ["demo-self", "demo-value"]
    assert _ids(chosen.to_judge) == ["demo-manual"]
    assert _ids(chosen.dropped) == ["demo-dropped"]
    assert _ids(chosen.folded) == ["demo-merged"]
    assert chosen.close_candidates == []
    assert picker.headline(chosen) == (
        "이번 확인 줄 8(물음 2 · 안전 1 · 이번 변경 4 · 보드 대기 1) — 사용자 손 3 · 대략 8분"
    )


def test_decided_board_drops_the_pending_count_from_the_headline(repo: Path) -> None:
    changes = picker.collect_changes(repo, "deploy/202601010000")
    registry = _registry()
    for item in registry["items"]:
        if item["audit"]["state"] == picker.PENDING:
            item["audit"]["state"] = "확정"
    chosen = picker.select(registry, changes, TODO_TEXT)
    assert chosen.pending == []
    assert "demo-pending-drop" in _ids(chosen.dropped)
    assert "demo-pending-new" in _ids(chosen.to_judge)
    assert picker.headline(chosen).startswith("이번 확인 줄 7(물음 2 · 안전 1 · 이번 변경 4) — ")


def _same(*flags: bool) -> list[dict[str, Any]]:
    return [{"stamp": f"20260{n}010000", "same": flag} for n, flag in enumerate(flags, 1)]


def test_repeat_answers_raise_close_candidates_only_when_enabled(repo: Path) -> None:
    changes = picker.collect_changes(repo, "deploy/202601010000")
    registry = _registry()
    items = {item["id"]: item for item in registry["items"]}
    for name in ("demo-later", "demo-guard", "demo-migration", "demo-self"):
        items[name]["answers"] = _same(True, True, True)
    assert picker.select(registry, changes, TODO_TEXT).close_candidates == []
    registry["repeat_answer"]["enabled"] = True
    chosen = picker.select(registry, changes, TODO_TEXT)
    # 안전 줄(demo-guard)은 정상이면 늘 같은 답이라 띄우지 않는다 — 물음 줄만.
    assert _ids(chosen.close_candidates) == ["demo-later"]
    assert picker.headline(chosen).endswith("대략 8분 · 닫을 후보 1")
    assert "## 닫을 후보 1 — 같은 답이 거듭 왔다 · 닫거나 남긴다" in picker.render(chosen)
    items["demo-later"]["answers"] = _same(True, True, False)
    assert picker.select(registry, changes, TODO_TEXT).close_candidates == []
    items["demo-later"]["answers"] = _same(True, True, True)
    items["demo-later"]["repeat_kept"] = "202603010000"
    assert picker.select(registry, changes, TODO_TEXT).close_candidates == []
    items["demo-later"]["answers"] += _same(True, True, True, True, True, True)[3:]
    assert _ids(picker.select(registry, changes, TODO_TEXT).close_candidates) == ["demo-later"]


def test_repeated_counts_only_the_unbroken_tail_after_kept() -> None:
    item: dict[str, Any] = {"answers": _same(False, True, True)}
    assert not picker.repeated(item, 3)
    assert picker.repeated(item, 2)
    item["answers"] = _same(True, True, True, True)
    item["repeat_kept"] = "202602010000"
    assert not picker.repeated(item, 3)
    assert picker.repeated(item, 2)


def test_value_fold_lines_are_marked_outside_the_open_section() -> None:
    guard = _item("demo-judged", "guard", ["review:판정"], catches="합성", fold="value")
    assert picker._line(guard).endswith("합성 demo-judged · 늘 값")
    opened = _item("demo-asked", "open", ["review:부대"], waits="DEMO")
    assert "늘 값" not in picker._line(opened)


def test_bundle_steps_follow_the_key_spaces() -> None:
    items = [
        {"keys": ["summary:8-2L"]},
        {"keys": ["summary:8-4#Q", "summary:8-5"]},
        {"keys": ["count:fab", "screen:toolbar"]},
        {"keys": ["review:6-3a#예외", "step:home"]},
    ]
    assert picker.bundle_steps(items) == (
        ["counts", "real", "legacy", "revisions", "screens", "home"],
        [],
    )
    assert picker.bundle_steps([{"keys": ["step:wf", "share:demo"]}]) == (["wf"], ["demo"])


def test_sql_tables_reads_writes_and_skips_comments() -> None:
    sql = (
        "-- DROP TABLE app_meta.demo_x\n"
        "ALTER TABLE IF EXISTS app_meta.Demo_A ADD COLUMN b INT;\n"
        "UPDATE demo_b SET a = 1;\n"
        "DELETE FROM equipment_ops.demo_c;\n"
        "CREATE UNIQUE INDEX IF NOT EXISTS demo_i ON app_meta.demo_d (a);\n"
    )
    assert picker.sql_tables(sql) == {"demo_a", "demo_b", "demo_c", "demo_d"}


def test_main_prints_the_headline_and_the_steps(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps(_registry(), ensure_ascii=False), encoding="utf-8")
    assert picker.main(["--repo", str(repo), "--registry", str(registry)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("이번 확인 줄 8(물음 2 · 안전 1 · 이번 변경 4 · 보드 대기 1)")
    assert out[2].startswith("- 견준 범위: `deploy/202601010000` → `")
    assert out[2].endswith("바뀐 경로 2 · 새 마이그레이션 equipment 0002")
    assert out[3] == "- 확인 묶음: `--steps counts,real,legacy,screens`"
    assert "## 물음이 닫힌 줄 1 — 등록부 항목을 고친다" in out
    assert "## 걷은 줄 1 — 다시 실을 조건은 `--table`" in out


def test_main_table_and_missing_tag(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps(_registry(), ensure_ascii=False), encoding="utf-8")
    assert picker.main(["--repo", str(repo), "--registry", str(registry), "--table"]) == 0
    table = capsys.readouterr().out.splitlines()
    assert len(table) == 2 + len(_registry()["items"])
    assert table[2].startswith("| `demo-guard` | guard | 남김-안전 (권장 · 보드 밖) |")
    _git(repo, "tag", "-d", "deploy/202601010000", "deploy/202512010000")
    assert picker.main(["--repo", str(repo), "--registry", str(registry)]) == 2
    assert "deploy/* 태그가 없다" in capsys.readouterr().err
    assert picker.main(["--repo", str(repo), "--registry", str(registry), "--since", "HEAD~1"]) == 0


def test_the_real_registry_runs_against_this_repository(capsys: pytest.CaptureFixture[str]) -> None:
    """저장소 등록부 그대로 — 앞 커밋과 견줘도 머리 한 줄이 서고, 보드 대기 셈은 그런 항목이 있을
    때만 머리에 선다."""
    assert picker.main(["--since", "HEAD~1"]) == 0
    head = capsys.readouterr().out.splitlines()[0]
    registry = picker.load_registry(PROJECT_ROOT / picker.REGISTRY)
    pending = any(item["audit"]["state"] == picker.PENDING for item in registry["items"])
    assert head.startswith("이번 확인 줄 ") and ("보드 대기 " in head) == pending


def test_every_question_the_real_registry_loads_has_a_line_that_answers_it() -> None:
    """저장소 등록부 · TODO 그대로 — 실리는 물음마다 답할 줄이 있다. 줄이 아직 없는 물음(`new:` 키
    뿐)을 고르면 런북이 손으로 빼 답이 한 판씩 밀린다 — 줄부터 짓고 키를 바꾼다. 7-8 첫 줄의 칸 ·
    줄로 답하는 물음은 묶음 `counts` 단계를 부른다."""
    registry = picker.load_registry(PROJECT_ROOT / picker.REGISTRY)
    changes = picker.Changes("앞", "뒤", (), {}, frozenset())
    todo = (PROJECT_ROOT / picker.TODO).read_text(encoding="utf-8")

    asked = picker.select(registry, changes, todo).ask

    assert asked
    for item in asked:
        assert any(not key.startswith("new:") for key in item["keys"]), item["id"]
        if any(key.startswith(("count:", "line:")) for key in item["keys"]):
            assert "counts" in picker.bundle_steps([item])[0], item["id"]
