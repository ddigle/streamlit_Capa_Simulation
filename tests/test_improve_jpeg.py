# Purpose: 개선 사진 서버 검사의 머리 · 구조 · 크기 · 긴 변 · 메타 걷기 · 구획 고리를 고정한다.

"""`io/improve_jpeg` — 합성 바이트만 쓴다(`tests/improve_fakes.py`)."""

from __future__ import annotations

from typing import Any

import improve_fakes as F
import pytest

from capa_simulation.io import improve_jpeg as J
from capa_simulation.io import improve_store as S

VIEW = {"max_edge": S.VIEW_EDGE, "max_bytes": S.VIEW_MAX_BYTES}
THUMB = {"max_edge": S.THUMB_EDGE, "max_bytes": S.THUMB_MAX_BYTES}


def test_the_limits_are_the_store_constants() -> None:
    assert VIEW == {"max_edge": 1600, "max_bytes": 2 * 1024 * 1024}
    assert THUMB == {"max_edge": 400, "max_bytes": 256 * 1024}


def _refused(data: bytes, **limits: int) -> str:
    with pytest.raises(J.JpegRefused) as caught:
        J.accept(data, **(limits or VIEW))
    assert str(caught.value) == caught.value.code
    assert caught.value.__context__ is None
    return caught.value.code


# --- 머리 ---------------------------------------------------------------------------------
def test_sniff_tells_the_heads_apart() -> None:
    assert J.sniff(F.jpeg_bytes(10, 10)) == "jpeg"
    assert J.sniff(F.png_head()) == "png"
    assert J.sniff(F.heic_head()) == "heic"
    assert J.sniff(F.drm_head()) == "drm"
    assert J.sniff(b"GIF89a" + b"\x00" * 20) == "other"
    assert J.sniff(b"") == "other"
    compatible = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00isomheix"
    assert J.sniff(compatible) == "heic", "호환 상표로도 HEIC 를 가린다"
    assert J.sniff(b"\x00\x00\x00\x1cftypavif\x00\x00\x00\x00avifmif1miaf") == "other"
    assert J.sniff(b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp41") == "other"


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (F.heic_head(), "heic"),
        (F.png_head(), "not_jpeg"),
        (F.drm_head(), "drm"),
        (b"", "not_jpeg"),
        (b"\x00" * 100, "not_jpeg"),
        (b"\xff\xd8\xfe", "not_jpeg"),
    ],
)
def test_only_a_jpeg_head_passes(data: bytes, code: str) -> None:
    assert _refused(data) == code


# --- 크기 · 긴 변 ----------------------------------------------------------------------------
def test_the_byte_limit_holds_to_the_byte() -> None:
    data = F.jpeg_bytes(100, 80, pad=1000)
    assert J.accept(data, max_edge=1600, max_bytes=len(data))
    assert _refused(data, max_edge=1600, max_bytes=len(data) - 1) == "too_large"
    assert _refused(F.heic_head(), max_edge=1600, max_bytes=8) == "too_large", "크기가 먼저다"


@pytest.mark.parametrize(
    ("width", "height", "limits", "ok"),
    [
        (1600, 1200, VIEW, True),
        (1601, 1200, VIEW, False),
        (900, 1601, VIEW, False),
        (400, 300, THUMB, True),
        (300, 400, THUMB, True),
        (401, 300, THUMB, False),
        (300, 401, THUMB, False),
    ],
)
def test_the_long_side_comes_from_the_frame(
    width: int, height: int, limits: dict[str, int], ok: bool
) -> None:
    data = F.jpeg_bytes(width, height)
    assert J.inspect(data) == J.JpegInfo(width=width, height=height)
    if ok:
        assert J.accept(data, **limits)
    else:
        assert _refused(data, **limits) == "too_wide"


def test_a_view_over_one_mebibyte_passes_in_one_walk() -> None:
    data = F.jpeg_bytes(1600, 1200, pad=2 * 1024 * 1024 - 16_384)
    assert 1024 * 1024 < len(data) <= VIEW["max_bytes"]
    assert J.accept(data, **VIEW) == data, "메타가 없으면 바이트 그대로다"


# --- 구조 ---------------------------------------------------------------------------------
def _broken_cases() -> list[bytes]:
    good = F.jpeg_bytes(20, 10)
    sof = F._sof(20, 10)
    return [
        good[:-2],
        good[:-10],
        good.replace(sof, b""),
        good.replace(sof, F._sof(0, 10)),
        good.replace(sof, F._sof(20, 0)),
        good.replace(sof, sof + sof),
        good.replace(F._SOS + F.entropy(0), F._SOS + F.entropy(0) + sof),
        good.replace(F._DQT, b"\xff\xdb\xff\xff" + F._DQT[4:]),
        good.replace(F._DQT, b"\xff\xdb\x00\x01" + F._DQT[4:]),
        good.replace(F._DQT, b"\xff\xd8" + F._DQT),
        good.replace(F._DQT, b"\x00\x00" + F._DQT),
        good.replace(F._DQT, b"\xff\x00" + F._DQT),
        b"\xff\xd8\xff\xd9",
        b"\xff\xd8\xff",
    ]


@pytest.mark.parametrize("index", range(len(_broken_cases())))
def test_a_broken_structure_is_refused(index: int) -> None:
    data = _broken_cases()[index]
    assert _refused(data) == "broken"
    with pytest.raises(J.JpegRefused):
        J.inspect(data)


def test_fill_bytes_and_restart_markers_are_structure() -> None:
    plain = F.jpeg_bytes(30, 20)
    filled = plain.replace(F._DQT, b"\xff\xff" + F._DQT)
    assert J.inspect(filled) == J.JpegInfo(30, 20)
    restarts = plain.replace(F.entropy(0), b"\x12\xff\xd0\x34\xff\x00\x56\xff\xd7\x01")
    assert J.inspect(restarts) == J.JpegInfo(30, 20)
    assert J.accept(restarts, **VIEW) == restarts


# --- 메타 걷기 -----------------------------------------------------------------------------
def test_location_and_comments_are_stripped_and_app0_stays() -> None:
    data = F.jpeg_bytes(640, 480, app1=F.gps_exif(), com=b"DEMO camera note", pad=5000)
    assert b"GPSLatitude" in data
    out = J.accept(data, **VIEW)
    assert b"GPSLatitude" not in out and b"Exif" not in out and b"DEMO camera" not in out
    assert b"JFIF" in out, "APP0 은 둔다"
    assert J.inspect(out) == J.JpegInfo(640, 480)
    assert J.strip_meta(out) == out, "두 번 걸러도 같다"
    assert len(data) - len(out) == len(F.segment(0xE1, b"Exif\x00\x00" + F.gps_exif())) + len(
        F.segment(0xFE, b"DEMO camera note")
    )


def test_every_app_marker_from_1_to_15_and_com_go() -> None:
    extra = [F.segment(marker, b"DEMO-meta-%d" % marker) for marker in range(0xE1, 0xF0)]
    data = F.jpeg_bytes(50, 50, segments=[*extra, F.segment(0xFE, b"DEMO-meta-com")])
    out = J.strip_meta(data)
    assert b"DEMO-meta" not in out
    assert out == F.jpeg_bytes(50, 50)


def test_meta_between_scans_and_bytes_after_the_end_go() -> None:
    hidden = F.segment(0xE1, b"Exif\x00\x00" + F.gps_exif())
    trailer = b"DEMO trailer GPSLatitude"
    data = F.jpeg_bytes(60, 40, between=[hidden], trailer=trailer)
    out = J.accept(data, **VIEW)
    assert b"GPSLatitude" not in out and b"trailer" not in out
    assert out == data.replace(hidden, b"")[: -len(trailer)]
    assert out.endswith(b"\xff\xd9")
    assert J.inspect(out) == J.JpegInfo(60, 40)


# --- 빠르기 --------------------------------------------------------------------------------
def _calls(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    counted: list[int] = []
    real = J._segment_at

    def counting(data: bytes, pos: int) -> Any:
        counted.append(pos)
        return real(data, pos)

    monkeypatch.setattr(J, "_segment_at", counting)
    return counted


def test_the_loop_runs_once_per_segment_not_per_byte(monkeypatch: pytest.MonkeyPatch) -> None:
    counted = _calls(monkeypatch)
    J.accept(F.jpeg_bytes(100, 100), **VIEW)
    base = len(counted)
    assert base == 6, "APP0 · DQT · SOF · DHT · SOS · EOI"
    for count in (1, 5, 20):
        counted.clear()
        apps = [F.segment(0xE1, b"Exif\x00\x00" + b"\x00" * 60_000) for _ in range(count)]
        J.accept(F.jpeg_bytes(100, 100, segments=apps), **VIEW)
        assert len(counted) == base + count
    counted.clear()
    J.accept(F.jpeg_bytes(1600, 1200, pad=2 * 1024 * 1024 - 16_384), **VIEW)
    assert len(counted) == base, "엔트로피 바이트 수와 상관없이 구획 수만큼"


def test_a_flood_of_tiny_segments_is_broken_within_the_segment_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """길이 없는 마커(TEM `FF 01`)나 빈 구획(길이 2)을 잇대 2 MiB 를 채워도 고리는 `MAX_SEGMENTS`
    번 안에서 멈춘다 — 이벤트 루프를 붙잡지 않는다."""
    counted = _calls(monkeypatch)
    tail = F.jpeg_bytes(100, 100)[2:]
    room = VIEW["max_bytes"] - len(tail) - 2
    floods = (
        b"\xff\xd8" + b"\xff\x01" * (room // 2) + tail,
        b"\xff\xd8" + F.segment(0xE1, b"") * (room // 4) + tail,
    )
    for data in floods:
        assert len(data) <= VIEW["max_bytes"]
        counted.clear()
        assert _refused(data) == "broken"
        assert len(counted) < J.MAX_SEGMENTS
    fits = [F.segment(0xE1, b"") for _ in range(J.MAX_SEGMENTS - 7)]
    counted.clear()
    J.accept(F.jpeg_bytes(100, 100, segments=fits), **VIEW)
    assert len(counted) == J.MAX_SEGMENTS - 1, "SOI 를 뺀 구획마다 한 번 — 상한에 꼭 맞으면 받는다"
    with pytest.raises(J.JpegRefused):
        J.inspect(F.jpeg_bytes(100, 100, segments=[*fits, F.segment(0xE1, b"")]))
