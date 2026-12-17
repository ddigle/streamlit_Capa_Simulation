# Purpose: 개선 접두가 다른 접두 · 정리 · 모듈 파일과 겹치지 않고 import 경계를 지키는지 본다.

"""`improve/` 접두의 그물 넷 — ⓐ 다른 접두와 서로 밖 · ⓑ 하루 정리가 나열 · 지우기를 하지 않음 ·
ⓒ 모듈 파일 이름이 닿지 못함 · ⓓ `improve*` 모듈은 `io.object_storage` · `streamlit` 을 들이지
않음(능력 값은 `io/bucket_place` 가 준다 — 그물의 예외). 값은 모두 합성이다."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from object_store_fakes import FakeStore, fake_client

from capa_simulation import module_helpers
from capa_simulation import object_sync_engine as engine
from capa_simulation.audit import layout as audit_layout
from capa_simulation.io import bdq_login_store, improve_store, village_saves
from capa_simulation.services import object_storage_manifest as manifest

S = improve_store
SOURCE = Path(__file__).resolve().parents[1] / "src" / "capa_simulation"
STORAGE = "capa_simulation.io.object_storage"
TOKEN = "0123456789abcdef" * 2


def _keys() -> list[str]:
    """개선 키 꼴마다 하나씩(번호 · 판은 끝값까지)."""
    top = S.NUMBER_MAX
    return [
        S.INDEX_KEY,
        S.card_key(1, 1),
        S.card_key(top, top),
        S.purged_key(12),
        S.photo_key(12, 3, "v"),
        S.photo_key(top, top, "t"),
        S.category_key(1),
        S.probe_key(TOKEN),
        *S.purge_keys(7, last_rev=2, photo_next=1),
    ]


def _others() -> tuple[str, ...]:
    return (
        *manifest.PRUNE_PREFIXES,
        manifest.HEAD_PREFIX,
        *(manifest.snapshot_prefix(name) for name in manifest.DATASET_NAMES),
        *(manifest.writer_key(name) for name in manifest.DATASET_NAMES),
        audit_layout.PREFIX,
        "audit/",
        module_helpers.S3_KEY_PREFIX,
        bdq_login_store.SECRETS_PREFIX,
        "access/",
        "extra_process/",
        village_saves.PREFIX,
    )


def test_a_improve_keys_sit_outside_every_other_prefix() -> None:
    for key in _keys():
        assert key.startswith(S.PREFIX), key
        assert key.isascii() and ".." not in key and "//" not in key, key
        for prefix in _others():
            assert prefix, "빈 접두는 버킷 전체를 덮는다"
            assert not key.startswith(prefix), prefix
            assert not prefix.startswith(S.PREFIX), prefix
    assert not S.PREFIX.startswith(_others())


def test_b_the_daily_prune_neither_lists_nor_deletes_improve_keys() -> None:
    fake = FakeStore()
    for key in _keys():
        fake.objects[key] = b"{}"
        fake.modified[key] = "2026-01-01T00:00:00+00:00"
    engine.prune(fake_client(fake), keep_days=1, include_orphans=True)
    assert set(_keys()) <= set(fake.objects)
    listed = [
        call[call.index("--prefix") + 1] for call in map(list, fake.calls) if "--prefix" in call
    ]
    assert set(manifest.PRUNE_PREFIXES) <= set(listed), "정리가 정말 훑었다"
    for prefix in listed:
        assert prefix and not any(key.startswith(prefix) for key in _keys()), prefix


@pytest.mark.parametrize(
    "name",
    [
        "../improve/index.json",
        "a/../../improve/index.json",
        "/improve/index.json",
        "..\\improve\\index.json",
        "improve/../../improve/cards/1/r000001.json",
    ],
)
def test_c_module_file_names_cannot_reach_improve_keys(name: str) -> None:
    if module_helpers.valid_s3_name(name):
        assert not module_helpers.s3_object_key("demo_mod", name).startswith(S.PREFIX)
    key = module_helpers.s3_object_key("demo_mod", "improve/index.json")
    assert not key.startswith(S.PREFIX)


def _imports(path: Path, root: Path = SOURCE.parent) -> set[str]:
    """그 파일이 들이는 모듈 이름 — 함수 안 import 까지 나무 전체를 훑는다. 상대 import 는 그
    파일의 꾸러미 기준으로 편다."""
    package = path.relative_to(root).with_suffix("").parts[:-1]
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            parts = list(package[: len(package) - node.level + 1]) if node.level else []
            base = ".".join([*parts, node.module] if node.module else parts)
            found.add(base)
            found.update(f"{base}.{alias.name}" for alias in node.names)
    return found


def _improve_files() -> list[Path]:
    return sorted(SOURCE.rglob("improve*.py"))


def _bad(found: set[str]) -> list[str]:
    return sorted(
        name
        for name in found
        if name == STORAGE or name.startswith(f"{STORAGE}.") or name.split(".")[0] == "streamlit"
    )


def test_d_improve_modules_do_not_import_object_storage_or_streamlit() -> None:
    files = _improve_files()
    assert {"improve_store.py", "improve_jpeg.py"} <= {path.name for path in files}
    for path in files:
        assert _bad(_imports(path)) == [], path


@pytest.mark.parametrize(
    "text",
    [
        "def f() -> None:\n    from . import object_storage\n",
        "def f() -> None:\n    from .object_storage import load_settings\n",
        "import capa_simulation.io.object_storage as storage\n",
        "from capa_simulation.io import object_storage\n",
        "class A:\n    def f(self) -> None:\n        import streamlit as st\n",
        "from streamlit import session_state\n",
    ],
)
def test_d_the_net_sees_every_import_shape(tmp_path: Path, text: str) -> None:
    sample = tmp_path / "capa_simulation" / "io" / "improve_sample.py"
    sample.parent.mkdir(parents=True)
    sample.write_text(text, encoding="utf-8")
    assert _bad(_imports(sample, tmp_path)) != []


def test_d_bucket_place_is_the_one_exception() -> None:
    assert _bad(_imports(SOURCE / "io" / "bucket_place.py")) == [STORAGE]
    assert "capa_simulation.io.bucket_place" in _imports(SOURCE / "io" / "improve_store.py")
