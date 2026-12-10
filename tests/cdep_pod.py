# Purpose: C-DEP pod 하나를 흉내 내는 자식 프로세스 — data/ 를 tmp 로 옮겨 입구 몫을 돌려 본다.

"""C-DEP pod 흉내(시험이 자식으로 띄운다).

    python tests/cdep_pod.py <role> <data 폴더> [<결과물 폴더>]

- **저장소 `data/` 를 tmp 로 옮긴다** — `settings` 의 `data/` 자리를 다른 무엇보다 먼저 tmp 로
  바꾼 뒤에 나머지를 들인다. 동기화 등록 자리(`sync_boot.MANAGED_PATHS`)와 받기 스크립트의
  `DATASET_PATHS` 는 import 때 굳으므로 그 뒤에 들이면 tmp 를 본다. 들인 뒤 두 자리가 tmp
  밑인지 단언하고, 아니면 아무것도 읽고 쓰기 전에 종료 코드 3 으로 끝난다(받기가 진짜 `data/` 를
  덮지 않게).
- **가짜 S3** — `aws` 실행기(`SubprocessCommandRunner.run`)를 `tests/s3_mock_runner` 로 바꿔
  부모가 띄운 가짜 S3(`scripts/s3_mock_store.py`)에 서명한 요청을 보낸다. 닿을 곳은 환경변수
  `CDEP_POD_STORE`(JSON — 주소 · 버킷 · 영역 · 합성 키 둘)로 받는다. 받기 스크립트 · 동기화 일꾼은
  고치지 않은 그대로 돈다.
- 결과는 표준 출력 마지막 줄 JSON 한 줄이다. 표준 출력 · 오류는 UTF-8 로 쓴다(`_use_utf8_output`) —
  부모는 그것을 `encoding="utf-8"` 로 읽는다.

역할:

- `probe` — C-DEP 입구가 들일 모듈을 미리 import 해 보고(조건 ④) 판정 · 폴더 넘기기를 부른 뒤
  `duckdb.connect` 부름 수와 `data` 폴더가 생겼는지를 낸다.
- `seed` — 사내 PC 의 첫 올리기 흉내: 빈 `data/` 에 두 DB 마이그레이션 →
  `sync_object_storage.py init`.
- `pull` — 시작 스크립트의 받기(`sync_object_storage.py boot-pull`) — 앱과 다른 프로세스다.
- `serve` — C-DEP 입구 흉내: `start_object_sync` → `install_drive_source` → 새 서버(`data/`) →
  VOC 글 하나 저장(창구) → 「지금 올리기」(일꾼 `request_now`) → 원격 머리가 오를 때까지 → 꽂힌
  Drive 원천의 머리 보기(Admin 「S3 Drive 에서 가져오기」 가 누를 때 하는 일) 한 번. 진단으로
  일꾼 상태(`worker_state` — 멈추기 전)와 회차마다의 결과 한 줄(`uploads` — 예외면 종류 · 글)을
  함께 낸다 — 일꾼은 예외 글을 남기지 않는다.
- `read` — 받은 DB 의 VOC 글 제목들.
"""

from __future__ import annotations

import io
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts"), str(ROOT / "tests")]

SAVED_TITLE = "DEMO 왕복 저장 글"
UPLOAD_DEADLINE_SECONDS = 60.0
POLL_SECONDS = 0.2
UNSAFE = 3
# 결과에 싣는 일꾼 회차 줄 수와 한 줄 길이 — 부모 실패 글의 첫 줄이 CI 주석(400자에서 자름)에 들게.
UPLOAD_NOTES = 2
NOTE_CHARS = 160


def _rebind(data_dir: Path) -> None:
    """`settings` 의 `data/` 자리를 그 폴더로 — 다른 앱 모듈을 들이기 **전**에만 부른다."""
    from capa_simulation import settings

    settings.DATA_DIR = data_dir
    settings.MODULES_DATA_DIR = data_dir / "modules"
    settings.INPUT_DIR = data_dir / "input"
    settings.DUCKDB_PATH = data_dir / "capa_simulation.duckdb"
    settings.EQUIPMENT_DUCKDB_PATH = data_dir / "equipment_availability.duckdb"
    settings.CORE_DATA_CSV_PATH = settings.INPUT_DIR / "Core_Data.csv"
    settings.CONTAINER_START_REPORT_PATH = data_dir / "temp" / "container_start.json"


def _guard(data_dir: Path, *, script: bool) -> None:
    """굳은 자리(동기화 등록 · 받기 스크립트)가 tmp 밑인가 — 아니면 손대기 전에 끝낸다. 받기
    스크립트는 Streamlit 을 따라 들이므로 앱 역할(`serve`)에서는 들이지 않는다."""
    from capa_simulation import sync_boot

    frozen = list(sync_boot.MANAGED_PATHS)
    if script:
        import sync_object_storage

        frozen.extend(sync_object_storage.DATASET_PATHS.values())
    if any(path.parent != data_dir for path in frozen):
        print(json.dumps({"unsafe": [str(path) for path in frozen]}), flush=True)
        raise SystemExit(UNSAFE)


def _use_mock_store() -> Any:
    """`aws` 실행기를 가짜 S3 로 — 받기 · 일꾼 · 판정이 만드는 클라이언트가 모두 여기로 온다."""
    from s3_mock_runner import MockStoreRunner

    from capa_simulation.io import object_storage

    store = json.loads(os.environ["CDEP_POD_STORE"])
    runner = MockStoreRunner(
        store["endpoint"],
        store["bucket"],
        store["region"],
        store["access_key"],
        store["secret_key"],
    )

    def run(self: object, argv: Any, env: Any, *, timeout_seconds: float) -> Any:
        return runner.run(argv, env, timeout_seconds=timeout_seconds)

    object_storage.SubprocessCommandRunner.run = run  # type: ignore[method-assign]
    return runner


def _remote_seq() -> int | None:
    from capa_simulation.io.object_storage import ObjectStorageClient, load_settings
    from capa_simulation.object_sync_engine import read_remote_head

    return read_remote_head(ObjectStorageClient(settings=load_settings())).head_seq


def _probe(data_dir: Path) -> dict[str, Any]:
    import duckdb

    opened: list[str] = []
    real_connect = duckdb.connect

    def counting_connect(*args: Any, **kwargs: Any) -> Any:
        opened.append(str(args[0]) if args else str(kwargs.get("database")))
        return real_connect(*args, **kwargs)

    duckdb.connect = counting_connect
    _rebind(data_dir)
    from capa_simulation import extra_process_drive, object_sync_worker, sync_boot  # noqa: F401
    from capa_simulation.api import data_place, host  # noqa: F401

    verdict = data_place.judge_place(data_dir)
    return {
        "kind": verdict.kind,
        "entry": str(data_place.entry_data_dir()),
        "connects": opened,
        "data_dir_exists": data_dir.exists(),
        "boot_decided": sync_boot._BOOT is not None,
    }


def _seed(data_dir: Path) -> dict[str, Any]:
    import sync_object_storage

    from capa_simulation import settings
    from capa_simulation.audit.recorder import as_system
    from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    with as_system("system:app"):
        DuckDBScenarioRepository(settings.DUCKDB_PATH).initialize()
        DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH).initialize()
    code = sync_object_storage.main(["init"])
    return {"code": code, "seq": _remote_seq()}


def _pull() -> dict[str, Any]:
    import sync_object_storage

    from capa_simulation import sync_boot

    code = sync_object_storage.main(["boot-pull"])
    record = sync_boot.read_boot_record()
    return {"code": code, "seq": None if record is None else record.seq}


def _read() -> dict[str, Any]:
    from capa_simulation import settings
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    posts = DuckDBScenarioRepository(settings.DUCKDB_PATH).list_voc_posts()
    return {"titles": sorted(str(title) for title in posts["title"])}


def _one_line(text: str, limit: int = NOTE_CHARS) -> str:
    """CI 주석은 실패 글의 첫 줄만 싣는다 — 줄바꿈을 걷고 길이를 줄인다."""
    flat = " / ".join(part.strip() for part in text.splitlines() if part.strip())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def _record_uploads() -> list[str]:
    """일꾼 회차(`StorageEngine.upload`)마다 결과 한 줄을 적는다 — 감쌀 뿐 차례는 그대로 돈다.

    일꾼은 실패를 갈래 낱말(`failure_kind`)로만 남기고 예외 글을 적지 않는다. 그 글이 없으면 부모의
    실패 글로 원인을 가리지 못한다.
    """
    from capa_simulation.object_sync_worker import StorageEngine

    notes: list[str] = []
    real_upload = StorageEngine.upload

    def upload(self: Any) -> Any:
        try:
            outcome = real_upload(self)
        except BaseException as exc:
            notes.append(_one_line(f"{type(exc).__name__}: {exc}"))
            raise
        stop = None if outcome.stop is None else outcome.stop.value
        notes.append(f"{outcome.decision.value} stop={stop} published={outcome.published}")
        return outcome

    StorageEngine.upload = upload  # type: ignore[method-assign]
    return notes


def _worker_state(worker: Any) -> dict[str, Any] | None:
    """일꾼 상태에서 실패를 가리는 칸만 — 멈추기 전에 읽는다."""
    if worker is None:
        return None
    status = worker.status()
    return {
        "phase": status.phase,
        "failures": status.failures,
        "failure_kind": status.failure_kind,
        "blocked": status.blocked,
        "seq": status.seq,
    }


def _serve(www: Path) -> dict[str, Any]:
    from asgi_driver import http

    from capa_simulation import settings
    from capa_simulation.api import data_place, host
    from capa_simulation.extra_process_drive import install_drive_source
    from capa_simulation.extra_process_intake import installed_source
    from capa_simulation.object_sync_worker import start_object_sync
    from capa_simulation.persistence import sync_state

    uploads = _record_uploads()
    # C-DEP 입구의 차례(capa_server.py 와 같다) — 일꾼 · Drive 원천을 앱보다 먼저 세운다.
    worker = start_object_sync()
    install_drive_source()
    app = host.create_host(www, data_dir=data_place.entry_data_dir())
    before = _remote_seq()
    response = http(
        app,
        "POST",
        "/api/v1/voc/posts",
        headers={"content-type": "application/json"},
        body=json.dumps(
            {"category": "질문", "title": SAVED_TITLE, "body": "합성 본문", "author": "demo"}
        ).encode("utf-8"),
    )
    dirty = sync_state.read_dirty_mark(settings.DUCKDB_PATH).dirty_seq
    after = before
    state = None
    if worker is not None:
        worker.request_now()
        deadline = time.monotonic() + UPLOAD_DEADLINE_SECONDS
        while time.monotonic() < deadline:
            after = _remote_seq()
            if after is not None and before is not None and after > before:
                break
            time.sleep(POLL_SECONDS)
        state = _worker_state(worker)
        worker.stop(timeout=10)
    source = installed_source()
    drive = None if source is None else source.head().etag
    return {
        "worker": worker is not None,
        "title": SAVED_TITLE,
        "source": None if source is None else type(source).__name__,
        "drive": drive,
        "post": response.status,
        "dirty": dirty,
        "panel": data_place.sync_panel_applies(),
        "served": str(Path(settings.DUCKDB_PATH).resolve().parent),
        "before": before,
        "after": after,
        "worker_state": state,
        "uploads": uploads[-UPLOAD_NOTES:],
    }


def _use_utf8_output() -> None:
    """표준 출력 · 오류를 UTF-8 로 — 부모가 읽는 인코딩과 짝을 맞춘다(AGENTS 2장 ⑪).

    부모는 환경을 좁혀(`narrow_child_env`) `PYTHONIOENCODING` 이 오지 않는다. 그대로면 자식은 로캘
    (Windows cp1252)로 써서 결과에 한글이 드는 역할(`serve` 의 글 제목 · `read` 의 제목들)에서
    `UnicodeEncodeError` 로 죽는다. 받기 스크립트도 같은 일을 한다(`sync_object_storage`).
    오류 쪽은 파이썬 기본 오류 처리(`backslashreplace`)를 그대로 둔다."""
    for stream, errors in ((sys.stdout, "strict"), (sys.stderr, "backslashreplace")):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors=errors)


def main(argv: list[str]) -> int:
    _use_utf8_output()
    role, data_dir = argv[0], Path(argv[1]).resolve()
    if role == "probe":
        print(json.dumps(_probe(data_dir), ensure_ascii=False), flush=True)
        return 0
    _rebind(data_dir)
    _guard(data_dir, script=role in ("seed", "pull"))
    _use_mock_store()
    if role == "seed":
        result = _seed(data_dir)
    elif role == "pull":
        result = _pull()
    elif role == "serve":
        result = _serve(Path(argv[2]))
    elif role == "read":
        result = _read()
    else:
        raise SystemExit(f"모르는 역할: {role}")
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
