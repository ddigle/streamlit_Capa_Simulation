# Purpose: 개선 카드 시험 도우미 — 합성 JPEG · 머리 바이트 · 메모리 저장소 · 카드 짓개.

"""개선 카드 시험이 함께 읽는 도우미(시험 파일이 아니다 — `import improve_fakes`).

- **합성 JPEG**(`jpeg_bytes`): SOF 크기를 고른 구조만 맞는 JPEG. 픽셀은 풀지 않는다 — 서버 검사
  (`io/improve_jpeg`)는 마커 구조만 걷는다. 엔트로피 자리에는 `FF 00` 채움이 섞인 바이트를 둔다.
- **머리 바이트**: `heic_head` · `png_head` · `drm_head`.
- **메모리 저장소**(`MemoryDrive`): `improve_store.Drive` 를 채운다 — 요청 기록 · 조건 무시 깃발 ·
  코드 없는 404 깃발 · 놓인 시각과 저장소 시계 · 실패 끼우기(「들어갔는데 답이 끊김」 포함).
- **카드 짓개**: `draft(**고칠칸)` · `writer(n)`(「DEMO 사용자 n」).

값은 모두 합성이다.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from typing import Any

from capa_simulation.io import improve_jpeg, improve_store, s3_small
from capa_simulation.io.s3_small import S3Failure, S3Head, S3Object


def segment(marker: int, payload: bytes) -> bytes:
    """길이가 있는 구획 한 벌(마커 · 길이 2 · 본문)."""
    return bytes((0xFF, marker)) + (len(payload) + 2).to_bytes(2, "big") + payload


def entropy(size: int) -> bytes:
    """엔트로피 자리 바이트 — `FF` 는 `FF 00` 으로 채운다(마커가 섞이지 않게)."""
    if size <= 0:
        return b"\x12\x34"
    pattern = bytes(range(256))
    raw = (pattern * (size // 256 + 1))[:size]
    return raw.replace(b"\xff", b"\xff\x00")


def _sof(width: int, height: int) -> bytes:
    components = b"\x01\x22\x00\x02\x11\x01\x03\x11\x01"
    return segment(
        0xC0, b"\x08" + height.to_bytes(2, "big") + width.to_bytes(2, "big") + b"\x03" + components
    )


_APP0 = segment(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
_DQT = segment(0xDB, b"\x00" + bytes(range(1, 65)))
_DHT = segment(0xC4, b"\x00" + b"\x01" + b"\x00" * 15 + b"\x00")
_SOS = segment(0xDA, b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00")


def jpeg_bytes(
    width: int,
    height: int,
    *,
    app1: bytes = b"",
    com: bytes = b"",
    pad: int = 0,
    segments: Sequence[bytes] = (),
    between: Sequence[bytes] = (),
    trailer: bytes = b"",
) -> bytes:
    """SOF 크기가 `width` × `height` 인 합성 JPEG.

    `app1` 은 APP1(EXIF 꼴 — 앞에 `Exif\\0\\0`) 본문, `com` 은 COM 본문, `pad` 는 엔트로피
    바이트 수다(`FF` 채움만큼 조금 는다). `segments` 는 SOF 앞에 넣을 구획(바이트 그대로),
    `between` 은 첫 스캔 뒤 · 둘째 스캔 앞에 넣을 구획이다(주면 둘째 스캔이 선다). `trailer` 는
    EOI 뒤에 붙는다.
    """
    parts = [b"\xff\xd8", _APP0]
    if app1:
        parts.append(segment(0xE1, b"Exif\x00\x00" + app1))
    if com:
        parts.append(segment(0xFE, com))
    parts.extend(segments)
    parts += [_DQT, _sof(width, height), _DHT, _SOS, entropy(pad)]
    if between:
        parts.extend(between)
        parts += [_SOS, entropy(64)]
    parts += [b"\xff\xd9", trailer]
    return b"".join(parts)


def gps_exif() -> bytes:
    """위치 정보 꼴 EXIF 본문(합성 — GPS 꼬리표 이름과 좌표 글을 싣는다)."""
    return b"MM\x00\x2a\x00\x00\x00\x08GPSLatitude 37.0000N GPSLongitude 127.0000E"


def heic_head() -> bytes:
    """HEIC 사진의 머리(`ftyp` 상자 — 상표 heic)."""
    return b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + b"\x00" * 40


def png_head() -> bytes:
    """PNG 머리(서명 + IHDR 1 × 1)."""
    ihdr = b"\x00\x00\x00\x0dIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
    return improve_jpeg.PNG_HEAD + ihdr + b"\x00" * 40


def drm_head() -> bytes:
    """알려진 보호 문서 감싸기 꼴 머리(합성 — `DRM_HEADS` 첫 꼴 + 빈 바이트)."""
    return improve_jpeg.DRM_HEADS[0] + b"\x00" * 56


# --- 메모리 저장소 -------------------------------------------------------------------------
@dataclass(frozen=True)
class Call:
    """저장소 요청 하나(차례대로 쌓인다)."""

    method: str
    key: str
    if_none_match: bool = False


@dataclass
class _Fault:
    method: str
    prefix: str
    failure: S3Failure
    stored: bool
    times: int


START = datetime(2026, 12, 18, 3, 0, tzinfo=timezone.utc)


class MemoryDrive:
    """`improve_store.Drive` 를 메모리로 채운다.

    - `calls` 는 요청 기록이다. `objects` · `modified` 를 시험이 바로 고쳐도 된다.
    - `ignore_if_none_match` 가 참이면 조건 머리를 무시하고 덮는다(조건을 모르는 저장소).
    - `codeless_404` 가 참이면 없는 키 GET 이 코드 없는 404 실패다(HEAD 는 그대로 없음).
    - `now` 는 저장소 시계(`Date`)다. 놓인 시각(`Last-Modified`)은 쓸 때의 `now` 다.
    - `fail(...)` 은 그 메서드 · 접두의 다음 `times` 번을 실패로 바꾼다. `stored=True` 면 일은
      하고 답만 끊긴다(닿지 못함).
    """

    def __init__(self, *, now: datetime = START) -> None:
        self.objects: dict[str, bytes] = {}
        self.modified: dict[str, datetime] = {}
        self.now = now
        self.calls: list[Call] = []
        self.ignore_if_none_match = False
        self.codeless_404 = False
        self._faults: list[_Fault] = []

    def fail(
        self,
        method: str,
        prefix: str,
        *,
        kind: str = s3_small.KIND_UNREACHABLE,
        status: int | None = None,
        code: str = "",
        stored: bool = False,
        times: int = 1,
    ) -> None:
        self._faults.append(_Fault(method, prefix, S3Failure(kind, status, code), stored, times))

    def tick(self, **delta: float) -> None:
        """저장소 시계를 민다(`days=` · `seconds=` 등)."""
        self.now += timedelta(**delta)

    def keys(self, prefix: str = "") -> list[str]:
        return sorted(key for key in self.objects if key.startswith(prefix))

    def count(self, method: str, prefix: str = "") -> int:
        return sum(
            1 for call in self.calls if call.method == method and call.key.startswith(prefix)
        )

    def _fault(self, method: str, key: str) -> _Fault | None:
        for fault in self._faults:
            if fault.times > 0 and fault.method == method and key.startswith(fault.prefix):
                fault.times -= 1
                return fault
        return None

    def _etag(self, key: str) -> str:
        return hashlib.md5(self.objects[key], usedforsecurity=False).hexdigest()

    def get(self, key: str, *, max_bytes: int) -> S3Object | None:
        self.calls.append(Call("GET", key))
        fault = self._fault("GET", key)
        if fault is not None:
            raise fault.failure
        if key not in self.objects:
            if self.codeless_404:
                raise S3Failure(s3_small.KIND_OTHER, 404, "")
            return None
        body = self.objects[key]
        if len(body) > max_bytes:
            raise S3Failure(s3_small.KIND_TOO_LARGE, 200)
        return S3Object(body, self._etag(key), self.modified.get(key), self.now)

    def head(self, key: str) -> S3Head | None:
        self.calls.append(Call("HEAD", key))
        fault = self._fault("HEAD", key)
        if fault is not None:
            raise fault.failure
        if key not in self.objects:
            return None
        return S3Head(self._etag(key), self.modified.get(key), self.now)

    def put(
        self, key: str, body: bytes, *, content_type: str, max_bytes: int, if_none_match: bool
    ) -> str:
        del content_type
        self.calls.append(Call("PUT", key, if_none_match))
        if len(body) > max_bytes:
            raise S3Failure(s3_small.KIND_TOO_LARGE)
        fault = self._fault("PUT", key)
        if fault is not None and not fault.stored:
            raise fault.failure
        if if_none_match and key in self.objects and not self.ignore_if_none_match:
            raise S3Failure(s3_small.KIND_PRECONDITION, 412, "PreconditionFailed")
        self.objects[key] = body
        self.modified[key] = self.now
        if fault is not None:
            raise fault.failure
        return self._etag(key)

    def delete(self, key: str) -> None:
        self.calls.append(Call("DELETE", key))
        fault = self._fault("DELETE", key)
        if fault is not None and not fault.stored:
            raise fault.failure
        self.objects.pop(key, None)
        self.modified.pop(key, None)
        if fault is not None:
            raise fault.failure


# --- 카드 짓개 -----------------------------------------------------------------------------
def writer(n: int | str) -> improve_store.Writer:
    """합성 사람 하나 — 보이는 이름 「DEMO 사용자 n」."""
    return improve_store.writer_of(f"demo.user.{n}", f"DEMO 사용자 {n}")


_DRAFT = improve_store.CardDraft(
    floor="C1-2F",
    x=12.5,
    y=40.0,
    canvas_w=120.0,
    canvas_h=60.0,
    around=improve_store.Around(zones=("DEMO 영역 1",), units=("DEMO-EQP-01",), columns=("A-3",)),
    around_day=date(2026, 12, 17),
    title="DEMO-EQP-01 곁 바닥 정리",
    text="합성 글",
    cat=None,
    before=date(2026, 12, 10),
)


def draft(**changes: Any) -> improve_store.CardDraft:
    """합성 카드 초안 — 고칠 칸만 이름으로 준다."""
    return replace(_DRAFT, **changes)
