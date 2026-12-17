# Purpose: 개선 사진 JPEG 를 표준 라이브러리로 구조 검사하고 메타 마커(APP1 ~ APP15 · COM)를 걷는다.

"""개선 사진 검사 — 브라우저가 줄여 올린 JPEG 두 벌(화면용 · 미리보기)을 받기 전에 본다.

픽셀은 풀지 않는다(새 라이브러리 없음). 마커 구조만 걷는다.

- **머리 가르기**(`sniff`): JPEG(`FF D8 FF`) · PNG · HEIC(`ftyp` 상표) · 알려진 보호 문서 감싸기 꼴
  (`DRM_HEADS`) · 그 밖.
- **구조**(`inspect`): SOI 로 시작하고 SOF 가 첫 SOS 앞에 하나만 있으며 EOI 로 끝난다. 크기는
  SOF 의 높이 · 너비다(0 이면 깨짐).
- **메타 걷기**(`strip_meta`): APP1 ~ APP15 · COM 을 어디에 있든(스캔 사이 포함) 걷고, APP0 과
  나머지는 차례 그대로 둔다. EOI 뒤 바이트는 자른다. 그래서 위치 정보(EXIF GPS 는 APP1)는 서버가
  남기지 않는다.

**빠르기.** 이벤트 루프에서 바로 부른다. 고리는 구획(마커 하나)마다 한 번 돌고, SOS 뒤 엔트로피
바이트는 컴파일한 바이트 정규식 한 번으로 다음 마커까지 건너뛴다 — 바이트마다 도는 파이썬 고리가
없다. 구획 수는 `MAX_SEGMENTS` 까지다(넘으면 `broken`). 길이 없는 마커(2바이트)나 빈 구획(4바이트)을
잇대면 2 MiB 에 구획이 수십만 개 서서 루프를 오래 붙잡기 때문이다 — 브라우저 캔버스가 구운 JPEG
은 구획이 열 개 남짓이다. 예외 글에는 본문을 싣지 않는다(거절 낱말 `code` 만).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final, Literal

JpegCode = Literal["not_jpeg", "heic", "drm", "broken", "too_large", "too_wide"]
Sniffed = Literal["jpeg", "png", "heic", "drm", "other"]

JPEG_HEAD: Final = b"\xff\xd8\xff"
PNG_HEAD: Final = b"\x89PNG\r\n\x1a\n"
# 알려진 보호 문서 감싸기 꼴 — OLE 복합 문서 상자(사무 문서 보호가 파일을 감쌀 때 흔한 꼴).
# 그림 파일은 이 머리로 시작하지 않는다.
DRM_HEADS: Final[tuple[bytes, ...]] = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",)
# HEIF 계열 상표(HEIC 사진). AVIF 는 JPG · PNG 가 아니라 「그 밖」 이다.
HEIC_BRANDS: Final = frozenset(
    {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"hevm", b"hevs", b"mif1", b"msf1"}
)
_NOT_HEIC_BRANDS: Final = frozenset({b"avif", b"avis"})
SNIFF_BYTES: Final = 64
# 한 파일의 구획(SOI · EOI 포함) 상한.
MAX_SEGMENTS: Final = 256

_SOI: Final = 0xD8
_EOI: Final = 0xD9
_SOS: Final = 0xDA
# 길이가 없는 마커 — TEM · RST0 ~ RST7.
_STANDALONE: Final = frozenset({0x01, *range(0xD0, 0xD8)})
# SOF0 ~ SOF15 가운데 DHT(C4) · JPG(C8) · DAC(CC) 를 뺀 것.
_SOF: Final = frozenset(set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC})
# 걷는 메타 — APP1 ~ APP15 · COM.
META_MARKERS: Final = frozenset({*range(0xE1, 0xF0), 0xFE})
# 마커 앞 채움(FF 여럿)을 건너 마커 바이트 바로 앞에서 멈춘다.
_MARKER_AT: Final = re.compile(rb"\xff+(?=[^\x00\xff])")
# 엔트로피 바이트 안의 다음 마커 — FF 뒤가 00(채움) · RST · FF 가 아닌 첫 자리.
_NEXT_MARKER: Final = re.compile(rb"\xff(?![\x00\xd0-\xd7\xff])")


class JpegRefused(ValueError):
    """받지 않는 사진. 글은 거절 낱말뿐이다."""

    def __init__(self, code: JpegCode) -> None:
        super().__init__(code)
        self.code: JpegCode = code


@dataclass(frozen=True)
class JpegInfo:
    width: int
    height: int


@dataclass(frozen=True)
class _Segment:
    """구획 하나 — `data[start:end]`(앞 채움 FF 포함). `at` 은 마커 바이트 자리다. SOS 는 뒤따르는
    엔트로피 바이트까지 든다."""

    marker: int
    start: int
    end: int
    at: int


def sniff(head: bytes) -> Sniffed:
    """파일 머리로 꼴을 가른다(앞 `SNIFF_BYTES` 바이트면 넉넉하다)."""
    if head.startswith(JPEG_HEAD):
        return "jpeg"
    if head.startswith(PNG_HEAD):
        return "png"
    if any(head.startswith(mark) for mark in DRM_HEADS):
        return "drm"
    if len(head) >= 12 and head[4:8] == b"ftyp":
        major = head[8:12]
        if major in _NOT_HEIC_BRANDS:
            return "other"
        size = min(int.from_bytes(head[0:4], "big"), len(head))
        brands = {major, *(head[at : at + 4] for at in range(16, size - 3, 4))}
        if brands & HEIC_BRANDS:
            return "heic"
    return "other"


def _segment_at(data: bytes, pos: int) -> _Segment:
    """`pos`(마커 앞 FF)에서 시작하는 구획 하나. SOS 면 엔트로피 바이트를 정규식 한 번으로 건너
    다음 마커 앞까지 든다. 어긋나면 `broken`."""
    matched = _MARKER_AT.match(data, pos)
    if matched is None or matched.end() >= len(data):
        raise JpegRefused("broken")
    at = matched.end()
    marker = data[at]
    if marker == _EOI or marker in _STANDALONE:
        return _Segment(marker, pos, at + 1, at)
    if marker == _SOI or marker == 0x00:
        raise JpegRefused("broken")
    length = int.from_bytes(data[at + 1 : at + 3], "big")
    end = at + 1 + length
    if length < 2 or end > len(data):
        raise JpegRefused("broken")
    if marker == _SOS:
        scan_end = _NEXT_MARKER.search(data, end)
        if scan_end is None:
            raise JpegRefused("broken")
        end = scan_end.start()
    return _Segment(marker, pos, end, at)


def _walk(data: bytes) -> tuple[list[_Segment], JpegInfo]:
    """SOI 부터 EOI 까지 구획 목록과 크기. 구획마다 한 번 돈다(`MAX_SEGMENTS` 넘으면 `broken`)."""
    if not data.startswith(JPEG_HEAD):
        raise JpegRefused("not_jpeg")
    segments = [_Segment(_SOI, 0, 2, 1)]
    pos = 2
    size: JpegInfo | None = None
    scans = 0
    while True:
        if len(segments) >= MAX_SEGMENTS:
            raise JpegRefused("broken")
        segment = _segment_at(data, pos)
        segments.append(segment)
        pos = segment.end
        if segment.marker == _EOI:
            break
        if segment.marker in _SOF:
            if size is not None or scans:
                raise JpegRefused("broken")
            size = _frame_size(data, segment)
        elif segment.marker == _SOS:
            if size is None:
                raise JpegRefused("broken")
            scans += 1
    if size is None or not scans:
        raise JpegRefused("broken")
    return segments, size


def _frame_size(data: bytes, segment: _Segment) -> JpegInfo:
    """SOF 구획의 높이 · 너비(마커 · 길이 2 · 정밀도 1 뒤)."""
    body = data[segment.at + 3 : segment.end]
    if len(body) < 6:
        raise JpegRefused("broken")
    height = int.from_bytes(body[1:3], "big")
    width = int.from_bytes(body[3:5], "big")
    if not height or not width:
        raise JpegRefused("broken")
    return JpegInfo(width=width, height=height)


def inspect(data: bytes) -> JpegInfo:
    """마커 구조를 걷고 SOF 크기를 준다. JPEG 머리가 아니면 `not_jpeg`, 구조가 어긋나면 `broken`."""
    return _walk(data)[1]


def _joined(data: bytes, segments: list[_Segment]) -> bytes:
    kept = (data[part.start : part.end] for part in segments if part.marker not in META_MARKERS)
    return b"".join(kept)


def strip_meta(data: bytes) -> bytes:
    """APP1 ~ APP15 · COM 을 걷고 EOI 뒤를 자른 바이트(APP0 · 나머지는 차례 그대로)."""
    return _joined(data, _walk(data)[0])


def accept(data: bytes, *, max_edge: int, max_bytes: int) -> bytes:
    """받을 사진이면 걸러진 바이트, 아니면 `JpegRefused`.

    차례: 크기(`too_large`) → 머리(`heic` · `drm` · `not_jpeg`) → 구조(`broken`) → 긴 변
    (`too_wide`) → 메타 걷기.
    """
    if len(data) > max_bytes:
        raise JpegRefused("too_large")
    kind = sniff(data[:SNIFF_BYTES])
    if kind == "heic":
        raise JpegRefused("heic")
    if kind == "drm":
        raise JpegRefused("drm")
    if kind != "jpeg":
        raise JpegRefused("not_jpeg")
    segments, size = _walk(data)
    if max(size.width, size.height) > max_edge:
        raise JpegRefused("too_wide")
    return _joined(data, segments)
