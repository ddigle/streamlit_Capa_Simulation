# Purpose: 개선 카드 창구(R1 ~ R14)를 새 서버 · 가짜 S3 로 끝에서 끝까지 — 등급 · 잠금 · 열쇠 ·
# 날짜 · 본문 상한 · 칸 · 사진 머리 · 분류 · 열람에게 열림.

"""`api/improve_view` — 쓰기 · 읽기 창구를 끝에서 끝까지.

- 서버는 통합인증 켜짐(`web_sso_support.start_operational`) + 동기화 `managed` 이고, 개선 객체
  (`improve/…`)만 서명을 검증하는 가짜 S3(`scripts/s3_mock_store.py`)로 간다 — 명단 · 등급 파일은
  그 도우미의 가짜 버킷 그대로다.
- 공식 도면은 합성 데모 fleet 한 층(`test_improve_plan.drawn` — 캔버스 400×300 · `DEMO-ZONE` ·
  베이 80 · 기둥 `DEMO-COL-7`)이다.
- 사람 · 글은 합성이다.
"""

from __future__ import annotations

import asyncio
import json
import sys
import threading
import time
import uuid
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Final

import pytest
from asgi_driver import AsgiResponse, _http, http
from grade_support import GRADE_ACCOUNTS
from improve_fakes import jpeg_bytes, png_head
from improve_shapes import improve_shapes
from test_improve_plan import BAY, ZONE, _served_data_dir, drawn  # noqa: F401
from web_sso_support import api_headers, plugged, session_cookie, start_operational, write_www

from capa_simulation import settings
from capa_simulation.api import app as api_app
from capa_simulation.api import audit_hooks, host, improve_gate, improve_plan, write_gate
from capa_simulation.audit import recorder
from capa_simulation.auth import grades, names, runtime
from capa_simulation.io import improve_store, object_storage, s3_small
from capa_simulation.services.fab_layout import FLOOR_KEYS, floor_param

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from s3_mock_store import MockStore, start_mock  # noqa: E402

API: Final = "/api/v1"
VIEWER: Final = GRADE_ACCOUNTS[grades.VIEWER]
EDITOR: Final = GRADE_ACCOUNTS[grades.EDITOR]
MANAGER: Final = GRADE_ACCOUNTS[grades.MANAGER]
MANAGED: Final = {object_storage.MODE_ENV: object_storage.MODE_MANAGED}
VIEW: Final = jpeg_bytes(1600, 900)
THUMB: Final = jpeg_bytes(400, 225)
# conftest · 도우미가 바꾸기 전의 진짜 S3 부르기.
REAL_GET, REAL_PUT, REAL_HEAD, REAL_DELETE = (
    s3_small.get_object,
    s3_small.put_object,
    s3_small.head_meta,
    s3_small.delete_object,
)
mock_endpoint: dict[int, str] = {}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    # 창구 시험은 저장소 씨앗에 기대지 않는다 — 빈 씨앗(첫 판 없음)에서 센다.
    empty_seed = tmp_path / "empty-seed.json"
    empty_seed.write_text('{"format": 1, "items": []}', encoding="utf-8")
    monkeypatch.setattr(improve_store, "SEED_PATH", empty_seed)
    monkeypatch.delenv(improve_store.SWITCH_ENV, raising=False)
    monkeypatch.delenv(object_storage.MODE_ENV, raising=False)
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", settings.EQUIPMENT_DUCKDB_PATH)
    monkeypatch.setattr(settings, "DUCKDB_PATH", settings.DUCKDB_PATH)
    improve_store.reset()
    write_gate.BOOK.clear()
    yield
    improve_store.reset()
    write_gate.BOOK.clear()
    recorder.reset()


@pytest.fixture
def mock() -> Iterator[MockStore]:
    store = MockStore()
    server, endpoint = start_mock(store)
    mock_endpoint[id(store)] = endpoint
    yield store
    del mock_endpoint[id(store)]
    server.shutdown()
    server.server_close()


def _s3(store: MockStore) -> dict[str, str]:
    return {
        names.ENV_S3_ACCESS_KEY: store.access_key,
        names.ENV_S3_SECRET_KEY: store.secret_key,
        names.ENV_S3_ENDPOINT: mock_endpoint[id(store)],
        names.ENV_S3_BUCKET: store.bucket,
        names.ENV_S3_REGION: store.region,
    }


class Meter:
    """개선 객체 S3 부름의 동시 수 — 가장 많이 겹친 수(`peak`)와 부름마다 늦춤(`delay`)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.now = 0
        self.peak = 0
        self.calls = 0
        self.delay = 0.0

    def __enter__(self) -> None:
        with self.lock:
            self.now += 1
            self.calls += 1
            self.peak = max(self.peak, self.now)
        if self.delay:
            time.sleep(self.delay)

    def __exit__(self, *_exc: object) -> None:
        with self.lock:
            self.now -= 1


class Server:
    """통합인증 켜진 새 서버 하나 — 사람마다의 쿠키로 창구를 부른다."""

    def __init__(self, app: Any, cfg: Any, store: MockStore, meter: Meter, floor: str) -> None:
        self.app = app
        self.cfg = cfg
        self.store = store
        self.meter = meter
        self.floor = floor

    def headers(self, loginid: str | None, **more: str | None) -> dict[str, str]:
        cookie = None if loginid is None else session_cookie(self.cfg, loginid)
        return api_headers(cookie, **more)

    def call(
        self,
        method: str,
        path: str,
        loginid: str | None,
        body: object = None,
        *,
        raw: bytes | None = None,
        **more: str | None,
    ) -> AsgiResponse:
        payload = raw if raw is not None else b"" if body is None else json.dumps(body).encode()
        return http(
            self.app, method, API + path, headers=self.headers(loginid, **more), body=payload
        )

    def improve_requests(self) -> list[tuple[str, str]]:
        with self.store.lock:
            return [item for item in self.store.requests if "/improve/" in item[1]]

    def create(self, loginid: str = VIEWER, **changes: Any) -> dict[str, Any]:
        answer = self.call("POST", "/improve/cards", loginid, card_body(self.floor, **changes))
        assert answer.status == 200, answer.text
        card = data(answer)["card"]
        assert isinstance(card, dict)
        return card

    def upload(
        self,
        no: int,
        side: str = "before",
        loginid: str = VIEWER,
        *,
        view: bytes = VIEW,
        thumb: bytes = THUMB,
        **more: str | None,
    ) -> AsgiResponse:
        heads: dict[str, str | None] = {
            "content_type": "application/octet-stream",
            "x_capa_split": str(len(view)),
        }
        heads.update(more)
        return self.call(
            "POST", f"/improve/cards/{no}/photos?side={side}", loginid, raw=view + thumb, **heads
        )


def _route(meter: Meter, real: Any, fake: Any) -> Any:
    def routed(target: Any, key: str, *args: Any, **more: Any) -> Any:
        if not key.startswith(improve_store.PREFIX):
            return fake(target, key, *args, **more)
        with meter:
            return real(target, key, *args, **more)

    return routed


def _serve(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    store: MockStore,
    overrides: dict[str, str],
    floor: str,
) -> Server:
    app = plugged(host.create_host(write_www(tmp_path / "www")))
    api_app.remember_data_dir(tmp_path)
    cfg = start_operational(monkeypatch, {**_s3(store), **overrides})
    meter = Meter()
    for name, real in (
        ("get_object", REAL_GET),
        ("put_object", REAL_PUT),
        ("head_meta", REAL_HEAD),
        ("delete_object", REAL_DELETE),
    ):
        monkeypatch.setattr(s3_small, name, _route(meter, real, getattr(s3_small, name)))
    return Server(app, cfg, store, meter, floor)


@pytest.fixture
def world(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    mock: MockStore,
    drawn: tuple[Path, tuple[str, str]],  # noqa: F811
) -> Server:
    return _serve(monkeypatch, tmp_path, mock, MANAGED, floor_param(drawn[1]))


def card_body(where: str, **changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "floor": where,
        "x": ZONE[0] + 3.0,
        "y": ZONE[1] + 3.0,
        "title": "DEMO 개선 제목",
        "text": "DEMO 개선 글",
        "cat": None,
        "before": (date.today() - timedelta(days=3)).isoformat(),
    }
    body.update(changes)
    return body


def envelope(answer: AsgiResponse) -> dict[str, Any]:
    parsed = json.loads(answer.text)
    assert isinstance(parsed, dict)
    return parsed


def data(answer: AsgiResponse) -> dict[str, Any]:
    found = envelope(answer)["data"]
    assert isinstance(found, dict), answer.text
    return found


def refused(answer: AsgiResponse) -> tuple[int, str]:
    return answer.status, str(envelope(answer).get("error"))


def refusal(answer: AsgiResponse) -> tuple[str, str | None]:
    assert answer.status == 200, answer.text
    body = data(answer)
    return body["refusal"]["code"], body["beside"]["field"]


def header(answer: AsgiResponse, name: str) -> str | None:
    return next((value for key, value in answer.headers if key == name), None)


# --- 쓰기 · 주인 ---------------------------------------------------------------------------
def test_a_viewer_writes_a_card_and_reads_it_back(world: Server) -> None:
    answer = world.call("POST", "/improve/cards", VIEWER, card_body(world.floor))
    assert answer.status == 200, answer.text
    body = data(answer)
    card = body["card"]
    assert body["beside"] is None and body["replayed"] is False and body["ver"] >= 1
    assert [notice["code"] for notice in body["notices"]] == ["IM-05"]
    assert (card["no"], card["rev"], card["floor"], card["mine"]) == (1, 1, world.floor, True)
    assert card["around"]["zones"] == ["DEMO-ZONE"] and card["around"]["bays"] == ["B80"]
    assert card["around"]["columns"] == ["DEMO-COL-7"]
    assert card["around_day"] == date.today().isoformat()
    assert card["canvas"] == {"w": 400.0, "h": 300.0}
    assert card["can"] == {
        "edit": True,
        "hide": True,
        "restore": False,
        "purge": False,
        "photo": True,
        "restore_photo": False,
    }
    assert card["removed"] == [] and card["hidden"] is None and card["after"] is None
    read = world.call("GET", "/improve/cards/1", EDITOR)
    assert read.status == 200, read.text
    seen = data(read)
    assert seen["card"]["title"] == "DEMO 개선 제목" and seen["card"]["mine"] is False
    assert seen["card"]["can"]["edit"] is False
    assert refused(world.call("GET", "/improve/cards/9", VIEWER)) == (404, "gone")


def test_only_the_owner_edits_and_others_need_the_manager(world: Server) -> None:
    world.create()
    before = len(world.improve_requests())
    other = world.call("PATCH", "/improve/cards/1", EDITOR, {"rev": 1, "text": "남"})
    assert refused(other) == (403, "grade")
    # 메모리 요약만으로 끊었다 — 본문 · S3 를 보지 않는다.
    assert len(world.improve_requests()) == before
    mine = world.call("PATCH", "/improve/cards/1", VIEWER, {"rev": 1, "text": "DEMO 고침"})
    assert mine.status == 200, mine.text
    assert data(mine)["card"]["rev"] == 2
    assert [notice["full"] for notice in data(mine)["notices"]] == ["고쳤습니다"]
    stale = world.call("PATCH", "/improve/cards/1", VIEWER, {"rev": 1, "text": "늦음"})
    assert refused(stale) == (409, "conflict")
    managed = world.call("PATCH", "/improve/cards/1", MANAGER, {"rev": 2, "cat": None})
    assert managed.status == 200, managed.text
    assert data(managed)["card"]["rev"] == 3
    assert refused(world.call("POST", "/improve/cards/1/hide", EDITOR, {})) == (403, "grade")


def test_hidden_cards_are_gone_except_for_managers(world: Server) -> None:
    world.create()
    hidden = world.call("POST", "/improve/cards/1/hide", VIEWER, {})
    assert hidden.status == 200, hidden.text
    assert data(hidden)["card"]["hidden"] is not None
    for method, path, body in (
        ("GET", "/improve/cards/1", None),
        ("PATCH", "/improve/cards/1", {"rev": 2, "text": "x"}),
        ("POST", "/improve/cards/1/hide", {}),
    ):
        assert refused(world.call(method, path, VIEWER, body)) == (404, "gone"), path
    seen = world.call("GET", "/improve/cards/1", MANAGER)
    assert seen.status == 200 and data(seen)["card"]["can"]["restore"] is True
    edit = world.call("PATCH", "/improve/cards/1", MANAGER, {"rev": 2, "text": "x"})
    assert refusal(edit) == ("card_hidden", None)
    again = world.call("POST", "/improve/cards/1/hide", MANAGER, {})
    assert again.status == 200 and data(again)["card"]["rev"] == 2
    back = world.call("POST", "/improve/cards/1/restore", MANAGER)
    assert back.status == 200 and data(back)["card"]["hidden"] is None
    assert [notice["full"] for notice in data(back)["notices"]] == ["되살렸습니다"]
    assert world.call("PATCH", "/improve/cards/1", VIEWER, {"rev": 3, "text": "y"}).status == 200


def test_the_same_key_twice_makes_one_card(world: Server) -> None:
    key = f"demo-{uuid.uuid4().hex}"
    first = world.call(
        "POST", "/improve/cards", VIEWER, card_body(world.floor), idempotency_key=key
    )
    second = world.call(
        "POST", "/improve/cards", VIEWER, card_body(world.floor), idempotency_key=key
    )
    assert first.status == second.status == 200
    assert data(first)["card"]["no"] == data(second)["card"]["no"] == 1
    assert (data(first)["replayed"], data(second)["replayed"]) == (False, True)
    puts = [path for method, path in world.improve_requests() if method == "PUT"]
    assert sum("/improve/cards/1/r" in path for path in puts) == 1
    index = json.loads(world.store.objects[improve_store.INDEX_KEY])
    assert len(index["rows"]) == 1


def test_a_write_that_landed_stays_ok_when_the_index_put_fails(world: Server) -> None:
    """카드 판이 들어간 뒤 같은 쓰기의 요약 쓰기가 저장소 안 됨(5xx)으로 실패해 물러남이 걸려도
    답은 200 이고 감사는 ok 한 줄이며, 같은 열쇠로 다시 보내면 장부가 답을 되풀이한다(카드 · 사진이
    겹쳐 서지 않는다)."""
    recorder.start(env="cdep", version="202612180000", inst="demo-inst")
    world.create()
    world.store.force_on("PUT", improve_store.INDEX_KEY, status=503, code="SlowDown", times=9)
    key = f"demo-{uuid.uuid4().hex}"
    first = world.call(
        "POST", "/improve/cards", VIEWER, card_body(world.floor), idempotency_key=key
    )
    assert first.status == 200, first.text
    assert data(first)["card"]["no"] == 2 and data(first)["replayed"] is False
    store = improve_store.current()
    assert store is not None and store.paused_for() > 0
    again = world.call(
        "POST", "/improve/cards", VIEWER, card_body(world.floor), idempotency_key=key
    )
    assert again.status == 200, again.text
    assert data(again)["card"]["no"] == 2 and data(again)["replayed"] is True
    puts = [path for method, path in world.improve_requests() if method == "PUT"]
    assert sum("/improve/cards/2/r" in path for path in puts) == 1
    assert not any("/improve/cards/3/" in path for path in puts)
    lines = [line for line in recorder.take_pending() if line["ev"] == "data_improve_card"]
    assert [line["det"]["result"] for line in lines] == ["ok", "ok"]


def test_a_photo_that_landed_stays_ok_when_the_index_put_fails(world: Server) -> None:
    recorder.start(env="cdep", version="202612180000", inst="demo-inst")
    world.create()
    world.store.force_on("PUT", improve_store.INDEX_KEY, status=503, code="SlowDown", times=9)
    key = f"demo-{uuid.uuid4().hex}"
    first = world.upload(1, idempotency_key=key)
    assert first.status == 200, first.text
    assert len(data(first)["card"]["photos"]["before"]) == 1
    again = world.upload(1, idempotency_key=key)
    assert again.status == 200, again.text
    assert data(again)["replayed"] is True
    assert len(data(again)["card"]["photos"]["before"]) == 1
    photos = {improve_store.photo_key(1, 1, "v"), improve_store.photo_key(1, 1, "t")}
    assert {key for key in world.store.objects if "/photos/1/" in key} == photos
    lines = [line for line in recorder.take_pending() if line["ev"] == "data_improve_photo"]
    assert [line["det"]["result"] for line in lines] == ["ok"]


def test_bad_bodies_are_422_and_off_plan_is_beside_the_floor(world: Server) -> None:
    for change in (
        {"title": "   "},
        {"title": "가" * 81},
        {"text": "가" * 2001},
        {"x": 401},
        {"y": -1},
        {"x": True},
        {"before": "2026/12/01"},
        {"asof": "어제"},
        {"floor": "Z9-9F"},
        {"cat": "1"},
    ):
        answer = world.call("POST", "/improve/cards", VIEWER, card_body(world.floor, **change))
        assert refused(answer) == (422, "bad_body"), change
    no_canvas = floor_param(next(key for key in FLOOR_KEYS if floor_param(key) != world.floor))
    off = world.call("POST", "/improve/cards", VIEWER, card_body(no_canvas))
    assert refusal(off) == ("off_plan", "floor")
    assert [notice["code"] for notice in data(off)["notices"]] == ["FL-04"]
    assert world.improve_requests() == []


# --- 날짜 ----------------------------------------------------------------------------------
def test_dates_are_refused_beside_the_field(world: Server) -> None:
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    future = world.call("POST", "/improve/cards", VIEWER, card_body(world.floor, before=tomorrow))
    assert refusal(future) == ("before_future", "before")
    assert [notice["code"] for notice in data(future)["notices"]] == ["IM-04"]
    missing = world.call("POST", "/improve/cards", VIEWER, card_body(world.floor, before=None))
    assert refusal(missing) == ("before_missing", "before")
    card = world.create()
    today = date.today().isoformat()
    early = (date.today() - timedelta(days=9)).isoformat()
    no_photo = world.call("PATCH", "/improve/cards/1", VIEWER, {"rev": 1, "after": today})
    assert refusal(no_photo) == ("after_no_photo", "after")
    added = world.upload(card["no"], "after")
    assert added.status == 200, added.text
    rev = data(added)["card"]["rev"]
    backwards = world.call("PATCH", "/improve/cards/1", VIEWER, {"rev": rev, "after": early})
    assert refusal(backwards) == ("after_early", "after")
    fine = world.call("PATCH", "/improve/cards/1", VIEWER, {"rev": rev, "after": today})
    assert fine.status == 200 and data(fine)["card"]["after"] == today


# --- 잠금 · 기동 ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("case", "expected"),
    [
        ("switch_off", (404, improve_gate.OFF)),
        ("switch_read", (403, improve_gate.READ_ONLY)),
        ("place_local", (404, improve_gate.OFF)),
        ("place_unset", (503, improve_gate.UNSET)),
    ],
)
def test_writes_are_locked_without_s3(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    mock: MockStore,
    drawn: tuple[Path, tuple[str, str]],  # noqa: F811
    case: str,
    expected: tuple[int, str],
) -> None:
    overrides = (
        {object_storage.MODE_ENV: object_storage.MODE_LOCAL} if case == "place_local" else MANAGED
    )
    world = _serve(monkeypatch, tmp_path, mock, overrides, floor_param(drawn[1]))
    if case == "switch_off":
        monkeypatch.setenv(improve_store.SWITCH_ENV, "off")
    if case == "switch_read":
        monkeypatch.setenv(improve_store.SWITCH_ENV, "read")
    if case == "place_unset":

        def broken() -> Any:
            raise object_storage.StorageSettingsError("DEMO 자리 없음", label="DEMO")

        monkeypatch.setattr(object_storage, "load_settings", broken)
    for method, path, body in (
        ("POST", "/improve/cards", card_body(world.floor)),
        ("PATCH", "/improve/cards/1", {"rev": 1}),
        ("POST", "/improve/cards/1/hide", {}),
        ("DELETE", "/improve/cards/1/photos/1", None),
        ("PUT", "/improve/categories", {"rev": 0, "items": []}),
    ):
        answer = world.call(method, path, MANAGER, body)
        assert refused(answer) == expected, (case, path)
    upload = world.upload(1, loginid=MANAGER)
    assert refused(upload) == expected
    assert world.improve_requests() == [] and world.meter.calls == 0


def test_the_sso_off_server_refuses_writes_without_s3(
    tmp_path: Path,
    mock: MockStore,
    drawn: tuple[Path, tuple[str, str]],  # noqa: F811
) -> None:
    """통합인증을 켜지 않은 서버(앞 시험의 기동 상태를 걷음) — 신원이 없어 401, S3 0."""
    runtime.reset()
    app = host.create_host(write_www(tmp_path / "www"))
    api_app.remember_data_dir(tmp_path)
    answer = http(
        app,
        "POST",
        f"{API}/improve/cards",
        headers=api_headers(),
        body=json.dumps(card_body(floor_param(drawn[1]))).encode(),
    )
    assert refused(answer) == (401, improve_gate.LOGIN)
    assert mock.requests == []


def test_boot_and_reads_of_other_screens_do_not_touch_the_store(world: Server) -> None:
    assert world.call("GET", "/me", VIEWER).status == 200
    assert improve_store.current() is None
    assert world.improve_requests() == []


# --- 본문 · 칸 -----------------------------------------------------------------------------
def test_a_body_over_the_cap_is_413(world: Server) -> None:
    big = b"{" + b" " * improve_gate.BODY_MAX_BYTES + b"}"
    assert refused(world.call("POST", "/improve/cards", VIEWER, raw=big)) == (413, "too_large")
    streamed = http(
        world.app,
        "POST",
        f"{API}/improve/cards",
        headers=world.headers(VIEWER),
        chunks=[b"{", b" " * improve_gate.BODY_MAX_BYTES, b"}"],
    )
    assert refused(streamed) == (413, "too_large")
    assert world.improve_requests() == []


def test_a_full_gate_answers_503(world: Server, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(improve_gate, "WRITE_WAIT", 0.05)
    entered = threading.Event()
    release = threading.Event()
    real_plan = improve_plan.floor_plan

    def slow_plan(floor: str, day: date | None) -> Any:
        entered.set()
        release.wait(10)
        return real_plan(floor, day)

    monkeypatch.setattr(improve_plan, "floor_plan", slow_plan)
    body = json.dumps(card_body(world.floor)).encode()

    async def scene() -> tuple[AsgiResponse, AsgiResponse]:
        first = asyncio.ensure_future(
            _http(world.app, "POST", f"{API}/improve/cards", world.headers(VIEWER), [body])
        )
        while not entered.is_set():
            await asyncio.sleep(0.01)
        second = await _http(
            world.app, "POST", f"{API}/improve/cards", world.headers(EDITOR), [body]
        )
        release.set()
        return await first, second

    first, second = asyncio.run(scene())
    assert first.status == 200, first.text
    assert refused(second) == (503, improve_gate.BUSY)
    assert header(second, "retry-after") == str(improve_gate.BUSY_RETRY_SECONDS)


async def _held_body(
    app: Any, target: str, headers: dict[str, str], parts: tuple[bytes, bytes], go: asyncio.Event
) -> AsgiResponse:
    """본문 앞 조각을 보낸 뒤 `go` 까지 뒤 조각을 늦추는 요청 하나(느리게 흘리는 손님)."""
    from asgi_driver import _scope_headers, _split_target

    raw_path, query = _split_target(target)
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": raw_path,
        "raw_path": raw_path.encode("ascii"),
        "query_string": query.encode("ascii"),
        "root_path": "",
        "headers": _scope_headers(headers),
        "client": ("127.0.0.1", 50001),
        "server": ("127.0.0.1", 8581),
    }
    pending = [
        {"type": "http.request", "body": parts[0], "more_body": True},
        {"type": "http.request", "body": parts[1], "more_body": False},
    ]

    async def receive() -> dict[str, Any]:
        if len(pending) == 1:
            await go.wait()
        return pending.pop(0) if pending else {"type": "http.disconnect"}

    sent: list[dict[str, Any]] = []

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    await asyncio.wait_for(app(scope, receive, send), timeout=30)
    start = next(message for message in sent if message["type"] == "http.response.start")
    answer = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    pairs = tuple(
        (bytes(key).decode("latin-1").lower(), bytes(value).decode("latin-1"))
        for key, value in start.get("headers", [])
    )
    return AsgiResponse(status=int(start["status"]), headers=pairs, body=answer)


def test_a_slowly_streamed_body_does_not_hold_the_write_gate(
    world: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    """본문을 느리게 흘리는 요청이 있어도 다른 쓰기는 칸을 얻는다 — 본문은 칸 밖에서 다 읽는다."""
    monkeypatch.setattr(improve_gate, "WRITE_WAIT", 0.05)
    body = json.dumps(card_body(world.floor)).encode()

    async def scene() -> tuple[AsgiResponse, AsgiResponse]:
        go = asyncio.Event()
        slow = asyncio.ensure_future(
            _held_body(
                world.app,
                f"{API}/improve/cards",
                world.headers(VIEWER),
                (body[:10], body[10:]),
                go,
            )
        )
        await asyncio.sleep(0.05)
        other = await _http(
            world.app, "POST", f"{API}/improve/cards", world.headers(EDITOR), [body]
        )
        go.set()
        return await slow, other

    slow, other = asyncio.run(scene())
    assert other.status == 200, other.text
    assert slow.status == 200, slow.text
    assert {data(slow)["card"]["no"], data(other)["card"]["no"]} == {1, 2}


def test_a_slow_store_holds_at_most_five_slots(world: Server) -> None:
    """읽기 2 · 사진 2 · 쓰기 1 칸 — 칸을 넓히면 같은 장면이 5 를 넘는다(잰 값 9)."""
    card = world.create()
    assert world.upload(card["no"]).status == 200
    world.meter.delay = 0.05
    world.meter.peak = 0
    reads = [("GET", "/improve/cards/1", b"")] * 8
    photos = [("GET", "/improve/photos/1/1.t.jpg", b"")] * 8
    edits = [("PATCH", "/improve/cards/1", b'{"rev": 2, "text": "DEMO"}')] * 4

    async def scene() -> list[AsgiResponse]:
        return list(
            await asyncio.gather(
                *(
                    _http(world.app, method, API + path, world.headers(VIEWER), [raw])
                    for method, path, raw in (*reads, *photos, *edits)
                )
            )
        )

    answers = asyncio.run(scene())
    assert {answer.status for answer in answers} <= {200, 409}
    assert 1 <= world.meter.peak <= 5


# --- 사진 ----------------------------------------------------------------------------------
def test_photos_upload_and_serve_with_their_headers(world: Server) -> None:
    card = world.create()
    added = world.upload(card["no"])
    assert added.status == 200, added.text
    photos = data(added)["card"]["photos"]["before"]
    assert photos == [
        {
            "pid": 1,
            "view": "/improve/photos/1/1.v.jpg",
            "thumb": "/improve/photos/1/1.t.jpg",
        }
    ]
    view = world.call("GET", "/improve/photos/1/1.v.jpg", EDITOR)
    assert view.status == 200 and view.body == VIEW
    assert header(view, "content-type") == "image/jpeg"
    caches = [value for key, value in view.headers if key == "cache-control"]
    assert caches == ["private, no-cache"]
    assert header(view, "etag") == '"1-1-v"'
    assert header(view, "x-content-type-options") == "nosniff"
    assert header(view, "content-security-policy") == "sandbox; default-src 'none'"
    assert world.call("GET", "/improve/photos/1/1.t.jpg", EDITOR).body == THUMB
    assert world.call("GET", "/improve/photos/1/1.v.jpg", None).status == 401
    for path in ("/improve/photos/1/7.v.jpg", "/improve/photos/1/1.x.jpg"):
        missing = world.call("GET", path, VIEWER)
        assert refused(missing) == (404, "gone")
        assert header(missing, "cache-control") != "private, no-cache"
        assert header(missing, "etag") is None
    removed = world.call("DELETE", "/improve/cards/1/photos/1", VIEWER)
    assert removed.status == 200 and data(removed)["card"]["photos"]["before"] == []
    assert data(removed)["card"]["removed"] == []
    assert refused(world.call("GET", "/improve/photos/1/1.v.jpg", VIEWER)) == (404, "gone")
    assert world.call("GET", "/improve/photos/1/1.v.jpg", MANAGER).status == 200
    shown = data(world.call("GET", "/improve/cards/1", MANAGER))["card"]
    assert [item["pid"] for item in shown["removed"]] == [1]
    assert shown["can"]["restore_photo"] is True
    assert refused(world.call("POST", "/improve/cards/1/photos/1/restore", VIEWER)) == (
        403,
        "grade",
    )
    back = world.call("POST", "/improve/cards/1/photos/1/restore", MANAGER)
    assert back.status == 200 and data(back)["card"]["photos"]["before"][0]["pid"] == 1


def test_a_matching_tag_gets_304_only_after_the_photo_is_judged(
    world: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    """꼬리표가 맞으면 304(사진 바이트 읽기 0) — 판정은 그 앞이라 없는 사진 · 낮은 등급의 숨긴 카드
    사진은 꼬리표가 맞아도 404 다."""
    world.create()
    assert world.upload(1).status == 200
    read: list[tuple[int, int, str]] = []
    store = improve_gate.the_store()
    real = store.read_photo

    def counted(no: int, pid: int, size: improve_store.Size) -> bytes:
        read.append((no, pid, size))
        return real(no, pid, size)

    monkeypatch.setattr(store, "read_photo", counted)
    first = world.call("GET", "/improve/photos/1/1.t.jpg", VIEWER)
    tag = header(first, "etag")
    assert (first.status, tag, read) == (200, '"1-1-t"', [(1, 1, "t")])
    for asked in (tag, f"W/{tag}", f'"9-9-v", {tag}', "*"):
        again = world.call("GET", "/improve/photos/1/1.t.jpg", EDITOR, if_none_match=asked)
        assert (again.status, again.body) == (304, b""), asked
        assert (
            header(again, "etag") == tag and header(again, "cache-control") == "private, no-cache"
        )
    assert read == [(1, 1, "t")]
    other = world.call("GET", "/improve/photos/1/1.v.jpg", VIEWER, if_none_match=tag)
    assert other.status == 200 and other.body == VIEW and header(other, "etag") == '"1-1-v"'
    gone = world.call("GET", "/improve/photos/1/7.t.jpg", VIEWER, if_none_match='"1-7-t"')
    assert refused(gone) == (404, "gone")
    assert world.call("GET", "/improve/photos/1/1.t.jpg", None, if_none_match=tag).status == 401

    assert world.call("POST", "/improve/cards/1/hide", VIEWER, {}).status == 200
    read.clear()
    for loginid in (VIEWER, EDITOR):
        hidden = world.call("GET", "/improve/photos/1/1.t.jpg", loginid, if_none_match=tag)
        assert refused(hidden) == (404, "gone"), loginid
    assert read == []


def test_photos_only_managers_receive_are_not_stored(world: Server) -> None:
    """숨긴 카드 · 뺀 사진(관리자만 받는 것)은 `no-store` 에 꼬리표가 없고, 꼬리표가 맞아도
    바이트다."""
    world.create()
    assert world.upload(1).status == 200
    assert world.upload(1).status == 200
    assert world.call("DELETE", "/improve/cards/1/photos/1", VIEWER).status == 200
    removed = world.call("GET", "/improve/photos/1/1.v.jpg", MANAGER, if_none_match='"1-1-v"')
    assert (removed.status, removed.body) == (200, VIEW)
    assert header(removed, "cache-control") == "no-store" and header(removed, "etag") is None
    kept = world.call("GET", "/improve/photos/1/2.v.jpg", MANAGER)
    assert header(kept, "cache-control") == "private, no-cache" and header(kept, "etag")
    assert world.call("POST", "/improve/cards/1/hide", VIEWER, {}).status == 200
    hidden = world.call("GET", "/improve/photos/1/2.v.jpg", MANAGER, if_none_match='"1-2-v"')
    assert (hidden.status, hidden.body) == (200, VIEW)
    assert header(hidden, "cache-control") == "no-store" and header(hidden, "etag") is None


def test_photo_uploads_check_side_split_and_jpeg(world: Server) -> None:
    world.create()
    assert refused(world.upload(1, "middle")) == (422, "bad_query")
    for split in ("0", str(len(VIEW + THUMB)), "a"):
        assert refused(world.upload(1, x_capa_split=split)) == (422, "bad_body"), split
    over = world.call(
        "POST",
        "/improve/cards/1/photos?side=before",
        VIEWER,
        raw=b"\xff" * (improve_gate.UPLOAD_MAX_BYTES + 1),
        x_capa_split="10",
    )
    assert refused(over) == (413, "too_large")
    not_jpeg = world.upload(1, view=png_head() + b"\x00" * 64)
    assert refusal(not_jpeg) == ("not_jpeg", "photo")
    assert [notice["code"] for notice in data(not_jpeg)["notices"]] == ["IM-02"]
    assert refused(world.upload(1, loginid=EDITOR)) == (403, "grade")
    assert refused(world.upload(9)) == (404, "gone")


# --- 영구 지우기 ---------------------------------------------------------------------------
def test_purge_previews_then_needs_the_seen_revision(world: Server) -> None:
    world.create()
    assert refusal(world.call("GET", "/improve/cards/1/purge_preview", MANAGER)) == (
        "not_hidden",
        None,
    )
    assert world.call("POST", "/improve/cards/1/hide", VIEWER, {}).status == 200
    assert refused(world.call("GET", "/improve/cards/1/purge_preview", VIEWER)) == (
        403,
        "grade",
    )
    preview = world.call("GET", "/improve/cards/1/purge_preview", MANAGER)
    assert preview.status == 200, preview.text
    shown = data(preview)
    assert (shown["no"], shown["rev"], shown["photos"]) == (1, 2, 0)
    assert shown["objects"] >= 2 and shown["line"].startswith("카드 1을 영구히 지웁니다 — ")
    assert refused(world.call("DELETE", "/improve/cards/1", MANAGER)) == (422, "bad_query")
    assert refused(world.call("DELETE", "/improve/cards/1", VIEWER)) == (403, "grade")
    assert refused(world.call("DELETE", "/improve/cards/1?rev=1", MANAGER)) == (409, "conflict")
    gone = world.call("DELETE", "/improve/cards/1?rev=2", MANAGER)
    assert gone.status == 200, gone.text
    body = data(gone)
    assert (body["no"], body["objects"]) == (1, shown["objects"])
    assert [notice["full"] for notice in body["notices"]] == ["카드 1을 영구히 지웠습니다"]
    assert refused(world.call("GET", "/improve/cards/1", MANAGER)) == (404, "gone")


# --- 분류 · 감사 ---------------------------------------------------------------------------
def test_categories_keep_old_ids_and_audit_lines_carry_no_words(world: Server) -> None:
    recorder.start(env="cdep", version="202612180000", inst="demo-inst")
    first = world.call("GET", "/improve/categories", VIEWER)
    assert first.status == 200, first.text
    book = data(first)
    assert book["items"] == [] and book["can"] == {"edit": False}
    assert data(world.call("GET", "/improve/categories", MANAGER))["can"] == {"edit": True}
    item = {"id": None, "name": "DEMO 안전 분류", "letter": "S", "retired": False}
    wrong = world.call("PUT", "/improve/categories", VIEWER, {"rev": book["rev"], "items": [item]})
    assert refused(wrong) == (403, "grade")
    saved = world.call("PUT", "/improve/categories", MANAGER, {"rev": book["rev"], "items": [item]})
    assert saved.status == 200, saved.text
    made = data(saved)["categories"]
    assert [(row["id"], row["name"], row["letter"]) for row in made["items"]] == [
        (1, "DEMO 안전 분류", "S")
    ]
    dropped = world.call("PUT", "/improve/categories", MANAGER, {"rev": made["rev"], "items": []})
    assert refused(dropped) == (422, "bad_body")
    world.create(cat=1, title="DEMO 비밀 제목", text="DEMO 비밀 글")
    lines = [line for line in recorder.take_pending() if line["ev"].startswith("data_improve_")]
    events = [line["ev"] for line in lines]
    # 씨앗이 빈 목록이면 첫 판을 쓰지 않는다 — 줄은 저장 하나 · 카드 하나(등급 · 꼴 거절은 없음).
    assert events == ["data_improve_categories", "data_improve_card"]
    assert [line["det"] for line in lines] == [
        {"result": "ok", "bytes": lines[0]["det"]["bytes"]},
        {"act": "create", "result": "ok", "bytes": lines[1]["det"]["bytes"]},
    ]
    flat = json.dumps(lines, ensure_ascii=False)
    for word in ("DEMO 안전 분류", "DEMO 비밀 제목", "DEMO 비밀 글"):
        assert word not in flat


# --- 답 꼴 --------------------------------------------------------------------------------
def test_every_answer_matches_the_types_file(world: Server) -> None:
    """창구 답(카드 · 쓰기 · 업무 거절 · 분류 · 영구 지우기 미리 보기 · 그때 이름)이
    `frontend/src/improve/types.ts` 의 타입과 열쇠가 맞는다."""
    shapes = improve_shapes()

    def check(answer: AsgiResponse, name: str) -> dict[str, Any]:
        assert answer.status == 200, answer.text
        body = data(answer)
        shapes.check(body, name, f"{name} {answer.text[:80]}")
        return body

    made = check(
        world.call("POST", "/improve/cards", VIEWER, card_body(world.floor)), "ImproveWriteResult"
    )
    assert {"card", "ver", "notices", "beside", "replayed"} <= set(made)
    check(world.upload(1), "ImproveWriteResult")
    check(world.upload(1, "after"), "ImproveWriteResult")
    check(world.call("DELETE", "/improve/cards/1/photos/1", VIEWER), "ImproveWriteResult")
    read = check(world.call("GET", "/improve/cards/1", MANAGER), "ImproveCardAnswer")
    assert read["card"]["removed"] and read["card"]["photos"]["after"] and read["ver"] is not None
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    future = world.call("POST", "/improve/cards", VIEWER, card_body(world.floor, before=tomorrow))
    assert check(future, "ImproveWriteResult")["refusal"]["code"] == "before_future"
    book = check(world.call("GET", "/improve/categories", MANAGER), "ImproveCategoriesAnswer")
    item = {"id": None, "name": "DEMO 분류", "letter": "D", "retired": False}
    saved = world.call("PUT", "/improve/categories", MANAGER, {"rev": book["rev"], "items": [item]})
    assert check(saved, "ImproveWriteResult")["categories"]["items"]
    check(world.call("POST", "/improve/cards/1/hide", VIEWER, {}), "ImproveWriteResult")
    preview = check(
        world.call("GET", "/improve/cards/1/purge_preview", MANAGER), "ImprovePurgePreview"
    )
    gone = world.call("DELETE", f"/improve/cards/1?rev={preview['rev']}", MANAGER)
    assert {"no", "objects"} <= set(check(gone, "ImproveWriteResult"))
    x, y = BAY[0] + 1.0, BAY[1] + 1.0
    around = world.call("GET", f"/improve/around?floor={world.floor}&x={x}&y={y}", VIEWER)
    check(around, "ImproveAroundAnswer")


# --- 열기(「구현 중」 걷음) -------------------------------------------------------------------
# (방법, 경로, 본문, 관리자 몫) — 관리자 몫은 열람에게 등급 벽 `grade`, 나머지는 열람에게 열린다.
ALL_ROUTES: Final[tuple[tuple[str, str, object, bool], ...]] = (
    ("GET", "/improve/cards/1", None, False),
    ("POST", "/improve/cards", {}, False),
    ("PATCH", "/improve/cards/1", {}, False),
    ("POST", "/improve/cards/1/restore", {}, True),
    ("GET", "/improve/cards/1/purge_preview", None, True),
    ("DELETE", "/improve/cards/1?rev=1", None, True),
    ("POST", "/improve/cards/1/photos?side=before", {}, False),
    ("DELETE", "/improve/cards/1/photos/1", None, False),
    ("POST", "/improve/cards/1/photos/1/restore", {}, True),
    ("GET", "/improve/photos/1/1.v.jpg", None, False),
    ("GET", "/improve/categories", None, False),
    ("PUT", "/improve/categories", {}, True),
    ("GET", "/improve/around?floor=C1-1F&x=1&y=1", None, False),
    ("POST", "/improve/cards/1/hide", {}, False),
)


def test_every_route_is_open_to_a_viewer_but_the_manager_walls(world: Server) -> None:
    """모두에게 연 판 — 열람 쿠키로 열람 몫 경로는 등급 · 멈춤 거절 없이 닿고(본문 꼴 · 없음 거절은
    그 경로의 답), 관리자 몫만 403 `grade` 다. 「구현 중」 멈춤 낱말은 어디에도 없다."""
    world.create()
    assert len(ALL_ROUTES) == 14
    for method, path, body, manager in ALL_ROUTES:
        answer = world.call(method, path, VIEWER, body)
        status, code = refused(answer)
        assert code != "unfinished_hidden", path
        if manager:
            assert (status, code) == (403, "grade"), path
        else:
            assert status != 403 and status < 500, (path, answer.text)


# --- 그때 이름 미리 보기 -------------------------------------------------------------------
def test_around_previews_names_from_the_official_plan_without_s3(world: Server) -> None:
    x, y = BAY[0] + 1.0, BAY[1] + 1.0
    answer = world.call("GET", f"/improve/around?floor={world.floor}&x={x}&y={y}", VIEWER)
    assert answer.status == 200, answer.text
    body = data(answer)
    assert body["around"]["zones"] == ["DEMO-ZONE"] and body["around"]["bays"] == ["B80"]
    assert body["off_plan"] is None and body["around_day"] == date.today().isoformat()
    assert "DEMO-ZONE" in body["place"]
    no_canvas = floor_param(next(key for key in FLOOR_KEYS if floor_param(key) != world.floor))
    off = data(world.call("GET", f"/improve/around?floor={no_canvas}&x=1&y=1", VIEWER))
    assert off["off_plan"] == "no_floor" and off["around"]["zones"] == []
    for query in ("floor=Z9-9F&x=1&y=1", f"floor={world.floor}&x=401&y=1", f"floor={world.floor}"):
        assert refused(world.call("GET", f"/improve/around?{query}", VIEWER)) == (
            422,
            "bad_query",
        )
    assert world.improve_requests() == []


def test_managers_still_see_removed_photos_when_writes_are_read_only(
    world: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    card = world.create()
    assert world.upload(card["no"]).status == 200
    assert world.call("DELETE", "/improve/cards/1/photos/1", VIEWER).status == 200
    monkeypatch.setenv(improve_store.SWITCH_ENV, "read")
    shown = data(world.call("GET", "/improve/cards/1", MANAGER))["card"]
    assert [item["pid"] for item in shown["removed"]] == [1]
    assert shown["can"]["restore_photo"] is False and shown["can"]["edit"] is False
    assert data(world.call("GET", "/improve/cards/1", VIEWER))["card"]["removed"] == []
    assert world.call("GET", "/improve/photos/1/1.v.jpg", MANAGER).status == 200
    assert refused(world.call("GET", "/improve/photos/1/1.v.jpg", VIEWER)) == (404, "gone")


def test_each_write_leaves_one_audit_line_with_its_actor_and_result(world: Server) -> None:
    """쓰기 창구마다 성공 · 실패 한 줄 — 행위자는 요청의 신원(스레드 풀 안에서도), 같은 열쇠로 다시
    낸 답은 줄을 더하지 않는다."""
    recorder.start(env="cdep", version="202612180000", inst="demo-inst")
    recorder.set_resolver(audit_hooks.api_resolver)
    key = f"demo-{uuid.uuid4().hex}"
    for _ in range(2):
        made = world.call(
            "POST", "/improve/cards", VIEWER, card_body(world.floor), idempotency_key=key
        )
        assert made.status == 200, made.text
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    future = world.call("POST", "/improve/cards", VIEWER, card_body(world.floor, before=tomorrow))
    assert refusal(future)[0] == "before_future"
    assert world.call("PATCH", "/improve/cards/1", VIEWER, {"rev": 9, "text": "x"}).status == 409
    assert world.upload(1).status == 200
    assert world.call("POST", "/improve/cards/1/hide", VIEWER, {}).status == 200
    assert world.call("DELETE", "/improve/cards/1?rev=3", MANAGER).status == 200
    lines = [line for line in recorder.take_pending() if line["ev"].startswith("data_improve_")]
    seen = [
        (line["ev"], line["actor"], line["out"], line["det"].get("act"), line["det"]["result"])
        for line in lines
    ]
    assert seen == [
        ("data_improve_card", VIEWER, "success", "create", "ok"),
        ("data_improve_card", VIEWER, "fail", "create", "refused"),
        ("data_improve_card", VIEWER, "fail", "edit", "conflict"),
        ("data_improve_photo", VIEWER, "success", "add", "ok"),
        ("data_improve_card", VIEWER, "success", "hide", "ok"),
        ("data_improve_purge", MANAGER, "success", None, "ok"),
    ]
    assert lines[0]["tgt"] == {"type": "improve_card", "id": "1"}
    assert lines[1]["tgt"] == {"type": "improve_card", "id": "new"}
    assert lines[-1]["det"]["objects"] >= 3
