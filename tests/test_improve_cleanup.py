# Purpose: 개선 하루 정리의 저장소 시계 나이 · 31일 경계 · 겹침 물러남 · 셈만 · 회차 예산을 본다.

"""`io/improve_cleanup` — 메모리 저장소(시각을 손으로 정함)와 가짜 S3(놓인 시각을 앞당김) 위에서.
값은 모두 합성이다."""

from __future__ import annotations

import json
import sys
import threading
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest
from improve_fakes import MemoryDrive, draft, jpeg_bytes, writer

from capa_simulation.io import bucket_place, s3_small
from capa_simulation.io import improve_cleanup as C
from capa_simulation.io import improve_store as S
from capa_simulation.io.bucket_place import PlaceInfo
from capa_simulation.io.s3_small import S3Target

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from s3_mock_store import MockStore, start_mock  # noqa: E402

NOW = datetime(2026, 12, 18, 3, 0, tzinfo=timezone.utc)
TODAY = date(2026, 12, 18)
VIEW = jpeg_bytes(1600, 900)
THUMB = jpeg_bytes(400, 225)
A = writer("A")
TARGET = S3Target("http://127.0.0.1:9", "demo-bucket", "us-east-1", "demo-key", "demo-secret")


@pytest.fixture(autouse=True)
def _fresh(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv(S.SWITCH_ENV, raising=False)
    S.reset()
    C.forget()
    yield
    S.reset()
    C.forget()


@pytest.fixture
def drive() -> MemoryDrive:
    return MemoryDrive()


def make(drive: MemoryDrive) -> S.ImproveStore:
    return S.ImproveStore(drive, conditional_put=True, clock=lambda: NOW)


def since(drive: MemoryDrive, start: int, method: str, prefix: str = "") -> list[str]:
    return [
        call.key
        for call in drive.calls[start:]
        if call.method == method and call.key.startswith(prefix)
    ]


def hidden_card(store: S.ImproveStore, **changes: object) -> S.Card:
    card = store.create_card(draft(**changes), who=A)
    return store.hide_card(card.no, who=A)


# --- 셈 · 나이 --------------------------------------------------------------------------------
def test_count_only_counts_and_writes_nothing(drive: MemoryDrive) -> None:
    """셈만(`delete=False`) — 지울 것을 세되 DELETE · 카드 판 쓰기가 없다."""
    store = make(drive)
    hidden_card(store)
    store.create_card(draft(title="뺀 사진"), who=A)
    store.add_photo(2, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.remove_photo(2, 1, who=A)
    store.create_card(draft(title="그대로"), who=A)
    drive.tick(days=C.AGE_DAYS)
    start = len(drive.calls)
    tally = C.run_round(store, delete=False)
    assert (tally.deleted, tally.cards, tally.photos, tally.objects, tally.skipped) == (
        False,
        1,
        1,
        0,
        0,
    )
    assert tally.error is None and tally.at == NOW
    assert since(drive, start, "DELETE") == [] and since(drive, start, "PUT") == []


def test_the_scheduled_default_deletes_from_the_31st_day(drive: MemoryDrive) -> None:
    """정리 지우기 켬(`DELETE_ENABLED`) — 기본 회차가 지운다. 31일이 차기 1초 전에는 아무것도 지우지
    않고, 차면 숨긴 카드는 카드째 · 숨기지 않은 카드는 뺀 사진만 지우며 남는 카드는 그대로다."""
    assert C.DELETE_ENABLED is True
    store = make(drive)
    hidden_card(store)
    store.create_card(draft(title="뺀 사진"), who=A)
    store.add_photo(2, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.remove_photo(2, 1, who=A)
    store.create_card(draft(title="그대로"), who=A)
    drive.tick(days=C.AGE_DAYS)
    drive.now -= timedelta(seconds=1)
    start = len(drive.calls)
    early = C.run_round(store)
    assert (early.deleted, early.cards, early.photos, early.objects) == (True, 0, 0, 0)
    assert since(drive, start, "DELETE") == []
    drive.now += timedelta(seconds=1)
    start = len(drive.calls)
    tally = C.run_round(store)
    card_keys = S.purge_keys(1, last_rev=2, photo_next=1)
    photo_keys = [S.photo_key(2, 1, "t"), S.photo_key(2, 1, "v")]
    assert (tally.deleted, tally.cards, tally.photos) == (True, 1, 1)
    assert tally.objects == len(card_keys) + len(photo_keys)
    assert sorted(since(drive, start, "DELETE")) == sorted([*card_keys, *photo_keys])
    assert store.read_index().purged == frozenset({1})
    assert store.read_card(2).removed == () and store.read_card(3).title == "그대로"


@pytest.mark.parametrize(
    ("delta", "due"),
    [
        (timedelta(days=30), False),
        (timedelta(days=C.AGE_DAYS) - timedelta(seconds=1), False),
        (timedelta(days=C.AGE_DAYS), True),
        (timedelta(days=C.AGE_DAYS + 5), True),
    ],
)
def test_the_age_edge(drive: MemoryDrive, delta: timedelta, due: bool) -> None:
    store = make(drive)
    hidden_card(store)
    drive.now += delta
    assert C.run_round(store).cards == int(due)


def test_a_forged_body_date_does_not_delete(drive: MemoryDrive) -> None:
    store = make(drive)
    card = hidden_card(store)
    forged = json.loads(S.card_bytes(replace(card, rev=3, hidden_at="2025-01-01T00:00:00Z")))
    drive.objects[S.card_key(1, 3)] = json.dumps(forged).encode()
    drive.modified[S.card_key(1, 3)] = drive.now
    del drive.objects[S.INDEX_KEY]
    fresh = make(drive)
    assert fresh.read_card(1).hidden_at == "2025-01-01T00:00:00Z"
    start = len(drive.calls)
    tally = C.run_round(fresh, delete=True)
    assert (tally.cards, tally.objects) == (0, 0)
    assert since(drive, start, "DELETE", "improve/cards/") == []


def test_no_time_headers_means_no_delete(drive: MemoryDrive) -> None:
    store = make(drive)
    hidden_card(store)
    drive.tick(days=40)
    del drive.modified[S.card_key(1, 2)]
    tally = C.run_round(store, delete=True)
    assert (tally.cards, tally.skipped, tally.objects) == (0, 1, 0)


def test_a_removed_photo_is_aged_by_the_revision_that_removed_it(drive: MemoryDrive) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.remove_photo(1, 1, who=A)
    drive.tick(days=20)
    store.edit_card(1, base_rev=4, change=S.CardChange(text="나중 고침"), who=A)
    store.remove_photo(1, 2, who=A)
    drive.tick(days=C.AGE_DAYS - 20)
    assert C.run_round(store, delete=False).photos == 1
    start = len(drive.calls)
    tally = C.run_round(store, delete=True)
    assert (tally.deleted, tally.photos, tally.objects) == (True, 1, 2)
    assert sorted(since(drive, start, "DELETE")) == [S.photo_key(1, 1, "t"), S.photo_key(1, 1, "v")]
    card = store.read_card(1)
    assert card.rev == 7 and card.by == "system" and [item.pid for item in card.removed] == [2]
    assert S.photo_key(1, 2, "v") in drive.objects


def test_a_hidden_card_keeps_its_removed_photos_until_the_card_goes(drive: MemoryDrive) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.remove_photo(1, 1, who=A)
    drive.tick(days=C.AGE_DAYS)
    store.hide_card(1, who=A)
    tally = C.run_round(store, delete=True)
    assert (tally.cards, tally.photos, tally.objects) == (0, 0, 0)
    assert store.read_card(1).rev == 4


# --- 겹침 · 못 읽음 ---------------------------------------------------------------------------
def test_a_restore_that_landed_first_makes_it_back_off(drive: MemoryDrive) -> None:
    store = make(drive)
    card = hidden_card(store)
    drive.tick(days=40)
    restored = replace(card, rev=3, hidden_at=None, hidden_by=None)
    drive.objects[S.card_key(1, 3)] = S.card_bytes(restored)
    start = len(drive.calls)
    tally = C.run_round(store, delete=True)
    assert (tally.cards, tally.skipped, tally.objects) == (0, 1, 0)
    assert since(drive, start, "DELETE") == []
    assert S.card_key(1, 1) in drive.objects
    row = store.read_index(fresh=False).row(1)
    assert row is not None and row.rev == 3 and not row.hidden


def test_a_restore_waits_for_the_round_on_the_card_lock(drive: MemoryDrive) -> None:
    store = make(drive)
    hidden_card(store)
    drive.tick(days=40)
    outcome: list[str] = []
    waited: list[bool] = []

    def restore() -> None:
        try:
            store.restore_card(1, who=A)
        except S.Gone:
            outcome.append("gone")
        else:
            outcome.append("restored")

    worker = threading.Thread(target=restore)
    real_head = drive.head

    def head(key: str) -> s3_small.S3Head | None:
        if key == S.card_key(1, 2) and not waited:
            worker.start()
            worker.join(0.3)
            waited.append(worker.is_alive())
        return real_head(key)

    drive.head = head  # type: ignore[method-assign]
    assert C.run_round(store, delete=True).cards == 1
    worker.join(10)
    assert waited == [True] and outcome == ["gone"]


def test_unreadable_or_403_deletes_nothing(drive: MemoryDrive) -> None:
    store = make(drive)
    card = hidden_card(store)
    hidden_card(store)
    drive.tick(days=40)
    forged = json.loads(S.card_bytes(card))
    forged["floor"] = "Z9-9F"
    drive.objects[S.card_key(1, 2)] = json.dumps(forged).encode()
    drive.fail("HEAD", "improve/cards/2/", kind=s3_small.KIND_AUTH, status=403, times=10)
    start = len(drive.calls)
    tally = C.run_round(make(drive), delete=True)
    assert (tally.cards, tally.skipped, tally.objects, tally.error) == (0, 2, 0, None)
    assert since(drive, start, "DELETE") == []


def test_an_unreadable_index_stops_the_round(drive: MemoryDrive) -> None:
    drive.objects[S.INDEX_KEY] = b"{"
    tally = C.run_round(make(drive), delete=True)
    assert tally.error == "unreadable" and tally.line().startswith("못 돎 unreadable · ")
    assert since(drive, 0, "DELETE") == [] and since(drive, 0, "PUT") == []


def test_a_store_down_stops_the_round(drive: MemoryDrive) -> None:
    store = make(drive)
    hidden_card(store)
    drive.tick(days=40)
    drive.fail("HEAD", S.card_key(1, 3))
    tally = C.run_round(store, delete=True)
    assert tally.error == "store_down" and tally.objects == 0


# --- 낡은 요약 줄 고침 -------------------------------------------------------------------------
def test_versions_the_index_missed_before_a_restart_are_picked_up_in_one_round(
    drive: MemoryDrive,
) -> None:
    """요약 쓰기가 줄곧 실패하는 동안 쓴 판(완료 · 숨김)이 재기동 뒤 한 회차 안에 요약에 실린다 —
    그 카드를 누가 고치기 전에도."""
    store = make(drive)
    store.create_card(draft(), who=A)
    store.create_card(draft(title="둘"), who=A)
    store.create_card(draft(title="셋"), who=A)
    drive.fail("PUT", S.INDEX_KEY, kind=s3_small.KIND_AUTH, status=403, times=50)
    store.add_photo(1, "after", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.hide_card(2, who=A)
    drive._faults.clear()  # 남은 고장을 걷는다(재기동 뒤 저장소는 멀쩡하다)
    assert {key for key in drive.objects if key.endswith("r000002.json")} == {
        S.card_key(1, 2),
        S.card_key(2, 2),
    }
    S.reset()
    C.forget()
    again = make(drive)
    stale = again.read_index()
    assert [(row.no, row.rev, row.hidden, row.n_after) for row in stale.rows] == [
        (1, 1, False, 0),
        (2, 1, False, 0),
        (3, 1, False, 0),
    ]
    start = len(drive.calls)
    tally = C.run_round(again)
    assert (tally.cards, tally.skipped, tally.error) == (0, 0, None)
    healed = again.read_index(fresh=False)
    assert [(row.no, row.rev, row.hidden, row.n_after) for row in healed.rows] == [
        (1, 2, False, 1),
        (2, 2, True, 0),
        (3, 1, False, 0),
    ]
    assert since(drive, start, "DELETE") == []
    assert set(since(drive, start, "PUT")) == {S.INDEX_KEY}, "셈만도 요약 줄 고침만 쓴다"
    assert json.loads(drive.objects[S.INDEX_KEY])["rows"][1]["hidden_at"] is not None
    assert again.read_card(1).n_after == 1 and again.read_card(2).hidden


def test_the_index_sweep_has_its_own_budget_and_carries_over(drive: MemoryDrive) -> None:
    store = make(drive)
    for n in range(5):
        store.create_card(draft(title=f"카드 {n}"), who=A)
    late = replace(store.read_card(5), rev=2, title="요약 밖 고침")
    drive.objects[S.card_key(5, 2)] = S.card_bytes(late)
    start = len(drive.calls)
    C.run_round(store, budget=2)
    swept = [key for key in since(drive, start, "HEAD") if key.endswith("r000002.json")]
    assert swept == [S.card_key(1, 2), S.card_key(2, 2)]
    row = store.read_index(fresh=False).row(5)
    assert row is not None and row.rev == 1
    C.run_round(store, budget=2)
    row = store.read_index(fresh=False).row(5)
    assert row is not None and row.rev == 1
    C.run_round(store, budget=2)
    row = store.read_index(fresh=False).row(5)
    assert row is not None and row.rev == 2 and row.title == "요약 밖 고침"


def test_a_round_gives_way_between_cards_and_resumes_there(drive: MemoryDrive) -> None:
    store = make(drive)
    for _ in range(3):
        hidden_card(store)
    drive.tick(days=40)
    asked: list[int] = []

    def stop() -> bool:
        asked.append(1)
        return True

    tally = C.run_round(store, delete=False, should_stop=stop)
    assert (tally.cards, tally.error, len(asked)) == (1, None, 1), "첫 줄은 가고 그 뒤에 멈춘다"
    start = len(drive.calls)
    assert C.run_round(store, delete=False).cards == 3
    judged = [key for key in since(drive, start, "HEAD") if key.endswith("r000003.json")]
    assert judged[0] == S.card_key(2, 3), "멈춘 카드부터 잇는다"


# --- 지움 · 예산 -------------------------------------------------------------------------------
def test_delete_mode_purges_only_under_that_number(drive: MemoryDrive) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    store.add_photo(1, "after", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.hide_card(1, who=A)
    store.create_card(draft(title="남는 카드"), who=A)
    drive.tick(days=40)
    kept = {key: body for key, body in drive.objects.items() if "/2/" in key}
    start = len(drive.calls)
    tally = C.run_round(store, delete=True)
    keys = S.purge_keys(1, last_rev=3, photo_next=2)
    assert (tally.cards, tally.objects) == (1, len(keys))
    deleted = since(drive, start, "DELETE")
    assert tuple(deleted) == keys
    assert {key: body for key, body in drive.objects.items() if "/2/" in key} == kept
    assert 1 in store.read_index().purged


def test_the_round_budget_carries_over_to_the_next_round(drive: MemoryDrive) -> None:
    store = make(drive)
    for _ in range(5):
        hidden_card(store)
    drive.tick(days=40)
    assert [C.run_round(store, delete=False, budget=4).cards for _ in range(3)] == [2, 2, 2]
    C.forget()
    assert C.run_round(store, delete=False, budget=5).cards == 2
    assert C.run_round(store, delete=False).cards == 5
    assert C.ROUND_HEAD_BUDGET == C.ROUND_DELETE_LIMIT == 200


def test_the_delete_limit_carries_over_to_the_next_round(drive: MemoryDrive) -> None:
    store = make(drive)
    for _ in range(5):
        hidden_card(store)
    drive.tick(days=40)
    per_card = len(S.purge_keys(1, last_rev=2, photo_next=1))
    assert [C.run_round(store, delete=False, limit=per_card * 3).cards for _ in range(2)] == [3, 3]
    C.forget()
    assert C.run_round(store, delete=False, limit=per_card * 3 - 1).cards == 2
    C.forget()
    tally = C.run_round(store, delete=True, limit=per_card * 2)
    assert (tally.cards, tally.objects) == (2, per_card * 2)
    tally = C.run_round(store, delete=True, limit=per_card * 2)
    assert (tally.cards, tally.objects) == (2, per_card * 2)
    assert store.read_index().purged == frozenset({1, 2, 3, 4})
    assert C.run_round(store).cards == 1


def test_the_deleting_round_resumes_where_the_budget_or_giving_way_stopped(
    drive: MemoryDrive,
) -> None:
    """지우는 회차(기본값)도 판단 예산 · 올리기에 비킴에서 멈춘 번호부터 잇는다. 앞 번호 1 · 2 는
    갓 숨겨 아직 지울 때가 아니라 늘 후보로 남는다 — 처음부터 다시 보면 예산이 거기서 다 쓰여
    3 ~ 5 에 닿지 못한다."""
    store = make(drive)
    for _ in range(2):
        store.create_card(draft(), who=A)
    for _ in range(3):
        hidden_card(store)
    drive.tick(days=40)
    for no in (1, 2):
        store.hide_card(no, who=A)
    tallies = [C.run_round(store, budget=4) for _ in range(3)]
    assert [(tally.deleted, tally.cards) for tally in tallies] == [(True, 0), (True, 2), (True, 1)]
    assert store.read_index().purged == frozenset({3, 4, 5})
    assert C.run_round(store).cards == 0

    C.forget()
    for _ in range(3):
        hidden_card(store)
    drive.tick(days=40)
    tally = C.run_round(store, should_stop=lambda: True)
    assert (tally.deleted, tally.cards) == (True, 1), "첫 줄은 지우고 그 뒤에 비킨다"
    assert C.run_round(store).cards == 4, "1 · 2 도 이제 31일이 지났다"
    assert store.read_index().purged == frozenset(range(1, 9))


def test_a_card_bigger_than_the_limit_still_goes_first(drive: MemoryDrive) -> None:
    store = make(drive)
    hidden_card(store)
    hidden_card(store)
    drive.tick(days=40)
    assert C.run_round(store, limit=1).cards == 1
    assert C.run_round(store, limit=1).cards == 1


# --- 한 줄 · 일꾼 길 ---------------------------------------------------------------------------
def test_tally_lines() -> None:
    count = C.CleanupTally(NOW, False, 1, 2, 0, 3, None)
    assert count.line() == "셈만 · 지울 카드 1 · 지울 사진 2 · 건너뜀 3 · 마지막 12-18 12:00"
    done = replace(count, deleted=True, objects=40)
    assert done.line() == "지움 · 지운 카드 1 · 지운 사진 2 · 건너뜀 3 · 마지막 12-18 12:00"
    stopped = replace(count, error="store_down")
    assert stopped.line() == "못 돎 store_down · 마지막 12-18 12:00"


def _no_s3(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("S3 를 불렀다")

    for name in ("get_object", "head_meta", "put_object", "delete_object", "head_object"):
        monkeypatch.setattr(s3_small, name, refuse)


@pytest.mark.parametrize(("switch", "place"), [("off", "ready"), ("read", "ready"), ("on", "off")])
def test_scheduled_round_rests_without_s3(
    monkeypatch: pytest.MonkeyPatch, switch: str, place: bucket_place.Place
) -> None:
    _no_s3(monkeypatch)
    monkeypatch.setenv(S.SWITCH_ENV, switch)
    target = TARGET if place == "ready" else None
    monkeypatch.setattr(bucket_place, "place", lambda: PlaceInfo(place, target, True))
    assert C.run_scheduled() is None and C.last_tally() is None and S.current() is None


def test_scheduled_round_rests_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_s3(monkeypatch)
    monkeypatch.setattr(bucket_place, "place", lambda: PlaceInfo("unset", None, False))
    assert C.run_scheduled() is None and C.last_tally() is None


def test_scheduled_round_keeps_the_last_tally(
    monkeypatch: pytest.MonkeyPatch, drive: MemoryDrive
) -> None:
    store = make(drive)
    hidden_card(store)
    drive.tick(days=40)
    monkeypatch.setattr(bucket_place, "place", lambda: PlaceInfo("ready", TARGET, True))
    monkeypatch.setattr(S, "store", lambda: store)
    tally = C.run_scheduled()
    assert tally is not None and tally.cards == 1 and tally.deleted
    assert store.read_index().purged == frozenset({1})
    assert C.last_tally() == tally and C.FIRST_SECONDS == 900.0 and C.EVERY_SECONDS == 86_400.0


# --- 가짜 S3 -----------------------------------------------------------------------------------
@pytest.fixture
def mock_s3() -> Iterator[tuple[MockStore, S3Target]]:
    mock = MockStore()
    server, endpoint = start_mock(mock)
    try:
        yield mock, S3Target(endpoint, mock.bucket, mock.region, mock.access_key, mock.secret_key)
    finally:
        server.shutdown()
        server.server_close()


def _sent(mock: MockStore, start: int, method: str) -> list[str]:
    with mock.lock:
        requests = list(mock.requests[start:])
    return [
        unquote(urlsplit(path).path).lstrip("/").partition("/")[2]
        for got, path in requests
        if got == method
    ]


def test_on_s3_age_comes_from_the_store_and_deletes_stay_under_the_number(
    mock_s3: tuple[MockStore, S3Target],
) -> None:
    mock, target = mock_s3
    store = S.ImproveStore(S.S3Drive(target), conditional_put=True)
    store.create_card(draft(), who=A)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.hide_card(1, who=A)
    store.create_card(draft(title="남는 카드"), who=A)
    store.hide_card(2, who=A)
    start = len(mock.requests)
    assert C.run_round(store).cards == 0
    with mock.lock:
        for key in list(mock.modified):
            if key.startswith(("improve/cards/1/", "improve/photos/1/")):
                mock.modified[key] -= timedelta(days=40)
    tally = C.run_round(store, delete=False)
    assert (tally.cards, tally.objects) == (1, 0) and _sent(mock, start, "DELETE") == []
    tally = C.run_round(store, delete=True)
    deleted = _sent(mock, start, "DELETE")
    assert tally.objects == len(deleted) == len(S.purge_keys(1, last_rev=3, photo_next=2))
    assert all(key.startswith(("improve/cards/1/", "improve/photos/1/")) for key in deleted)
    with mock.lock:
        assert S.card_key(2, 2) in mock.objects
