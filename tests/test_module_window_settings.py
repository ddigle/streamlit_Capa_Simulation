# Purpose: 모듈 창 손님의 Streamlit 설정이 지금 입구(`streamlit run`)와 같은 차례 · 값인지 맞댄다.

"""모듈 창 손님 설정(장부 L42 — 새 서버 안 Streamlit 손님 설정 = 이미지 `STREAMLIT_*` 칸).

지금 입구는 `streamlit run capa_server.py` 라 설정 칸 환경변수(이미지 `docker/Dockerfile-prod` 의
`ENV STREAMLIT_*` — 오류 꼴 `type` · 파일 감시 `none`)를 CLI 가 옵션으로 바꿔 넘기고, 진입 파일
폴더(저장소 뿌리)의 `.streamlit/config.toml` 을 읽는다. 새 서버는 CLI 를 거치지 않으므로 손님을
세우기 전에 `module_window.load_guest_settings` 가 같은 규칙으로 설정을 세운다.

맞댐은 자식 프로세스 둘이다(Streamlit 설정은 프로세스 전역).

- **지금 입구** — `streamlit run <진입 파일> --server.port 8080` 을 CLI 그대로 부르고 설정을 읽은
  자리(`bootstrap.load_config_options`)에서 멈춰 모든 칸을 적는다. 띄운 폴더는 진입 파일 폴더(시작
  스크립트가 저장소 뿌리로 옮겨 띄운다).
- **새 서버 손님** — 새 서버를 세워 `/m/_stcore/health` 를 불러 손님을 실제 길로 세운 뒤 모든 칸을
  적는다. 띄운 폴더는 일부러 다른 곳이다(진입 파일 자리가 띄운 폴더에 기대지 않는다).

칸마다 같아야 한다 — 다른 칸은 까닭이 있는 것만(`APART`). 같은 차례(환경변수가 `config.toml` 을
덮는다)는 두 칸을 다른 값으로 적은 시험용 진입 폴더로 본다. 바깥 판정 하나로 `streamlit config show`
의 두 칸도 맞댄다.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from child_env import narrow_child_env

from capa_simulation import module_window

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import container_start  # noqa: E402

IMAGE = PROJECT_ROOT / "docker" / "Dockerfile-prod"
_IMAGE_SETTING = re.compile(r"^ENV (STREAMLIT_[A-Z0-9_]+)=(\S+)$", re.MULTILINE)
ERROR_DETAILS = "client.showErrorDetails"
FILE_WATCHER = "server.fileWatcherType"
# 맞대지 않는 칸 — 까닭.
APART = {
    "server.port": "지금 입구 CLI 줄의 포트 — 손님 포트는 새 서버(uvicorn) 몫",
    "browser.serverPort": "위 포트에서 따라 나온 값",
    "server.cookieSecret": "프로세스마다 새로 짓는 난수",
    "server.enableStaticServing": "손님은 끈다 — 저장소 static/ 은 새 서버가 /m/app/static 에서",
    "secrets.files": "띄운 폴더 자리가 하나 더 붙는다 — 진입 파일 폴더 자리는 같다(따로 본다)",
}

# 지금 입구 — CLI 를 그대로 부르고 설정을 읽은 뒤 멈춘다(서버는 세우지 않는다).
_CURRENT = r"""
import json
import sys

from streamlit import config
from streamlit.web import bootstrap, cli


class Loaded(Exception):
    pass


load = bootstrap.load_config_options


def stop_after_load(*args, **kwargs):
    load(*args, **kwargs)
    raise Loaded


bootstrap.load_config_options = stop_after_load
try:
    cli.main(
        ["run", sys.argv[1], "--server.port", "8080"], prog_name="streamlit", standalone_mode=False
    )
except Loaded:
    pass
else:
    raise SystemExit("설정을 읽기 전에 끝남")
keys = sorted(config._config_options_template)
print(json.dumps({key: config.get_option(key) for key in keys}, default=repr))
"""

# 새 서버 손님 — `request` 는 새 서버의 손님 요청으로(실제 길), `entry` 는 진입 파일을 바꿔서.
_GUEST = r"""
import json
import sys
from pathlib import Path

if sys.argv[1] == "request":
    sys.path.insert(0, sys.argv[2])
    from asgi_driver import http

    from capa_simulation.api.host import create_host

    status = http(create_host(Path(sys.argv[3])), "GET", "/m/_stcore/health").status
    if status != 200:
        raise SystemExit(f"손님 상태 검사 {status}")
else:
    from capa_simulation import module_window

    module_window.load_guest_settings(Path(sys.argv[2]))
from streamlit import config

keys = sorted(config._config_options_template)
print(json.dumps({key: config.get_option(key) for key in keys}, default=repr))
"""


def image_settings() -> dict[str, str]:
    """운영 이미지가 싣는 Streamlit 설정 칸(`ENV STREAMLIT_*`)."""
    return dict(_IMAGE_SETTING.findall(IMAGE.read_text(encoding="utf-8")))


def _run(args: list[str], *, cwd: Path, home: Path, settings: dict[str, str]) -> str:
    values = {"PYTHONPATH": str(PROJECT_ROOT / "src"), "HOME": str(home), **settings}
    result = subprocess.run(
        [sys.executable, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=180,
        env=narrow_child_env(values),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def _options(script: str, args: list[str], **where: Any) -> dict[str, Any]:
    found = json.loads(_run(["-c", script, *args], **where).strip().splitlines()[-1])
    assert isinstance(found, dict)
    return found


def _assert_same(current: dict[str, Any], guest: dict[str, Any]) -> None:
    assert set(current) == set(guest)
    differ = {
        key: (current[key], guest[key])
        for key in current
        if key not in APART and current[key] != guest[key]
    }
    assert differ == {}
    # 비밀 파일 자리 — 지금 입구의 자리가 손님에도 다 있고, 맨 뒤(가장 센 자리)는 진입 파일 폴더다.
    assert set(current["secrets.files"]) <= set(guest["secrets.files"])
    assert current["secrets.files"][-1] == guest["secrets.files"][-1]


def _shown(text: str) -> dict[str, str]:
    """`streamlit config show` 글 → `<묶음>.<칸>` → 값 글."""
    found: dict[str, str] = {}
    section = ""
    for line in text.splitlines():
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
        elif line and not line.startswith("#") and " = " in line:
            key, _, value = line.partition(" = ")
            found[f"{section}.{key}"] = value
    return found


@pytest.fixture
def home(tmp_path: Path) -> Path:
    folder = tmp_path / "home"
    folder.mkdir()
    return folder


@pytest.fixture
def elsewhere(tmp_path: Path) -> Path:
    folder = tmp_path / "elsewhere"
    folder.mkdir()
    return folder


def test_the_image_carries_the_two_settings_the_guest_must_take() -> None:
    settings = image_settings()
    assert settings["STREAMLIT_CLIENT_SHOW_ERROR_DETAILS"] == "type"
    assert settings["STREAMLIT_SERVER_FILE_WATCHER_TYPE"] == "none"


def test_the_guest_anchors_at_the_current_entry_file() -> None:
    assert module_window.CURRENT_ENTRY == PROJECT_ROOT / container_start.APP_ENTRY
    assert module_window.CURRENT_ENTRY.is_file()


@pytest.mark.parametrize("from_image", [True, False], ids=["image-env", "no-env"])
def test_the_guest_takes_the_current_entry_settings_from_any_folder(
    tmp_path: Path, home: Path, elsewhere: Path, from_image: bool
) -> None:
    """저장소 `config.toml` + (이미지 칸 · 칸 없음) — 손님은 다른 폴더에서 떠도 지금 입구와 같다."""
    settings = image_settings() if from_image else {}
    www = tmp_path / "www"
    www.mkdir()
    (www / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
    current = _options(
        _CURRENT, [container_start.APP_ENTRY], cwd=PROJECT_ROOT, home=home, settings=settings
    )
    guest = _options(
        _GUEST,
        ["request", str(PROJECT_ROOT / "tests"), str(www)],
        cwd=elsewhere,
        home=home,
        settings=settings,
    )
    _assert_same(current, guest)
    assert guest["server.enableStaticServing"] is False
    if not from_image:
        return
    assert (guest[ERROR_DETAILS], guest[FILE_WATCHER]) == ("type", "none")
    shown = _shown(
        _run(["-m", "streamlit", "config", "show"], cwd=PROJECT_ROOT, home=home, settings=settings)
    )
    assert shown[ERROR_DETAILS] == json.dumps(guest[ERROR_DETAILS])
    assert shown[FILE_WATCHER] == json.dumps(guest[FILE_WATCHER])


@pytest.mark.parametrize("from_image", [True, False], ids=["image-env", "no-env"])
def test_the_environment_comes_over_the_entry_folder_config_like_the_current_entry(
    tmp_path: Path, home: Path, elsewhere: Path, from_image: bool
) -> None:
    """진입 폴더 `config.toml` 이 두 칸을 다른 값으로 적어도 — 칸이 없으면 그 값, 이미지 칸이 있으면
    이미지 값(지금 입구와 같은 차례)."""
    settings = image_settings() if from_image else {}
    project = tmp_path / "project"
    (project / ".streamlit").mkdir(parents=True)
    (project / ".streamlit" / "config.toml").write_text(
        '[client]\nshowErrorDetails = "stacktrace"\n\n[server]\nfileWatcherType = "poll"\n',
        encoding="utf-8",
    )
    entry = project / container_start.APP_ENTRY
    entry.write_text("", encoding="utf-8")
    current = _options(_CURRENT, [str(entry)], cwd=project, home=home, settings=settings)
    guest = _options(_GUEST, ["entry", str(entry)], cwd=elsewhere, home=home, settings=settings)
    _assert_same(current, guest)
    expected = ("type", "none") if from_image else ("stacktrace", "poll")
    assert (guest[ERROR_DETAILS], guest[FILE_WATCHER]) == expected
