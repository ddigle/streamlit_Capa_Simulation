# Purpose: C-DEP pod 하나를 흉내 내는 자식 프로세스 — data/ 를 tmp 로 옮겨 입구 몫을 돌려 본다.

"""C-DEP pod 흉내(시험이 자식으로 띄운다).

    python tests/cdep_pod.py <role> <data 폴더>

- **저장소 `data/` 를 tmp 로 옮긴다** — `settings` 의 `data/` 자리를 다른 무엇보다 먼저 tmp 로
  바꾼 뒤에 나머지를 들인다. 동기화 등록 자리(`sync_boot.MANAGED_PATHS`)는 import 때 굳으므로 그
  뒤에 들이면 tmp 를 본다.
- 결과는 표준 출력 마지막 줄 JSON 한 줄이다.

역할:

- `probe` — C-DEP 입구가 들일 모듈을 미리 import 해 보고(조건 ④) 판정 · 폴더 넘기기를 부른 뒤
  `duckdb.connect` 부름 수와 `data` 폴더가 생겼는지를 낸다.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts"), str(ROOT / "tests")]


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


def main(argv: list[str]) -> int:
    role, data_dir = argv[0], Path(argv[1]).resolve()
    if role == "probe":
        result = _probe(data_dir)
    else:
        raise SystemExit(f"모르는 역할: {role}")
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
