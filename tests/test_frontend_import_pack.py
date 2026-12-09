# Purpose: 새 화면 반입 꾸러미(꾸러미 목록 · 표)가 커밋한 잠금 파일 · 결과물과 맞고 빨간 줄이
# 없는지, 합성 입력으로 짓기 · 낡음 · 빨간 줄이 도는지 Node 없이 본다.

"""반입 꾸러미(결정 기록 「운영·배포」 2026-12-09 — 조건 「배포마다 꾸러미 목록 · 표 · 라이선스
전문을 그 판과 함께 저장소에」 · 「빌드마다 라이선스 빨간 줄」).

이 저장소의 꾸러미는 `scripts/build_frontend_import_pack.py --check` 로 본다 — 잠금 파일이나
결과물이 바뀌었는데 다시 짓지 않으면 여기서 실패한다. 합성 시험은 임시 폴더에 작은 잠금 파일 ·
결과물을 지어 짓기 · 낡음 · 빨간 줄을 본다(`node_modules` · Node 없음 — 사내 관문에서도 돈다).
"""

from __future__ import annotations

import base64
import dataclasses
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import build_frontend_import_pack as pack  # noqa: E402
import check_frontend_release as release  # noqa: E402
import export_frontend_licenses as licenses  # noqa: E402


# ---------------------------------------------------------------- 이 저장소의 꾸러미
def test_the_committed_pack_is_current() -> None:
    assert pack.main(["--check"]) == 0, f"`{pack.GENERATOR}` 를 돌려 함께 커밋합니다."


def test_the_committed_release_has_no_red_line() -> None:
    assert pack.red_lines(PROJECT_ROOT, pack.read_facts(PROJECT_ROOT)) == []


def test_the_sbom_refs_are_unique_and_every_dependency_names_a_component() -> None:
    document = json.loads((PROJECT_ROOT / pack.SBOM_NAME).read_text(encoding="utf-8"))
    refs: list[str] = []

    def walk(components: list[dict[str, Any]]) -> None:
        for component in components:
            refs.append(component["bom-ref"])
            walk(component.get("components", []))

    walk(document["components"])
    assert len(refs) == len(set(refs))
    known = set(refs) | {pack.ROOT_REF}
    for row in document["dependencies"]:
        assert row["ref"] in known
        assert set(row["dependsOn"]) <= known, row["ref"]
    assert document["bomFormat"] == "CycloneDX"
    assert document["specVersion"] == "1.5"


def test_the_inner_table_follows_the_license_tool() -> None:
    """한 파일 안에 묶인 꾸러미의 라이선스 · 고지 파일은 `export_frontend_licenses` 가 주인이다 —
    줄이 빠지거나 라이선스가 갈리면 빨간 줄이다."""
    rows = [r for r in licenses.BUNDLED_FILES if not r["path"].endswith(".woff2")]
    assert {r["path"] for r in rows} == set(pack.INNER)


def test_a_dropped_inner_row_is_a_red_line(monkeypatch: pytest.MonkeyPatch) -> None:
    dropped = dict(pack.INNER)
    path = sorted(dropped)[0]
    dropped.pop(path)
    monkeypatch.setattr(pack, "INNER", dropped)

    problems = pack.red_lines(PROJECT_ROOT, pack.read_facts(PROJECT_ROOT))

    assert problems == [f"묶인 꾸러미 표와 BUNDLED_FILES 가 다름 {path}"]


_PLOTLY_FILE = "frontend/node_modules/plotly.js-dist-min/plotly.min.js"
# plotly.min.js 안에서 결과물 고지에 짧은 고지(라이선스 이름 · 저작자)만 든 MIT 꾸러미 아홉.
_SHORT_NOTICE_NINE = {
    "buffer",
    "is-buffer",
    "pad-left",
    "repeat-string",
    "native-promise-only",
    "polybooljs",
    "safe-buffer",
    "assert",
    "object-assign",
}


def test_the_nine_short_notice_packages_carry_a_pinned_original_license_text() -> None:
    """결정 조건 ① 「라이선스 전문을 저장소에」 — 짧은 고지만 든 아홉은 원본 꾸러미의 라이선스
    파일을 `licenses/` 에 두고 생성기가 sha256 을 쥔다. 그 폴더에 쥐지 않은 파일은 없다."""
    items = pack.INNER[_PLOTLY_FILE].items
    with_text = {inner.name for inner in items if inner.text is not None}
    short = {inner.name for inner in items if not inner.full_text}

    assert with_text == short == _SHORT_NOTICE_NINE
    assert all(inner.version for inner in items), "판은 plotly 가 실은 판을 찾아 적는다"
    assert pack.license_text_problems(PROJECT_ROOT) == []
    folder = PROJECT_ROOT / pack.LICENSE_DIR
    present = {p.relative_to(PROJECT_ROOT).as_posix() for p in folder.iterdir()}
    assert present == set(pack.license_texts())
    assert all(len(shas) == 1 for shas in pack.license_texts().values())


def test_the_plotly_inner_versions_follow_the_host_version_they_were_found_for(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """plotly 를 올리면 안에 든 꾸러미 판 · 전문을 다시 찾는다 — 찾은 판과 잠금 파일 판이 다르면
    빨간 줄이다."""
    moved = dict(pack.INNER)
    moved[_PLOTLY_FILE] = dataclasses.replace(moved[_PLOTLY_FILE], host_version="3.6.0")
    monkeypatch.setattr(pack, "INNER", moved)

    problems = pack.red_lines(PROJECT_ROOT, pack.read_facts(PROJECT_ROOT))

    assert problems == [
        "묶은 꾸러미 plotly.js-dist-min 의 잠금 파일 판(3.7.0)이 안에 든 꾸러미 판 · 전문을 찾은"
        " 판(3.6.0)과 다름"
    ]


def test_a_notice_without_a_licence_file_is_not_called_a_full_text() -> None:
    """native-promise-only 는 원본에 라이선스 파일이 없어 README 의 라이선스 절을 그대로 둔다 —
    표 B · B-1 · 꾸러미 목록이 그것을 「전문」 이라 부르지 않고 「원본 고지 그대로(전문 파일 없음 —
    MIT)」 라 부른다. 나머지 여덟 파일만 전문이다."""
    name = "원본 고지 그대로(전문 파일 없음 — MIT)"
    items = pack.INNER[_PLOTLY_FILE].items
    notices = {inner.name for inner in items if inner.text is not None and not inner.text.full}
    table = (PROJECT_ROOT / pack.TABLE_NAME).read_text(encoding="utf-8")
    rows = [line for line in table.splitlines() if "`native-promise-only`" in line]
    document = json.loads((PROJECT_ROOT / pack.SBOM_NAME).read_text(encoding="utf-8"))
    plotly = next(c for c in document["components"] if c["name"] == "plotly.js-dist-min")
    npo = next(c for c in plotly["components"] if c["name"] == "native-promise-only")

    assert notices == {"native-promise-only"}
    assert len(rows) == 2 and all(name in row and "전문 B-1" not in row for row in rows), rows
    assert "| 전문 |" not in rows[1]
    assert "(전문 8 · 원본 고지 그대로 1)" in table
    kinds = {p["name"]: p["value"] for p in npo["properties"]}
    assert kinds["capa:license-text.kind"] == name
    assert set(pack.license_text_names().values()) == {"라이선스 전문", name}


# ---------------------------------------------------------------- 합성 입력
_INTEGRITY = "sha512-" + base64.b64encode(bytes(range(64))).decode()


def _lock(beta: str = "1.0.0") -> dict[str, Any]:
    return {
        "name": "demo-frontend",
        "lockfileVersion": 3,
        "packages": {
            "": {
                "name": "demo-frontend",
                "dependencies": {"alpha": "1.0.0", "@demo/gamma": "3.0.0"},
                "devDependencies": {"devtool": "2.0.0"},
            },
            "node_modules/alpha": {
                "version": "1.0.0",
                "resolved": "https://registry.npmjs.org/alpha/-/alpha-1.0.0.tgz",
                "integrity": _INTEGRITY,
                "license": "MIT",
                "dependencies": {"beta": beta},
            },
            "node_modules/beta": {"version": beta, "license": "ISC"},
            "node_modules/@demo/gamma": {"version": "3.0.0", "license": "(MIT OR Apache-2.0)"},
            "node_modules/devtool": {"version": "2.0.0", "dev": True, "license": "MIT"},
        },
    }


_NOTICE = (
    "# Licenses\n\nThe app bundles dependencies which contain the following licenses:\n\n"
    "## @demo/gamma - 3.0.0 ((MIT OR Apache-2.0))\n\n"
    "## alpha - 1.0.0 (MIT)\n\nMIT License\n\nCopyright (c) demo\n\n"
    "# 꾸러미가 아닌 결과물 파일 · 꾸러미 한 파일 안에 묶인 꾸러미\n\n## 글꼴 — OFL-1.1\n\n본문\n"
)


def _tree(root: Path, *, script: str = "export const a=1;", notice: str = _NOTICE) -> None:
    front = root / "frontend"
    (front / "release" / "assets").mkdir(parents=True, exist_ok=True)
    (front / "release" / ".vite").mkdir(exist_ok=True)
    (front / "package-lock.json").write_text(json.dumps(_lock()), encoding="utf-8")
    (front / "package.json").write_text(
        json.dumps(
            {
                "name": "demo-frontend",
                "version": "0.0.0",
                "packageManager": "npm@10.9.11",
                "dependencies": {"alpha": "1.0.0", "@demo/gamma": "3.0.0"},
            }
        ),
        encoding="utf-8",
    )
    (front / ".nvmrc").write_text("22.22.1\n", encoding="utf-8", newline="\n")
    (front / "release" / "index.html").write_text(
        '<script type="module" src="/assets/app.js"></script>', encoding="utf-8"
    )
    (front / "release" / "assets" / "app.js").write_text(script, encoding="utf-8")
    (front / "release" / ".vite" / "license.md").write_text(notice, encoding="utf-8", newline="\n")
    (root / release.LISTING_NAME).write_text(
        release.render_listing(root), encoding="utf-8", newline="\n"
    )


@pytest.fixture
def synthetic(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(licenses, "BUNDLED_FILES", ())
    monkeypatch.setattr(pack, "INNER", {})
    _tree(tmp_path)
    return tmp_path


def test_the_pack_is_written_then_checks_clean(synthetic: Path) -> None:
    assert pack.main(["--check"], root=synthetic) == 1
    assert pack.main([], root=synthetic) == 0
    assert pack.main(["--check"], root=synthetic) == 0

    document = json.loads((synthetic / pack.SBOM_NAME).read_text(encoding="utf-8"))
    by_name = {c["name"]: c for c in document["components"]}
    assert set(by_name) == {"alpha", "@demo/gamma"}, "결과물 고지에 든 꾸러미만 싣는다"
    assert by_name["@demo/gamma"]["purl"] == "pkg:npm/%40demo/gamma@3.0.0"
    assert by_name["@demo/gamma"]["licenses"] == [{"expression": "(MIT OR Apache-2.0)"}]
    assert by_name["alpha"]["licenses"] == [{"license": {"id": "MIT"}}]
    assert by_name["alpha"]["hashes"] == [{"alg": "SHA-512", "content": bytes(range(64)).hex()}]
    assert by_name["alpha"]["externalReferences"][0]["type"] == "distribution"
    assert "timestamp" not in document["metadata"], "시각을 적지 않는다 — 같은 입력이면 같은 바이트"
    table = (synthetic / pack.TABLE_NAME).read_text(encoding="utf-8")
    assert "## A. 결과물에 드는 npm 꾸러미 — 2개" in table
    assert "| `@demo/gamma` | 3.0.0 | (MIT OR Apache-2.0) | 직접 | 원문 없음 |" in table
    assert "## E. 잠금 파일의 런타임 항목이지만 결과물에 들지 않는 것 — 1개" in table
    assert "## F. 개발 도구 — 결과물에 들지 않음 · 반입 대상 아님 — 1개" in table


def test_the_same_inputs_give_the_same_bytes(synthetic: Path) -> None:
    first, _ = pack.render(synthetic)
    second, _ = pack.render(synthetic)

    assert first == second


def test_a_changed_lock_file_makes_the_pack_stale(synthetic: Path) -> None:
    assert pack.main([], root=synthetic) == 0
    (synthetic / pack.LOCK_NAME).write_text(json.dumps(_lock(beta="1.0.1")), encoding="utf-8")

    assert pack.main(["--check"], root=synthetic) == 1


def test_a_rebuilt_release_makes_the_pack_stale(synthetic: Path) -> None:
    assert pack.main([], root=synthetic) == 0
    _tree(synthetic, script="export const a=2;")

    assert pack.main(["--check"], root=synthetic) == 1


def test_a_left_over_file_in_the_pack_folder_is_named(
    synthetic: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert pack.main([], root=synthetic) == 0
    (synthetic / pack.PACK_DIR / "old.md").write_text("옛", encoding="utf-8")

    assert pack.main(["--check"], root=synthetic) == 1
    assert "남음: docs/react/import_pack/old.md" in capsys.readouterr().out
    assert pack.main([], root=synthetic) == 0
    assert not (synthetic / pack.PACK_DIR / "old.md").exists()


@pytest.mark.parametrize(
    ("script", "notice", "expected"),
    [
        (
            "/*! license: GPL-3.0 */export const a=1;",
            _NOTICE,
            "결과물 assets/app.js 에 GPL 계열 · 상용 제한 낱말 GPL-3.0",
        ),
        (
            "export const a=1;",
            _NOTICE.replace("## alpha - 1.0.0 (MIT)", "## alpha - 1.0.0 (Apache-2.0)"),
            "결과물 고지의 라이선스가 잠금 파일과 다름 alpha@1.0.0 Apache-2.0 ≠ MIT",
        ),
        (
            "export const a=1;",
            _NOTICE.replace("## alpha - 1.0.0 (MIT)", "## delta - 9.0.0 (MIT)"),
            "결과물 고지의 delta@9.0.0 이 잠금 파일에 없음",
        ),
        (
            "export const a=1;",
            _NOTICE.replace("## alpha - 1.0.0 (MIT)", "## devtool - 2.0.0 (MIT)"),
            "개발 항목이 결과물에 묶임 devtool@2.0.0",
        ),
    ],
)
def test_a_red_line_stops_the_pack(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    script: str,
    notice: str,
    expected: str,
) -> None:
    monkeypatch.setattr(licenses, "BUNDLED_FILES", ())
    monkeypatch.setattr(pack, "INNER", {})
    _tree(tmp_path, script=script, notice=notice)

    assert pack.main([], root=tmp_path) == 1
    assert expected in capsys.readouterr().out
    assert not (tmp_path / pack.PACK_DIR).exists(), "빨간 줄이면 짓지 않는다"


def test_a_lock_license_outside_the_allow_list_is_a_red_line(
    synthetic: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lock = _lock()
    lock["packages"]["node_modules/beta"]["license"] = "GPL-3.0-only"
    (synthetic / pack.LOCK_NAME).write_text(json.dumps(lock), encoding="utf-8")

    assert pack.main(["--check"], root=synthetic) == 1
    assert "runtime beta@1.0.0 GPL-3.0-only" in capsys.readouterr().out


def test_the_notice_reader_stops_at_the_other_section() -> None:
    found = pack.read_bundled(_NOTICE)

    assert [(b.name, b.version, b.license, b.has_text) for b in found] == [
        ("@demo/gamma", "3.0.0", "(MIT OR Apache-2.0)", False),
        ("alpha", "1.0.0", "MIT", True),
    ]


# ---------------------------------------------------------------- 합성 입력 — 원본 라이선스 전문
_INNER_PATH = "frontend/node_modules/alpha/dist/alpha.js"
_OMEGA_TEXT = b"MIT License\n\nCopyright (c) demo omega\n"
_OMEGA_FILE = f"{pack.LICENSE_DIR}/omega.txt"


def _inner(*, host_version: str | None = "1.0.0", text: bool = True) -> dict[str, Any]:
    pinned = pack.LicenseText(
        "licenses/omega.txt",
        hashlib.sha256(_OMEGA_TEXT).hexdigest(),
        "합성 원본 omega-2.0.0.tgz 의 package/LICENSE",
        "합성 근거",
    )
    item = pack.InnerItem("omega", "MIT", version="2.0.0", text=pinned if text else None)
    return {
        _INNER_PATH: pack.InnerFile(items=(item,), version_note="합성", host_version=host_version)
    }


@pytest.fixture
def with_text(synthetic: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """alpha 의 묶은 파일 안에 omega(짧은 고지 · 원본 전문 파일 하나)가 든 합성 꾸러미."""
    row = {
        "path": _INNER_PATH,
        "name": "alpha 1.0.0 안에 묶인 꾸러미(omega)",
        "license": "MIT",
        "notice": "frontend/src/demo-notices.txt",
        "source": "합성",
    }
    monkeypatch.setattr(licenses, "BUNDLED_FILES", (row,))
    monkeypatch.setattr(pack, "INNER", _inner())
    (synthetic / pack.LICENSE_DIR).mkdir(parents=True)
    (synthetic / _OMEGA_FILE).write_bytes(_OMEGA_TEXT)
    return synthetic


def test_a_pinned_license_text_is_listed_and_neither_written_nor_removed(with_text: Path) -> None:
    assert pack.main([], root=with_text) == 0
    assert pack.main(["--check"], root=with_text) == 0

    assert (with_text / _OMEGA_FILE).read_bytes() == _OMEGA_TEXT, "받은 원본은 바이트 그대로"
    sha = hashlib.sha256(_OMEGA_TEXT).hexdigest()
    table = (with_text / pack.TABLE_NAME).read_text(encoding="utf-8")
    assert "### B-1. 짧은 고지만 든 꾸러미의 원본 라이선스 전문 — 1줄 · 파일 1개" in table
    assert f"| [`licenses/omega.txt`](licenses/omega.txt) | `{sha}` |" in table
    document = json.loads((with_text / pack.SBOM_NAME).read_text(encoding="utf-8"))
    alpha = next(c for c in document["components"] if c["name"] == "alpha")
    (omega,) = alpha["components"]
    assert omega["bom-ref"] == "alpha@1.0.0/bundled/omega@2.0.0"
    properties = {p["name"]: p["value"] for p in omega["properties"]}
    assert properties["capa:license-text"] == _OMEGA_FILE
    assert properties["capa:license-text.sha256"] == sha
    alpha_row = next(r for r in document["dependencies"] if r["ref"] == "alpha@1.0.0")
    assert omega["bom-ref"] in alpha_row["dependsOn"]


def test_a_missing_license_text_is_a_red_line(
    with_text: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert pack.main([], root=with_text) == 0
    (with_text / _OMEGA_FILE).unlink()

    assert pack.main(["--check"], root=with_text) == 1
    assert f"라이선스 전문 파일 빠짐 {_OMEGA_FILE}" in capsys.readouterr().out
    assert pack.main([], root=with_text) == 1, "빨간 줄이면 짓지 않는다"


def test_a_changed_license_text_is_a_red_line_and_is_not_restored(
    with_text: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert pack.main([], root=with_text) == 0
    edited = _OMEGA_TEXT.replace(b"demo omega", b"someone else")
    (with_text / _OMEGA_FILE).write_bytes(edited)

    assert pack.main(["--check"], root=with_text) == 1
    out = capsys.readouterr().out
    assert (
        f"라이선스 전문 파일 바뀜 {_OMEGA_FILE} sha256 {hashlib.sha256(edited).hexdigest()}" in out
    )
    assert pack.main([], root=with_text) == 1
    assert (with_text / _OMEGA_FILE).read_bytes() == edited, "생성기는 원본을 고쳐 쓰지 않는다"


def test_an_unlisted_file_in_the_license_folder_is_left_over(
    with_text: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert pack.main([], root=with_text) == 0
    (with_text / pack.LICENSE_DIR / "stray.txt").write_text("옛", encoding="utf-8")

    assert pack.main(["--check"], root=with_text) == 1
    assert f"남음: {pack.LICENSE_DIR}/stray.txt" in capsys.readouterr().out
    assert pack.main([], root=with_text) == 0
    assert not (with_text / pack.LICENSE_DIR / "stray.txt").exists()
    assert (with_text / _OMEGA_FILE).read_bytes() == _OMEGA_TEXT


@pytest.mark.parametrize(
    ("inner", "expected"),
    [
        (
            _inner(text=False),
            "묶인 꾸러미 omega 의 라이선스 전문 없음(고지는 짧은 고지뿐 · licenses/ 에 원본 파일"
            " 없음)",
        ),
        (
            _inner(host_version="0.9.0"),
            "묶은 꾸러미 alpha 의 잠금 파일 판(1.0.0)이 안에 든 꾸러미 판 · 전문을 찾은 판(0.9.0)과"
            " 다름",
        ),
    ],
)
def test_a_short_notice_without_text_or_a_moved_host_is_a_red_line(
    with_text: Path, monkeypatch: pytest.MonkeyPatch, inner: dict[str, Any], expected: str
) -> None:
    monkeypatch.setattr(pack, "INNER", inner)

    assert pack.red_lines(with_text, pack.read_facts(with_text)) == [expected]


def test_a_missing_notice_kept_as_is_is_named_as_a_notice(
    with_text: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """원본에 라이선스 파일이 없어 고지를 그대로 둔 파일은 표 · `--check` 가 전문이라 부르지
    않는다."""
    notice = pack.LicenseText(
        "licenses/omega.txt",
        hashlib.sha256(_OMEGA_TEXT).hexdigest(),
        "합성 원본 omega-2.0.0.tgz 의 package/README.md 끝 절",
        "합성 근거",
        full=False,
    )
    item = pack.InnerItem("omega", "MIT", version="2.0.0", text=notice)
    inner_file = pack.InnerFile(items=(item,), version_note="합성", host_version="1.0.0")
    monkeypatch.setattr(pack, "INNER", {_INNER_PATH: inner_file})
    assert pack.main([], root=with_text) == 0

    table = (with_text / pack.TABLE_NAME).read_text(encoding="utf-8")
    title = "원본 라이선스 글 — 1줄 · 파일 1개(전문 0 · 원본 고지 그대로 1)"
    assert f"### B-1. 짧은 고지만 든 꾸러미의 {title}" in table
    assert "| 원본 고지 그대로(전문 파일 없음 — MIT) |" in table
    (with_text / _OMEGA_FILE).unlink()
    assert pack.main(["--check"], root=with_text) == 1
    out = capsys.readouterr().out
    assert f"원본 고지 그대로(전문 파일 없음 — MIT) 파일 빠짐 {_OMEGA_FILE}" in out
    assert "라이선스 전문 파일 빠짐" not in out
