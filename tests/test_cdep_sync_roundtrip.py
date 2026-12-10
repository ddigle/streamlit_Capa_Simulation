# Purpose: C-DEP 새 서버 저장이 버킷에 올라가 새 pod 가 받는 왕복과 동기화 펼침 판정을 지킨다.

"""C-DEP 새 서버 ↔ 정본 버킷 왕복(장부 G2) — 가짜 S3 위, pod 마다 새 프로세스.

부모는 가짜 S3(`scripts/s3_mock_store.py`)만 띄우고 단언한다. 일은 모두 자식(`tests/cdep_pod.py`)이
한다 — 저장소 `data/` 를 자식마다 다른 tmp 로 옮겨 pod 의 빈 디스크를 흉내 낸다.

1. 사내 PC 의 첫 올리기(`init`) — 빈 두 DB 를 마이그레이션해 세대를 하나 낸다.
2. pod A 시작 스크립트의 받기(`boot-pull` — 앱과 다른 프로세스, 펜스로 세대 +1).
3. pod A 새 서버 — C-DEP 표지 · `managed` 로 `start_object_sync` → `install_drive_source`(장부
   G3) → 새 서버(`data/`, 꽂기 연습) → 창구로 VOC 글 하나 저장 → 「지금 올리기」 → 원격 머리가
   오른다. 꽂힌 Drive 원천은 누를 때 놓는 자리(`extra_process/`)에 닿는다.
4. pod B(새 빈 디스크)의 받기 → 그 글이 있다.

실제 `aws` 왕복은 `test_object_storage_real_aws.py`(CI 밖)가 본다.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from child_env import narrow_child_env

from capa_simulation import settings, sync_boot
from capa_simulation.api import data_place, host
from capa_simulation.api.app import remember_data_dir
from capa_simulation.auth import names
from capa_simulation.extra_process_drive import DRIVE_KEYS
from capa_simulation.io import object_storage
from capa_simulation.persistence import sync_state

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from s3_mock_store import MockStore, start_mock  # noqa: E402

POD = PROJECT_ROOT / "tests" / "cdep_pod.py"
STDERR_TAIL_CHARS = 200


@pytest.fixture
def bucket() -> Iterator[SimpleNamespace]:
    store = MockStore()
    server, endpoint = start_mock(store)
    try:
        yield SimpleNamespace(store=store, endpoint=endpoint)
    finally:
        server.shutdown()
        server.server_close()


def _pod(
    bucket: SimpleNamespace,
    base: Path,
    role: str,
    name: str,
    *extra: str,
    more_env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """pod 하나의 한 걸음 — 그 pod 의 `data/` 는 `base/name`, 임시 · 홈은 그 옆."""
    store = bucket.store
    scratch = base / f"{name}-tmp"
    scratch.mkdir(exist_ok=True)
    env = {
        "PYTHONPATH": str(PROJECT_ROOT / "src"),
        "HOME": str(scratch),
        "TMPDIR": str(scratch),
        "TEMP": str(scratch),
        "TMP": str(scratch),
        "CDEP_POD_STORE": json.dumps(
            {
                "endpoint": bucket.endpoint,
                "bucket": store.bucket,
                "region": store.region,
                "access_key": store.access_key,
                "secret_key": store.secret_key,
            }
        ),
        object_storage.MODE_ENV: object_storage.MODE_MANAGED,
        object_storage.ENDPOINT_ENV: bucket.endpoint,
        object_storage.BUCKET_ENV: store.bucket,
        object_storage.PROFILE_ENV: "demo-profile",
        object_storage.REGION_ENV: store.region,
        names.ENV_CDEP_CONTAINER: names.CDEP_CONTAINER_VALUE,
        names.ENV_SSO: "off",
        **(more_env or {}),
    }
    result = subprocess.run(
        [sys.executable, str(POD), role, str(base / name), *extra],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=180,
        cwd=PROJECT_ROOT,
        env=narrow_child_env(env),
    )
    tail = _last_line(result.stderr)
    # CI 주석은 실패 글의 첫 줄만 싣는다 — 그 줄에 자식 표준 오류의 끝 줄을 둔다.
    assert result.returncode == 0, f"{role} {name}: {tail}\n{result.stdout}\n{result.stderr}"
    answer: dict[str, Any] = json.loads(result.stdout.strip().splitlines()[-1])
    answer["stderr_tail"] = tail
    return answer


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1][:STDERR_TAIL_CHARS] if lines else ""


def _upload_story(served: dict[str, Any]) -> str:
    """원격 머리가 오르지 않은 까닭을 한 줄로 — 회차 결과 · 일꾼 상태 · 자식 표준 오류 끝 줄 차례.

    CI 주석은 이 줄을 400자에서 끝을 자른다 — 원인을 가장 잘 말하는 회차 결과(예외 종류 · 글)를
    앞에 둔다.
    """
    uploads = json.dumps(served.get("uploads"), ensure_ascii=False)
    state = json.dumps(served.get("worker_state"), ensure_ascii=False)
    return f"회차 {uploads} · 일꾼 {state} · 자식 오류 끝 {served.get('stderr_tail')!r}"


def test_a_save_on_the_cdep_server_reaches_the_bucket_and_the_next_pod(
    tmp_path: Path, bucket: SimpleNamespace
) -> None:
    """C-DEP 에서 한 저장이 버킷에 올라가 다음 CI/CD 의 새 pod 가 받는다 — 일꾼이 없으면(G2 전) 이
    글은 pod A 와 함께 사라진다."""
    www = tmp_path / "release"
    www.mkdir()
    (www / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")

    seeded = _pod(bucket, tmp_path, "seed", "office")
    assert seeded["code"] == 0 and seeded["seq"] is not None

    pulled = _pod(bucket, tmp_path, "pull", "pod-a")
    assert pulled["code"] == 0 and pulled["seq"] > seeded["seq"]
    assert _pod(bucket, tmp_path, "read", "pod-a")["titles"] == []
    if sys.platform == "win32":
        pytest.skip("일꾼의 앱 안 바이트 복사(_copy_live_bytes)는 Linux 만 — C-DEP pod 도 Linux")

    bucket.store.put(DRIVE_KEYS[0], b"demo")
    # S3 명단 키(앱이 기동 때 읽는 접속 정보) — Drive 원천이 누를 때 닿을 곳을 고르는 조건.
    access = {
        names.ENV_S3_ACCESS_KEY: bucket.store.access_key,
        names.ENV_S3_SECRET_KEY: bucket.store.secret_key,
    }
    served = _pod(bucket, tmp_path, "serve", "pod-a", str(www), more_env=access)
    assert served["worker"] is True
    assert served["post"] == 200
    assert served["dirty"] > 0
    assert served["panel"] is True
    assert served["served"] == str((tmp_path / "pod-a").resolve())
    assert served["before"] >= pulled["seq"]
    assert served["after"] > served["before"], _upload_story(served)
    # C-DEP 차례로 꽂은 Drive 원천이 같은 프로세스에서 놓는 자리(`extra_process/`)에 닿는다.
    assert served["source"] == "DriveSource"
    assert str(served["drive"]).startswith("set-")
    assert ("HEAD", f"/{bucket.store.bucket}/{DRIVE_KEYS[0]}") in bucket.store.requests

    next_pod = _pod(bucket, tmp_path, "pull", "pod-b")
    assert next_pod["code"] == 0 and next_pod["seq"] > served["after"]
    assert _pod(bucket, tmp_path, "read", "pod-b")["titles"] == [served["title"]]


# --------------------------------------------------------------------------- 펼침 판정
@pytest.fixture
def served_place(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[SimpleNamespace]:
    """저장소 `data/` 를 tmp 로 옮기고(동기화 등록 자리 함께) 동기화 판정을 시험이 고르게 한다."""
    data = tmp_path / "data"
    simulation = data / host.SIMULATION_DB_NAME
    equipment = data / host.EQUIPMENT_DB_NAME
    monkeypatch.setattr(settings, "DATA_DIR", data)
    monkeypatch.setattr(settings, "DUCKDB_PATH", simulation)
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", equipment)
    monkeypatch.setattr(
        sync_boot, "MANAGED_PATHS", {simulation: "simulation", equipment: "equipment"}
    )
    mode: dict[str, object_storage.SyncMode] = {"value": "managed"}
    monkeypatch.setattr(
        sync_boot,
        "load_settings",
        lambda: object_storage.StorageSettings(
            mode=mode["value"],
            endpoint_url="http://127.0.0.1:9",
            bucket="Demo_bucket",
            profile="demo-profile",
            region="us-east-1",
            capabilities={},
        ),
    )
    sync_boot.forget_boot_result()
    sync_state.clear_all()
    try:
        yield SimpleNamespace(data=data, simulation=simulation, mode=mode, tmp=tmp_path)
    finally:
        remember_data_dir(None)
        sync_boot.forget_boot_result()
        sync_state.clear_all()


def test_the_sync_panel_needs_a_served_database_before_deciding(
    served_place: SimpleNamespace,
) -> None:
    """DB 폴더 없이 뜬 새 서버 — 펼침 없음, 프로세스에 한 번인 동기화 판정도 내리지 않는다."""
    remember_data_dir(None)

    assert data_place.sync_panel_applies() is False
    assert sync_boot._BOOT is None


def test_the_sync_panel_speaks_only_for_the_registered_data_place(
    served_place: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`managed` + 이 서버가 연 DB 가 동기화 등록 자리(`data/`)일 때만 펼침이 선다."""
    remember_data_dir(served_place.data)
    assert data_place.sync_panel_applies() is True

    served_place.mode["value"] = "local"
    sync_boot.forget_boot_result()
    sync_state.clear_all()
    assert data_place.sync_panel_applies() is False


def test_a_copy_folder_server_shows_no_sync_panel_even_when_managed(
    served_place: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """사본 폴더로 뜬 새 서버(개발 · 사본 확인)는 동기화 표가 `managed` 여도 펼침이 없다 — 그 펼침은
    `data/` 의 동기화를 말하고 이 서버가 고친 DB 가 아니다."""
    copy = served_place.tmp / "copy"
    monkeypatch.setattr(settings, "DUCKDB_PATH", copy / host.SIMULATION_DB_NAME)
    remember_data_dir(copy)

    assert data_place.sync_panel_applies() is False
    assert sync_boot.is_managed() is True
