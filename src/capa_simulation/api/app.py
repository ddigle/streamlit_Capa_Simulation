# Purpose: 새 서버 `/api/v1` 창구 묶음 — 봉투 · 공통 머리 · 나 · 껍데기 · 화면 값 · 바닥 셋 창구.

"""창구 묶음(Streamlit 없는 ASGI 하위 앱).

- **앞머리는 `/api/v1`** 이다(`API_PREFIX` — 창구 계약 틀이 이름을 다시 정하면 여기 한 곳).
  모르는 주소는 이 묶음 스스로 **JSON 404** 를 낸다 — 바깥의 화면 되돌림이 `index.html` 200 으로
  답해 화면이 「성공한 HTML」 을 받는 일이 없게.
- **응답 봉투**는 `{data, alerts, versions}` 다. 맨 위 `alerts` 는 지금 비워 두고, 화면 알림(ST-01 ·
  ST-20 · SC-01)은 서버가 지어 화면 덩이(`blocks` 의 `<화면>/alerts`)에 싣는다. 거절은 봉투에
  평평한 `error`(코드) · `message`(사람이 읽는 글)를 더한 꼴이고 화면이 그 글을 그린다 — 설계
  `api.md` 11-1 의 오류 객체 꼴(`{error: {code, alarm, level, text, …}}`)로 맞출지는 창구 계약
  틀(N2)에서 정한다(가정). 공식버전 없음은 거절이 아니라 장면이다(`calc_entry.NoRevision`).
- 모든 응답에 `Cache-Control: no-store` · `X-Content-Type-Options: nosniff` · `X-Capa-Api: 1` 을
  단다(머리가 이미 있으면 덮지 않는다 — 예외는 지문이 든 주소의 등록 js 모듈로, 제
  `Cache-Control: … max-age=31536000, immutable` 을 지킨다. Space 편집기
  `GET /space/editor/module/<지문>.js` · 입장 화면 모듈은 `public`, Admin 잠금 뒤의 운영 탐침
  `GET /admin/ops-probe/module/<지문>.js` 는 `private`).
  판 머리가 없거나 JSON 이 아니면 새 화면은 「서버가 바뀌었다」 로 읽는다(되돌린 날 Streamlit
  이 모르는 GET 에 `index.html` 을 내는 자리).
- 저장소 · 계산에 닿는 처리기는 **동기 `def`** 로 짓는다 — 스레드 풀 일꾼 하나가 처음부터 끝까지
  돌아 스레드 로컬(등급 깊이 · 감사 깊이 · DB 핀)이 섞이지 않는다.
- **화면 값 묶음**(`/views/<화면>`)과 껍데기 창구는 `data` 안에 `blocks`(지문 등록표 덩이 id → 자료)
  ·
  `meta`(오늘 · 고른 조회기간 · 리비전)를 싣는다. 새 화면은 이 덩이를 그리기만 하고, 지문 대조
  (`scripts/fp_api.py`)는 같은 덩이를 지금 앱 화면과 견준다.
- 계산 대상은 질의 `source`(빈 값 = 최신 공식버전 · `revision:<id>` · `draft:<id>`), 조회기간은
  `from` · `to`(YYYYMM — 비우면 리비전 프리셋). 질의 `today` 는 **아직 쓰지 않는다** — 업무 「오늘」
  을 한 곳으로 모으는 일(R3 ㄷ) 전이라 서버는 벽시계로 돈다. 대신 `meta.today` 에 서버가 이 요청에서
  본 업무 오늘을, `meta.input` 에 기동 때 연 두 DB 의 바이트
  정체(`host.create_host(input_identity=)` — 지문 판만)를 싣는다. 지문 대조(`scripts/fp_api.py`)는
  그 두 값으로 머리를 적는다. `versions` 에는 내용 토큰을 싣는다.
- 계산에 닿는 창구는 계산 함수를 **처리기 안에서** 들인다 — 그 함수들이 아직 Streamlit 을 끌고 온다
  (`calc_entry` 머리말). `/me` · 상태 검사 · 결과물은 Streamlit 없이 선다.
"""

from __future__ import annotations

import datetime
from contextvars import ContextVar
from typing import Any, Final

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from capa_simulation import settings
from capa_simulation.api import (
    calc_entry,
    execution_management_view,
    figures,
    grid_drafts,
    internal_modules_view,
    pending_view,
    process_detail_view,
    shell_manifest,
    space_editor,
    voc_view,
)
from capa_simulation.api.guide_react import react_guide
from capa_simulation.api.guide_text import guide_tree
from capa_simulation.auth import grades, request_context, runtime

API_PREFIX: Final = "/api/v1"
API_HEADERS: Final = (
    (b"cache-control", b"no-store"),
    (b"x-content-type-options", b"nosniff"),
    (b"x-capa-api", b"1"),
)
ALL_METHODS: Final = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"]


def envelope(
    data: Any, *, status: int = 200, versions: dict[str, Any] | None = None
) -> JSONResponse:
    """창구 응답 봉투 하나."""
    return JSONResponse(
        {"data": data, "alerts": [], "versions": versions or {}}, status_code=status
    )


def refusal(status: int, code: str, message: str) -> JSONResponse:
    """창구 거절 — 봉투 꼴 그대로 `error` · `message` 를 더한다(화면 `client.ts` 가 `ApiError` 에
    실어 그 글을 그린다)."""
    return JSONResponse(
        {"data": None, "alerts": [], "versions": {}, "error": code, "message": message},
        status_code=status,
    )


# 기동 때 연 두 DB 의 바이트 정체(`host.database_identity`) — 지문 판(`input_identity=True`)만
# 채운다.
_SERVED: dict[str, str | None] = {"input": None, "data_dir": None}


def remember_input(identity: str | None) -> None:
    """기동 확인이 잰 DB 정체를 적는다(없으면 None — 응답 `meta.input` 이 빈 값)."""
    _SERVED["input"] = identity


def remember_data_dir(folder: Any) -> None:
    """기동 확인이 고른 DB 폴더(`host.use_data_dir`). None 이면 DB 에 닿는 창구는 거절한다."""
    _SERVED["data_dir"] = None if folder is None else str(folder)


# 요청 하나의 업무 「오늘」 — `RequestDay` 가 요청이 들어올 때 한 번 읽어 담는다(R3 ㄷ · 결정 6).
# 계산 창구 · 응답 머리(`served_meta`)가 모두 이 칸을 읽어, 같은 요청 안에서 머리의 오늘과 계산에
# 쓴 오늘이 자정 무렵 갈리지 않는다.
_TODAY: ContextVar[datetime.date | None] = ContextVar("capa_business_today", default=None)


def _wall_today() -> datetime.date:
    """서버 벽시계의 오늘 — 이 모듈의 한 자리(지문 도구가 같은 프로세스에서 얼리면 그 날)."""
    return datetime.date.today()


def business_today() -> datetime.date:
    """지금 요청의 업무 오늘(요청 밖 · 일감 스레드는 그 순간의 벽시계)."""
    held = _TODAY.get()
    return held if held is not None else _wall_today()


class RequestDay:
    """요청이 들어올 때 업무 오늘을 한 번 읽어 요청 문맥 칸에 담는다(순수 ASGI)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        token = _TODAY.set(_wall_today())
        try:
            await self.app(scope, receive, send)
        finally:
            _TODAY.reset(token)


def served_meta() -> dict[str, Any]:
    """모든 화면 값 · 껍데기 응답의 공통 머리 — 서버가 본 업무 오늘(`business_today` — 계산과 같은
    값) · 연 DB 정체."""
    return {"today": business_today().isoformat(), "input": _SERVED["input"]}


def database() -> str:
    """이 요청이 여는 시뮬레이션 DB — 부를 때의 `settings.DUCKDB_PATH`(`host.use_data_dir`).

    기동 때 DB 폴더를 받지 않았으면 `SourceError(503)` — 저장소 `data/`(지금 앱 DB)로 떨어지지
    않는다(결정 1)."""
    if _SERVED["data_dir"] is None:
        raise calc_entry.SourceError(
            503, "no_data_dir", "새 서버에 DB 폴더가 정해지지 않았습니다(--data-dir)."
        )
    return str(settings.DUCKDB_PATH.resolve())


def _meta(request: Request, selected: tuple[int, int] | None, source: Any) -> dict[str, Any]:
    return {
        **served_meta(),
        "period": None if selected is None else list(selected),
        "revision": None if source is None else source.revision_id,
        "source": None if source is None else source.source.text,
    }


def _versions(source: Any) -> dict[str, Any]:
    if source is None:
        return {}
    return {
        "content_token": source.content_token,
        "revision_id": source.revision_id,
        "scenario_id": source.scenario_id,
        "official": None if source.official is None else list(source.official),
    }


GUIDES_DIR: Final = settings.PROJECT_ROOT / "src" / "capa_simulation" / "guides"


def guide_view(request: Request) -> JSONResponse:
    """화면 Guide(A12) — `guides/<화면 id>.md` 원문을 서버가 글 나무로 바꿔 낸다(`guide_text` — L50
    권장,
    지금 `st.markdown` 과 같은 풀이). 화면은 그 나무를 그리기만 한다. 원문은 요청마다 읽는다(글만
    고치면
    다음 Guide 부터 바뀐다). 새 화면에서 동작 · 자리가 달라진 글은 새 화면 판으로 갈아 끼운다
    (`guide_react` — 지금 앱 원문 · Guide 는 그대로).

    잠긴 Admin Area 의 Guide 는 내지 않는다 — 지금 화면은 잠금 안내 뒤 멈춰 Guide 를 그리지
    않는다(`app_pages/admin_area.py`). 사이드바에서만 숨는 구현 중 화면은 주소로 열면 Guide 가
    서므로(지금 화면과 같다) 그대로 낸다."""
    screen = str(request.path_params["screen"])
    known = {item["id"] for item in shell_manifest.declarations()["screens"]}
    path = GUIDES_DIR / f"{screen}.md"
    if screen not in known or not path.is_file():
        return refusal(404, "no_guide", "이 화면의 Guide 가 없습니다.")
    admin = shell_manifest.declarations()["support"]["admin_area"]
    # 잠긴 Admin 의 Guide 는 막힌 읽기 — 감사 한 줄(`read_gate` — 끝 검토 R6).
    from capa_simulation.api import read_gate

    if screen == admin and read_gate.refused("admin.area"):
        return refusal(403, "admin_locked", "개발자만 여는 화면입니다.")
    title = next(
        item["title"] for item in shell_manifest.declarations()["screens"] if item["id"] == screen
    )
    return envelope(
        {
            "screen": screen,
            "title": title,
            # 대화상자 제목 — 지금 `page_guide._open_guide` 의 「Guide · <화면 이름>」 그대로.
            "heading": f"Guide · {title}",
            # 새 화면 판 — 새 화면에서 달라진 글만 갈아 끼운다(`guide_react` — 지금 앱
            # 원문은 그대로).
            # 만드는 중인 기능의 글은 그 기능이 보이는 사람에게만 선다.
            "blocks": guide_tree(
                react_guide(
                    screen,
                    path.read_text(encoding="utf-8"),
                    unfinished=request_context.screen_allowed("screen.unfinished"),
                )
            ),
        }
    )


def shell_manifest_view(request: Request) -> JSONResponse:
    """껍데기 목록 — 사이드바 그룹 · Support · 화면 선언(Streamlit 없음)."""
    listed = shell_manifest.manifest()
    blocks = {"shell/menu": {"items": shell_manifest.menu_items(listed)}}
    return envelope({**listed, "blocks": blocks, "meta": served_meta()})


def shell_status_view(request: Request) -> JSONResponse:
    """껍데기 상태 — 머리 띠 · 중립 조회 조건 · 앱 정보 카드 · 껍데기 알림(GL-02)."""
    from capa_simulation.api import grade_preview, scenario_edits, scenario_save, shell_status

    query = request.query_params
    source: calc_entry.CalcSource | None
    try:
        ref = calc_entry.parse_source(query.get("source"))
        start, end = query.get("from"), query.get("to")
        # 새로고침 뒤 첫 상태(질의 resume) — 그 탭이 쥔 편집본의 리비전으로 선다(상태 설계 3-3).
        first_state = ref.kind == "official" and scenario_save.RESUME_QUERY in query
        if first_state:
            ref, start, end = scenario_save.resume_source(query) or (ref, start, end)
        try:
            # 불러올 때 본 최신은 리비전을 열기 앞에서 읽는다(이어 쓰는 편집본은 그 편집본 값).
            latest = (
                scenario_edits.latest_revisions(database())
                if first_state and ref.kind != "draft"
                else None
            )
            source = calc_entry.open_source(database(), ref)
            selected = calc_entry.selected_period(source, start, end)
            # 탭은 이 답의 리비전으로 선다 — 불러올 때 본 최신을 적는다(뒤 상태 다시 받기는
            # 리비전을 실어 오므로 적지 않는다).
            if first_state:
                scenario_save.note_first_state(source, latest)
        except calc_entry.NoRevision:
            # 공식버전 없음 — 거절이 아니라 「올라온 리비전 없음」 머리 띠 · 조건 줄(지금 화면).
            source = None
            selected = calc_entry.default_period(start, end)
    except calc_entry.SourceError as error:
        return refusal(error.status, error.code, error.message)
    # 그 탭이 오래 고치지 않아 버린 편집본 알림 · 버릴 번호 표지 · 이어 쓸 설비 쌍(draft_life).
    from capa_simulation.api import admin_access, draft_life, ops_alerts

    expired_notes, drafts = draft_life.shell_parts(scenario_save._who())
    # 운영 알림 — 지금 `app.py` 가 모든 화면 회차 앞에 내는 개발자 상태 알림(시작 점검 · 화면 오류 ·
    # 부하 · BigDataQuery 토큰 넷 · 동기화) · 로그인 최대 시간 10분 전(AD-20, ops_alerts)과 접속
    # 운영 틀 알림(통합인증 · 접속 명단, admin_access). 낼 일이 없는 서버(개발 · 합성 표본)는 빈
    # 목록이라 지문 덩이 그대로다.
    items = [
        shell_status.schema_ahead_note(database()),
        *expired_notes,
        *ops_alerts.frame_notes(),
        *admin_access.shell_notes(),
    ]
    blocks = {"shell/alerts": {"items": items}}
    equipment = shell_status.equipment_session()
    data = {
        "header": shell_status.header(source),
        # 설비 시나리오를 읽는 화면만 머리 띠 아래 줄 끝에 붙인다(화면 목록 `equipment_scenario`).
        "equipment": shell_status.equipment_suffix(equipment),
        "equipment_row": shell_status.equipment_row(equipment),
        "conditions": shell_status.conditions(source, selected),
        # 계산 앞에 조회기간을 정하는 화면이 다시 읽는 동안의 조회기간 줄 표지(「✓ 적용 · …」).
        "period_early": shell_status.period_early(source, selected),
        "credits": shell_status.credits(),
        # 「정본 아님」 표지의 알림 코드(정본이 아닌 데이터로 뜬 서버만 — 아니면 None).
        "canon": shell_status.canon_code(),
        "drafts": drafts,
        # 앱 정보 카드 셋째 줄(통합인증 켜짐 — 「이 등급으로 보기」 표지 · 끝내기 포함).
        "credits_sso": grade_preview.card_line(),
        # 공용 표시명 프로필 — 머리 칩 · 판 · 탭 풍선을 그 화면 글자로(지금 _label_of).
        "process_labels": shell_status.process_labels(database()),
        # 서버 재시작 표지(GL-07) — 탭이 앞서 받은 부트 표지와 다르면 바깥 틀이 알림을 띄운다.
        "boot": ops_alerts.restart_payload(),
        "blocks": blocks,
        "meta": _meta(request, selected, source),
    }
    return envelope(data, versions=_versions(source))


class _NoRevisionScene:
    """공식버전이 없어 불러온 리비전이 없는 요청 — 고른(또는 기본) 조회기간을 든다."""

    def __init__(self, selected: tuple[int, int]) -> None:
        self.selected = selected


def _static_capa(
    request: Request,
) -> tuple[Any, Any, tuple[int, int]] | _NoRevisionScene | JSONResponse:
    from capa_simulation.api import static_capa_view

    query = request.query_params
    try:
        ref = calc_entry.parse_source(query.get("source"))
        try:
            source = calc_entry.open_source(database(), ref)
        except calc_entry.NoRevision:
            return _NoRevisionScene(calc_entry.default_period(query.get("from"), query.get("to")))
        selected = calc_entry.selected_period(source, query.get("from"), query.get("to"))
    except calc_entry.SourceError as error:
        return refusal(error.status, error.code, error.message)
    return source, static_capa_view.compute(source, selected), selected


def static_capa_view_route(request: Request) -> JSONResponse:
    """Static Capa 화면 값 묶음(D01). 공식버전이 없으면 거절이 아니라 200 과 함께 그 장면 덩이
    (빈 상태 회색 줄 · `SC-01` · 「올라온 리비전 없음」 — 결정 9)."""
    from capa_simulation.api import static_capa_view

    opened = _static_capa(request)
    if isinstance(opened, JSONResponse):
        return opened
    if isinstance(opened, _NoRevisionScene):
        data = {
            "blocks": static_capa_view.no_revision_blocks(database(), opened.selected),
            "meta": _meta(request, opened.selected, None),
        }
        return envelope(data)
    source, done, selected = opened
    data = {
        "blocks": static_capa_view.blocks(source, done, selected),
        "meta": _meta(request, selected, source),
    }
    return envelope(data, versions=_versions(source))


def me(request: Request) -> JSONResponse:
    """「나」 — 신원 · 실제 등급 · 화면 등급(「이 등급으로 보기」 를 따른다) · 통합인증 모드(화면은
    이 값으로 단추를 잠글 뿐, 벽은 서버다)."""
    from capa_simulation.api import grade_preview

    cfg = runtime.config()
    caller = grades.caller()
    held = request_context.current()
    identity = held.identity if held is not None else None
    return envelope(
        {
            "signed_in": identity is not None,
            "loginid": identity.loginid if identity is not None else None,
            "name": identity.name if identity is not None else None,
            "dept": identity.dept if identity is not None else None,
            "grade": caller.grade,
            "grade_label": grades.GRADE_LABELS[caller.grade],
            "unrestricted": caller.unrestricted,
            "sign_in_ended": caller.ended,
            "sso": cfg.mode.value,
            "operational": cfg.operational,
            "tab": held.tab if held is not None else None,
            **grade_preview.me_fields(),
        }
    )


async def not_found(request: Request) -> JSONResponse:
    return JSONResponse(
        {"data": None, "alerts": [], "versions": {}, "error": "not_found"}, status_code=404
    )


class ApiHeaders:
    """창구 응답마다 공통 머리를 단다(순수 ASGI)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                names = {bytes(key).lower() for key, _value in message.get("headers", [])}
                extra = [(key, value) for key, value in API_HEADERS if key not in names]
                message["headers"] = [*message.get("headers", []), *extra]
            await send(message)

        await self.app(scope, receive, with_headers)


def api_app() -> ASGIApp:
    """`/api/v1` 아래에 꽂는 창구 묶음."""
    # 화면 갈래 창구 — 늦은 import(서버 기동 때 화면마다 무거운 계산 모듈을 들이지 않게).
    from capa_simulation.api import (
        admin_area,  # Admin Area
        admin_diag,
        availability_gap_view,  # 가용설비 현황 › Summary › Static 대비 일정
        available_equipment_view,
        calculation_result_view,
        constraint_simulation_view,
        equipment_drafts,
        equipment_loader,  # 설비 마스터 불러오기 줄 재료(읽기 — 지문 덩이)
        equipment_main_view,  # 가용설비 현황 › Summary › Main 호기 현황 · 비가동 호기
        equipment_scenario_archive,  # 설비 시나리오 보관 · 되살리기 · 영구 삭제
        equipment_scenario_compare,  # 시나리오 관리 › 설비 시나리오 › 견주기
        equipment_scenario_tools,
        equipment_tables,  # 설비 마스터 비가동 일정 작은 편집표 · 엑셀·CSV 넣기 · 양식
        equipment_units,  # 설비 마스터 오른쪽 칸 · 기존 보유대수 작은 편집표
        home_settings,
        home_view,
        improve_view,  # 개선 카드 창구
        intro_view,  # 입장 화면 · Summary · 티저 섬
        production_plan,
        scenario_mgmt,  # 시나리오 관리 · 사이드바 조건 팝업
        scenario_save,  # 사이드바 시나리오 팝업의 편집본 상태 · 버리기 · 저장
        shell_changes,  # 머리 변경 칩 · 화면 탭 점 · 떠나기 확인
        shortening_view,  # 필요 단축 일정(화면 갈래)
        standard_target_view,
        start_check_view,  # Admin 서버 시작 점검 · 배포 확인
        stop_panel_view,  # 화면 오류 멈춤 판(참고 번호 · 판 글)
        table_csv,  # 읽기 표 도구 막대 CSV(지금 st.dataframe 내려받기와 같은 바이트)
    )
    from capa_simulation.api import improve_views as improve_read_views
    from capa_simulation.api import reference_data as reference_data_view
    from capa_simulation.api import space_status as space_status_view

    routes = [
        Route("/me", me, methods=["GET"]),
        Route("/shell/manifest", shell_manifest_view, methods=["GET"]),
        Route("/guides/{screen}", guide_view, methods=["GET"]),
        Route("/shell/status", shell_status_view, methods=["GET"]),
        *shell_changes.ROUTES,
        *stop_panel_view.ROUTES,
        Route("/views/static-capa", static_capa_view_route, methods=["GET"]),
        # 바닥 셋 — 편집 표(서버 편집본) · Space 편집기 섬 · 그림. 모르는 주소 404 보다 앞에 둔다.
        *grid_drafts.routes(),
        *space_editor.routes(),
        *space_status_view.routes(),
        *figures.ROUTES,
        # 웨이브 A — VOC · 실행 관리 · 모듈 · 자리 상자.
        *voc_view.ROUTES,
        *improve_view.ROUTES,
        *execution_management_view.ROUTES,
        *internal_modules_view.ROUTES,
        *pending_view.ROUTES,
        *calculation_result_view.routes(),
        *standard_target_view.routes(),
        *process_detail_view.routes(),
        *constraint_simulation_view.ROUTES,
        *shortening_view.routes(),
        *home_view.ROUTES,
        *home_settings.routes(),
        *reference_data_view.routes(),
        *production_plan.routes(),
        *scenario_save.routes(),
        *scenario_mgmt.routes(),
        *available_equipment_view.ROUTES,
        *availability_gap_view.ROUTES,
        *equipment_main_view.ROUTES,
        *equipment_drafts.ROUTES,
        *equipment_loader.ROUTES,
        *equipment_units.ROUTES,
        *equipment_tables.ROUTES,
        *admin_area.routes(),
        *admin_diag.routes(),
        *start_check_view.routes(),
        *intro_view.routes(),
        # 설비 시나리오 쓰기 · 사이드바 설비 시나리오 팝업 · 미저장 표지(3차 eq-scenario).
        *equipment_scenario_tools.routes(),
        *equipment_scenario_archive.routes(),
        *equipment_scenario_compare.routes(),
        *improve_read_views.ROUTES,
        # 읽기 표 도구 막대 CSV — 화면 값 창구를 같은 머리로 다시 불러 그 표의 원본 프레임을 잡는다.
        *table_csv.ROUTES,
        Route("/{rest:path}", not_found, methods=ALL_METHODS),
    ]
    from capa_simulation.api.draft_life import DraftLife
    from capa_simulation.api.draft_mark import DraftMark
    from capa_simulation.api.equipment_scenarios import EquipmentPairGate

    # 편집본 수명(DraftLife)은 쌍 머리를 읽은 뒤 — 쌍 머리 없는 요청을 이어 쓸 쌍으로 읽는다.
    return ApiHeaders(RequestDay(DraftMark(EquipmentPairGate(DraftLife(Starlette(routes=routes))))))
