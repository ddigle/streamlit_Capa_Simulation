# Purpose: 텃밭마을 저장 객체의 열쇠 · 자리 · 읽기 판정 · 켜지는 곳 · 실패 갈래를 고정한다.

"""`io/village_saves.py` — S3 를 부르지 않는 순수한 몫과, 그 자리(`community/`)가 이미 쓰는 접두 ·
하루 정리 · 모듈 파일 이름과 겹치지 않음을 본다. 값은 모두 합성이다."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest
from object_store_fakes import FakeStore, fake_client
from sso_support import OTHER_LOGINID

from capa_simulation import module_helpers
from capa_simulation import object_sync_engine as engine
from capa_simulation.api import community_store
from capa_simulation.audit import layout as audit_layout
from capa_simulation.auth import runtime
from capa_simulation.io import bdq_login_store, improve_store, s3_small, village_saves
from capa_simulation.io.s3_small import S3Failure
from capa_simulation.services import object_storage_manifest as manifest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOGINID = "Demo.User"
SAVE = {"v": 2, "coins": 120, "name": "한글 🌱"}
V = village_saves


def _file(**changes: Any) -> bytes:
    document: dict[str, Any] = {
        "format": 1,
        "rev": 12,
        "made": "ticket-a",
        "saved_at": "2026-12-15T11:20:31+00:00",
        "name": "감자",
        "save": SAVE,
    }
    document.update(changes)
    return json.dumps(document, ensure_ascii=False).encode("utf-8")


# --- 열쇠 --------------------------------------------------------------------------------
def test_the_same_person_has_one_key_and_nobody_shares_it() -> None:
    key = V.person_id(LOGINID)
    for same in (LOGINID, LOGINID.lower(), LOGINID.upper(), f"  {LOGINID} "):
        assert V.person_id(same) == key
        assert V.object_name(same) == V.object_name(LOGINID)
    assert V.person_id(OTHER_LOGINID) != key
    assert V.person_of(V.object_name(LOGINID)) == key, "이름 표의 주인과 허브의 사람이 같은 열쇠다"
    assert community_store.person_key(LOGINID) == f"id:{key}"
    with pytest.raises(ValueError) as caught:
        V.person_id("not a login id")
    assert "not a login id" not in str(caught.value)


def test_no_key_path_or_file_carries_the_loginid() -> None:
    name = V.object_name(LOGINID)
    file = V.SaveFile(3, "ticket-a", "2026-12-15T00:00:00+00:00", "감자", V.pack(SAVE))
    texts = [V.save_key(name), V.day_key(name, 6), V.NAMES_KEY, repr(file)]
    texts += [V.write_save(file).decode("utf-8"), V.write_names({name: "감자"}).decode("utf-8")]
    for text in texts:
        assert LOGINID.lower() not in text.lower()
        assert "demo" not in text.lower()
    assert "감자" not in repr(file) and "ticket-a" not in repr(file) and "coins" not in repr(file)
    assert re.fullmatch(r"community/saves/[0-9a-f]{32}\.json", V.save_key(name))
    assert re.fullmatch(r"community/days/[0-9a-f]{32}/6\.json", V.day_key(name, 6))


def test_the_key_is_not_the_browser_save_key() -> None:
    """브라우저 저장 열쇠(loginid 의 SHA-256 앞 16자)를 본 사람이 파일 이름을 바로 짚지 못한다."""
    browser = hashlib.sha256(LOGINID.lower().encode()).hexdigest()
    assert not V.object_name(LOGINID).startswith(browser[:16])
    assert V.object_name(LOGINID) not in browser


def _script() -> Any:
    path = PROJECT_ROOT / "scripts" / "village_save_name.py"
    spec = importlib.util.spec_from_file_location("village_save_name_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["village_save_name_under_test"] = module
    spec.loader.exec_module(module)
    return module


def test_the_tool_prints_the_file_name_only(capsys: pytest.CaptureFixture[str]) -> None:
    script = _script()
    assert script.main([LOGINID]) == 0
    assert capsys.readouterr().out == f"{V.save_key(V.object_name(LOGINID))}\n"
    assert script.main(["꼴 밖"]) == script.REFUSED
    printed = capsys.readouterr()
    assert printed.out == "" and "꼴 밖" not in printed.err


# --- 자리 --------------------------------------------------------------------------------
def _keys() -> list[str]:
    name = V.object_name(LOGINID)
    return [V.save_key(name), V.day_key(name, 0), V.NAMES_KEY]


def test_the_objects_sit_outside_every_other_prefix() -> None:
    others = (
        *manifest.PRUNE_PREFIXES,
        manifest.HEAD_PREFIX,
        *(manifest.snapshot_prefix(name) for name in manifest.DATASET_NAMES),
        *(manifest.writer_key(name) for name in manifest.DATASET_NAMES),
        audit_layout.PREFIX,
        module_helpers.S3_KEY_PREFIX,
        bdq_login_store.SECRETS_PREFIX,
        "access/",
        "extra_process/",
        improve_store.PREFIX,
    )
    for key in _keys():
        assert key.startswith(V.PREFIX)
        for prefix in others:
            assert prefix and not key.startswith(prefix), prefix
            assert not prefix.startswith(V.PREFIX), prefix


def test_the_daily_prune_neither_lists_nor_deletes_the_saves() -> None:
    fake = FakeStore()
    for key in _keys():
        fake.objects[key] = b"{}"
        fake.modified[key] = "2026-01-01T00:00:00+00:00"
    engine.prune(fake_client(fake), keep_days=1, include_orphans=True)
    assert set(_keys()) <= set(fake.objects)
    listed = [
        call[call.index("--prefix") + 1] for call in map(list, fake.calls) if "--prefix" in call
    ]
    assert set(manifest.PRUNE_PREFIXES) <= set(listed), "정리가 정말 훑었다"
    for prefix in listed:
        assert prefix and not any(key.startswith(prefix) for key in _keys()), prefix


def test_module_file_names_cannot_reach_the_saves() -> None:
    for name in ("../community/names.json", "a/../../community/names.json", "/community/x.json"):
        assert not module_helpers.valid_s3_name(name)
    key = module_helpers.s3_object_key("demo_mod", "community/names.json")
    assert not key.startswith(V.PREFIX)


# --- 꼴 ----------------------------------------------------------------------------------
def test_a_save_file_round_trips_with_the_same_save_bytes() -> None:
    packed = V.pack(SAVE)
    for nick in ("감자", None):
        body = V.write_save(V.SaveFile(7, "ticket-a", "2026-12-15T00:00:00+00:00", nick, packed))
        document = json.loads(body)
        assert list(document) == ["format", "rev", "made", "saved_at", "name", "save"]
        assert document["save"] == SAVE and document["name"] == nick
        assert V.read_save(body) == V.SaveFile(
            7, "ticket-a", "2026-12-15T00:00:00+00:00", nick, packed
        )


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b'{"format":1,"rev":3',
        b"\xff\xfe",
        b"[]",
        b"null",
        _file(format=2),
        _file(format=None),
        _file(rev=0),
        _file(rev=-1),
        _file(rev=True),
        _file(rev="12"),
        _file(rev=2**53),
        _file(made=""),
        _file(made=None),
        _file(made="x" * 65),
        _file().replace(b"ticket-a", b"\\ud800"),
        _file(save=None),
        _file(save=[]),
        _file(save={"v": 1}),
        _file(save={}),
        _file().replace(b"120", b"NaN"),
        _file().replace(b"120", b"1e999"),
        _file().replace(b"120", b'"\\ud800"'),
    ],
)
def test_an_out_of_shape_file_is_broken_and_its_error_keeps_no_text(body: bytes) -> None:
    with pytest.raises(V.BrokenSave) as caught:
        V.read_save(body)
    error = caught.value
    assert error.__context__ is None and error.__cause__ is None
    assert "감자" not in str(error) and "coins" not in str(error)


def test_a_hand_restored_file_reads_and_a_bad_nick_only_loses_the_nick() -> None:
    restored = V.read_save(b"\xef\xbb\xbf" + _file(made="restore-202612151130"))
    assert restored.made == "restore-202612151130" and restored.name == "감자"
    assert V.read_save(_file(made="되살림-1")).made == "되살림-1"
    for nick in (None, 3, "", ["감자"]):
        read = V.read_save(_file(name=nick))
        assert read.name is None and json.loads(read.save) == SAVE
    assert V.read_save(_file(saved_at=None)).saved_at == ""


def test_a_file_without_a_save_is_never_written() -> None:
    for rev, save in ((0, V.pack(SAVE)), (3, b"")):
        with pytest.raises(ValueError):
            V.write_save(V.SaveFile(rev, "ticket-a", "", "감자", save))


def test_the_names_table_round_trips_and_a_bad_row_drops_alone() -> None:
    assert V.read_names(V.write_names({"a": "감자", "b": "고구마"})) == {"a": "감자", "b": "고구마"}
    assert V.read_names(b'{"format":1,"names":{"a":"x","b":3,"c":""}}') == {"a": "x"}
    for body in (b"", b"{}", b'{"format":2,"names":{}}', b'{"format":1,"names":[]}'):
        with pytest.raises(V.BrokenSave):
            V.read_names(body)


def test_the_saved_day_is_counted_in_korea() -> None:
    assert str(V.saved_day("2026-12-15T14:59:59+00:00")) == "2026-12-15"
    assert str(V.saved_day("2026-12-15T15:00:00+00:00")) == "2026-12-16"
    for text in ("", "yesterday", "2026-12-15T15:00:00", "9999-12-31T23:59:59+00:00"):
        assert V.saved_day(text) is None


def test_the_body_limit_holds_the_largest_save_the_game_allows() -> None:
    """게임의 상한은 UTF-16 바이트라 글자 수는 그 절반이고, 한 글자는 UTF-8 로 3바이트까지다."""
    source = (PROJECT_ROOT / "frontend" / "village" / "rules" / "save.js").read_text("utf-8")
    found = re.search(r"export const SAVE_MAX = (\d+);", source)
    assert found is not None
    envelope = len(
        V.pack({"turn": "x" * 64, "rev": V.MAX_REV, "made": "x" * 64, "save": None, "last": True})
    )
    assert community_store.MAX_SAVE_BODY >= 3 * int(found.group(1)) // 2 + envelope
    # 그 판에 별명 · 덧말을 얹은 파일도 S3 작은 객체 경계의 상한 안이다.
    assert community_store.MAX_SAVE_BODY * 2 < s3_small.MAX_OBJECT_BYTES


# --- 실패 갈래 · 켜지는 곳 ------------------------------------------------------------------
@pytest.mark.parametrize(
    ("failure", "down"),
    [
        (S3Failure(s3_small.KIND_UNREACHABLE), True),
        (S3Failure(s3_small.KIND_TIMEOUT), True),
        (S3Failure(s3_small.KIND_TLS), True),
        (S3Failure(s3_small.KIND_OTHER, 500), True),
        (S3Failure(s3_small.KIND_OTHER, 503, "SlowDown"), True),
        (S3Failure(s3_small.KIND_OTHER, 429), True),
        (S3Failure(s3_small.KIND_AUTH, 403, "AccessDenied"), False),
        (S3Failure(s3_small.KIND_OTHER, 400), False),
        (S3Failure(s3_small.KIND_OTHER, 404), False),
        (S3Failure(s3_small.KIND_NO_BUCKET, 404, "NoSuchBucket"), False),
        (S3Failure(s3_small.KIND_TOO_LARGE), False),
    ],
)
def test_only_a_dead_store_rests_everyone(failure: S3Failure, down: bool) -> None:
    assert village_saves.store_down(failure) is down


def test_the_place_tells_off_from_a_wrong_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    from grade_support import S3_ENVIRON
    from sso_support import sso_environ

    from capa_simulation.auth import names
    from capa_simulation.auth.config import SsoMode
    from capa_simulation.io import object_storage

    def stand(**environ: str) -> tuple[str, bool]:
        with monkeypatch.context() as patch:
            for name in (*S3_ENVIRON, object_storage.MODE_ENV):
                patch.delenv(name, raising=False)
            for name, value in environ.items():
                patch.setenv(name, value)
            runtime.reset()
            runtime.start(environ)
            state, target = V.place()
            on = runtime.config().mode is SsoMode.ON
        runtime.reset()
        assert (target is not None) is (state == "ready")
        return state, on

    login = dict(sso_environ())
    drive = dict(S3_ENVIRON)
    managed = {object_storage.MODE_ENV: object_storage.MODE_MANAGED}
    assert stand(**managed, **drive)[1] is False
    assert stand(**managed, **drive)[0] == "off", "통합인증 꺼짐"
    assert stand(**login, **drive) == ("off", True), "동기화 local"
    assert stand(**login, **drive, **managed) == ("ready", True)
    assert stand(**login, **drive, CAPA_S3_SYNC_MODE="manged") == ("unset", True), "모드 글 틀림"
    keyless = {name: value for name, value in drive.items() if name != names.ENV_S3_SECRET_KEY}
    assert stand(**login, **keyless, **managed) == ("unset", True), "키 없음"
