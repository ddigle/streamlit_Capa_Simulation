# Purpose: Admin Area 진단 창구(접속 기록 · DB 동기화 · 사내 DB 계정 · 모듈 상태 읽기와 벽
# 친 쓰기)다.

"""Admin 진단 몫(`GET /api/v1/admin/diag` · `/admin/audit` · 벽 친 쓰기 넷).

지금 화면은 이 자리들을 조건이 맞을 때만 그린다 — 동기화 펼침은 `managed` 서버, 사내 DB 계정
펼침은 `managed` + 키 서버의 실제 개발자, 모듈 상태 팝오버는 모듈 기록이 있을 때, 접속 · 작업 기록
탭은 감사 기록이 켜진 서버의 실제 개발자. 그 밖(개발 PC · 이 시험 빌드)에서는 아무것도 그리지
않는다.
창구는 같은 판정으로 `visible` 을 싣고, 보이지 않는 자리의 값은 싣지 않는다(숨김만으로는 GET 이
막히지 않는다 — 설계 `api.md` 5-3).

쓰기(동기화 「지금 올리기」 · 계정 넣기 · 지우기 · 토큰 넣기)의 벽과 감사 줄은 `admin_walls` 가
진다 — 개발 PC 에서도 닫히는 실제 개발자 판정이다.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Mapping
from typing import Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api import admin_area, admin_walls, read_gate

VIEW: Final = "admin_area"
# 접속 · 작업 기록 한 번에 싣는 줄 상한(새것 먼저) — 기록이 커도 응답이 커지지 않게.
AUDIT_ROW_LIMIT: Final = 2_000
AUDIT_LOCKED: Final = "접속 · 작업 기록은 감사 기록이 켜진 서버의 개발자만 봅니다"


# 목록 줄 둘째 줄 점의 갈래(보드 답 D4-A — 판정 낱말 + 점, UI-ACC-03 색만으로 뜻을 나르지 않음).
# 낱말은 그 펼침이 지금 싣는 판정 그대로이고 점은 그 판정의 갈래 — 정상(ok) · 기다림 · 볼 것(wait) ·
# 막힘 · 실패(bad).
TONE_OK: Final = "ok"
TONE_WAIT: Final = "wait"
TONE_BAD: Final = "bad"
_COLOR_TONES: Final = {"green": TONE_OK, "orange": TONE_WAIT, "red": TONE_BAD}
_COLOR_RANK: Final = {"green": 0, "orange": 1, "red": 2}

# 「DB 동기화」 CI/CD 판정에 감사 올리기를 얹는다(새 화면만 — 지금 화면 배지는 DB 판정 그대로).
# 감사 미전송 수는 쓰는 동안 늘 0 이 아니라 보지 않는다 — 올리기 실패면 기다리라고(주황), 올리지
# 못한 줄이 30분(`shipper.OVERDUE_SECONDS`) 넘게 남았으면 누르면 그 줄을 잃는다고(빨강) 한다(설계
# 규칙 UI-DAT-03 · UI-ACC-03 — 색 + 낱말). DB 판정은 지금 화면 표(`CICD_VERDICTS`) 한 벌이고 더
# 나쁜 쪽이 이긴다.
AUDIT_WAIT: Final = ("orange", "기다리세요")
AUDIT_LOSS: Final = ("red", "누르면 감사 기록 잃음")


def audit_verdict(now: float) -> tuple[str, str] | None:
    """감사 올리기의 (색, 낱말) — 기록기가 꺼졌거나 탈이 없으면 None. `now` 는 단조 시계."""
    from capa_simulation.audit import recorder, shipper

    if not recorder.enabled():
        return None
    state = shipper.health()
    if shipper.shipping_overdue(state, now):
        return AUDIT_LOSS
    return AUDIT_WAIT if state.failures else None


def cicd_verdict(health: Any, now: float) -> tuple[str, str]:
    """(색, 낱말) — DB 판정(`object_sync_status.cicd_verdict`)과 감사 판정 가운데 나쁜 쪽."""
    from capa_simulation.components import object_sync_status as screen

    verdict = screen.cicd_verdict(health)
    audit = audit_verdict(now)
    if audit is not None and _COLOR_RANK[audit[0]] > _COLOR_RANK.get(verdict[0], 1):
        return audit
    return verdict


def cicd_words() -> frozenset[str]:
    """판정 낱말 전부 — 보낼 묶음이 이 밖의 글을 싣지 않게 거른다."""
    from capa_simulation.components import object_sync_status as screen

    words = {word for _color, word in screen.CICD_VERDICTS.values()}
    return frozenset({*words, AUDIT_WAIT[1], AUDIT_LOSS[1]})


def audit_overdue_line(now: float) -> str | None:
    """감사 줄이 밀려 빨강이 선 까닭 한 줄(라벨 · 값 — UI-TXT-04). 아니면 None."""
    from capa_simulation.audit import shipper

    if audit_verdict(now) != AUDIT_LOSS:
        return None
    return f"**감사 올리기 밀림** · {shipper.OVERDUE_SECONDS / 60:.0f}분 넘음"


def _plain_table(frame: Any) -> dict[str, Any]:
    """읽기 표 자료 — 표 도구 막대 CSV 는 이 프레임(지금 화면이 `st.dataframe` 에 넘기는 것)으로
    짓는다(`table_csv.offer`)."""
    from capa_simulation.api.table_csv import offer

    columns = [str(name) for name in frame.columns]
    block = {
        "columns": [{"name": name, "label": name} for name in columns],
        "rows": [
            [admin_area._plain(value) for value in row] for row in frame.itertuples(index=False)
        ],
    }
    return offer(block, frame)


def bdq_section() -> dict[str, Any]:
    """사내 DB 자동 로그인 펼침 — `bdq_login_admin.form_visible` 과 같은 판정."""
    from capa_simulation.io import bdq_login_store as login_store

    try:
        available = login_store.availability() is None
    except Exception:  # 설정을 읽다 깨져도 Admin Area 는 선다 — 펼침만 없다(지금 화면과 같다)
        available = False
    if not (available and admin_walls.real_developer()):
        return {"visible": False}
    from capa_simulation.components import bdq_login_admin as screen
    from capa_simulation.io import bdq_login

    try:
        status = bdq_login.status()
    except Exception:  # 상태를 못 읽으면 줄만 「모름」 — 지금 `_read_status` 와 같은 물러섬
        status = None
    from capa_simulation.io.container_start_report import BDQ_LOGIN_LABEL

    verdict, tone = bdq_verdict(status)
    return {
        "visible": True,
        "title": BDQ_LOGIN_LABEL,
        "verdict": verdict,
        "tone": tone,
        "status": screen.status_line(status),
        "last": screen.last_line(status),
        "diag": screen.diag_line(status),
    }


def bdq_verdict(status: Any) -> tuple[str, str]:
    """「상태」 값 줄 첫 낱말(`bdq_login_admin.status_line`)과 점 — 정상 · 멈춤 · 없음 · 확인하지
    못함."""
    from capa_simulation.components import bdq_login_admin as screen

    if status is None:
        return screen.UNREAD_WORD, TONE_WAIT
    if status.load.stored is None:
        return screen.NONE_WORD, TONE_WAIT
    if status.state == "ok":
        return screen.OK_WORD, TONE_OK
    return screen.STOPPED_WORD, TONE_BAD


def sync_section() -> dict[str, Any]:
    """DB 동기화 펼침 — `managed` 이고 이 서버가 연 DB 가 동기화 등록 자리일 때만
    (`data_place.sync_panel_applies` — 사본 폴더로 뜬 새 서버는 data/ 의 동기화를 말하지 않는다).
    「지금 올리기」 는 실제 개발자에게만."""
    from capa_simulation.api.data_place import sync_panel_applies

    if not sync_panel_applies():
        return {"visible": False}
    import time

    from capa_simulation.components import object_sync_status as screen
    from capa_simulation.components.diagnostic_copy import diagnostic_text, plain_lines

    status, health = screen.current_health()
    # 「다음 시도」 · 감사 밀림은 일꾼 시계(`time.monotonic` — `WorkerStatus.next_try_at` ·
    # `AuditHealth.unshipped_since`)로 센다(지금 `_render_body`).
    now = time.monotonic()
    lines = screen.status_lines(status, health, now=now)
    overdue = audit_overdue_line(now)
    if overdue is not None:
        lines.append(overdue)
    title = screen.panel_title(health)
    color, word = cicd_verdict(health, now)
    return {
        "visible": True,
        "title": title,
        # 목록 줄 둘째 줄 — 펼침 제목의 판정 + CI/CD 판정 낱말(지금 `panel_label` 의 배지에 감사
        # 올리기 판정을 얹은 것 — `cicd_verdict`).
        "verdict": f"{health.title} · {word}",
        "tone": _COLOR_TONES.get(color, TONE_WAIT),
        "lines": lines,
        # 「복사」 글 — 지금 `_render_body` 와 같은 제목(판정 + CI/CD 판정 낱말) · 평문 줄.
        "copy": diagnostic_text(f"{title} · {word}", plain_lines(lines)),
        "upload": admin_walls.real_developer(),
    }


def modules_section() -> dict[str, Any]:
    """모듈 상태 팝오버 — 모듈 기록이 있거나 뿌리를 못 읽었을 때만(사외 · `off` 는 없음)."""
    from capa_simulation.navigation import module_scan

    scan = module_scan()
    if not scan.records and not scan.root_error:
        return {"visible": False}
    from capa_simulation.components import module_status as screen

    table = screen.build_status_table(scan) if scan.records else None
    states = [str(record.state) for record in scan.records]
    title = screen.status_title(scan)
    tone = (
        TONE_BAD
        if "failed" in states or scan.root_error
        else TONE_WAIT
        if "off" in states
        else TONE_OK
    )
    return {
        "visible": True,
        "title": title,
        # 목록 줄 둘째 줄 — 제목의 셈(「켜짐 n · 꺼짐 n · 실패 n」) · 점.
        "verdict": title.split(" · ", 1)[1] if " · " in title else title,
        "tone": tone,
        "root_error": scan.root_error or None,
        "table": None if table is None else _plain_table(table),
        "environment": screen.environment_caption(scan),
    }


def audit_visible() -> bool:
    """접속 · 작업 기록 탭이 서나 — `viewer_can_audit` 와 같은 판정(감사 기록이 켜진 서버의 실제
    개발자이고 「이 등급으로 보기」 중이 아니다)."""
    from capa_simulation.audit import recorder as audit_recorder
    from capa_simulation.auth import request_context

    return (
        audit_recorder.enabled()
        and admin_walls.real_developer()
        and request_context.preview_grade() is None
    )


def diag_view(request: Request) -> JSONResponse:
    """GET /admin/diag — 진단 자리 넷의 보임 · 값."""
    from capa_simulation.api.app import envelope, refusal

    if read_gate.refused("admin.area"):
        return refusal(403, "admin_locked", admin_area._admin_only_text())
    from capa_simulation.api.app import served_meta

    data = {
        "blocks": {
            f"{VIEW}/diag": {
                "audit": {"visible": audit_visible()},
                "bdq": bdq_section(),
                "sync": sync_section(),
                "modules": modules_section(),
            }
        },
        # 공통 머리 — 지문 도구가 닫힌 「모듈 상태」 단추 글(modules.title)을 이 창구에서 뜬다.
        "meta": served_meta(),
    }
    return envelope(data)


def audit_view(request: Request) -> JSONResponse:
    """GET /admin/audit?from=YYYY-MM-DD&to=YYYY-MM-DD — 기간의 기록 줄(새것 먼저, 상한)."""
    from capa_simulation.api.app import envelope, refusal

    # 잠긴 Admin(등급)만 막힌 읽기 감사 한 줄이다 — 기록기가 꺼졌거나 실제 개발자가 아닌 것은 등급
    # 거절이 아니라 탭이 서지 않는 자리다(`audit_visible`).
    if read_gate.refused("admin.area") or not audit_visible():
        return refusal(403, "not_admin", AUDIT_LOCKED)
    from capa_simulation.audit import read, spool
    from capa_simulation.components import audit_log_view as screen

    today = read.kst_today()
    try:
        start = dt.date.fromisoformat(request.query_params.get("from") or today.isoformat())
        end = dt.date.fromisoformat(request.query_params.get("to") or today.isoformat())
    except ValueError:
        return refusal(422, "bad_range", "기간을 읽지 못했습니다(YYYY-MM-DD).")
    lines = read.load_lines(spool.root(), start, end)
    names = screen.people_names(lines)
    table = screen.record_table(lines[-AUDIT_ROW_LIMIT:], names)
    return envelope(
        {
            "blocks": {
                f"{VIEW}/audit": {
                    **_plain_table(table),
                    "summary": _plain_table(screen.summary_table(lines, start, end)),
                    "range": screen.range_text(len(lines), start, end),
                }
            }
        }
    )


def _walled_route(work: Callable[[Mapping[str, Any]], admin_walls.Outcome]) -> Callable[..., Any]:
    async def route(request: Request) -> JSONResponse:
        try:
            body = await admin_area._body(request)
            # 쓰기 창구 잠금 — 잠긴 등급의 거절은 감사 한 줄을 남긴다(다른 Admin 쓰기와 같다).
            # 잠금을 지난 개발자 아닌 등급은 벽(`admin_walls._developer_or_refuse`)이 거절 ·
            # 감사한다.
            admin_area._require_open_write()
            # 허용되면 사내 DB 로그인은 하위 프로세스를 띄운다 — 스레드 풀 일꾼에서 돌린다.
            data = await run_in_threadpool(admin_area._walled, lambda: work(body))
        except admin_area.AdminError as error:
            return admin_area._refuse(error)
        return admin_area._reply(data)

    return route


def routes() -> list[Route]:
    """`api/app.py` 가 꽂는 진단 창구들 — 접속 운영 창구(`admin_access` — 통합인증 점검 · 접속 명단)
    · 「전달 묶음」(`handoff_bundle`) · 「설정 판 이력」(`setting_history`) · 「운영 탐침」 면
    (`ops_probe_view`)도 여기서 함께 꽂는다."""
    from capa_simulation.api import admin_access, handoff_bundle, ops_probe_view, setting_history

    return [
        *admin_access.routes(),
        *handoff_bundle.routes(),
        *setting_history.routes(),
        *ops_probe_view.routes(),
        Route("/admin/diag", diag_view, methods=["GET"]),
        Route("/admin/audit", audit_view, methods=["GET"]),
        Route(
            "/admin/sync/upload",
            _walled_route(lambda _body: admin_walls.request_sync_upload()),
            methods=["POST"],
        ),
        Route(
            "/admin/bdq-login",
            _walled_route(
                lambda body: admin_walls.save_bdq_login(
                    str(body.get("account") or ""), str(body.get("password") or "")
                )
            ),
            methods=["PUT"],
        ),
        Route(
            "/admin/bdq-login",
            _walled_route(lambda _body: admin_walls.forget_bdq_login()),
            methods=["DELETE"],
        ),
        Route(
            "/admin/bdq-login/token",
            _walled_route(lambda body: admin_walls.install_bdq_token(str(body.get("token") or ""))),
            methods=["PUT"],
        ),
    ]
