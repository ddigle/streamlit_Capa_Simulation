# Purpose: 새 서버가 어느 DB 자리를 여는지 가른다 — C-DEP 입구 표지일 때만 저장소 data/ 를 받는다.

"""새 서버의 데이터 자리 판정(장부 G1 — 결정 1 의 운영 꼴).

시험 빌드의 새 서버는 저장소 `data/`(지금 앱의 DB 자리)를 거절하고 사본 폴더만 연다
(`host.data_paths` — 개발 PC 에서 두 앱이 같은 DB 를 함께 쓰지 않게). 그런데 C-DEP 에서는 시작
스크립트의 받기(`sync_object_storage.py boot-pull`) · 부트 기록 · 동기화 일꾼 · 저장 표시 등록이
**모두 `data/`** 를 본다 — `sync_boot.MANAGED_PATHS` 와 받기 스크립트의 `DATASET_PATHS` 는 import
때 `settings` 값으로 굳는다. 그래서 새 서버가 C-DEP 에서 다른 폴더를 열면 저장 표시가 엉뚱한 자리에
남아 버킷에 안 올라가고 다음 CI/CD 에 사라진다. 이 모듈이 「C-DEP 입구일 때만 `data/` 를
받는다」 를 가른다.

**조건**(장부 G1 ① ~ ⑥) — 이 판정이 보는 것과 구조가 지키는 것을 나눠 적는다.

- ① C-DEP 표지 — 시작 스크립트가 앱 환경에 늘 세우는 `CAPA_CDEP_CONTAINER=1`
  (`container_start.app_environment`). 읽는 꼴은 통합인증 설정(`auth/config.py`)과 같다. 누구나
  넣을 수 있는 환경변수라 잠금이 아니라 실수 막기다(결정 1 의 거절도 개발 PC 실수 막기였다).
  **판정이 본다.**
- ② 일꾼 1 — 진입 스크립트가 uvicorn 에 `workers=1` 을 못박는다(`run_web_server.uvicorn_options`).
  구조가 지킨다.
- ③ 그 컨테이너에 다른 입구가 없음 — 시작 스크립트는 입구 하나로 `exec` 해 갈아 끼우고, pod 는
  겹치지 않는다. 구조가 지킨다(심장박동 같은 파일 표지로 가르지 않는다 — 같은 컨테이너가 다시 뜰 때
  앞 프로세스의 흔적으로 기동이 막히는 길을 새로 만들지 않는다).
- ④ 입구를 미리 import 해 봐도 DB 를 열지 않음 — 이 모듈은 import 때 아무것도 읽지 않고, 판정도
  경로를 견주기만 한다(DB · 폴더를 만들지 않고, 프로세스에 한 번인 동기화 판정
  `sync_boot.is_managed()` 를 부르지 않는다). **시험이 본다.**
- ⑤ 그 밖(표지 없음 — 개발 PC · 사내 PC 사본 · 지문)은 지금 판 그대로 — `host.data_paths` 의 두
  거절(같은 DB 폴더 · 파일 없음) 글이 바이트로 같다. **판정은 「지금 판」 을 돌려줄 뿐이다.**
- ⑥ 표지가 선 `data/` 는 DB 파일이 없어도 받는다 — 서버 시작 때의 마이그레이션이 새로 만든다(키가
  없거나 키만 있는 C-DEP 는 빈 디스크로 뜬다 — 지금 앱과 같다). **판정이 본다.**

표지가 선 자리에서 `data/` 밖의 폴더를 주면 거절한다 — 위의 「저장 표시가 엉뚱한 자리」 가 바로 그
꼴이다. 표지가 선 `data/` 라도 지금 `settings` 의 두 DB 자리가 동기화 등록 자리(`MANAGED_PATHS`)와
다르면(앞서 다른 폴더로 자리를 옮긴 프로세스) 거절한다.

`host.data_paths` 가 이 판정을 부르고(공유 자리 — 입구 갈래가 꽂는다), C-DEP 진입 파일은 폴더를
`entry_data_dir()` 로 받는다. Admin 「DB 동기화」 펼침이 이 서버가 연 DB 를 말하는지는
`sync_panel_applies()` 가 가른다(Admin 갈래가 꽂는다).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

from capa_simulation import settings
from capa_simulation.auth import names

# 판정 셋 — 지금 판(사본 폴더 판정은 `host.data_paths` 가 그대로) · 저장소 data/ 받음 · 거절.
COPY: Final = "copy"
REPOSITORY: Final = "repository"
REFUSED: Final = "refused"
PlaceKind = Literal["copy", "repository", "refused"]

OUTSIDE_DATA_REFUSAL: Final = (
    "C-DEP 입구는 저장소 data/ 만 엽니다 — 시작 받기 · 동기화 일꾼 · 저장 표시가 모두 data/ 를"
    " 보므로 다른 폴더({folder})를 열면 저장이 버킷에 올라가지 않습니다."
)
DIVERGED_REFUSAL: Final = (
    "C-DEP 입구의 두 DB 자리가 동기화 등록 자리와 다릅니다 — 이 프로세스가 앞서 DB 자리를"
    " 옮겼습니다(저장 표시가 올라가지 않는 자리에 남습니다)."
)


@dataclass(frozen=True)
class PlaceVerdict:
    """데이터 자리 판정 하나. `paths` 는 저장소 data/ 를 받을 때만, `refusal` 은 거절할 때만
    찬다."""

    kind: PlaceKind
    paths: tuple[Path, Path] | None = None
    refusal: str | None = None


def on_cdep(environ: Mapping[str, str] | None = None) -> bool:
    """C-DEP 시작 스크립트가 띄운 프로세스인가 — 표지 `CAPA_CDEP_CONTAINER=1`(조건 ①)."""
    env = os.environ if environ is None else environ
    return (env.get(names.ENV_CDEP_CONTAINER, "") or "").strip() == names.CDEP_CONTAINER_VALUE


def _resolved(path: Path) -> Path:
    return path.expanduser().resolve()


def _registered_paths() -> frozenset[Path]:
    """동기화 등록 자리(시작 받기 · 일꾼 · 저장 표시가 보는 두 DB) — import 때 굳은 값이다."""
    from capa_simulation import sync_boot

    return frozenset(_resolved(path) for path in sync_boot.MANAGED_PATHS)


def judge_place(folder: Path, environ: Mapping[str, str] | None = None) -> PlaceVerdict:
    """새 서버가 그 폴더를 열어도 되나. 아무것도 바꾸지 않고 DB 를 열지 않는다(조건 ④).

    - 표지 없음 → `COPY`(지금 판 — 사본 폴더 판정은 `host.data_paths` 가 그대로 한다, 조건 ⑤).
    - 표지 + 저장소 data/ → `REPOSITORY` 와 두 DB 자리(`settings` 의 그 경로 — 파일이 없어도,
      조건 ⑥).
    - 표지 + data/ 밖 폴더 · 표지 + 자리가 동기화 등록과 어긋남 → `REFUSED` 와 까닭 한 줄.
    """
    if not on_cdep(environ):
        return PlaceVerdict(COPY)
    resolved = _resolved(folder)
    data_dir = _resolved(settings.DATA_DIR)
    if resolved != data_dir:
        return PlaceVerdict(REFUSED, refusal=OUTSIDE_DATA_REFUSAL.format(folder=resolved))
    simulation = _resolved(settings.DUCKDB_PATH)
    equipment = _resolved(settings.EQUIPMENT_DUCKDB_PATH)
    current = frozenset((simulation, equipment))
    if len(current) != 2 or any(path.parent != data_dir for path in current):
        return PlaceVerdict(REFUSED, refusal=DIVERGED_REFUSAL)
    if current != _registered_paths():
        return PlaceVerdict(REFUSED, refusal=DIVERGED_REFUSAL)
    return PlaceVerdict(REPOSITORY, paths=(simulation, equipment))


def entry_data_dir(environ: Mapping[str, str] | None = None) -> Path | None:
    """C-DEP 진입 파일이 새 서버에 넘길 DB 폴더 — 표지가 서면 저장소 `data/`, 아니면 None(폴더 없음
    → 진입 스크립트의 `require_data_dir` 가 띄우지 않는다)."""
    return settings.DATA_DIR if on_cdep(environ) else None


def sync_panel_applies() -> bool:
    """Admin 「DB 동기화」 펼침 · 「지금 올리기」 가 이 서버가 연 DB 를 말하는가.

    `managed` 이고, 이 서버가 연 시뮬레이션 DB 가 동기화 등록 자리일 때만 참이다(C-DEP 입구의
    data/). 사본 폴더로 뜬 새 서버(개발 · 사본 확인)는 동기화 표가 `managed` 로 섞여 있어도
    거짓이다 — 그 펼침 · 알림은 data/ 의 동기화를 말하고 이 서버가 고친 DB 가 아니다. DB 폴더
    없이 뜬 서버도 거짓이다. 프로세스에 한 번인 동기화 판정(`sync_boot.is_managed`)은 DB 자리를
    확인한 뒤에 부른다.
    """
    from capa_simulation.api import app as api_app
    from capa_simulation.api.calc_entry import SourceError

    try:
        served = Path(api_app.database())
    except SourceError:
        return False
    from capa_simulation import sync_boot
    from capa_simulation.persistence import sync_state

    return sync_boot.is_managed() and sync_state.is_enabled(served)
