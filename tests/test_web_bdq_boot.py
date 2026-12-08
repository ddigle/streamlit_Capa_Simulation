# Purpose: 새 서버 기동의 BDQ 자동 로그인 차례(키 빼기 · 한 번 읽기 · 멈춤 넘겨받기)를 지킨다.

"""새 서버(C-DEP 입구) 기동의 BigDataQuery 자동 로그인 몫(장부 H1).

지금 진입 파일(`capa_server.py`)은 `start_sso()` 바로 뒤에 `start_bdq_login(os.environ)`
(`io/bdq_login.start_in_app`)을 부른다. 새 서버의 진입 파일(W5 몫 — 장부 3-3)도 같은 차례로 그
함수를 그대로 부른다(`io/bdq_login.py` 0 줄). 이 시험은 그 차례를 **새 인터프리터**에서 손으로
밟는다 — 프로세스 안 기억(쥔 키 · 통합인증 설정)이 처음부터이고, 새 서버 쪽 모듈만 들인
프로세스다.

- 키(`CAPA_BDQ_SECRET_KEY`)와 통합인증이 빼는 이름(S3 명단 키 둘 따위)이 `os.environ` 에서 빠지고,
  그 뒤 띄운 하위 프로세스도 물려받지 않는다.
- 닿을 곳은 통합인증 설정이 기동 때 읽어 둔 것(`runtime.config().access_s3`)이다 — 그래서 차례가
  「통합인증 기동 → 자동 로그인 기동」 이다. 저장 객체는 기동에 한 번만 읽는다.
- 시작 스크립트가 거절을 보고도 멈춤 표시를 쓰지 못했으면 앱이 그 멈춤을 넘겨받는다(계정 잠김 방지).
- 그 길에 Streamlit 이 따라 들어오지 않는다.
- 지금 Streamlit 입구(`capa_server.py`)는 새 서버 모듈(`capa_simulation.api`)을 들이지
  않는다(장부 3-1).

가짜 S3(`scripts/s3_mock_store.py`)는 이 시험 프로세스에서 돌고 새 프로세스가 그 주소로 닿는다. 값은
모두 합성이다(`bdq_login_support`).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from bdq_login_support import (
    ACCOUNT,
    ADMIN_ID,
    PASSWORD,
    new_key,
    requests_on,
    running_mock,
    s3_environment,
    target_of,
)
from test_server_pre_runtime_imports import _loaded_modules

from capa_simulation.auth import names as sso_names
from capa_simulation.io import bdq_login_store as store
from capa_simulation.io import container_start_report as report_contract
from capa_simulation.io.object_storage import MODE_ENV

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# 기동 뒤 프로세스 환경에 남으면 안 되는 이름 — 자동 로그인 키와 통합인증이 빼는 이름 전부.
WATCHED = (store.SECRET_KEY_ENV, *sso_names.WITHHELD_ENVIRONMENT)

# 새 서버 진입 파일이 밟을 차례 그대로(`capa_server.py:37-41` 의 짝) — 새 서버 집을 먼저
# 들이고(그 길이 새 서버 프로세스다), 통합인증 기동 → 자동 로그인 기동. 그 뒤 하위 프로세스 하나가
# 무엇을 물려받나 본다.
BOOT = """
import json
import os
import subprocess
import sys
from pathlib import Path

from capa_simulation import settings

settings.CONTAINER_START_REPORT_PATH = Path(sys.argv[1])
watched = sys.argv[2:]

import capa_simulation.api.host  # noqa: F401 — 새 서버 프로세스
from capa_simulation.auth.server import start_sso
from capa_simulation.io.bdq_login import start_in_app as start_bdq_login

start_sso()
start_bdq_login(os.environ)

from capa_simulation.io import bdq_login
from capa_simulation.io import bdq_login_store as store

child = subprocess.run(
    [
        sys.executable,
        "-c",
        "import json, os, sys; print(json.dumps([n for n in sys.argv[1:] if n in os.environ]))",
        *watched,
    ],
    capture_output=True,
    text=True,
    check=True,
)
view = bdq_login.current_view()
print(
    json.dumps(
        {
            "left": [name for name in watched if name in os.environ],
            "child": json.loads(child.stdout),
            "available": store.availability() is None,
            "view": view.state,
            "stop_reason": view.stop_reason,
            "streamlit": sorted(m for m in sys.modules if m.split(".")[0] == "streamlit"),
        }
    )
)
"""


def _start_report(path: Path, cell: Mapping[str, object]) -> None:
    """시작 스크립트가 남기는 결과 파일(단계는 모두 정상) — 자동 로그인 칸만 시험이 고른다."""
    steps = {name: {"status": "ok", "reason": "정상"} for name in report_contract.STEPS}
    data = {"version": 1, "written_at": "", "steps": steps, "bdq_login": dict(cell)}
    path.write_text(json.dumps(data), encoding="utf-8")


def _boot(report: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    """새 인터프리터에서 새 서버 기동 차례를 밟고 그 프로세스가 본 것을 돌려준다. 부모 환경의 앱 ·
    통합인증 칸은 걷고 시험이 준 칸만 싣는다."""
    env = {
        key: value for key, value in os.environ.items() if not key.startswith(("CAPA_", "ADFS_"))
    }
    env.update(environment)
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    env["PYTHONIOENCODING"] = "utf-8"
    done = subprocess.run(
        [sys.executable, "-c", BOOT, str(report), *WATCHED],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=PROJECT_ROOT,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr[-2000:]
    # 통합인증 기동이 표준 출력에 기동 줄을 쓴다 — 시험이 읽는 것은 마지막 줄 하나.
    return dict(json.loads(done.stdout.strip().splitlines()[-1]))


def test_the_new_server_boot_takes_the_key_and_reads_the_stored_login_once(
    tmp_path: Path,
) -> None:
    key = new_key()
    report = tmp_path / "start.json"
    _start_report(report, {"status": "ok", "remaining_minutes": 470})
    with running_mock() as (mock, endpoint):
        store.save_login(
            target_of(mock, endpoint), key.encode(), store.LoginSecret(ACCOUNT, PASSWORD), ADMIN_ID
        )
        # 저장은 이 시험 프로세스의 기억도 바꾼다 — 잴 것은 새 프로세스이므로 이쪽 기억은 비운다.
        store.forget_state()
        before = requests_on(mock, store.OBJECT_KEY).count("GET")
        seen = _boot(
            report,
            {MODE_ENV: "managed", store.SECRET_KEY_ENV: key, **s3_environment(mock, endpoint)},
        )
        gets = requests_on(mock, store.OBJECT_KEY).count("GET") - before
    assert seen["left"] == [] and seen["child"] == []
    assert seen["available"] is True, "키를 뺀 뒤에도 기능은 쥔 키로 선다"
    assert seen["view"] == "ok"
    assert gets == 1, "저장 객체는 기동에 한 번만 읽는다(닿을 곳은 통합인증 설정이 쥔 S3)"
    assert seen["streamlit"] == []


def test_the_new_server_boot_takes_over_a_start_rejection_it_could_not_store(
    tmp_path: Path,
) -> None:
    """시작 스크립트가 거절을 보고도 멈춤 표시를 쓰지 못했으면(객체는 아직 `ok`) 새 서버가 그 멈춤을
    넘겨받고 표시를 한 번 더 써 본다 — 첫 토큰 예외가 같은 계정으로 또 로그인하지 않게."""
    key = new_key()
    report = tmp_path / "start.json"
    with running_mock() as (mock, endpoint):
        written = store.save_login(
            target_of(mock, endpoint), key.encode(), store.LoginSecret(ACCOUNT, PASSWORD), ADMIN_ID
        )
        assert written.stored is not None
        store.forget_state()
        _start_report(
            report,
            {
                "status": "rejected",
                "reason": "token_unchanged",
                "stop_write": "write_failed:timeout",
                "entered_at": written.stored.entered_at,
            },
        )
        seen = _boot(
            report,
            {MODE_ENV: "managed", store.SECRET_KEY_ENV: key, **s3_environment(mock, endpoint)},
        )
        saved = json.loads(mock.objects[store.OBJECT_KEY])["state"]
    assert seen["view"] == "stopped" and seen["stop_reason"] == "token_unchanged"
    assert saved == "stopped"
    assert seen["left"] == [] and seen["child"] == []


def test_the_new_server_boot_without_a_key_asks_nothing_and_keeps_the_feature_off(
    tmp_path: Path,
) -> None:
    report = tmp_path / "start.json"
    _start_report(report, {"status": "off", "reason": "no_key"})
    with running_mock() as (mock, endpoint):
        seen = _boot(report, {MODE_ENV: "managed", **s3_environment(mock, endpoint)})
        assert requests_on(mock, store.OBJECT_KEY) == []
    assert seen["view"] == "off" and seen["available"] is False
    assert seen["left"] == [] and seen["child"] == []


def test_the_streamlit_entry_does_not_load_the_new_server() -> None:
    """지금 Streamlit 입구(`capa_server.py` 를 그대로 import — 모듈 수준 기동 전부)는 새 서버
    모듈을 들이지 않는다 — 새 서버 쪽에 무엇을 더해도 지금 앱 길은 그대로다(장부 3-1 ③)."""
    loaded = _loaded_modules()
    assert "capa_simulation.io.bdq_login" in loaded
    assert [name for name in loaded if name.split(".")[:2] == ["capa_simulation", "api"]] == []
