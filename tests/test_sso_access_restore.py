# Purpose: 받아 둔 접속 명단 파일이 저장소에서 사라졌을 때 「기억한 명단으로 파일 다시 만들기」가
# 파일이 정말 없을 때만 · 개발자에게만 메모리 명단을 그대로 다시 쓰는지 지킨다.

"""기억한 명단으로 파일 다시 만들기(`access_store.restore_file` · `can_restore`).

저장소는 서명을 검증하는 가짜 S3(`scripts/s3_mock_store.py`)이고 값은 모두 합성(`demo.*`)이다.
지운 뒤 「다시 읽기」 가 「파일 없음」 으로 읽고 → 다시 만들면 → 저장이 「그 사이 바뀜」 없이 되고 →
재시작해도 명단이 돌아오는지, 파일이 있거나(그 사이 돌아옴 · 앞단의 코드 없는 404) · 기억한 명단이
없거나(못 읽음 · 환경변수 첫 판) · 개발자가 아니면 아무것도 쓰지 않는지 본다.
표지 객체까지 함께 지워졌으면 명단 다음에 표지도 다시 쓰고(옛 환경변수 명단이 첫 판으로 되살아나지
않게), 표지를 못 써도 명단은 되살아나며 다음 저장이 표지를 쓰는지 본다.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from test_sso_access import events_named
from test_sso_access_s3 import (
    ADMIN,
    GONE,
    OBJECT,
    OTHER,
    USER,
    file_body,
    identity_of,
    mock_s3,
    problem_of,
    requests_named,
    s3_config,
    started,
)

from capa_simulation.audit import recorder
from capa_simulation.auth import access_store, names, runtime
from capa_simulation.auth.config import SsoConfig
from capa_simulation.auth.identity import IdentityProblem
from capa_simulation.components import sso_status
from capa_simulation.io import s3_small
from capa_simulation.io.s3_small import S3Failure

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from s3_mock_store import MockStore  # noqa: E402

__all__ = ["mock_s3"]


@pytest.fixture()
def audit_on() -> Iterator[None]:
    """감사 기록기를 켠다 — 끄기는 공용 고정 장치(`conftest._audit_recorder_off`)가 한다."""
    recorder.start(env="cdep", version="test", inst="abcabcabcabc")
    yield


def gone_after_a_good_read(store: MockStore, endpoint: str) -> SsoConfig:
    """두 사람 명단을 읽어 둔 뒤 파일이 지워지고 「다시 읽기」 가 「파일 없음」 으로 읽은 서버."""
    cfg = started(store, endpoint, USER, OTHER)
    del store.objects[OBJECT]
    problem = access_store.reread(cfg, identity_of(cfg, ADMIN))
    assert problem is not None and problem.kind == access_store.KIND_FILE_GONE
    return cfg


def keys_put(store: MockStore, since: int) -> list[str]:
    """`since` 번째 요청부터 보낸 PUT 의 객체 키 — 보낸 차례대로."""
    root = f"/{store.bucket}/"
    return [
        path.removeprefix(root) for method, path in list(store.requests)[since:] if method == "PUT"
    ]


def test_the_button_stands_only_while_a_held_file_is_read_as_gone(
    mock_s3: tuple[MockStore, str],
) -> None:
    store, endpoint = mock_s3
    cfg = started(store, endpoint, USER)
    assert not access_store.can_restore(cfg), "파일이 있는 평상 꼴"
    del store.objects[OBJECT]
    assert not access_store.can_restore(cfg), "다시 읽기 전에는 사라진 것을 모른다"

    access_store.reread(cfg, identity_of(cfg, ADMIN))

    assert access_store.can_restore(cfg)
    store.force["GET"] = (503, "SlowDown")
    access_store.reread(cfg, identity_of(cfg, ADMIN))
    assert not access_store.can_restore(cfg), "까닭이 「파일 없음」 일 때만"


def test_the_remembered_list_goes_back_as_it_was_and_the_next_save_is_not_a_conflict(
    mock_s3: tuple[MockStore, str],
) -> None:
    store, endpoint = mock_s3
    cfg = gone_after_a_good_read(store, endpoint)
    identity = identity_of(cfg, ADMIN)
    remembered = runtime.access_source()
    assert remembered is not None and remembered.document is not None
    before = len(store.requests)

    written = access_store.restore_file(cfg, identity)

    saved = json.loads(store.objects[OBJECT])
    assert saved["revision"] == remembered.document.revision == written.revision
    assert [item["loginid"] for item in saved["users"]] == [USER, OTHER], "받은 차례 그대로"
    assert store.objects[OBJECT] == access_store.render_document(remembered.document)
    assert keys_put(store, before) == [OBJECT], "있던 표지는 다시 쓰지 않는다"
    assert not access_store.can_restore(cfg)
    source = runtime.access_source()
    assert source is not None and source.problem is None and source.save_problem is None
    assert source.saved_at is not None and source.etag
    assert "파일 없음" not in sso_status.access_s3_line(cfg)
    [event] = events_named("access_restored")
    assert (event.value("users"), event.value("revision")) == ("2", "1")
    assert USER not in str(event.fields) and OTHER not in str(event.fields)

    result = access_store.save_changes(cfg, identity, add=[GONE])

    assert result.revision == 2, "다시 만든 파일 위에 그 사이 바뀜 없이 저장된다"
    assert problem_of(cfg, GONE) is None


def test_a_restart_after_the_restore_reads_the_list_back(mock_s3: tuple[MockStore, str]) -> None:
    """다시 띄우기 전에 누르면 명단이 살아난다 — 누르지 않으면 재시작 뒤 개발자만 들어온다."""
    store, endpoint = mock_s3
    cfg = gone_after_a_good_read(store, endpoint)
    access_store.restore_file(cfg, identity_of(cfg, ADMIN))

    again = s3_config(store, endpoint)
    access_store.read_at_start(again)

    assert problem_of(again, USER) is None and problem_of(again, OTHER) is None

    del store.objects[OBJECT]
    lost = s3_config(store, endpoint)
    access_store.read_at_start(lost)
    assert problem_of(lost, USER) is IdentityProblem.DENIED, "누르지 않고 띄우면 개발자만"


def test_a_mark_that_went_with_the_file_is_written_after_the_list(
    mock_s3: tuple[MockStore, str],
) -> None:
    """명단과 표지가 함께 지워진 버킷 — 명단 다음에 표지도 쓴다. 표지가 빠지면 파일이 또 사라진
    뒤의 재시작이 옛 환경변수 명단을 첫 판으로 되살린다."""
    store, endpoint = mock_s3
    cfg = gone_after_a_good_read(store, endpoint)
    del store.objects[names.ACCESS_SEEDED_OBJECT]
    before = len(store.requests)

    access_store.restore_file(cfg, identity_of(cfg, ADMIN))

    assert keys_put(store, before) == [OBJECT, names.ACCESS_SEEDED_OBJECT]
    source = runtime.access_source()
    assert source is not None and source.seed_mark_pending is False

    del store.objects[OBJECT]
    lost = s3_config(store, endpoint, **{names.ENV_ACCESS_USERS: USER})
    access_store.read_at_start(lost)
    source = runtime.access_source()
    assert source is not None and source.seeded is False
    assert problem_of(lost, USER) is IdentityProblem.DENIED, "옛 환경변수 명단이 되살아나지 않는다"


def test_a_mark_that_fails_does_not_fail_the_restore_and_the_next_save_writes_it(
    mock_s3: tuple[MockStore, str],
) -> None:
    store, endpoint = mock_s3
    cfg = gone_after_a_good_read(store, endpoint)
    identity = identity_of(cfg, ADMIN)
    del store.objects[names.ACCESS_SEEDED_OBJECT]
    store.force_on("PUT", names.ACCESS_SEEDED_OBJECT)

    written = access_store.restore_file(cfg, identity)

    assert store.objects[OBJECT] == access_store.render_document(written)
    assert names.ACCESS_SEEDED_OBJECT not in store.objects
    assert events_named("access_seed_mark_failed")
    source = runtime.access_source()
    assert source is not None and source.seed_mark_pending is True
    assert source.problem is None and source.save_problem is None, "명단은 되살아났다"

    before = len(store.requests)
    access_store.save_changes(cfg, identity, add=[GONE])

    assert keys_put(store, before) == [OBJECT, names.ACCESS_SEEDED_OBJECT]
    source = runtime.access_source()
    assert source is not None and source.seed_mark_pending is False


def test_a_file_that_came_back_in_between_is_not_overwritten(
    mock_s3: tuple[MockStore, str], audit_on: None
) -> None:
    store, endpoint = mock_s3
    cfg = gone_after_a_good_read(store, endpoint)
    elsewhere = file_body(USER, GONE, revision=7)
    store.put(OBJECT, elsewhere)
    puts = requests_named(store, "PUT")
    recorder.take_pending()

    with pytest.raises(access_store.FilePresentError):
        access_store.restore_file(cfg, identity_of(cfg, ADMIN))

    assert store.objects[OBJECT] == elsewhere and requests_named(store, "PUT") == puts
    assert [item.value("reason") for item in events_named("access_save_failed")] == ["file_present"]
    [line] = [item for item in recorder.take_pending() if item["ev"] == "user_list_restored"]
    assert line["out"] == "fail" and line["actor"] == ADMIN


def test_a_404_from_the_front_is_not_a_missing_file(mock_s3: tuple[MockStore, str]) -> None:
    """코드 없는 404(앞단 HTML · 빈 본문)는 없음이 아니다 — 멀쩡한 파일을 덮지 않는다."""
    store, endpoint = mock_s3
    cfg = gone_after_a_good_read(store, endpoint)
    store.raw["GET"] = (404, b"<html>not here</html>")
    puts = requests_named(store, "PUT")

    with pytest.raises(S3Failure):
        access_store.restore_file(cfg, identity_of(cfg, ADMIN))

    assert requests_named(store, "PUT") == puts and OBJECT not in store.objects


@pytest.mark.parametrize("files", [(), (USER,)], ids=["first-edition", "unread"])
def test_without_a_list_held_from_a_file_nothing_is_written(
    files: tuple[str, ...], mock_s3: tuple[MockStore, str]
) -> None:
    """기억한 명단이 없는 칸 — 환경변수 첫 판(파일도 표지도 없음) · 못 읽은 채로 뜬 서버(표지는
    있고 파일 없음)."""
    store, endpoint = mock_s3
    if files:
        store.put(names.ACCESS_SEEDED_OBJECT, b'{"format": 1}')
        cfg = s3_config(store, endpoint)
        access_store.read_at_start(cfg)
        assert access_store.is_unread(cfg)
    else:
        cfg = started(store, endpoint, **{names.ENV_ACCESS_USERS: USER})
        source = runtime.access_source()
        assert source is not None and source.seeded
    puts = requests_named(store, "PUT")

    with pytest.raises(access_store.StoreUnreadError):
        access_store.restore_file(cfg, identity_of(cfg, ADMIN))

    assert not access_store.can_restore(cfg)
    assert requests_named(store, "PUT") == puts and OBJECT not in store.objects


def test_below_developer_nothing_is_written(mock_s3: tuple[MockStore, str]) -> None:
    store, endpoint = mock_s3
    cfg = gone_after_a_good_read(store, endpoint)
    puts = requests_named(store, "PUT")

    with pytest.raises(access_store.NotAdminError):
        access_store.restore_file(cfg, identity_of(cfg, USER))
    with pytest.raises(access_store.NotAdminError):
        access_store.restore_file(cfg, None)

    assert requests_named(store, "PUT") == puts and OBJECT not in store.objects


def test_a_refused_put_keeps_the_memory_and_says_so(
    mock_s3: tuple[MockStore, str], audit_on: None
) -> None:
    store, endpoint = mock_s3
    cfg = gone_after_a_good_read(store, endpoint)
    before = runtime.access_source()
    store.force["PUT"] = (403, "AccessDenied")
    recorder.take_pending()

    with pytest.raises(S3Failure) as caught:
        access_store.restore_file(cfg, identity_of(cfg, ADMIN))

    assert not isinstance(caught.value, access_store.SaveUnconfirmedError)
    assert caught.value.kind == s3_small.KIND_AUTH
    source = runtime.access_source()
    assert source is not None and before is not None
    assert source.document == before.document and source.problem == before.problem
    assert source.save_problem is not None and source.save_problem.status == 403
    assert access_store.can_restore(cfg), "다시 누를 수 있다"
    assert problem_of(cfg, USER) is None, "메모리 명단으로 판정이 이어진다"
    [line] = [item for item in recorder.take_pending() if item["ev"] == "user_list_restored"]
    assert line["out"] == "fail"


def test_a_put_with_no_answer_is_unconfirmed_and_keeps_the_memory(
    mock_s3: tuple[MockStore, str], monkeypatch: pytest.MonkeyPatch, audit_on: None
) -> None:
    store, endpoint = mock_s3
    cfg = gone_after_a_good_read(store, endpoint)
    store.answer_delay["PUT"] = 1.0
    monkeypatch.setattr(s3_small, "READ_TIMEOUT_SECONDS", 0.2)
    recorder.take_pending()

    with pytest.raises(access_store.SaveUnconfirmedError):
        access_store.restore_file(cfg, identity_of(cfg, ADMIN))

    source = runtime.access_source()
    assert source is not None and source.problem is not None, "「파일 없음」 은 다시 읽기가 걷는다"
    assert "쓰기 결과 모름" in sso_status.access_s3_line(cfg)
    [line] = [item for item in recorder.take_pending() if item["ev"] == "user_list_restored"]
    assert line["out"] == "unknown"

    store.answer_delay.clear()
    assert access_store.reread(cfg, identity_of(cfg, ADMIN)) is None
    assert not access_store.can_restore(cfg), "다시 읽으면 들어간 파일이 보인다"


def test_the_audit_line_carries_the_count_and_the_unchanged_revision(
    mock_s3: tuple[MockStore, str], audit_on: None
) -> None:
    store, endpoint = mock_s3
    cfg = gone_after_a_good_read(store, endpoint)
    recorder.take_pending()

    access_store.restore_file(cfg, identity_of(cfg, ADMIN))

    [line] = [item for item in recorder.take_pending() if item["ev"] == "user_list_restored"]
    assert (line["out"], line["actor"], line["cat"]) == ("success", ADMIN, "admin")
    assert line["det"] == {"count": 2, "rev_from": 1, "rev_to": 1}
    assert USER not in json.dumps(line) and OTHER not in json.dumps(line)
