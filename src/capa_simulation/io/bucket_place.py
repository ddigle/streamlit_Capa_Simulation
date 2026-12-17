# Purpose: 운영 버킷 작은 저장이 서는 곳인지 판정하고 닿을 곳 · 조건부 쓰기 능력을 준다.

"""저장 자리 판정 공용(텃밭마을 · 개선 카드).

**켜지는 곳.** 통합인증이 켜져 있고 동기화 모드가 `managed` 인 서버뿐이다(`ready`). 켜짐인데
설정이 어긋나면(모드 글 틀림 · 설정 파일 깨짐 · S3 키 없음) `unset` 이고, 그 밖은 `off` 다.
`unset` 을 `off` 와 가르는 까닭은 부르는 쪽이 빈 저장으로 서지 않고 「데이터 Error」 로 기다리게
하려는 것이다.

**능력 값.** 능력 파일(`config/object_storage_capabilities.json`)의
`conditional_put_if_none_match_star` 가 참일 때만 `conditional_put` 이 참이다 — 능력 파일을 읽는
곳이 `io/object_storage.load_settings` 하나뿐이라 자리와 함께 준다. 파일이 없거나 값이 참이 아니면
거짓이다. 그래서 개선 모듈(`improve_*`)은 `io.object_storage` 를 들이지 않고 이 모듈만 부른다.

S3 는 부르지 않는다. 설정 파일을 읽으므로 부르는 쪽이 한 번만 묻는다. 무거운 설정 모듈은 함수 안에서
들여 모듈 속성으로 부른다(시험의 갈아 끼우기가 그대로 듣게).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final, Literal

from capa_simulation.io.s3_small import S3Target

Place = Literal["off", "unset", "ready"]
CONDITIONAL_PUT_KEY: Final = "conditional_put_if_none_match_star"


@dataclass(frozen=True)
class PlaceInfo:
    """자리 판정 한 벌 — 닿을 곳은 `ready` 일 때만 있고 repr 에 나오지 않는다."""

    state: Place
    target: S3Target | None = field(repr=False)
    conditional_put: bool


def place() -> PlaceInfo:
    """지금 서버의 저장 자리(모듈 설명 켜지는 곳)."""
    from capa_simulation.auth import runtime
    from capa_simulation.auth.config import SsoMode
    from capa_simulation.io import object_storage

    cfg = runtime.config()
    if cfg.mode is not SsoMode.ON:
        return PlaceInfo("off", None, False)
    try:
        settings = object_storage.load_settings()
    except object_storage.StorageSettingsError:
        return PlaceInfo("unset", None, False)
    conditional = settings.capabilities.get(CONDITIONAL_PUT_KEY) is True
    if settings.mode != object_storage.MODE_MANAGED:
        return PlaceInfo("off", None, conditional)
    target = cfg.access_s3
    if target is None:
        return PlaceInfo("unset", None, conditional)
    return PlaceInfo("ready", target, conditional)
