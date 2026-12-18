# Purpose: 개선 저장을 가짜 S3 위에서 돌려 판 · 겹침 · 사진 칸 · 영구 지우기 · 마감을 본다.

"""`io/improve_store` 를 `scripts/s3_mock_store.py` 위에서 — 판 · 겹침 · 사진 칸 · 마감.

다른 서버는 같은 가짜 저장소를 보는 `ImproveStore` 한 벌 더로 흉내 낸다. 「요약을 못 쓴 서버」 는
요약 PUT 실패로 짓는다. 값은 모두 합성이다."""

from __future__ import annotations

import json
import sys
import threading
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest
from improve_fakes import draft, jpeg_bytes, writer

from capa_simulation.io import improve_store as S
from capa_simulation.io import s3_small
from capa_simulation.io.s3_small import S3Failure, S3Head, S3Object, S3Target

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from s3_mock_store import MockStore, start_mock  # noqa: E402

A = writer("A")
B = writer("B")
VIEW = jpeg_bytes(1600, 900)
THUMB = jpeg_bytes(400, 225)
TODAY = date(2026, 12, 18)
Mock = tuple[MockStore, S3Target]


@pytest.fixture
def mock_s3() -> Iterator[Mock]:
    store = MockStore()
    server, endpoint = start_mock(store)
    try:
        yield (
            store,
            S3Target(endpoint, store.bucket, store.region, store.access_key, store.secret_key),
        )
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture(autouse=True)
def _switch_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(S.SWITCH_ENV, raising=False)


def server(target: S3Target, *, seed_path: Path = S.SEED_PATH) -> S.ImproveStore:
    return S.ImproveStore(S.S3Drive(target), conditional_put=True, seed_path=seed_path)


def sent(mock: MockStore, start: int = 0) -> list[tuple[str, str]]:
    """받은 요청(메서드, 키) — 질의는 뗀다."""
    with mock.lock:
        requests = list(mock.requests[start:])
    return [
        (method, unquote(urlsplit(path).path).lstrip("/").partition("/")[2])
        for method, path in requests
    ]


def keys_of(mock: MockStore, method: str, prefix: str = "", start: int = 0) -> list[str]:
    return [key for got, key in sent(mock, start) if got == method and key.startswith(prefix)]


def objects(mock: MockStore, prefix: str = "") -> dict[str, bytes]:
    with mock.lock:
        return {key: body for key, body in mock.objects.items() if key.startswith(prefix)}


def index_rows(mock: MockStore) -> list[dict[str, object]]:
    rows = json.loads(objects(mock)[S.INDEX_KEY])["rows"]
    assert isinstance(rows, list)
    return rows


def stale_index(mock: MockStore, times: int = 1) -> None:
    """다음 요약 PUT 을 거절한다 — 그 서버의 카드 판만 들어가고 요약은 낡는다."""
    mock.force_on("PUT", S.INDEX_KEY, times=times, status=403, code="AccessDenied")


class Spy:
    """`S3Drive` 앞에서 부름(메서드 · 키 · 조건 머리)을 적는다."""

    def __init__(self, inner: S.S3Drive) -> None:
        self.inner = inner
        self.calls: list[tuple[str, str, bool]] = []

    def get(self, key: str, *, max_bytes: int) -> S3Object | None:
        self.calls.append(("GET", key, False))
        return self.inner.get(key, max_bytes=max_bytes)

    def head(self, key: str) -> S3Head | None:
        self.calls.append(("HEAD", key, False))
        return self.inner.head(key)

    def put(
        self, key: str, body: bytes, *, content_type: str, max_bytes: int, if_none_match: bool
    ) -> str:
        self.calls.append(("PUT", key, if_none_match))
        return self.inner.put(
            key, body, content_type=content_type, max_bytes=max_bytes, if_none_match=if_none_match
        )

    def delete(self, key: str) -> None:
        self.calls.append(("DELETE", key, False))
        self.inner.delete(key)


# --- 판 · 겹침 --------------------------------------------------------------------------------
def test_revision_keys_are_put_once_and_index_rows_never_shrink(mock_s3: Mock) -> None:
    mock, target = mock_s3
    store = server(target)
    counts: list[int] = []
    steps = (
        lambda: store.create_card(draft(), who=A),
        lambda: store.create_card(draft(title="둘째"), who=A),
        lambda: store.edit_card(1, base_rev=1, change=S.CardChange(text="고침"), who=A),
        lambda: store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY),
        lambda: store.hide_card(1, who=A),
        lambda: store.purge_card(1, expect_rev=4, who=A),
        lambda: store.create_card(draft(title="셋째"), who=A),
    )
    for step in steps:
        step()
        counts.append(len(index_rows(mock)))
    assert counts == sorted(counts) and counts[-1] == 3
    revisions = [key for key in keys_of(mock, "PUT", "improve/cards/") if "/r" in key]
    assert len(revisions) == len(set(revisions)) == 6
    assert index_rows(mock)[0] == {"no": 1, "rev": 4, "purged": True}
    versions = json.loads(objects(mock)[S.INDEX_KEY])["ver"]
    assert versions == len(keys_of(mock, "PUT", S.INDEX_KEY))


def test_a_412_on_the_next_revision_is_a_conflict(mock_s3: Mock) -> None:
    mock, target = mock_s3
    one, two = server(target), server(target)
    one.create_card(draft(), who=A)
    two.read_index()
    stale_index(mock)
    one.edit_card(1, base_rev=1, change=S.CardChange(text="먼저"), who=A)
    with pytest.raises(S.Conflict):
        two.edit_card(1, base_rev=1, change=S.CardChange(text="나중"), who=B)
    assert keys_of(mock, "PUT", S.card_key(1, 2)) == [S.card_key(1, 2)] * 2
    assert json.loads(objects(mock)[S.card_key(1, 2)])["text"] == "먼저"
    assert two.read_card(1).text == "먼저"


def test_a_store_ignoring_the_condition_still_lets_one_writer_win(mock_s3: Mock) -> None:
    mock, target = mock_s3
    mock.ignore_if_none_match = True
    one, two = server(target), server(target)
    one.create_card(draft(), who=A)
    probe = one.probe()
    assert probe is not None and probe.conditional == "무시"
    two.read_index()
    stale_index(mock)
    one.edit_card(1, base_rev=1, change=S.CardChange(text="먼저"), who=A)
    with pytest.raises(S.Conflict):
        two.edit_card(1, base_rev=1, change=S.CardChange(text="나중"), who=B)
    assert keys_of(mock, "PUT", S.card_key(1, 2)) == [S.card_key(1, 2)]
    assert json.loads(objects(mock)[S.card_key(1, 2)])["text"] == "먼저"


def test_two_threads_on_one_server_one_wins(mock_s3: Mock) -> None:
    _, target = mock_s3
    store = server(target)
    store.create_card(draft(), who=A)
    gate = threading.Barrier(2)
    results: list[str] = []

    def edit(text: str) -> None:
        gate.wait()
        try:
            store.edit_card(1, base_rev=1, change=S.CardChange(text=text), who=A)
        except S.Conflict:
            results.append("conflict")
        else:
            results.append("ok")

    threads = [threading.Thread(target=edit, args=(text,)) for text in ("하나", "둘")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert sorted(results) == ["conflict", "ok"]
    assert store.read_card(1).rev == 2


def test_a_cut_answer_after_a_stored_revision_is_a_success(mock_s3: Mock) -> None:
    mock, target = mock_s3
    store = server(target)
    store.create_card(draft(), who=A)
    mock.force_on("PUT", S.card_key(1, 2), stored=True)
    card = store.edit_card(1, base_rev=1, change=S.CardChange(text="끊김"), who=A)
    assert card.rev == 2 and store.paused_for() == 0.0
    assert json.loads(objects(mock)[S.card_key(1, 2)])["made"] == card.made
    assert keys_of(mock, "GET", S.card_key(1, 2)) == [S.card_key(1, 2)]


def test_a_cut_answer_on_a_new_card_does_not_make_two(mock_s3: Mock) -> None:
    mock, target = mock_s3
    store = server(target)
    store.read_index()
    mock.force_on("PUT", S.card_key(1, 1), stored=True)
    card = store.create_card(draft(), who=A)
    assert card.no == 1 and list(objects(mock, "improve/cards/")) == [S.card_key(1, 1)]
    assert [row["no"] for row in index_rows(mock)] == [1]


def test_a_cut_answer_on_the_index_is_a_success(mock_s3: Mock) -> None:
    mock, target = mock_s3
    store = server(target)
    store.create_card(draft(), who=A)
    mock.force_on("PUT", S.INDEX_KEY, stored=True)
    store.create_card(draft(), who=A)
    assert [row["no"] for row in index_rows(mock)] == [1, 2] and store.paused_for() == 0.0


def test_an_answer_that_never_comes_backs_off(
    mock_s3: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    mock, target = mock_s3
    store = server(target)
    store.create_card(draft(), who=A)
    monkeypatch.setattr(s3_small, "REQUEST_DEADLINE_SECONDS", 0.3)
    mock.delay_seconds = 0.8
    with pytest.raises(S.StoreDown) as caught:
        store.edit_card(1, base_rev=1, change=S.CardChange(text="늦음"), who=A)
    assert caught.value.retry_after == S.BACKOFF[0] and store.paused_for() > 0
    count = len(mock.requests)
    with pytest.raises(S.StoreDown):
        store.read_card(1, rev=1)
    assert len(mock.requests) == count


# --- 사진 --------------------------------------------------------------------------------------
def test_two_servers_on_one_photo_slot_do_not_overwrite(mock_s3: Mock) -> None:
    mock, target = mock_s3
    one, two = server(target), server(target)
    one.create_card(draft(), who=A)
    two.read_index()
    stale_index(mock)
    mine = jpeg_bytes(1600, 1000)
    one.add_photo(1, "before", view=mine, thumb=THUMB, who=A, today=TODAY)
    start = len(mock.requests)
    with pytest.raises(S.Conflict):
        two.add_photo(1, "before", view=VIEW, thumb=THUMB, who=B, today=TODAY)
    assert objects(mock)[S.photo_key(1, 1, "v")] == mine
    assert set(objects(mock, "improve/photos/")) == {S.photo_key(1, 1, "v"), S.photo_key(1, 1, "t")}
    assert sorted(keys_of(mock, "DELETE", "improve/photos/", start=start)) == [
        S.photo_key(1, 2, "t"),
        S.photo_key(1, 2, "v"),
    ]
    assert two.read_card(1).photos_before == (1,)


def test_orphans_are_skipped_and_purge_reaches_the_span(mock_s3: Mock) -> None:
    mock, target = mock_s3
    store = server(target)
    store.create_card(draft(), who=A)
    mock.put(S.photo_key(1, 1, "t"), b"\xff\xd8\xff orphan")
    card = store.add_photo(1, "after", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    assert card.photos_after == (2,) and card.photo_next == 3
    edge = S.photo_key(1, card.photo_next + S.ORPHAN_SPAN, "v")
    beyond = S.photo_key(1, card.photo_next + S.ORPHAN_SPAN + 1, "v")
    mock.put(edge, b"\xff\xd8\xff edge")
    mock.put(beyond, b"\xff\xd8\xff beyond")
    hidden = store.hide_card(1, who=A)
    store.purge_card(1, expect_rev=hidden.rev, who=A)
    assert list(objects(mock, "improve/photos/")) == [beyond]


def test_purge_deletes_only_under_the_number_and_matches_the_preview(mock_s3: Mock) -> None:
    mock, target = mock_s3
    store = server(target)
    store.create_card(draft(), who=A)
    store.create_card(draft(title="남는 카드"), who=A)
    for no in (1, 2):
        store.add_photo(no, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.remove_photo(1, 1, who=A)
    store.add_photo(1, "after", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    hidden = store.hide_card(1, who=A)
    kept = objects(mock, "improve/cards/2/") | objects(mock, "improve/photos/2/")
    plan = store.purge_plan(1)
    start = len(mock.requests)
    assert store.purge_card(1, expect_rev=hidden.rev, who=A) == len(plan.keys)
    deleted = keys_of(mock, "DELETE", start=start)
    assert tuple(deleted) == plan.keys
    assert all(key.startswith(("improve/cards/1/", "improve/photos/1/")) for key in deleted)
    assert objects(mock, "improve/cards/2/") | objects(mock, "improve/photos/2/") == kept
    assert list(objects(mock, "improve/cards/1/")) == [S.purged_key(1)]
    assert objects(mock, "improve/photos/1/") == {}


def test_purge_finishes_on_a_store_that_answers_missing_deletes_with_a_codeless_404(
    mock_s3: Mock,
) -> None:
    mock, target = mock_s3
    store = server(target)
    store.create_card(draft(), who=A)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    hidden = store.hide_card(1, who=A)
    plan = store.purge_plan(1)
    fault = mock.force_on("DELETE", "improve/photos/1/", after=2, times=10_000, status=404, code="")
    assert store.purge_card(1, expect_rev=hidden.rev, who=A) == len(plan.keys)
    assert fault.times < 10_000
    assert list(objects(mock, "improve/cards/1/")) == [S.purged_key(1)]
    assert objects(mock, "improve/photos/1/") == {}
    assert 1 in store.read_index().purged


def test_remove_deletes_nothing_and_restore_brings_the_slot_back(mock_s3: Mock) -> None:
    mock, target = mock_s3
    store = server(target)
    store.create_card(draft(), who=A)
    store.add_photo(1, "after", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    start = len(mock.requests)
    removed = store.remove_photo(1, 1, who=B)
    assert keys_of(mock, "DELETE", start=start) == []
    assert S.photo_state(removed, 1) == "removed" and removed.after is None
    assert store.read_photo(1, 1, "t") == THUMB
    back = store.restore_photo(1, 1, who=B, today=TODAY)
    assert back.photos_after == (1,) and S.photo_state(back, 1) == "current"
    assert back.after == TODAY


def test_a_view_photo_over_one_mib_and_a_big_index_travel(mock_s3: Mock) -> None:
    mock, target = mock_s3
    view = jpeg_bytes(1600, 1200, pad=1_300_000)
    assert s3_small.MAX_OBJECT_BYTES < len(view) <= S.VIEW_MAX_BYTES
    store = server(target)
    card = store.create_card(draft(), who=A)
    store.add_photo(1, "before", view=view, thumb=THUMB, who=A, today=TODAY)
    assert server(target).read_photo(1, 1, "v") == view
    rows = [dict(json.loads(objects(mock)[S.INDEX_KEY])["rows"][0], no=no) for no in range(2, 4000)]
    body = json.loads(objects(mock)[S.INDEX_KEY])
    body["rows"] += rows
    body["next"] = 4000
    packed = json.dumps(body, ensure_ascii=False).encode()
    assert len(packed) > s3_small.MAX_OBJECT_BYTES
    mock.put(S.INDEX_KEY, packed)
    again = server(target)
    assert len(again.read_index().rows) == 3999
    made = again.create_card(draft(), who=A)
    assert made.no == 4000
    stored = objects(mock)[S.INDEX_KEY]
    assert len(stored) > s3_small.MAX_OBJECT_BYTES
    assert len(server(target).read_index().rows) == 4000
    assert card.no == 1


def test_one_byte_over_a_limit_is_refused(mock_s3: Mock) -> None:
    mock, target = mock_s3
    drive = S.S3Drive(target)
    count = len(mock.requests)
    with pytest.raises(S3Failure) as caught:
        drive.put(
            S.card_key(1, 1),
            b"x" * (S.CARD_MAX_BYTES + 1),
            content_type="application/json",
            max_bytes=S.CARD_MAX_BYTES,
            if_none_match=True,
        )
    assert caught.value.kind == s3_small.KIND_TOO_LARGE and len(mock.requests) == count
    store = server(target)
    mock.put(S.photo_key(1, 1, "t"), b"\xff\xd8\xff" + b"\x00" * (S.THUMB_MAX_BYTES - 3))
    assert len(store.read_photo(1, 1, "t")) == S.THUMB_MAX_BYTES
    mock.put(S.photo_key(1, 2, "t"), b"\xff\xd8\xff" + b"\x00" * (S.THUMB_MAX_BYTES - 2))
    with pytest.raises(S.Unreadable):
        store.read_photo(1, 2, "t")


def test_each_object_gets_its_own_deadline(mock_s3: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    mock, target = mock_s3
    monkeypatch.setattr(s3_small, "REQUEST_DEADLINE_SECONDS", 0.3)
    monkeypatch.setattr(S, "MIN_MIB_PER_SECOND", 1.0)
    mock.answer_delay = {"PUT": 0.8}
    drive = S.S3Drive(target)
    with pytest.raises(S3Failure) as caught:
        _put(drive, "improve/_probe/" + "0" * 32, b"{}", 64)
    assert caught.value.kind == s3_small.KIND_TIMEOUT
    big = b"\xff\xd8\xff" + b"\x00" * (1024 * 1024)
    assert S.deadline_for(len(big)) > 1.0
    _put(drive, S.photo_key(1, 1, "v"), big, S.VIEW_MAX_BYTES)
    assert objects(mock)[S.photo_key(1, 1, "v")] == big


def _put(drive: S.S3Drive, key: str, body: bytes, limit: int) -> str:
    return drive.put(
        key, body, content_type="application/json", max_bytes=limit, if_none_match=True
    )


# --- 탐침 · 처음 · 다시 짓기 · 읽기 검사 ---------------------------------------------------------
def test_the_seed_write_probes_first_then_trusts_the_probe(mock_s3: Mock, tmp_path: Path) -> None:
    _, target = mock_s3
    seed = tmp_path / "seed.json"
    seed.write_text(
        json.dumps({"format": 1, "items": [{"name": "분류 1", "letter": "1"}]}), encoding="utf-8"
    )
    spy = Spy(S.S3Drive(target))
    store = S.ImproveStore(spy, conditional_put=True, seed_path=seed)
    book = store.read_categories()
    probe = store.probe()
    assert book.seeded and probe is not None
    assert probe.line() == "조건쓰기 지킴 · 없는키 404 · 지우기 됨"
    calls = [(method, cond) for method, key, cond in spy.calls if key == S.category_key(1)]
    assert calls == [("HEAD", False), ("PUT", True)]
    store.create_card(draft(cat=1), who=A)
    write = spy.calls.index(("PUT", S.card_key(1, 1), True))
    assert spy.calls[write - 1] != ("HEAD", S.card_key(1, 1), False)


def test_a_codeless_404_store_still_creates_the_first_card(mock_s3: Mock) -> None:
    mock, target = mock_s3
    fault = mock.force_on("GET", "improve/", times=10_000, status=404, code="")
    with pytest.raises(S3Failure):
        s3_small.get_object(target, S.INDEX_KEY)
    store = server(target)
    card = store.create_card(draft(), who=A)
    assert card.no == 1 and S.card_key(1, 1) in objects(mock)
    assert [row["no"] for row in index_rows(mock)] == [1]
    assert fault.times == 10_000 - 1


def test_a_codeless_404_store_answers_a_missing_photo_as_gone(mock_s3: Mock) -> None:
    mock, target = mock_s3
    store = server(target)
    store.create_card(draft(), who=A)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    with mock.lock:
        del mock.objects[S.photo_key(1, 1, "v")]
    mock.force_on("GET", S.photo_key(1, 1, "v"), status=404, code="")
    with pytest.raises(S.Gone):
        store.read_photo(1, 1, "v")
    assert store.paused_for() == 0.0
    mock.force_on("GET", S.photo_key(1, 1, "v"), status=403, code="AccessDenied")
    with pytest.raises(S.Unreadable):
        store.read_photo(1, 1, "v")


def test_a_crash_between_card_and_index_is_rebuilt_the_same(mock_s3: Mock) -> None:
    mock, target = mock_s3
    store = server(target)
    for n in range(3):
        store.create_card(draft(title=f"제목 {n}"), who=A)
    store.add_photo(2, "after", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    stale_index(mock)
    store.create_card(draft(title="요약 전에 죽음"), who=A)
    assert [row["no"] for row in index_rows(mock)] == [1, 2, 3]
    original = store.read_index(fresh=False)
    rebuilt = server(target).read_index()
    assert rebuilt.rows == original.rows
    with mock.lock:
        del mock.objects[S.INDEX_KEY]
    assert server(target).read_index().rows == original.rows


def test_unknown_fields_survive_and_a_forged_revision_is_unreadable(mock_s3: Mock) -> None:
    mock, target = mock_s3
    store = server(target)
    store.create_card(draft(), who=A)
    store.create_card(draft(), who=A)
    first = json.loads(objects(mock)[S.card_key(1, 1)])
    first["later"] = {"note": "뒤 단계 칸"}
    mock.put(S.card_key(1, 1), json.dumps(first, ensure_ascii=False).encode())
    forged = json.loads(objects(mock)[S.card_key(2, 1)])
    forged["floor"] = "Z9-9F"
    mock.put(S.card_key(2, 1), json.dumps(forged, ensure_ascii=False).encode())
    other = server(target)
    other.edit_card(1, base_rev=1, change=S.CardChange(text="고침"), who=B)
    assert json.loads(objects(mock)[S.card_key(1, 2)])["later"] == {"note": "뒤 단계 칸"}
    with pytest.raises(S.Unreadable):
        other.read_card(2)


def test_403_is_unreadable_and_writes_nothing(mock_s3: Mock) -> None:
    mock, target = mock_s3
    mock.force_on("HEAD", S.INDEX_KEY, status=403, code="AccessDenied")
    store = server(target)
    with pytest.raises(S.Unreadable):
        store.read_index()
    assert keys_of(mock, "PUT") == [] and store.paused_for() == 0.0
    store.create_card(draft(), who=A)
    mock.force_on("GET", S.card_key(1, 1), status=403, code="AccessDenied")
    with pytest.raises(S.Unreadable):
        server(target).read_card(1, rev=1)
