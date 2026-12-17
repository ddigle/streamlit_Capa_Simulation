# Purpose: s3_small 의 조건부 PUT · 412 가름 · 지우기 마감과 기본 부름 그대로를 고정한다.

"""`io/s3_small.put_object(if_none_match=…)` · `delete_object(deadline_seconds=…)`.

가짜 S3(`scripts/s3_mock_store.py`)가 서명을 받은 그대로 다시 지어 보므로, 조건 머리가 서명에 든
것도 그 저장소가 받아 주는 것으로 본다. 기본값 부름은 머리 한 벌이 지금과 바이트까지 같아야 한다 —
다른 쓰는 곳(접속 명단 · 모듈 데이터 · BDQ · 부대공정 · 텃밭마을)이 그대로 서게. 값은 모두 합성이다.
"""

from __future__ import annotations

import base64
import hashlib
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any
from urllib.parse import SplitResult, urlsplit

import pytest

from capa_simulation.io import s3_small, village_saves
from capa_simulation.io.s3_small import S3Failure, S3Target

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from s3_mock_store import MockStore, start_mock  # noqa: E402

KEY = "improve/cards/1/r000001.json"
BODY = b'{"format":1}'
MOMENT = 1_765_000_000.0


@pytest.fixture()
def mock_s3() -> Iterator[tuple[MockStore, S3Target]]:
    store = MockStore()
    server, endpoint = start_mock(store)
    yield store, S3Target(endpoint, store.bucket, store.region, store.access_key, store.secret_key)
    server.shutdown()
    server.server_close()


def _sent(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, str]]:
    """보낼 머리 한 벌을 붙잡는다 — 저장소에는 닿지 않고 200 으로 답한다."""
    sent: list[dict[str, str]] = []

    def capture(
        _parts: SplitResult,
        _method: str,
        _path: str,
        _body: bytes,
        headers: Mapping[str, str],
        **_more: Any,
    ) -> tuple[int, str, bytes]:
        sent.append(dict(headers))
        return 200, "etag", b""

    monkeypatch.setattr(s3_small, "_round_trip", capture)
    return sent


def _target() -> S3Target:
    return S3Target("http://127.0.0.1:9", "Demo_bucket", "us-east-1", "demo-a", "demo-s")


def test_a_default_put_sends_the_same_headers_as_before(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = _sent(monkeypatch)
    target = _target()
    s3_small.put_object(target, KEY, BODY, moment=MOMENT)
    digest = base64.b64encode(hashlib.md5(BODY, usedforsecurity=False).digest()).decode("ascii")
    parts = urlsplit(target.endpoint_url)
    expected = s3_small.signed_headers(
        target,
        "PUT",
        s3_small.object_path(target.bucket, KEY),
        host=parts.netloc,
        payload_sha256=hashlib.sha256(BODY).hexdigest(),
        moment=MOMENT,
        extra={"Content-Type": "application/json", "Content-MD5": digest},
    )
    assert sent == [expected]
    assert "If-None-Match" not in sent[0]
    assert "if-none-match" not in sent[0]["Authorization"]
    s3_small.put_object(target, KEY, BODY, moment=MOMENT, if_none_match=False)
    assert sent[1] == expected


def test_the_condition_is_sent_and_signed_only_when_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = _sent(monkeypatch)
    s3_small.put_object(_target(), KEY, BODY, moment=MOMENT, if_none_match=True)
    assert sent[0]["If-None-Match"] == "*"
    signed = sent[0]["Authorization"].split("SignedHeaders=")[1].split(",")[0].split(";")
    assert "if-none-match" in signed


def test_an_existing_key_refuses_a_conditional_put(mock_s3: tuple[MockStore, S3Target]) -> None:
    mock, target = mock_s3
    s3_small.put_object(target, KEY, BODY, if_none_match=True)
    with pytest.raises(S3Failure) as caught:
        s3_small.put_object(target, KEY, b'{"format":2}', if_none_match=True)
    assert (caught.value.kind, caught.value.status) == (s3_small.KIND_PRECONDITION, 412)
    with mock.lock:
        assert mock.objects[KEY] == BODY, "덮지 않았다"
    s3_small.put_object(target, KEY, b'{"format":3}')
    with mock.lock:
        assert mock.objects[KEY] == b'{"format":3}', "조건 없는 PUT 은 지금처럼 덮는다"


def test_a_store_that_ignores_the_condition_overwrites(mock_s3: tuple[MockStore, S3Target]) -> None:
    mock, target = mock_s3
    mock.ignore_if_none_match = True
    s3_small.put_object(target, KEY, BODY, if_none_match=True)
    s3_small.put_object(target, KEY, b"{}", if_none_match=True)
    with mock.lock:
        assert mock.objects[KEY] == b"{}"


@pytest.mark.parametrize(
    ("status", "code", "kind"),
    [
        (412, "PreconditionFailed", s3_small.KIND_PRECONDITION),
        (409, "ConditionalRequestConflict", s3_small.KIND_PRECONDITION),
        (409, "OperationAborted", s3_small.KIND_OTHER),
        (403, "AccessDenied", s3_small.KIND_AUTH),
        (404, "NoSuchBucket", s3_small.KIND_NO_BUCKET),
        (500, "InternalError", s3_small.KIND_OTHER),
    ],
)
def test_the_put_failure_kinds(
    mock_s3: tuple[MockStore, S3Target], status: int, code: str, kind: str
) -> None:
    mock, target = mock_s3
    mock.force["PUT"] = (status, code)
    with pytest.raises(S3Failure) as caught:
        s3_small.put_object(target, KEY, BODY, if_none_match=True)
    assert (caught.value.kind, caught.value.status, caught.value.code) == (kind, status, code)


def test_a_412_on_a_read_is_not_a_precondition(mock_s3: tuple[MockStore, S3Target]) -> None:
    mock, target = mock_s3
    mock.force["GET"] = (412, "PreconditionFailed")
    with pytest.raises(S3Failure) as caught:
        s3_small.get_object(target, KEY)
    assert caught.value.kind == s3_small.KIND_OTHER


def test_a_precondition_does_not_rest_the_store() -> None:
    failure = S3Failure(s3_small.KIND_PRECONDITION, 412, "PreconditionFailed")
    assert village_saves.store_down(failure) is False
    assert village_saves.store_down(S3Failure(s3_small.KIND_PRECONDITION, 409)) is False


def test_a_delete_keeps_its_deadline(mock_s3: tuple[MockStore, S3Target]) -> None:
    mock, target = mock_s3
    mock.put(KEY, BODY)
    s3_small.delete_object(target, KEY, deadline_seconds=5.0)
    with mock.lock:
        assert KEY not in mock.objects
    mock.delay_seconds = 0.6
    with pytest.raises(S3Failure) as caught:
        s3_small.delete_object(target, KEY, deadline_seconds=0.2)
    assert caught.value.kind == s3_small.KIND_TIMEOUT
