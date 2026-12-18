# Purpose: 개선 저장의 판 · 번호 · 사진 칸 · 숨김 · 분류 · 다시 짓기를 메모리 저장소로 본다.

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import improve_fakes
import pytest
from improve_fakes import MemoryDrive, draft, jpeg_bytes, writer

from capa_simulation.io import bucket_place, s3_small
from capa_simulation.io import improve_store as S
from capa_simulation.io.bucket_place import PlaceInfo
from capa_simulation.io.s3_small import S3Target

NOW = datetime(2026, 12, 18, 3, 0, tzinfo=timezone.utc)
TODAY = date(2026, 12, 18)
VIEW = jpeg_bytes(1600, 900)
THUMB = jpeg_bytes(400, 225)
A = writer("A")
B = writer("B")
SIZES: tuple[S.Size, S.Size] = ("t", "v")
TARGET = S3Target("http://127.0.0.1:9", "demo-bucket", "us-east-1", "demo-key", "demo-secret")


class Clock:
    """단조 시계 흉내 — 물러남 시험이 민다."""

    def __init__(self) -> None:
        self.value = 1_000.0

    def __call__(self) -> float:
        return self.value


Make = Callable[..., S.ImproveStore]


@pytest.fixture
def drive() -> MemoryDrive:
    return MemoryDrive()


@pytest.fixture
def make(tmp_path: Path) -> Make:
    empty = tmp_path / "seed.json"
    empty.write_text('{"format": 1, "items": []}', encoding="utf-8")

    def build(
        drive: MemoryDrive,
        *,
        conditional_put: bool = True,
        seed_path: Path = empty,
        monotonic: Callable[[], float] | None = None,
    ) -> S.ImproveStore:
        return S.ImproveStore(
            drive,
            conditional_put=conditional_put,
            clock=lambda: NOW,
            seed_path=seed_path,
            monotonic=monotonic or Clock(),
        )

    return build


@pytest.fixture(autouse=True)
def _switch_on(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv(S.SWITCH_ENV, raising=False)
    S.reset()
    yield
    S.reset()


def puts(drive: MemoryDrive, prefix: str = "") -> list[str]:
    return [
        call.key for call in drive.calls if call.method == "PUT" and call.key.startswith(prefix)
    ]


def stored_card(drive: MemoryDrive, no: int, rev: int) -> dict[str, object]:
    value = json.loads(drive.objects[S.card_key(no, rev)])
    assert isinstance(value, dict)
    return value


def plant(drive: MemoryDrive, card: S.Card, **fields: object) -> None:
    """카드 판을 저장소에 바로 둔다(다른 서버 · 웹 권한자 흉내)."""
    document = json.loads(S.card_bytes(card))
    document.update(fields)
    body = json.dumps(document, ensure_ascii=False).encode()
    drive.objects[S.card_key(card.no, card.rev)] = body
    drive.modified[S.card_key(card.no, card.rev)] = drive.now


def first(make: Make) -> S.Card:
    """다른 저장소에서 지은 첫 판(번호 · 칸을 바꿔 심는 재료)."""
    return make(MemoryDrive()).create_card(draft(), who=A)


# --- 키 · 열쇠 -------------------------------------------------------------------------------
def test_keys_are_built_from_integers_only() -> None:
    assert S.INDEX_KEY == "improve/index.json"
    assert S.card_key(12, 3) == "improve/cards/12/r000003.json"
    assert S.purged_key(12) == "improve/cards/12/purged.json"
    assert S.photo_key(12, 4, "v") == "improve/photos/12/p000004.v.jpg"
    assert S.photo_key(12, 4, "t") == "improve/photos/12/p000004.t.jpg"
    assert S.category_key(2) == "improve/categories/r000002.json"
    token = "0123456789abcdef" * 2
    assert S.probe_key(token) == f"improve/_probe/{token}"
    assert S.card_key(S.NUMBER_MAX, S.NUMBER_MAX).endswith("/999999/r999999.json")


@pytest.mark.parametrize("bad", [0, -1, S.NUMBER_MAX + 1, True, 1.0, "1", None])
def test_key_functions_refuse_numbers_out_of_range(bad: object) -> None:
    builds: tuple[Callable[[], str], ...] = (
        lambda: S.card_key(bad, 1),  # type: ignore[arg-type]
        lambda: S.card_key(1, bad),  # type: ignore[arg-type]
        lambda: S.purged_key(bad),  # type: ignore[arg-type]
        lambda: S.photo_key(bad, 1, "v"),  # type: ignore[arg-type]
        lambda: S.photo_key(1, bad, "v"),  # type: ignore[arg-type]
        lambda: S.category_key(bad),  # type: ignore[arg-type]
    )
    for build in builds:
        with pytest.raises(ValueError):
            build()


@pytest.mark.parametrize(
    "token", ["", "0" * 31, "0" * 33, "A" * 32, "../" + "0" * 29, "g" * 32, "0" * 31 + "\n"]
)
def test_probe_key_takes_only_lower_hex_32(token: str) -> None:
    with pytest.raises(ValueError):
        S.probe_key(token)


def test_photo_key_takes_only_two_sizes() -> None:
    with pytest.raises(ValueError):
        S.photo_key(1, 1, "x")  # type: ignore[arg-type]


def test_purge_keys_order_and_home() -> None:
    keys = S.purge_keys(7, last_rev=3, photo_next=2)
    span = 2 + S.ORPHAN_SPAN
    assert len(keys) == span * 2 + 3
    assert keys[:4] == (
        "improve/photos/7/p000001.v.jpg",
        "improve/photos/7/p000001.t.jpg",
        "improve/photos/7/p000002.v.jpg",
        "improve/photos/7/p000002.t.jpg",
    )
    assert keys[span * 2 - 1] == f"improve/photos/7/p{span:06d}.t.jpg"
    assert keys[-3:] == tuple(S.card_key(7, rev) for rev in (1, 2, 3))
    assert all(key.startswith(("improve/photos/7/", "improve/cards/7/")) for key in keys)
    assert S.purged_key(7) not in keys


def test_purge_keys_stop_at_the_number_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(S, "NUMBER_MAX", 20)
    keys = S.purge_keys(1, last_rev=1, photo_next=15)
    assert keys[-2] == "improve/photos/1/p000020.t.jpg"
    with pytest.raises(ValueError):
        S.purge_keys(1, last_rev=1, photo_next=21)


def test_deadline_grows_with_size() -> None:
    base = s3_small.REQUEST_DEADLINE_SECONDS
    assert S.deadline_for(0) == base
    assert S.deadline_for(int(0.3 * 1024 * 1024)) == pytest.approx(base + 1.0)
    assert S.deadline_for(S.VIEW_MAX_BYTES) > S.deadline_for(S.THUMB_MAX_BYTES)


def test_person_key_folds_the_loginid_and_is_always_a_hash() -> None:
    key = S.person_key("Demo.User")
    assert key == S.person_key("  demo.user ")
    expected = hashlib.sha256(b"capa-improve:demo.user").hexdigest()[:32]
    assert key == expected
    with pytest.raises(ValueError) as caught:
        S.person_key("demo user")
    assert "demo user" not in str(caught.value)


def test_writer_name_falls_back_to_the_loginid_and_is_clipped() -> None:
    assert S.writer_of("demo.a", None).name == "demo.a"
    assert S.writer_of(" demo.a ", "  ").name == "demo.a"
    assert S.writer_of("demo.a", " DEMO 사용자 A ").name == "DEMO 사용자 A"
    long = S.writer_of("demo.a", "가" * 65).name
    assert len(long) == S.AUTHOR_CHARS and long.endswith("…")
    assert len(S.writer_of("demo.a", "가" * 64).name) == 64
    assert writer("A").name == "DEMO 사용자 A"
    assert S.SYSTEM_WRITER == S.Writer("system", "시스템")


def test_place_line() -> None:
    around = S.Around(zones=("Z1", "Z2"), bays=("B1",), units=("U1", "U2"), columns=("A-3",))
    assert S.place_line(around) == "Z1 · B1 · U1"
    assert S.place_line(S.Around(units=("U1",), columns=("A-3",))) == "U1"
    assert S.place_line(S.Around(columns=("A-3", "A-4"))) == "A-3"
    assert S.place_line(S.Around()) == ""
    assert S.place_line(S.Around(zones=("가" * 64,))) == "가" * 64
    clipped = S.place_line(S.Around(zones=("가" * 60,), units=("U1",)))
    assert len(clipped) == 64 and clipped.endswith("…")


# --- 끄개 · 자리 ------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("value", "word"),
    [
        (None, "on"),
        ("", "on"),
        ("on", "on"),
        (" READ ", "read"),
        ("read", "read"),
        ("Off", "off"),
        (" off\n", "off"),
        ("0", "on"),
        ("false", "on"),
    ],
)
def test_switch_words(monkeypatch: pytest.MonkeyPatch, value: str | None, word: str) -> None:
    if value is None:
        monkeypatch.delenv(S.SWITCH_ENV, raising=False)
    else:
        monkeypatch.setenv(S.SWITCH_ENV, value)
    assert S.switch() == word


def _place(monkeypatch: pytest.MonkeyPatch, state: bucket_place.Place) -> list[int]:
    seen: list[int] = []

    def fake() -> PlaceInfo:
        seen.append(1)
        target = TARGET if state == "ready" else None
        return PlaceInfo(state, target, True)

    monkeypatch.setattr(bucket_place, "place", fake)
    return seen


@pytest.mark.parametrize(
    ("switch", "place", "word"),
    [
        ("off", "ready", "꺼짐"),
        ("off", "off", "꺼짐"),
        ("off", "unset", "꺼짐"),
        ("on", "off", "off"),
        ("read", "off", "off"),
        ("on", "unset", "unset"),
        ("read", "unset", "unset"),
        ("read", "ready", "읽기만"),
        ("on", "ready", "ready"),
    ],
)
def test_status_word_order(
    monkeypatch: pytest.MonkeyPatch, switch: str, place: bucket_place.Place, word: str
) -> None:
    monkeypatch.setenv(S.SWITCH_ENV, switch)
    seen = _place(monkeypatch, place)
    assert S.status_word() == word
    assert seen == ([] if switch == "off" else [1])


def _no_s3(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("S3 를 불렀다")

    for name in ("get_object", "head_meta", "put_object", "delete_object", "head_object"):
        monkeypatch.setattr(s3_small, name, refuse)


def test_store_is_built_once_per_target_without_s3(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_s3(monkeypatch)
    _place(monkeypatch, "ready")
    assert S.current() is None
    assert S.memory_card_count() is None
    assert S.probe_result() is None
    held = S.store()
    assert held is not None and S.store() is held and S.current() is held
    assert held.conditional_put is True
    assert S.memory_card_count() is None
    other = replace(TARGET, bucket="demo-bucket-2")
    monkeypatch.setattr(bucket_place, "place", lambda: PlaceInfo("ready", other, False))
    again = S.store()
    assert again is not None and again is not held and again.conditional_put is False


@pytest.mark.parametrize(("switch", "place"), [("off", "ready"), ("on", "off"), ("on", "unset")])
def test_no_store_when_off_or_not_ready(
    monkeypatch: pytest.MonkeyPatch, switch: str, place: bucket_place.Place
) -> None:
    _no_s3(monkeypatch)
    monkeypatch.setenv(S.SWITCH_ENV, switch)
    _place(monkeypatch, place)
    assert S.store() is None
    assert S.current() is None


def test_read_switch_still_builds_a_store(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_s3(monkeypatch)
    monkeypatch.setenv(S.SWITCH_ENV, "read")
    _place(monkeypatch, "ready")
    assert S.store() is not None


# --- 판 · 번호 --------------------------------------------------------------------------------
def test_create_then_edit_adds_revisions_and_never_rewrites_one(
    drive: MemoryDrive, make: Make
) -> None:
    store = make(drive)
    card = store.create_card(draft(), who=A)
    assert (card.no, card.rev) == (1, 1)
    assert card.owner == A.key and card.by == A.key and card.author == "DEMO 사용자 A"
    assert card.after is None and card.photo_next == 1 and not card.hidden
    first_body = drive.objects[S.card_key(1, 1)]
    edited = store.edit_card(1, base_rev=1, change=S.CardChange(title="새 제목"), who=B)
    assert (edited.rev, edited.title, edited.owner, edited.by) == (2, "새 제목", A.key, B.key)
    assert edited.made != card.made
    assert drive.objects[S.card_key(1, 1)] == first_body
    card_puts = puts(drive, "improve/cards/")
    assert len(card_puts) == len(set(card_puts)) == 2
    assert store.read_card(1) == edited
    assert store.read_card(1, rev=1) == card
    row = store.read_index().row(1)
    assert row is not None and row.rev == 2 and row.title == "새 제목"


def test_card_json_matches_the_contract_shape(drive: MemoryDrive, make: Make) -> None:
    make(drive).create_card(draft(x=12.54, y=40.0), who=A)
    stored = stored_card(drive, 1, 1)
    assert list(stored) == [
        "format", "no", "rev", "made", "at", "by", "owner", "author", "floor", "x", "y",
        "canvas", "around", "around_day", "title", "text", "cat", "before", "after", "photos",
        "photo_next", "hidden", "removed",
    ]  # fmt: skip
    assert stored["x"] == 12.5 and stored["at"] == "2026-12-18T03:00:00Z"
    assert stored["around"] == {
        "zones": ["DEMO 영역 1"],
        "bays": [],
        "units": ["DEMO-EQP-01"],
        "columns": ["A-3"],
    }
    assert stored["photos"] == {"before": [], "after": []}
    assert stored["hidden"] is None and stored["removed"] == []


def test_stale_base_rev_is_a_conflict_without_a_write(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    store.edit_card(1, base_rev=1, change=S.CardChange(text="하나"), who=A)
    before_puts = len(puts(drive))
    with pytest.raises(S.Conflict):
        store.edit_card(1, base_rev=1, change=S.CardChange(text="둘"), who=B)
    assert len(puts(drive)) == before_puts


def test_numbers_follow_the_index(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    numbers = [store.create_card(draft(title=f"제목 {n}"), who=A).no for n in range(3)]
    assert numbers == [1, 2, 3]
    index = store.read_index()
    assert index.next == 4 and [row.no for row in index.rows] == [1, 2, 3]
    assert S.memory_card_count() is None


def test_a_taken_number_moves_on_and_heals_the_index(drive: MemoryDrive, make: Make) -> None:
    one, two = make(drive), make(drive)
    one.read_index()
    drive.fail("PUT", S.INDEX_KEY, kind=s3_small.KIND_AUTH, status=403)
    theirs = two.create_card(draft(title="남의 카드"), who=B)
    assert theirs.no == 1 and S.INDEX_KEY not in drive.objects
    mine = one.create_card(draft(title="제 카드"), who=A)
    assert mine.no == 2
    rows = {row.no: row.title for row in one.read_index().rows}
    assert rows == {1: "남의 카드", 2: "제 카드"}
    assert drive.calls.count(improve_fakes.Call("PUT", S.card_key(1, 1), True)) == 2
    assert stored_card(drive, 1, 1)["title"] == "남의 카드"


def test_a_purged_number_is_not_used_again(drive: MemoryDrive, make: Make) -> None:
    drive.objects[S.purged_key(1)] = b"{}"
    store = make(drive)
    assert store.create_card(draft(), who=A).no == 2
    index = store.read_index()
    assert 1 in index.purged and index.row(1) is None


def test_a_purged_number_found_only_at_create_time_is_skipped(
    drive: MemoryDrive, make: Make
) -> None:
    store = make(drive)
    store.read_index()
    drive.objects[S.purged_key(1)] = b"{}"
    assert store.create_card(draft(), who=A).no == 2
    assert 1 in store.read_index().purged


def test_two_servers_editing_one_card_one_wins(drive: MemoryDrive, make: Make) -> None:
    one, two = make(drive), make(drive)
    one.create_card(draft(), who=A)
    two.read_index()
    one.edit_card(1, base_rev=1, change=S.CardChange(text="먼저"), who=A)
    drive.fail("HEAD", S.INDEX_KEY, kind=s3_small.KIND_OTHER, status=400)
    with pytest.raises(S.ImproveError):
        two.edit_card(1, base_rev=1, change=S.CardChange(text="나중"), who=B)
    assert stored_card(drive, 1, 2)["text"] == "먼저"
    assert S.card_key(1, 3) not in drive.objects


def test_a_412_on_the_next_revision_heals_the_row(drive: MemoryDrive, make: Make) -> None:
    one, two = make(drive), make(drive)
    one.create_card(draft(), who=A)
    two.read_index()
    drive.fail("PUT", S.INDEX_KEY, kind=s3_small.KIND_AUTH, status=403)
    one.edit_card(1, base_rev=1, change=S.CardChange(text="먼저"), who=A)
    with pytest.raises(S.Conflict):
        two.edit_card(1, base_rev=1, change=S.CardChange(text="나중"), who=B)
    row = two.read_index().row(1)
    assert row is not None and row.rev == 2
    assert two.read_card(1).text == "먼저"


# --- 사진 --------------------------------------------------------------------------------------
def test_photos_take_slots_and_fill_the_after_day(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    card = store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    assert card.photos_before == (1,) and card.after is None and card.photo_next == 2
    card = store.add_photo(1, "after", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    assert card.photos_after == (2,) and card.after == TODAY and card.photo_next == 3
    later = date(2026, 12, 20)
    card = store.add_photo(1, "after", view=VIEW, thumb=THUMB, who=A, today=later)
    assert card.photos_after == (2, 3) and card.after == TODAY
    assert puts(drive, "improve/photos/") == [
        S.photo_key(1, pid, size) for pid in (1, 2, 3) for size in SIZES
    ]
    assert store.read_photo(1, 2, "v") == VIEW and store.read_photo(1, 2, "t") == THUMB
    row = store.read_index().row(1)
    assert row is not None
    assert (row.cover_before, row.cover_after, row.n_before, row.n_after) == (1, 2, 1, 2)


def test_a_fourth_photo_is_refused_before_any_put(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    for _ in range(S.PHOTOS_PER_SIDE):
        store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    count = len(puts(drive))
    with pytest.raises(S.Refused) as caught:
        store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    assert caught.value.code == "photos_full" and caught.value.field == "photo"
    assert len(puts(drive)) == count
    assert store.add_photo(1, "after", view=VIEW, thumb=THUMB, who=A, today=TODAY).n_after == 1


def test_an_orphan_slot_is_skipped_not_overwritten(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    orphan = b"\xff\xd8\xff orphan"
    drive.objects[S.photo_key(1, 1, "t")] = orphan
    card = store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    assert card.photos_before == (2,) and card.photo_next == 3
    assert drive.objects[S.photo_key(1, 1, "t")] == orphan


def test_too_many_orphan_slots_is_a_conflict(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    for pid in range(1, S.ORPHAN_SPAN + 1):
        drive.objects[S.photo_key(1, pid, "t")] = b"\xff\xd8\xff"
    with pytest.raises(S.Conflict):
        store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    assert S.card_key(1, 2) not in drive.objects
    assert S.photo_key(1, S.ORPHAN_SPAN + 1, "t") not in drive.objects


def test_a_failed_revision_deletes_only_the_photo_keys_it_made(
    drive: MemoryDrive, make: Make
) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    orphan = b"\xff\xd8\xff orphan"
    drive.objects[S.photo_key(1, 1, "t")] = orphan
    drive.fail("PUT", S.card_key(1, 2), kind=s3_small.KIND_AUTH, status=403)
    with pytest.raises(S.Unreadable):
        store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    assert drive.keys("improve/photos/") == [S.photo_key(1, 1, "t")]
    deleted = [call.key for call in drive.calls if call.method == "DELETE"]
    assert sorted(deleted[1:]) == [S.photo_key(1, 2, "t"), S.photo_key(1, 2, "v")]
    assert deleted[0].startswith(S.PROBE_PREFIX)


@pytest.mark.parametrize(
    ("view", "thumb"),
    [
        (b"\x89PNG" + b"\x00" * 8, THUMB),
        (VIEW, b"GIF89a"),
        (b"\xff\xd8\xff" + b"\x00" * (S.VIEW_MAX_BYTES - 2), THUMB),
        (VIEW, b"\xff\xd8\xff" + b"\x00" * (S.THUMB_MAX_BYTES - 2)),
    ],
    ids=["view-not-jpeg", "thumb-not-jpeg", "view-over-limit", "thumb-over-limit"],
)
def test_photo_bytes_are_checked_again(
    drive: MemoryDrive, make: Make, view: bytes, thumb: bytes
) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    with pytest.raises(S.BadValue) as caught:
        store.add_photo(1, "before", view=view, thumb=thumb, who=A, today=TODAY)
    assert caught.value.field == "photo"


def test_photo_bytes_at_the_limit_pass(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    view = b"\xff\xd8\xff" + b"\x00" * (S.VIEW_MAX_BYTES - 3)
    thumb = b"\xff\xd8\xff" + b"\x00" * (S.THUMB_MAX_BYTES - 3)
    store.add_photo(1, "before", view=view, thumb=thumb, who=A, today=TODAY)
    assert store.read_photo(1, 1, "v") == view


def test_read_photo_refuses_what_is_not_a_jpeg(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    drive.objects[S.photo_key(1, 1, "v")] = b"<html>"
    with pytest.raises(S.Gone):
        store.read_photo(1, 1, "v")
    with pytest.raises(S.Gone):
        store.read_photo(1, 2, "v")


def test_a_missing_photo_is_gone_even_when_the_store_404s_without_a_code(
    drive: MemoryDrive, make: Make
) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    del drive.objects[S.photo_key(1, 1, "v")]
    drive.codeless_404 = True
    with pytest.raises(S.Gone):
        store.read_photo(1, 1, "v")
    assert store.paused_for() == 0.0
    assert store.read_photo(1, 1, "t") == THUMB
    drive.fail("GET", S.photo_key(1, 1, "v"), kind=s3_small.KIND_AUTH, status=403)
    with pytest.raises(S.Unreadable):
        store.read_photo(1, 1, "v")
    drive.fail("GET", S.photo_key(1, 1, "v"), kind=s3_small.KIND_NO_BUCKET, status=404)
    with pytest.raises(S.Unreadable):
        store.read_photo(1, 1, "v")


def test_remove_keeps_objects_and_restore_puts_the_slot_back(
    drive: MemoryDrive, make: Make
) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    store.add_photo(1, "after", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    removed = store.remove_photo(1, 1, who=B)
    assert removed.photos_after == () and removed.after is None
    assert removed.removed == (S.RemovedPhoto(1, "after", removed.rev),)
    assert S.photo_state(removed, 1) == "removed" and S.photo_state(removed, 2) == "current"
    assert S.photo_state(removed, 3) is None
    assert drive.count("DELETE") == 1
    assert S.photo_key(1, 1, "v") in drive.objects and S.photo_key(1, 1, "t") in drive.objects
    back = store.restore_photo(1, 1, who=B, today=date(2026, 12, 19))
    assert back.photos_after == (1,) and back.removed == () and back.after == date(2026, 12, 19)
    with pytest.raises(S.Gone):
        store.remove_photo(1, 9, who=B)
    with pytest.raises(S.Gone):
        store.restore_photo(1, 1, who=B)


def test_restore_without_a_day_uses_the_store_clock_in_korea(
    drive: MemoryDrive, make: Make
) -> None:
    store = S.ImproveStore(
        drive,
        conditional_put=True,
        clock=lambda: datetime(2026, 12, 18, 16, 0, tzinfo=timezone.utc),
    )
    store.create_card(draft(), who=A)
    store.add_photo(1, "after", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.remove_photo(1, 1, who=A)
    assert store.restore_photo(1, 1, who=A).after == date(2026, 12, 19)
    del make


def test_restore_refuses_a_full_side_or_a_missing_object(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.remove_photo(1, 1, who=A)
    store.remove_photo(1, 2, who=A)
    for _ in range(S.PHOTOS_PER_SIDE):
        store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    with pytest.raises(S.Refused) as caught:
        store.restore_photo(1, 1, who=A)
    assert caught.value.code == "photos_full"
    store.remove_photo(1, 3, who=A)
    del drive.objects[S.photo_key(1, 2, "t")]
    with pytest.raises(S.Gone):
        store.restore_photo(1, 2, who=A)
    assert store.restore_photo(1, 1, who=A).photos_before == (4, 5, 1)


# --- 숨김 · 되살림 · 영구 지우기 ---------------------------------------------------------------
def test_hide_and_restore_are_new_revisions_once(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    hidden = store.hide_card(1, who=B)
    assert hidden.rev == 2 and hidden.hidden_at == "2026-12-18T03:00:00Z"
    assert hidden.hidden_by == B.key and hidden.hidden
    again = store.hide_card(1, who=B)
    assert again == hidden and S.card_key(1, 3) not in drive.objects
    row = store.read_index().row(1)
    assert row is not None and row.hidden and row.hidden_at == hidden.hidden_at
    shown = store.restore_card(1, who=B)
    assert shown.rev == 3 and not shown.hidden and shown.hidden_by is None
    assert store.restore_card(1, who=B) == shown and S.card_key(1, 4) not in drive.objects


def test_purge_needs_a_hidden_card_and_the_seen_revision(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    for call in (lambda: store.purge_plan(1), lambda: store.purge_card(1, expect_rev=1, who=A)):
        with pytest.raises(S.Refused) as caught:
            call()
        assert caught.value.code == "not_hidden"
    store.hide_card(1, who=A)
    with pytest.raises(S.Conflict):
        store.purge_card(1, expect_rev=1, who=A)
    assert drive.count("DELETE", "improve/cards/") == 0


def test_purge_removes_every_key_of_the_number_and_keeps_the_row(
    drive: MemoryDrive, make: Make
) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    store.create_card(draft(title="남는 카드"), who=A)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.add_photo(1, "after", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.remove_photo(1, 2, who=A)
    store.hide_card(1, who=A)
    plan = store.purge_plan(1)
    assert plan.rev == 5 and plan.photos == 2
    assert plan.keys == S.purge_keys(1, last_rev=5, photo_next=3)
    start = len(drive.calls)
    assert store.purge_card(1, expect_rev=5, who=A) == len(plan.keys)
    deleted = [call.key for call in drive.calls[start:] if call.method == "DELETE"]
    assert tuple(deleted) == plan.keys
    assert drive.keys("improve/cards/1/") == [S.purged_key(1)]
    assert drive.keys("improve/photos/1/") == []
    index = store.read_index()
    assert index.row(1) is None and 1 in index.purged and index.row(2) is not None
    with pytest.raises(S.Gone):
        store.read_card(1)
    stored = json.loads(drive.objects[S.INDEX_KEY])
    assert stored["rows"][0] == {"no": 1, "rev": 5, "purged": True}
    assert store.create_card(draft(), who=A).no == 3


def test_purge_finishes_when_missing_keys_answer_a_codeless_404(
    drive: MemoryDrive, make: Make
) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    hidden = store.hide_card(1, who=A)
    real_delete = drive.delete

    def codeless_missing(key: str) -> None:
        if key not in drive.objects:
            raise s3_small.S3Failure(s3_small.KIND_OTHER, 404, "")
        real_delete(key)

    drive.delete = codeless_missing  # type: ignore[method-assign]
    plan = store.purge_plan(1)
    assert store.purge_card(1, expect_rev=hidden.rev, who=A) == len(plan.keys)
    assert drive.keys("improve/cards/1/") == [S.purged_key(1)]
    assert drive.keys("improve/photos/1/") == []
    assert 1 in store.read_index().purged and store.paused_for() == 0.0


def test_purge_backs_off_when_a_newer_revision_lands(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    hidden = store.hide_card(1, who=A)
    real_put = drive.put

    def put_then_race(key: str, body: bytes, **kwargs: object) -> str:
        etag = real_put(key, body, **kwargs)  # type: ignore[arg-type]
        if key == S.purged_key(1):
            plant(drive, replace(hidden, rev=3, hidden_at=None, hidden_by=None))
        return etag

    drive.put = put_then_race  # type: ignore[method-assign]
    with pytest.raises(S.Conflict):
        store.purge_card(1, expect_rev=2, who=A)
    assert S.purged_key(1) not in drive.objects
    assert S.card_key(1, 1) in drive.objects
    row = store.read_index().row(1)
    assert row is not None and row.rev == 3 and not row.hidden


# --- 분류 · 씨앗 ------------------------------------------------------------------------------
def seed(tmp_path: Path, items: object, *, form: int = 1) -> Path:
    path = tmp_path / "seed-items.json"
    path.write_text(json.dumps({"format": form, "items": items}, ensure_ascii=False), "utf-8")
    return path


def test_an_empty_seed_writes_nothing(drive: MemoryDrive, make: Make) -> None:
    book = make(drive).read_categories()
    assert (book.rev, book.items, book.seeded) == (0, (), False)
    assert puts(drive) == []


def test_the_repository_seed_is_read_whole() -> None:
    items = json.loads(S.SEED_PATH.read_text(encoding="utf-8"))["items"]
    found = S.seed_items(S.SEED_PATH)
    assert len(found) == len(items) > 0
    letters = [item.letter for item in found]
    assert all(letters) and len(set(letters)) == len(letters)


def test_the_seed_becomes_the_first_revision_once(
    drive: MemoryDrive, make: Make, tmp_path: Path
) -> None:
    path = seed(
        tmp_path,
        [
            {"name": "분류 1", "letter": "1"},
            {"name": "분류 2", "letter": "2"},
            {"name": "분류 3", "letter": "3"},
        ],
    )
    store = make(drive, seed_path=path)
    book = store.read_categories()
    assert (
        book.rev == 1 and book.seeded and book.seed_bytes == len(drive.objects[S.category_key(1)])
    )
    assert [(item.id, item.name, item.letter, item.order) for item in book.items] == [
        (1, "분류 1", "1", 1),
        (2, "분류 2", "2", 2),
        (3, "분류 3", "3", 3),
    ]
    again = store.read_categories()
    assert again.rev == 1 and not again.seeded
    other = make(drive, seed_path=seed(tmp_path, [{"name": "다른 씨앗"}]))
    assert [item.name for item in other.read_categories().items] == ["분류 1", "분류 2", "분류 3"]
    assert puts(drive, "improve/categories/") == [S.category_key(1)]


def test_the_seed_raises_the_index_categories_revision_at_once(
    drive: MemoryDrive, make: Make, tmp_path: Path
) -> None:
    store = make(drive, seed_path=seed(tmp_path, [{"name": "분류 1", "letter": "1"}]))
    first = store.read_index(fresh=True)
    assert first.cats_rev == 0
    assert store.read_categories().seeded
    held = store.memory_index()
    assert held is not None and held.cats_rev == 1 and held.ver > first.ver
    assert json.loads(drive.objects[S.INDEX_KEY])["cats_rev"] == 1
    assert store.read_index(fresh=True).ver == held.ver


def test_seed_letters_default_and_duplicates_go_blank(
    drive: MemoryDrive, make: Make, tmp_path: Path
) -> None:
    path = seed(tmp_path, [{"name": "분류 1"}, {"name": "분류 2"}, {"name": "기타", "letter": "x"}])
    letters = [item.letter for item in make(drive, seed_path=path).read_categories().items]
    assert letters == ["분", "", "x"]


@pytest.mark.parametrize(
    "items",
    [
        [{"name": f"분류 {n}"} for n in range(S.CATEGORY_ITEMS + 1)],
        [{"name": " "}],
        [{"name": "가" * (S.CATEGORY_NAME_MAX + 1)}],
        [{"name": "분류 1", "letter": "12"}],
        ["분류 1"],
        "분류 1",
    ],
)
def test_a_bad_seed_means_no_categories(
    drive: MemoryDrive, make: Make, tmp_path: Path, items: object
) -> None:
    book = make(drive, seed_path=seed(tmp_path, items)).read_categories()
    assert book.rev == 0 and puts(drive) == []


def test_a_seed_of_another_format_or_missing_file_is_ignored(
    drive: MemoryDrive, make: Make, tmp_path: Path
) -> None:
    assert make(
        drive, seed_path=seed(tmp_path, [{"name": "분류 1"}], form=2)
    ).read_categories() == (S.CategoryBook(0, ()))
    assert make(drive, seed_path=tmp_path / "없음.json").read_categories().rev == 0
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    assert make(drive, seed_path=broken).read_categories().rev == 0
    assert puts(drive) == []


def test_forty_seed_items_and_twenty_chars_are_fine(
    drive: MemoryDrive, make: Make, tmp_path: Path
) -> None:
    items = [{"name": f"{n:02d}" + "가" * 18, "letter": chr(0x41 + n)} for n in range(40)]
    book = make(drive, seed_path=seed(tmp_path, items)).read_categories()
    assert book.rev == 1 and len(book.items) == S.CATEGORY_ITEMS


def _inputs(*rows: tuple[int | None, str, str, bool]) -> list[S.CategoryInput]:
    return [S.CategoryInput(*row) for row in rows]


def test_category_revisions(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    first_book = store.write_categories(
        base_rev=0, items=_inputs((None, "분류 1", "1", False), (None, "분류 2", "2", False)), who=A
    )
    assert first_book.rev == 1 and [item.id for item in first_book.items] == [1, 2]
    second = store.write_categories(
        base_rev=1,
        items=_inputs(
            (2, "분류 2", "2", False), (None, "분류 3", "3", False), (1, " 분류 1 ", "1", True)
        ),
        who=A,
    )
    assert [(item.id, item.name, item.order, item.retired) for item in second.items] == [
        (2, "분류 2", 1, False),
        (3, "분류 3", 2, False),
        (1, "분류 1", 3, True),
    ]
    assert [item.id for item in second.live()] == [2, 3]
    assert store.read_index().cats_rev == 2
    assert json.loads(drive.objects[S.INDEX_KEY])["cats_rev"] == 2
    with pytest.raises(S.Conflict):
        store.write_categories(base_rev=1, items=_inputs((None, "분류 4", "4", False)), who=A)
    with pytest.raises(S.BadValue) as caught:
        store.write_categories(base_rev=2, items=_inputs((2, "분류 2", "2", False)), who=A)
    assert caught.value.field == "items"
    fresh = make(drive)
    assert fresh.read_categories().rev == 2


@pytest.mark.parametrize(
    ("rows", "code", "index"),
    [
        (((None, " ", "1", False),), "cat_name_blank", 0),
        (((None, "분류 1", "1", False), (None, "분류 2", " ", False)), "cat_letter_blank", 1),
        (((None, "분류 1", "1", False), (None, "분류 2", "1", False)), "cat_letter_dup", 1),
    ],
)
def test_category_refusals(
    drive: MemoryDrive,
    make: Make,
    rows: tuple[tuple[int | None, str, str, bool], ...],
    code: str,
    index: int,
) -> None:
    with pytest.raises(S.Refused) as caught:
        make(drive).write_categories(base_rev=0, items=_inputs(*rows), who=A)
    assert caught.value.code == code and caught.value.index == index


def test_retired_rows_may_share_or_lack_a_letter(drive: MemoryDrive, make: Make) -> None:
    book = make(drive).write_categories(
        base_rev=0,
        items=_inputs(
            (None, "분류 1", "1", False), (None, "옛 분류", "1", True), (None, "옛", "", True)
        ),
        who=A,
    )
    assert len(book.items) == 3 and len(book.live()) == 1


def test_category_limits(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    many = [S.CategoryInput(None, f"분류 {n}", chr(0x41 + n), False) for n in range(41)]
    with pytest.raises(S.Refused) as caught:
        store.write_categories(base_rev=0, items=many, who=A)
    assert caught.value.code == "cat_too_many"
    with pytest.raises(S.BadValue):
        store.write_categories(base_rev=0, items=_inputs((None, "가" * 21, "1", False)), who=A)
    with pytest.raises(S.BadValue):
        store.write_categories(base_rev=0, items=_inputs((None, "분류 1", "12", False)), who=A)
    book = store.write_categories(base_rev=0, items=many[:40], who=A)
    assert len(book.items) == 40
    assert store.write_categories(
        base_rev=1, items=[*many[:40]][:0] + _rename(book, "가" * 20), who=A
    ).items[0].name == ("가" * 20)


def _rename(book: S.CategoryBook, name: str) -> list[S.CategoryInput]:
    rows = [S.CategoryInput(item.id, item.name, item.letter, item.retired) for item in book.items]
    rows[0] = replace(rows[0], name=name)
    return rows


def test_card_category_must_be_live(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    with pytest.raises(S.Refused):
        store.create_card(draft(cat=1), who=A)
    assert store.create_card(draft(cat=None), who=A).cat is None
    store.write_categories(
        base_rev=0, items=_inputs((None, "분류 1", "1", False), (None, "분류 2", "2", False)), who=A
    )
    with pytest.raises(S.Refused) as caught:
        store.create_card(draft(cat=None), who=A)
    assert caught.value.code == "cat_unknown" and caught.value.field == "cat"
    card = store.create_card(draft(cat=2), who=A)
    store.write_categories(
        base_rev=1, items=_inputs((1, "분류 1", "1", False), (2, "분류 2", "2", True)), who=A
    )
    with pytest.raises(S.Refused):
        store.create_card(draft(cat=2), who=A)
    kept = store.edit_card(card.no, base_rev=1, change=S.CardChange(title="제목만"), who=A)
    assert kept.cat == 2
    with pytest.raises(S.Refused):
        store.edit_card(card.no, base_rev=2, change=S.CardChange(set_cat=True, cat=2), who=A)
    moved = store.edit_card(card.no, base_rev=2, change=S.CardChange(set_cat=True, cat=1), who=A)
    assert moved.cat == 1


# --- 다시 짓기 · 읽기 검사 ----------------------------------------------------------------------
def _rows(index: S.Index) -> tuple[S.IndexRow, ...]:
    return index.rows


def test_a_lost_index_is_rebuilt_the_same(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    for n in range(3):
        store.create_card(draft(title=f"제목 {n}"), who=A)
    store.edit_card(2, base_rev=1, change=S.CardChange(text="고침"), who=A)
    store.add_photo(3, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.hide_card(3, who=A)
    original = store.read_index()
    del drive.objects[S.INDEX_KEY]
    rebuilt = make(drive).read_index()
    assert _rows(rebuilt) == _rows(original) and rebuilt.next == original.next
    assert S.INDEX_KEY in drive.objects


def test_a_card_written_before_a_crash_is_picked_up(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    drive.fail("PUT", S.INDEX_KEY, kind=s3_small.KIND_AUTH, status=403)
    store.create_card(draft(title="새 카드"), who=A)
    stored = json.loads(drive.objects[S.INDEX_KEY])
    assert [row["no"] for row in stored["rows"]] == [1] and stored["rows"][0]["rev"] == 1
    index = make(drive).read_index()
    assert [(row.no, row.rev) for row in index.rows] == [(1, 1), (2, 1)]


def test_an_edit_after_a_crash_is_found_when_the_card_is_written(
    drive: MemoryDrive, make: Make
) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    drive.fail("PUT", S.INDEX_KEY, kind=s3_small.KIND_AUTH, status=403)
    store.edit_card(1, base_rev=1, change=S.CardChange(text="고침"), who=A)
    other = make(drive)
    assert other.read_card(1).rev == 1
    with pytest.raises(S.Conflict):
        other.edit_card(1, base_rev=1, change=S.CardChange(text="다시"), who=B)
    assert other.read_card(1).rev == 2


@pytest.mark.parametrize(("gap", "found"), [(S.REBUILD_GAP - 1, True), (S.REBUILD_GAP, False)])
def test_rebuild_looks_a_few_numbers_past_a_gap(
    drive: MemoryDrive, make: Make, gap: int, found: bool
) -> None:
    card = first(make)
    plant(drive, card)
    far = 2 + gap
    plant(drive, replace(card, no=far))
    index = make(drive).read_index()
    assert (index.row(far) is not None) is found


def test_unknown_fields_are_carried(drive: MemoryDrive, make: Make) -> None:
    plant(drive, first(make), later={"note": "뒤 단계 칸"})
    card = make(drive).edit_card(1, base_rev=1, change=S.CardChange(text="고침"), who=A)
    assert card.extra == {"later": {"note": "뒤 단계 칸"}}
    assert stored_card(drive, 1, 2)["later"] == {"note": "뒤 단계 칸"}


@pytest.mark.parametrize(
    "fields",
    [
        {"no": 2},
        {"rev": 2},
        {"floor": "Z9-9F"},
        {"floor": "c1-2f"},
        {"title": "가" * (S.TITLE_MAX + 1)},
        {"title": " "},
        {"text": "가" * (S.TEXT_MAX + 1)},
        {"x": S.COORD_MAX + 0.1},
        {"y": -0.1},
        {"x": True},
        {"made": "zz"},
        {"owner": "system"},
        {"at": "2026-12-18 03:00:00"},
        {"before": "2026-02-30"},
        {"after": "어제"},
        {"cat": 0},
        {"photos": {"before": [1, 2, 3, 4], "after": []}},
        {"photos": {"before": [5], "after": []}},
        {"photo_next": 0},
        {"photo_next": 2 + S.ORPHAN_SPAN},
        {"photo_next": S.NUMBER_MAX},
        {"removed": [{"pid": 1, "side": "옆", "rev": 1}]},
        {"hidden": {"at": "2026-12-18T03:00:00Z", "by": "누군가"}},
        {"around": {"zones": ["가" * (S.AROUND_CHARS + 1)]}},
        {"around": {"units": ["U"] * (S.AROUND_ITEMS + 1)}},
        {"canvas": {"w": -1, "h": 1}},
        {"format": "1"},
        {"before": "2026-12-20"},
        {"after": "2026-12-12"},
        {"photos": {"before": [], "after": [1]}, "photo_next": 2, "after": "2026-12-01"},
    ],
)
def test_a_forged_revision_is_unreadable(
    drive: MemoryDrive, make: Make, fields: dict[str, object]
) -> None:
    plant(drive, first(make), **fields)
    with pytest.raises(S.Unreadable) as caught:
        make(drive).read_card(1, rev=1)
    assert str(caught.value) == "unreadable"


def test_photo_slots_pushed_by_orphans_on_every_add_still_read(
    drive: MemoryDrive, make: Make
) -> None:
    """칸마다 고아가 서 있어 더할 때마다 `ORPHAN_SPAN` 칸씩 밀려도 판 수로 묶은 상한 안이다."""
    store = make(drive)
    card = store.create_card(draft(), who=A)
    for _ in range(3):
        for pid in range(card.photo_next, card.photo_next + S.ORPHAN_SPAN - 1):
            drive.objects[S.photo_key(1, pid, "t")] = THUMB
        card = store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    assert card.rev == 4 and card.photo_next == 1 + (card.rev - 1) * S.ORPHAN_SPAN
    assert make(drive).read_card(1, rev=card.rev).photo_next == card.photo_next
    plant(drive, first(make), photo_next=1 + S.ORPHAN_SPAN)
    assert make(drive).read_card(1, rev=1).photo_next == 1 + S.ORPHAN_SPAN


def test_dates_on_the_edge_of_the_read_check_still_read(drive: MemoryDrive, make: Make) -> None:
    """읽기 날짜 검사는 저장소 시계의 한국 날짜에 하루를 더 준다 — 다른 서버의 업무 오늘이 하루
    앞서도 방금 쓴 판을 읽는다. 후 사진이 있으면 전 날짜와 같은 후 날짜도 읽는다."""
    plant(drive, first(make), before="2026-12-19")
    assert make(drive).read_card(1, rev=1).before == date(2026, 12, 19)
    done = {"photos": {"before": [], "after": [1]}, "photo_next": 2}
    plant(drive, first(make), **done, before="2026-12-10", after="2026-12-10")
    assert make(drive).read_card(1, rev=1).after == date(2026, 12, 10)


def test_an_after_day_filled_from_a_lagging_clock_is_not_before_the_before_day(
    drive: MemoryDrive, make: Make
) -> None:
    """다른 서버의 업무 오늘이 하루 늦어도 첫 후 사진 · 되살림이 채우는 후 날짜는 전 날짜보다
    앞서지 않는다 — 그 판을 판 읽기 검사가 받는다."""
    store = make(drive)
    store.create_card(draft(before=TODAY), who=A)
    late = TODAY - timedelta(days=1)
    added = store.add_photo(1, "after", view=VIEW, thumb=THUMB, who=A, today=late)
    assert added.after == TODAY
    assert make(drive).read_card(1).after == TODAY
    store.remove_photo(1, 1, who=A)
    back = store.restore_photo(1, 1, who=A, today=late)
    assert back.after == TODAY and make(drive).read_card(1).rev == back.rev


def test_a_forged_later_revision_is_not_taken_into_the_index(
    drive: MemoryDrive, make: Make
) -> None:
    """앞날 전 날짜로 심은 뒤 판은 요약에 실리지 않는다 — 카드는 지난 판으로 계속 보인다."""
    store = make(drive)
    card = store.create_card(draft(), who=A)
    plant(drive, replace(card, rev=2), before="2027-03-01")
    store.heal(1)
    row = store.read_index(fresh=False).row(1)
    assert row is not None and row.rev == 1 and row.before == date(2026, 12, 10)
    assert store.read_card(1).before == date(2026, 12, 10)
    with pytest.raises(S.Unreadable):
        store.read_card(1, rev=2)


def test_limits_on_the_edge_still_read(drive: MemoryDrive, make: Make) -> None:
    edge = {
        "title": "가" * S.TITLE_MAX,
        "text": "가" * S.TEXT_MAX,
        "x": S.COORD_MAX,
        "y": 0,
        "around": {name: ["가" * S.AROUND_CHARS] * S.AROUND_ITEMS for name in ("zones", "units")},
    }
    plant(drive, first(make), **edge)
    card = make(drive).read_card(1, rev=1)
    assert len(card.title) == S.TITLE_MAX and card.x == S.COORD_MAX
    assert len(card.around.units) == S.AROUND_ITEMS and card.around.bays == ()


def test_broken_json_and_a_newer_format(drive: MemoryDrive, make: Make) -> None:
    drive.objects[S.card_key(1, 1)] = b'{"format": 1, "x": NaN'
    with pytest.raises(S.Unreadable):
        make(drive).read_card(1, rev=1)
    drive.objects[S.card_key(1, 1)] = b'{"format": 2, "no": 1}'
    with pytest.raises(S.ReadOnly) as caught:
        make(drive).read_card(1, rev=1)
    assert caught.value.code == "too_new"


def test_unreadable_errors_carry_no_body(drive: MemoryDrive, make: Make) -> None:
    secret = "DEMO 비밀 제목"
    plant(drive, first(make), title=secret, floor="Z9-9F")
    with pytest.raises(S.Unreadable) as caught:
        make(drive).read_card(1, rev=1)
    error = caught.value
    assert secret not in str(error) and error.__cause__ is None and error.__context__ is None


def test_a_newer_index_makes_everything_read_only(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    document = json.loads(drive.objects[S.INDEX_KEY])
    document["format"] = 2
    document["rows"].append({"no": 9, "shape": "새 꼴"})
    drive.objects[S.INDEX_KEY] = json.dumps(document).encode()
    fresh = make(drive)
    index = fresh.read_index()
    assert index.read_only and [row.no for row in index.rows] == [1]
    count = len(puts(drive))
    with pytest.raises(S.ReadOnly):
        fresh.create_card(draft(), who=A)
    with pytest.raises(S.ReadOnly):
        fresh.hide_card(1, who=A)
    assert len(puts(drive)) == count


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"[]",
        b'{"format": 1}',
        b'{"format": 1, "ver": 1, "next": 1, "cats_rev": 0, "rows": [1]}',
    ],
)
def test_a_broken_index_is_unreadable_and_not_overwritten(
    drive: MemoryDrive, make: Make, body: bytes
) -> None:
    drive.objects[S.INDEX_KEY] = body
    store = make(drive)
    with pytest.raises(S.Unreadable):
        store.read_index()
    with pytest.raises(S.Unreadable):
        store.create_card(draft(), who=A)
    assert drive.objects[S.INDEX_KEY] == body and puts(drive) == []


def test_index_rows_never_shrink(drive: MemoryDrive, make: Make) -> None:
    one, two = make(drive), make(drive)
    one.create_card(draft(), who=A)
    two.create_card(draft(), who=B)
    one.hide_card(1, who=A)
    one.purge_card(1, expect_rev=2, who=A)
    two.create_card(draft(), who=B)
    stored = json.loads(drive.objects[S.INDEX_KEY])
    assert [(row["no"], row.get("purged")) for row in stored["rows"]] == [
        (1, True),
        (2, False),
        (3, False),
    ]
    assert stored["ver"] == max(one.read_index().ver, two.read_index().ver)


def test_the_index_version_goes_up_on_every_write(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    seen = []
    for n in range(3):
        store.create_card(draft(title=f"제목 {n}"), who=A)
        seen.append(json.loads(drive.objects[S.INDEX_KEY])["ver"])
    assert seen == [1, 2, 3]
    assert store.read_index(fresh=False).ver == 3


def test_read_switch_does_not_write_the_rebuilt_index(
    drive: MemoryDrive, make: Make, monkeypatch: pytest.MonkeyPatch
) -> None:
    plant(drive, first(make))
    monkeypatch.setenv(S.SWITCH_ENV, "read")
    index = make(drive).read_index()
    assert [row.no for row in index.rows] == [1] and puts(drive) == []


def test_fresh_false_reads_memory_only(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    count = len(drive.calls)
    assert store.read_index(fresh=False).row(1) is not None
    assert store.read_card(1).no == 1
    assert len(drive.calls) == count


# --- 값 검사 · 상한 ±1 -------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"floor": "C9-9F"}, "floor"),
        ({"floor": "c1-2f"}, "floor"),
        ({"x": S.COORD_MAX + 0.1}, "x"),
        ({"x": -0.1}, "x"),
        ({"y": float("nan")}, "y"),
        ({"title": "가" * (S.TITLE_MAX + 1)}, "title"),
        ({"title": "  "}, "title"),
        ({"text": "가" * (S.TEXT_MAX + 1)}, "text"),
        ({"around": S.Around(units=("U",) * (S.AROUND_ITEMS + 1))}, "around"),
        ({"around": S.Around(units=("가" * (S.AROUND_CHARS + 1),))}, "around"),
        ({"before": datetime(2026, 12, 18)}, "before"),
        ({"cat": 0}, "cat"),
        ({"canvas_w": -1.0}, "canvas"),
    ],
)
def test_draft_values_out_of_range(
    drive: MemoryDrive, make: Make, changes: dict[str, object], field: str
) -> None:
    with pytest.raises(S.BadValue) as caught:
        make(drive).create_card(draft(**changes), who=A)
    assert caught.value.field == field and puts(drive) == []


def test_draft_values_on_the_edge(drive: MemoryDrive, make: Make) -> None:
    card = make(drive).create_card(
        draft(
            x=0.0,
            y=S.COORD_MAX,
            title=" " + "가" * S.TITLE_MAX + " ",
            text="가" * S.TEXT_MAX,
            around=S.Around(units=("가" * S.AROUND_CHARS,) * S.AROUND_ITEMS),
        ),
        who=A,
    )
    assert card.title == "가" * S.TITLE_MAX and card.y == S.COORD_MAX


def test_the_system_writes_no_card(drive: MemoryDrive, make: Make) -> None:
    with pytest.raises(S.BadValue):
        make(drive).create_card(draft(), who=S.SYSTEM_WRITER)


def test_edit_title_limits(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    with pytest.raises(S.BadValue):
        store.edit_card(1, base_rev=1, change=S.CardChange(title="가" * 81), who=A)
    with pytest.raises(S.BadValue):
        store.edit_card(1, base_rev=1, change=S.CardChange(text="가" * 2_001), who=A)
    changed = store.edit_card(
        1,
        base_rev=1,
        change=S.CardChange(before=date(2026, 12, 1), set_after=True, after=TODAY),
        who=A,
    )
    assert changed.before == date(2026, 12, 1) and changed.after is None


def test_missing_cards_are_gone(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    for no in (1, 0, -1, S.NUMBER_MAX + 1):
        with pytest.raises(S.Gone):
            store.read_card(no)
    with pytest.raises(S.Gone):
        store.edit_card(1, base_rev=1, change=S.CardChange(text="x"), who=A)


# --- 탐침 · 쓰기 길 · 물러남 --------------------------------------------------------------------
def test_the_first_write_takes_the_careful_path_then_trusts_the_probe(
    drive: MemoryDrive, make: Make
) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    probe = store.probe()
    assert probe is not None and probe.line() == "조건쓰기 지킴 · 없는키 404 · 지우기 됨"
    assert drive.keys(S.PROBE_PREFIX) == []
    start = len(drive.calls)
    store.edit_card(1, base_rev=1, change=S.CardChange(text="x"), who=A)
    tail = [(call.method, call.key, call.if_none_match) for call in drive.calls[start:]]
    write = tail.index(("PUT", S.card_key(1, 2), True))
    assert ("HEAD", S.card_key(1, 2), False) not in tail[:write]


def test_the_seed_write_probes_first_then_trusts_the_probe(
    drive: MemoryDrive, make: Make, tmp_path: Path
) -> None:
    store = make(drive, seed_path=seed(tmp_path, [{"name": "분류 1", "letter": "1"}]))
    assert store.read_categories().seeded
    probe = store.probe()
    assert probe is not None and probe.conditional == "지킴"
    order = [(call.method, call.key) for call in drive.calls]
    probed = next(at for at, (_, key) in enumerate(order) if key.startswith(S.PROBE_PREFIX))
    assert probed < order.index(("PUT", S.category_key(1)))
    keys = [
        (call.method, call.if_none_match) for call in drive.calls if call.key == S.category_key(1)
    ]
    assert keys == [("HEAD", False), ("PUT", True)]


def test_without_the_capability_the_seed_write_does_not_probe(
    drive: MemoryDrive, make: Make, tmp_path: Path
) -> None:
    path = seed(tmp_path, [{"name": "분류 1", "letter": "1"}])
    store = make(drive, conditional_put=False, seed_path=path)
    assert store.read_categories().seeded and store.probe() is None
    keys = [
        (call.method, call.if_none_match) for call in drive.calls if call.key == S.category_key(1)
    ]
    assert keys[-2:] == [("HEAD", False), ("PUT", False)]


@pytest.mark.parametrize(("status", "code"), [(400, "InvalidArgument"), (501, "NotImplemented")])
def test_a_store_that_refuses_the_condition_header_writes_without_it(
    drive: MemoryDrive, make: Make, tmp_path: Path, status: int, code: str
) -> None:
    refused: list[str] = []
    real_put = drive.put

    def refuse_header(key: str, body: bytes, **kwargs: object) -> str:
        if kwargs["if_none_match"]:
            refused.append(key)
            raise s3_small.S3Failure(s3_small.KIND_OTHER, status, code)
        return real_put(key, body, **kwargs)  # type: ignore[arg-type]

    drive.put = refuse_header  # type: ignore[method-assign]
    store = make(drive, seed_path=seed(tmp_path, [{"name": "분류 1", "letter": "1"}]))
    assert store.read_categories().seeded
    probe = store.probe()
    assert probe is not None and probe.line() == "조건쓰기 거절 · 없는키 404 · 지우기 됨"
    store.create_card(draft(cat=1), who=A)
    store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    store.edit_card(1, base_rev=2, change=S.CardChange(text="x"), who=A)
    assert len(refused) == 1 and refused[0].startswith(S.PROBE_PREFIX)
    for key in (S.card_key(1, 3), S.photo_key(1, 1, "v"), S.photo_key(1, 1, "t")):
        assert key in drive.objects
        calls = [call.method for call in drive.calls if call.key == key]
        assert calls[-2:] == ["HEAD", "PUT"], key


def test_a_store_that_ignores_the_condition_heads_first(drive: MemoryDrive, make: Make) -> None:
    drive.ignore_if_none_match = True
    store = make(drive)
    store.create_card(draft(), who=A)
    probe = store.probe()
    assert probe is not None and probe.conditional == "무시"
    start = len(drive.calls)
    store.edit_card(1, base_rev=1, change=S.CardChange(text="x"), who=A)
    tail = [(call.method, call.key) for call in drive.calls[start:]]
    assert tail.index(("HEAD", S.card_key(1, 2))) < tail.index(("PUT", S.card_key(1, 2)))


def test_without_the_capability_writes_are_plain_after_a_head(
    drive: MemoryDrive, make: Make
) -> None:
    store = make(drive, conditional_put=False)
    store.create_card(draft(), who=A)
    card_calls = [
        (call.method, call.if_none_match) for call in drive.calls if call.key == S.card_key(1, 1)
    ]
    assert card_calls[-2:] == [("HEAD", False), ("PUT", False)]


def test_probe_words_for_a_closed_store(drive: MemoryDrive, make: Make) -> None:
    drive.fail("HEAD", S.PROBE_PREFIX, kind=s3_small.KIND_AUTH, status=403)
    drive.fail("DELETE", S.PROBE_PREFIX, kind=s3_small.KIND_AUTH, status=403)
    store = make(drive)
    store.create_card(draft(), who=A)
    probe = store.probe()
    assert probe is not None and probe.line() == "조건쓰기 지킴 · 없는키 403 · 지우기 거절"
    empty = S.ProbeResult(NOW, None, None, None)
    assert empty.line() == "조건쓰기 모름 · 없는키 모름 · 지우기 모름"


def test_a_failed_probe_runs_again_on_the_next_write(drive: MemoryDrive, make: Make) -> None:
    clock = Clock()
    store = make(drive, monotonic=clock)
    store.read_index()
    drive.fail("PUT", S.PROBE_PREFIX)
    with pytest.raises(S.StoreDown):
        store.create_card(draft(), who=A)
    assert store.probe() is None and S.card_key(1, 1) not in drive.objects
    clock.value += 60
    store.create_card(draft(), who=A)
    assert store.probe() is not None
    store.create_card(draft(), who=A)
    assert drive.count("PUT", S.PROBE_PREFIX) == 3


def test_store_down_backs_off_in_steps(drive: MemoryDrive, make: Make) -> None:
    clock = Clock()
    store = make(drive, monotonic=clock)
    drive.fail("HEAD", S.INDEX_KEY, times=2)
    with pytest.raises(S.StoreDown) as caught:
        store.read_index()
    assert caught.value.retry_after == S.BACKOFF[0] and caught.value.code == "store_down"
    count = len(drive.calls)
    with pytest.raises(S.StoreDown):
        store.read_card(1)
    with pytest.raises(S.StoreDown):
        store.create_card(draft(), who=A)
    assert len(drive.calls) == count and store.paused_for() == S.BACKOFF[0]
    clock.value += S.BACKOFF[0]
    assert store.paused_for() == 0.0
    with pytest.raises(S.StoreDown) as caught:
        store.read_index()
    assert caught.value.retry_after == S.BACKOFF[1]
    clock.value += S.BACKOFF[1]
    assert store.read_index().rows == ()


def test_a_cut_answer_after_the_write_is_a_success(drive: MemoryDrive, make: Make) -> None:
    clock = Clock()
    store = make(drive, monotonic=clock)
    store.create_card(draft(), who=A)
    drive.fail("PUT", S.card_key(1, 2), stored=True)
    card = store.edit_card(1, base_rev=1, change=S.CardChange(text="끊김"), who=A)
    assert card.rev == 2 and store.paused_for() == 0.0
    assert stored_card(drive, 1, 2)["made"] == card.made


def test_a_cut_answer_does_not_make_two_cards(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.read_index()
    drive.fail("PUT", S.card_key(1, 1), stored=True)
    card = store.create_card(draft(), who=A)
    assert card.no == 1 and drive.keys("improve/cards/") == [S.card_key(1, 1)]


def test_a_lost_write_backs_off(drive: MemoryDrive, make: Make) -> None:
    store = make(drive)
    store.create_card(draft(), who=A)
    drive.fail("PUT", S.card_key(1, 2))
    with pytest.raises(S.StoreDown):
        store.edit_card(1, base_rev=1, change=S.CardChange(text="잃음"), who=A)
    assert S.card_key(1, 2) not in drive.objects and store.paused_for() > 0


def test_someone_elses_body_behind_a_cut_answer_is_a_conflict(
    drive: MemoryDrive, make: Make
) -> None:
    store = make(drive)
    card = store.create_card(draft(), who=A)
    real_put = drive.put

    def raced(key: str, body: bytes, **kwargs: object) -> str:
        if key == S.card_key(1, 2):
            plant(drive, replace(card, rev=2, made="f" * 32, text="남의 판"))
            raise s3_small.S3Failure(s3_small.KIND_TIMEOUT)
        return real_put(key, body, **kwargs)  # type: ignore[arg-type]

    drive.put = raced  # type: ignore[method-assign]
    with pytest.raises(S.Conflict):
        store.edit_card(1, base_rev=1, change=S.CardChange(text="제 판"), who=A)
    assert store.paused_for() == 0.0 and stored_card(drive, 1, 2)["text"] == "남의 판"


def test_403_is_unreadable_not_missing(drive: MemoryDrive, make: Make) -> None:
    drive.fail("HEAD", S.INDEX_KEY, kind=s3_small.KIND_AUTH, status=403)
    store = make(drive)
    with pytest.raises(S.Unreadable):
        store.read_index()
    assert store.paused_for() == 0.0 and puts(drive) == []


def test_errors_say_only_their_code() -> None:
    assert str(S.Conflict()) == "conflict" and S.Gone().code == "gone"
    assert str(S.StoreDown(5.0)) == "store_down" and S.ReadOnly().code == "too_new"
    assert S.BadValue("title").field == "title" and str(S.BadValue("title")) == "bad_value"
    refused = S.Refused("photos_full", field="photo")
    assert (refused.code, refused.field, refused.index) == ("photos_full", "photo", None)


def test_a_failed_first_scan_is_tried_again(drive: MemoryDrive, make: Make) -> None:
    card = first(make)
    plant(drive, card)
    plant(drive, replace(card, no=2))
    clock = Clock()
    store = make(drive, monotonic=clock)
    drive.fail("HEAD", S.card_key(2, 1))
    with pytest.raises(S.StoreDown):
        store.read_index()
    assert store.memory_index() is None
    clock.value += S.BACKOFF[0]
    assert [row.no for row in store.read_index().rows] == [1, 2]


def test_someone_elses_first_revision_behind_a_cut_answer_moves_on(
    drive: MemoryDrive, make: Make
) -> None:
    store = make(drive)
    store.read_index()
    theirs = first(make)
    real_put = drive.put

    def raced(key: str, body: bytes, **kwargs: object) -> str:
        if key == S.card_key(1, 1) and key not in drive.objects:
            plant(drive, replace(theirs, title="남의 카드"))
            raise s3_small.S3Failure(s3_small.KIND_UNREACHABLE)
        return real_put(key, body, **kwargs)  # type: ignore[arg-type]

    drive.put = raced  # type: ignore[method-assign]
    mine = store.create_card(draft(title="제 카드"), who=B)
    assert mine.no == 2 and store.paused_for() == 0.0
    rows = {row.no: row.title for row in store.read_index().rows}
    assert rows == {1: "남의 카드", 2: "제 카드"}


def test_a_store_down_on_the_revision_keeps_the_photo_keys(drive: MemoryDrive, make: Make) -> None:
    clock = Clock()
    store = make(drive, monotonic=clock)
    store.create_card(draft(), who=A)
    drive.fail("PUT", S.card_key(1, 2))
    with pytest.raises(S.StoreDown):
        store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    assert drive.keys("improve/photos/") == [S.photo_key(1, 1, "t"), S.photo_key(1, 1, "v")]
    assert drive.count("DELETE", "improve/photos/") == 0
    clock.value += S.BACKOFF[0]
    card = store.add_photo(1, "before", view=VIEW, thumb=THUMB, who=A, today=TODAY)
    assert card.photos_before == (2,) and card.photo_next == 3


def test_only_reading_categories_writes_the_seed(
    drive: MemoryDrive, make: Make, tmp_path: Path
) -> None:
    path = seed(tmp_path, [{"name": "분류 1", "letter": "1"}])
    store = make(drive, seed_path=path)
    card = store.create_card(draft(cat=None), who=A)
    assert card.cat is None and puts(drive, "improve/categories/") == []
    with pytest.raises(S.Conflict):
        store.write_categories(base_rev=1, items=[], who=A)
    book = store.read_categories()
    assert (
        book.seeded and book.rev == 1 and puts(drive, "improve/categories/") == [S.category_key(1)]
    )
