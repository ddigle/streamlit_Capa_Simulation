# Purpose: 커밋한 새 화면 결과물과 그 그물(지문 목록 · 정책 · 빌더 · 줄끝)을 Node 없이 본다.

"""새 화면 결과물 싣기(장부 A3 — 사내 관문에서도 돈다, Node 없음).

결과물(`frontend/release/`)은 사외에서 지어 커밋하고 배포 ZIP · 이미지에 그대로 실린다. 사내 ·
이미지에는 Node 가 없어 「받은 결과물이 커밋된 대로인가 · 정책에 맞는가」 를 파이썬이 본다
(`scripts/check_frontend_release.py`). 결과물이 없는 판(지금 앱만 싣는 main)은 볼 것이 없어
그대로 지난다.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import build_deploy_package  # noqa: E402
import check_frontend_release as release  # noqa: E402

GOOD_INDEX = (
    '<!doctype html><html lang="ko"><head>'
    '<script type="module" crossorigin src="/assets/index-abc.js"></script>'
    '<link rel="stylesheet" crossorigin href="/assets/index-abc.css">'
    "</head><body><div id=root></div></body></html>"
)

GOOD_VILLAGE = (
    '<!doctype html><html lang="ko"><head>'
    '<script type="module" crossorigin src="/assets/village-abc.js"></script>'
    "</head><body><canvas id=cv></canvas></body></html>"
)


def _fake_release(root: Path, *, listing: bool = True) -> Path:
    folder = root / release.RELEASE_NAME
    (folder / "assets").mkdir(parents=True)
    (folder / ".vite").mkdir()
    (folder / "index.html").write_text(GOOD_INDEX, encoding="utf-8")
    (folder / "assets" / "index-abc.js").write_text(
        'const ns="http://www.w3.org/2000/svg";import("./chunk-1.js");', encoding="utf-8"
    )
    (folder / "assets" / "chunk-1.js").write_text("export const x=1;", encoding="utf-8")
    (folder / "assets" / "index-abc.css").write_text(
        "@font-face{src:url(/assets/f.woff2)}", encoding="utf-8"
    )
    (folder / "assets" / "f.woff2").write_bytes(b"\x00\x01font\r\n")
    (folder / ".vite" / "manifest.json").write_text(
        json.dumps(
            {"index.html": {"file": "assets/index-abc.js", "css": ["assets/index-abc.css"]}}
        ),
        encoding="utf-8",
    )
    if listing:
        (root / release.LISTING_NAME).write_text(release.render_listing(root), encoding="utf-8")
    return folder


# ---------------------------------------------------------------- 이 저장소의 결과물
def test_the_committed_release_matches_its_listing_and_the_policy() -> None:
    assert release.problems(PROJECT_ROOT) == []


def test_the_release_and_its_listing_are_both_tracked() -> None:
    """결과물을 커밋하는 판은 지문 목록도 함께 커밋한다(한쪽만 있으면 사내 대조가 선다/안 선다가
    갈린다)."""
    tracked = subprocess.run(
        ["git", "ls-files", "--", release.RELEASE_NAME, release.LISTING_NAME],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout.splitlines()
    files = [path for path in tracked if path.startswith(release.RELEASE_NAME + "/")]

    assert (release.LISTING_NAME in tracked) == bool(files)
    if files:
        listed = release.read_listing((PROJECT_ROOT / release.LISTING_NAME).read_text("utf-8"))
        assert sorted(path.removeprefix(release.RELEASE_NAME + "/") for path in files) == sorted(
            listed
        )


def test_the_listing_is_the_sha256sum_form_in_name_order() -> None:
    text = (PROJECT_ROOT / release.LISTING_NAME).read_text(encoding="utf-8")
    names = [line.split("  ", 1)[1] for line in text.splitlines()]

    assert names == sorted(names)
    assert "index.html" in names and ".vite/license.md" in names
    assert not any(name.endswith(".map") or name == ".reform-built-sha" for name in names)
    assert text.endswith("\n") and "\r" not in text


# ---------------------------------------------------------------- 검사 그물(합성 결과물)
def test_a_clean_fake_release_passes(tmp_path: Path) -> None:
    _fake_release(tmp_path)

    assert release.listing_problems(tmp_path) == []
    assert [line for line in release.policy_problems(tmp_path) if "라이선스" not in line] == []


def test_nothing_to_check_without_a_release(tmp_path: Path) -> None:
    assert release.listing_problems(tmp_path) == []
    assert release.policy_problems(tmp_path) == []


def test_missing_extra_and_changed_files_are_named(tmp_path: Path) -> None:
    folder = _fake_release(tmp_path)
    (folder / "assets" / "chunk-1.js").unlink()
    (folder / "assets" / "extra.js").write_text("1", encoding="utf-8")
    (folder / "assets" / "f.woff2").write_bytes(b"\x00\x01font\n")

    assert release.listing_problems(tmp_path) == [
        "빠짐 assets/chunk-1.js",
        "남음 assets/extra.js",
        "다름 assets/f.woff2",
    ]


def test_a_release_without_a_listing_or_with_a_broken_one_fails(tmp_path: Path) -> None:
    _fake_release(tmp_path, listing=False)
    assert release.listing_problems(tmp_path) == [f"{release.LISTING_NAME} 이 없는데 결과물이 있음"]

    (tmp_path / release.LISTING_NAME).write_text("짧은 줄\n", encoding="utf-8")
    assert "꼴이 어긋남" in release.listing_problems(tmp_path)[0]


@pytest.mark.parametrize(
    ("relative", "text", "expected"),
    [
        (
            "index.html",
            GOOD_INDEX.replace("</head>", '<link href="https://fonts.example.invalid/a.css">'),
            "바깥 주소",
        ),
        ("index.html", GOOD_INDEX.replace('src="/assets/', 'src="./assets/'), "접두"),
        ("index.html", GOOD_INDEX.replace("index-abc.css", "gone.css"), "가리키는 파일이 없음"),
        ("assets/index-abc.css", "@import url('//cdn.example.invalid/x.css');", "CSS"),
        ("assets/index-abc.css", "a{background:url(https://x.example.invalid/a.png)}", "CSS"),
        ("assets/chunk-1.js", 'import("https://cdn.example.invalid/m.js")', "모듈을 받아 옴"),
        (
            "assets/chunk-1.js",
            "export const x=1;\n//# sourceMappingURL=chunk-1.js.map",
            "소스 지도",
        ),
        ("assets/chunk-1.js.map", "{}", "소스 지도"),
    ],
)
def test_a_policy_break_is_named(tmp_path: Path, relative: str, text: str, expected: str) -> None:
    folder = _fake_release(tmp_path)
    (folder / relative).write_text(text, encoding="utf-8")

    found = release.policy_problems(tmp_path)

    assert any(expected in line for line in found), found


def test_namespace_and_document_addresses_in_js_are_not_fetches(tmp_path: Path) -> None:
    """JS 글 속 이름공간 · 오류 설명 주소는 받아 오는 주소가 아니다 — 모듈 import 만 본다."""
    folder = _fake_release(tmp_path)
    (folder / "assets" / "chunk-1.js").write_text(
        'const a="https://react.dev/errors/1";const b="http://www.w3.org/1999/xlink";',
        encoding="utf-8",
    )

    assert not any("JS" in line for line in release.policy_problems(tmp_path))


def _add_village(folder: Path, page: str = GOOD_VILLAGE) -> None:
    """둘째 입구(커뮤니티 게임 문서)를 가짜 결과물에 더한다 — 이름표에도 입구로 싣는다."""
    (folder / "village.html").write_text(page, encoding="utf-8")
    (folder / "assets" / "village-abc.js").write_text("export const v=1;", encoding="utf-8")
    manifest = folder / ".vite" / "manifest.json"
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    entries["village.html"] = {"file": "assets/village-abc.js", "isEntry": True}
    manifest.write_text(json.dumps(entries), encoding="utf-8")


def test_a_second_entry_page_passes_the_same_net(tmp_path: Path) -> None:
    folder = _fake_release(tmp_path, listing=False)
    _add_village(folder)
    (tmp_path / release.LISTING_NAME).write_text(release.render_listing(tmp_path), encoding="utf-8")

    assert release.entry_pages(tmp_path) == ["index.html", "village.html"]
    assert release.problems(tmp_path) == []


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        (
            GOOD_VILLAGE.replace("</head>", '<link href="https://fonts.example.invalid/a.css">'),
            "입구 문서 village.html: 바깥 주소",
        ),
        (
            GOOD_VILLAGE.replace('src="/assets/', 'src="/village/'),
            "입구 문서 village.html: 스크립트 주소가 접두",
        ),
        (
            GOOD_VILLAGE.replace("village-abc.js", "village-gone.js"),
            "입구 문서 village.html: 가리키는 파일이 없음",
        ),
        (
            "<!doctype html><html><body>inline only</body></html>",
            "입구 문서 village.html: 스크립트 주소가 접두",
        ),
    ],
)
def test_a_second_entry_page_break_is_named(tmp_path: Path, page: str, expected: str) -> None:
    folder = _fake_release(tmp_path)
    _add_village(folder, page)

    found = release.policy_problems(tmp_path)

    assert any(expected in line for line in found), found


def test_an_entry_page_named_in_the_manifest_must_exist(tmp_path: Path) -> None:
    folder = _fake_release(tmp_path)
    _add_village(folder)
    (folder / "village.html").unlink()

    assert any(
        "이름표의 입구 문서가 없음 village.html" in line
        for line in release.policy_problems(tmp_path)
    )


def test_the_builder_stops_before_the_list_when_the_release_drifts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """빌더는 ZIP 을 만들기 전에 결과물 검사를 한 번 더 본다 — 어긋나면 목록도 내지 않고 멈춘다."""
    folder = _fake_release(tmp_path)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "--", "."], check=True)
    monkeypatch.setattr(build_deploy_package, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(build_deploy_package, "frontend_release_problems", release.listing_problems)

    assert build_deploy_package.main(["--list-only"]) == 0
    capsys.readouterr()
    (folder / "assets" / "chunk-1.js").write_text("바뀜", encoding="utf-8")

    assert build_deploy_package.main(["--list-only"]) == 1
    assert "다름 assets/chunk-1.js" in capsys.readouterr().err


def test_the_builder_runs_the_full_check() -> None:
    assert build_deploy_package.frontend_release_problems(PROJECT_ROOT) == release.problems(
        PROJECT_ROOT
    )


# ---------------------------------------------------------------- 줄끝 · 무시 목록
def test_the_release_rule_is_the_last_line_of_gitattributes() -> None:
    """결과물은 빌드한 바이트 그대로 — `-text -diff` 를 맨 끝에 둬야 `*.json` · `*.md` 가 다시
    text 가 되지 않는다(사내 Windows 작업 트리 · 사본 트리도 커밋 바이트 그대로)."""
    lines = [
        line
        for line in (PROJECT_ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    assert lines[-1] == "frontend/release/** -text -diff"
    checked = subprocess.run(
        [
            "git",
            "check-attr",
            "text",
            "--",
            "frontend/release/.vite/manifest.json",
            "frontend/release/.vite/license.md",
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout.splitlines()
    assert all(line.endswith("text: unset") for line in checked), checked


def test_the_release_is_neither_ignored_nor_left_out_of_the_image() -> None:
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", "--no-index", "frontend/release/index.html"],
        cwd=PROJECT_ROOT,
        check=False,
    )
    assert ignored.returncode == 1, "결과물은 커밋한다(무시 목록에 없다)"
    assert "release/" not in (PROJECT_ROOT / "frontend" / ".gitignore").read_text("utf-8").split()


def test_the_listing_digest_is_the_reproduce_document_digest() -> None:
    """반입 첨부 ⑤ 의 「지문 다시 뜨기」(파일마다 sha256 목록을 다시 sha256) 와 같은 셈이 이
    목록에서 나온다 — 사람이 `sha256sum -c` 로 견줄 수 있는 꼴."""
    text = (PROJECT_ROOT / release.LISTING_NAME).read_text(encoding="utf-8")
    folder = PROJECT_ROOT / release.RELEASE_NAME
    for line in text.splitlines()[:5]:
        digest, name = line.split("  ", 1)
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest
