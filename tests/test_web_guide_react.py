# Purpose: 새 화면 Guide 판(원문에 새 화면에서 달라진 글만 갈아 끼움)이 원문과 짝이 맞고
# 새 서버만 그 판을 내는지 지킨다.

"""새 화면 Guide 판(`api.guide_react` — 2026-12-13 보드 D6-BULK ④ 가 「새 화면 판 글 따로」).

두 앱이 한 원문(`guides/<화면 id>.md`)을 읽는다. 새 서버 창구만 새 화면 판 갈아 끼움을 얹고, 지금 앱
원문 · Guide(`page_guide`)는 그대로다. 갈아 끼울 원문 조각은 원문에 꼭 한 번 있어야 한다 — 원문 그
자리를 고치면 이 시험이 실패해 짝을 같이 고치게 한다(원문의 다른 줄은 두 판이 함께 쓴다).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation.api import react_words as words
from capa_simulation.api.guide_react import (
    EDITS_DIR,
    UNFINISHED,
    parse_edits,
    react_guide,
    screen_edits,
)
from capa_simulation.api.guide_text import guide_tree, unsupported
from capa_simulation.api.host import create_host
from capa_simulation.api.react_words import RENAMED, react_words
from capa_simulation.auth import request_context

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / "src" / "capa_simulation" / "guides"


@pytest.fixture
def app(tmp_path: Path) -> Any:
    return create_host(tmp_path)


def _source(screen: str) -> str:
    return (GUIDES / f"{screen}.md").read_text(encoding="utf-8")


SCREENS = sorted(path.stem for path in EDITS_DIR.glob("*.md"))


def test_edit_lists_belong_to_guides_and_parse_into_pairs() -> None:
    """짝 목록은 원문이 있는 화면에만 있고, 짝 표지 줄 수가 맞아 하나도 흘리지 않는다. 짝 목록은
    새 서버 쪽(`api/`)에 두고 지금 앱 원문 자리(`guides/`)에는 새 화면 몫을 두지 않는다."""
    assert EDITS_DIR == ROOT / "src" / "capa_simulation" / "api" / "guide_react_edits"
    assert not (GUIDES / "react").exists()
    assert SCREENS == [
        "admin_area",
        "available_equipment_status",
        "calculation_result",
        "constraint_simulation",
        "home",
        "process_capa_detail",
        "reference_data",
        "required_shortening",
        "scenario_management",
        "space_status",
        "standard_target_capa",
    ]
    for screen in SCREENS:
        assert (GUIDES / f"{screen}.md").is_file()
        text = (EDITS_DIR / f"{screen}.md").read_text(encoding="utf-8")
        pairs = parse_edits(text)
        assert len(pairs) == text.count("\n<<<< 원문\n") == text.count("\n==== 새 화면\n")
        assert len(pairs) == text.count("\n>>>>\n") and all(old and new for old, new in pairs)
    assert parse_edits("머리\n<<<< 원문\n가\n나\n==== 새 화면\n다\n>>>>\n") == [("가\n나", "다")]


def test_mb_reset_2_the_gap_guide_says_clear_the_unit_filter() -> None:
    """보드 MB-RESET ② — 가용설비 새 화면 판 Guide 는 Static 대비 일정 호기 필터 단추를 「호기 필터
    지우기」 로 쓰고 지금 앱 원문은 「호기 필터 초기화」 그대로다."""
    assert RENAMED["호기 필터 초기화"] == "호기 필터 지우기"
    source = _source("available_equipment_status")
    shown = react_guide("available_equipment_status", source)
    assert "**호기 필터 지우기** 는 전부 풉니다" in shown and "호기 필터 초기화" not in shown
    assert "**호기 필터 초기화** 는 전부 풉니다" in source


@pytest.mark.parametrize("screen", SCREENS)
def test_every_edit_matches_the_source_exactly_once(screen: str) -> None:
    """원문 조각은 원문에 꼭 한 번 — 갈아 끼운 판은 이 풀이가 아는 꼴만 쓴다."""
    source = _source(screen)
    pairs = screen_edits(screen)
    missing = [old[:40] for old, _new in pairs if source.count(old) != 1]
    assert missing == [], f"{screen}.md 에서 꼭 한 번 나오지 않는 원문 조각 — 짝을 같이 고친다"
    shown = react_guide(screen, source)
    assert shown != source
    assert unsupported(shown) == []
    for old, new in pairs:
        assert old != new and new in shown


def test_mb_reset_3_new_screen_guides_say_clear_the_input() -> None:
    """보드 MB-RESET ③ — 새 화면 판 Guide 는 월별 확보율 기준 단추를 「입력 지우기」 로 쓰고(월별
    확보율 기준 · HOME 접속 등급 표), 그 단추 뒤를 「지운 뒤」 로 쓴다. 지금 앱 원문은 「입력
    초기화」 · 「초기화 뒤」 그대로다."""
    assert RENAMED["입력 초기화"] == "입력 지우기"
    source = _source("standard_target_capa")
    shown = react_guide("standard_target_capa", source)
    assert "- **입력 지우기** — 저장된 주차별 가용설비를" in shown and "초기화" not in shown
    assert "(지운 뒤 내려받는 양식은 모두 빈칸입니다)" in shown
    assert "- **입력 초기화** —" in source and "(초기화 뒤 내려받는" in source
    assert "가용설비 붙여넣기 · 입력 지우기 |" in react_guide("home", _source("home"))


def test_n1_new_screen_guides_say_undo_as_one_step_back() -> None:
    """낱말 N-1 — 새 화면 판 Guide 는 한 걸음 거꾸로를 「되돌리기」 로 쓰고 지금 앱 원문은
    「실행 취소」 그대로다."""
    assert RENAMED["실행 취소"] == "되돌리기"
    space = react_guide("space_status", _source("space_status"))
    assert "`되돌리기` 한 번" in space and "`실행 취소` 한 번" in _source("space_status")
    assert react_words("**선택** · `실행 취소`") == "**선택** · `되돌리기`"


def test_the_compare_panel_is_only_in_the_new_screen_guide() -> None:
    """설비 시나리오 「견주기」 는 새 화면에만 있다 — 지금 앱 원문은 그대로이고 새 화면 판만 표 셋과
    엑셀을 적는다."""
    from capa_simulation.components.equipment_compare_workbook import (
        AVAILABILITY_SHEET,
        CHANGES_SHEET,
        ONE_SIDED_SHEET,
    )

    source = _source("scenario_management")
    shown = react_guide("scenario_management", source)
    words = ("**견주기**", "**엑셀로 받기**", CHANGES_SHEET, ONE_SIDED_SHEET, AVAILABILITY_SHEET)
    assert all(word in shown and word not in source for word in words)
    assert "시나리오끼리 일정 비교는 다음 단계" in source and "일정 비교는 다음" not in shown


def test_mb_reset_4_the_register_guide_says_clear_the_input() -> None:
    """보드 MB-RESET ④ — 시나리오 관리 새 화면 판 Guide 는 등록 단추를 「선택 해제 · 입력
    지우기」 로 쓰고 지금 앱 원문은 「선택 해제 · 폼 초기화」 그대로다."""
    assert RENAMED["선택 해제 · 폼 초기화"] == "선택 해제 · 입력 지우기"
    source = _source("scenario_management")
    shown = react_guide("scenario_management", source)
    assert "**선택 해제 · 입력 지우기** 를 누르면" in shown and "폼 초기화" not in shown
    assert "**선택 해제 · 폼 초기화** 를 누르면" in source


def test_the_archive_box_says_revive_only_in_the_new_screen() -> None:
    """Capa 시나리오 보관함에서 꺼내는 단추는 새 화면만 「되살리기」(설비 시나리오 보관함과 같은
    말)다. 새 화면 판 Guide 와 공식버전 없음 알림이 그 이름을 가리키고, 같은 화면의 「이
    리비전으로 되돌리기」 와 지금 앱 글은 그대로다."""
    from capa_simulation import page_bootstrap

    source = _source("scenario_management")
    shown = " ".join(react_guide("scenario_management", source).split())
    plain = " ".join(source.split())
    for place in (
        "보관함 **{}** · 줄 옮기기",
        "보관함 **{}**. 남이 만든",
        "`보관함` 의 **{}** 를 먼저",
        "보관본을 고르고 **{}** 또는",
    ):
        assert place.format("되살리기") in shown and place.format("되돌리기") in plain, place
    assert "`보관함` 에서 되살린 뒤" in shown and "`보관함` 에서 되살릴 수 있습니다" in shown
    assert "이 리비전으로 되돌리기" in shown
    assert "보관 · 되살리기 · 리비전 이름" in react_guide("home", _source("home"))
    told = [
        text
        for by_grade in (
            page_bootstrap._MISSING_OFFICIAL_TEXTS,
            page_bootstrap._EDITOR_MISSING_OFFICIAL_TEXTS,
            page_bootstrap._VIEWER_MISSING_OFFICIAL_TEXTS,
        )
        for text in by_grade["archived_only"]
    ]
    assert all("되돌리기" in text for text in told)
    assert all("되살리기" in text and "되돌" not in text for text in map(react_words, told))


def test_space_guide_tells_the_new_screen_save_row() -> None:
    """Space 새 화면 판 — 「배치 편집」 켜기 자리(저장 줄 왼쪽 끝 · 도면 첫 줄 왼쪽
    끝), 「버리기 ▾」 › 「편집 취소」 · 「모두 버리기」, 화면 고정 중에도 남는 저장 줄
    (① 가), 칸 연 채 「적용」 한 번(③ 가), 버린 칸 값의 막음 알림을 걷음(② 나). 섬
    「처음 상태로」 · 사이드바 토글 · 「저장 안 한 배치 변경」 상자 서술은 없다. 지금 앱
    원문은 그대로다."""
    source = _source("space_status")
    shown = react_guide("space_status", source)
    for phrase in (
        "#### 배치 편집 — 저장 줄 왼쪽 끝 켜기",
        "도면 첫 줄(층 기준일 줄 · FAB 도구\n줄) 왼쪽 끝",
        "`버리기 ▾` › `편집 취소`",
        "`모두 버리기`",
        "고정 중에도 저장 줄이 틀 안에 남아",
        "칸을 확정하고 그 칸까지 한 번에 적용합니다",
        "풀린 것으로 걷힙니다",
        "저장 줄 왼쪽 끝, 저장 줄이 없으면 도면 첫 줄 왼쪽 끝",
        "- **도면** — 캔버스 폭·높이는 배치 편집 왼쪽 칸 「캔버스」 에서 바꿉니다",
    ):
        assert phrase in shown, phrase
    for phrase in (
        "처음 상태로",
        "본문 상자",
        "**배치 편집** 토글",
        "「저장 안 한 배치 변경」 상자",
        "**저장 안 한 배치 변경** 상자",
        "#### 배치 편집 — 사이드바",
    ):
        assert phrase not in shown, phrase
    assert (
        "처음 상태로" in source and "#### 배치 편집 — 사이드바 「Space 도면」 상자의 토글" in source
    )


def test_n7_new_screen_guides_say_files_are_taken_and_put() -> None:
    """낱말 N-7 — 새 화면 판 Guide 는 파일을 「내려받기 · 올리기」 로 쓰고 지금 앱 원문은
    「다운로드 · 업로드」 그대로다. 「CSV 양식 다운로드」 는 「CSV 양식 내려받기」 이고(「양식
    다운로드」 로 먼저 갈리지 않음), 이름이 아닌 꼴(「다운로드 양식」)은 「내려받은 양식」 이다."""
    from capa_simulation.api.react_words import CSV_DOWNLOAD_LABEL, CSV_TEMPLATE_LABEL

    assert (CSV_DOWNLOAD_LABEL, CSV_TEMPLATE_LABEL) == ("CSV 내려받기", "CSV 양식 내려받기")
    admin = react_guide("admin_area", _source("admin_area"))
    assert "`CSV 내려받기` 옆" in admin and "`CSV 다운로드` 옆" in _source("admin_area")
    assert react_words("「CSV 양식 다운로드」로 다시 받아") == "「CSV 양식 내려받기」로 다시 받아"
    assert react_words("열이 다운로드 양식과 다릅니다") == "열이 내려받은 양식과 다릅니다"
    assert react_words("또는 CSV 파일 업로드") == "또는 CSV 파일 올리기"


def test_ma_words_4_the_calc_menu_item_is_csv_like_the_static_gap_menu() -> None:
    """보드 MA-WORDS ④ — 산출 결과 「내려받기 ▾」 메뉴 안 CSV 항목은 「CSV」(Static 대비 일정
    「내려받기 ▾」 메뉴와 같은 이름)이고 메뉴 밖 홑 단추 · 제외 목록 단추는 「CSV 내려받기」
    그대로다. 새 화면 판 Guide 도 메뉴 항목을 「CSV」 로 쓰고, 지금 앱 원문은 「CSV 다운로드」
    그대로다."""
    from capa_simulation.api.calculation_result_view import texts_block

    texts = texts_block()
    assert (texts["csv_menu"], texts["csv"]) == ("CSV", "CSV 내려받기")
    gap = ROOT / "frontend/src/screens/available_equipment_status/Gap.tsx"
    assert "{ label: 'CSV', href: gapFileHref('units.csv'" in gap.read_text(encoding="utf-8")
    calc = react_guide("calculation_result", _source("calculation_result"))
    assert "메뉴에 `CSV` 와 함께 있는 `시트 엑셀`" in calc
    assert "메뉴에 `CSV 다운로드` 와 함께" in _source("calculation_result")


def test_only_the_new_server_serves_the_new_screen_guide(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """새 서버 Guide 창구는 새 화면 판을 글 나무로 내고, 갈아 끼움이 없는 화면은 원문 그대로다.
    만드는 중인 기능의 글은 「구현 중 화면」 이 막힌 사람에게는 얹지 않는다. 지금 앱 Guide
    (`page_guide`)는 이 판을 읽지 않는다."""
    source = _source("space_status")

    def served() -> Any:
        return json.loads(http(app, "GET", "/api/v1/guides/space_status").body)["data"]["blocks"]

    assert served() == guide_tree(react_guide("space_status", source, unfinished=True))
    assert served() != guide_tree(source)
    with monkeypatch.context() as held:
        held.setattr(
            request_context, "screen_allowed", lambda action: action != "screen.unfinished"
        )
        assert served() == guide_tree(react_guide("space_status", source))
    plain = json.loads(http(app, "GET", "/api/v1/guides/static_capa").body)["data"]
    assert plain["blocks"] == guide_tree(_source("static_capa"))
    page_guide = (ROOT / "src/capa_simulation/components/page_guide.py").read_text(encoding="utf-8")
    assert "guide_react" not in page_guide


def test_n9_new_screen_guides_say_selection_is_cleared() -> None:
    """낱말 N-9 — 새 화면 판 Guide 는 고른 것을 풂을 「선택 해제」 로 쓰고 지금 앱 원문은
    「선택 풀기」 그대로다."""
    sources = {path.stem: path.read_text(encoding="utf-8") for path in GUIDES.glob("*.md")}
    named = [stem for stem, text in sources.items() if "선택 풀기" in text]
    assert named
    for stem in named:
        assert "선택 해제" in react_guide(stem, sources[stem]), stem
    assert react_words("**선택 풀기** · Esc") == "**선택 해제** · Esc"


def test_mb_reset_1_card_guides_say_clear_the_filter() -> None:
    """보드 MB-RESET ① — 산출 결과 · 기준 정보 새 화면 판 Guide 는 표 조건 카드 단추를
    「필터 지우기」 로 쓰고 지금 앱 원문은 「필터 초기화」 그대로다. 같은 이름의 Admin 접속 · 작업
    기록 카드(새 화면에 없음)와 「호기 필터 초기화」(②)는 이 줄이 갈지 않는다."""
    from capa_simulation.api.react_words import FILTER_CLEAR_LABEL

    assert FILTER_CLEAR_LABEL == "필터 지우기" and "필터 초기화" not in RENAMED
    for screen in ("calculation_result", "reference_data"):
        shown = react_guide(screen, _source(screen))
        assert "표 조건 카드의 **필터 지우기** 는" in shown and "필터 초기화" not in shown, screen
        assert "표 조건 카드의 **필터 초기화** 는" in _source(screen), screen
    assert "「필터 초기화」 는 사람" in react_guide("admin_area", _source("admin_area"))


def test_only_the_new_screen_guide_tells_of_the_ratio_revival_alert() -> None:
    """측정률을 0 이하에서 고쳐 살린 경로의 빈 칸 알림은 새 화면 창구만 낸다 — 새 화면 판 Guide 는
    알림창이 고칠 칸을 알린다고 쓰고, 지금 앱 원문은 두 앱에 다 맞는 「적용은 되지만 계산이
    멈춥니다」 까지만 쓴다."""
    source = _source("reference_data")
    shown = react_guide("reference_data", source)
    assert "비어 있으면 적용은 되지만 계산이 멈춥니다." in source
    flat = " ".join(shown.split())
    assert (
        "적용은 되지만 계산이 멈추므로, 알림창이 어느 표의 어느 달·공정을 고칠지 알려 줍니다."
        in flat
    )
    assert "어느 달·공정을 고칠지" not in " ".join(source.split())


def test_only_the_new_screen_guide_names_the_gap_view_of_the_lob_chart() -> None:
    """생산계획 LOB 의 「과부족」 보기는 새 화면에만 있는 고르기다 — 새 화면 판 HOME Guide 만 그
    이름을 대고, 지금 앱이 함께 읽는 원문에는 없다."""
    from capa_simulation.api.home_view import LOB_CHART_GAP, LOB_CHARTS

    name = dict(LOB_CHARTS)[LOB_CHART_GAP]
    source = _source("home")
    assert name not in source
    assert "막대 위 확보율 · 판정 색은 **그 달 B/N Capa ÷ 선행 반영 계획**" in source
    shown = react_guide("home", source)
    assert f"판정 색 · `{name}` 보기는 **그 달 B/N Capa ÷ 선행 반영 계획**" in shown


def test_only_the_new_screen_guides_tell_the_second_round_of_process_sharing() -> None:
    """공정 공유 2차(공용 공정을 받는 세 자리 · 달 값 칸 네 자리)는 새 화면에만 있다 — 새 화면 판
    Guide 만 그 칸 이름과 받는 만큼을 말하고, 지금 앱이 함께 읽는 원문은 상자 둘 그대로다."""
    for screen, told, boxes in (
        ("required_shortening", "**다른 화면에서 고른 공정** — ", "시작 월·끝 월"),
        ("required_shortening", "**기간** 칸(", "UPEH 적용 시작/끝"),
        ("process_capa_detail", "**UPEH 적용 기간**", "UPEH 적용 시작/끝"),
        ("constraint_simulation", "**제약 기간**", "**제약 시작 · 제약 끝**"),
        ("scenario_management", "**덧붙일 월 범위** 칸(", ""),
        ("standard_target_capa", "**주차 표와 그 CSV 만 좁힙니다**", ""),
        ("available_equipment_status", "다른 화면의 공정 거름은 그대로이고", "카드의 **공정**에서"),
    ):
        source = _source(screen)
        shown = react_guide(screen, source)
        assert told in shown and told not in source, screen
        assert boxes in source and (not boxes or boxes not in shown), screen


@pytest.mark.parametrize(
    ("screen", "told"),
    [
        ("calculation_result", "`표준 목표` 에서 고른 공정이"),
        ("reference_data", "`표준 목표` 에서 고른 공정이"),
        ("space_status", "표준 목표 에서 고른 공정이"),
        ("available_equipment_status", "표준 목표 · HOME 과 같이 씁니다"),
        ("process_capa_detail", "`표준 목표` · `제약 시뮬레이션` 에서 공정을 **하나**로"),
    ],
)
def test_guides_that_list_the_sending_screens_name_the_standard_target(
    screen: str, told: str
) -> None:
    """표준 목표 「공정」 줄에서 고른 공정도 다른 화면에 걸린다 — 공정을 보내는 화면을 낱낱이 적은
    Guide 는 새 화면 판에서 그 이름을 함께 적는다(지금 앱의 표준 목표에는 그 줄이 없다)."""
    source = _source(screen)
    assert told in react_guide(screen, source) and told not in source


def test_the_gap_tab_guide_says_how_the_process_is_released() -> None:
    """「Static 대비 일정」 은 받기만 하는 탭이라 「모든 화면에서 해제」 뒤에도 보던 공정이다 —
    무엇으로 푸는지를 같은 자리에서 말한다(공정 Capa 상세의 「보던 공정 그대로」 와 같은 동작)."""
    shown = react_guide("available_equipment_status", _source("available_equipment_status"))
    told = shown[shown.index("다른 화면의 공정 거름은 그대로이고") :][:200]
    assert "**모든 화면에서 해제**" in told and "보던 공정 그대로" in told
    assert "판의 `전체 합계` 로 풉니다" in " ".join(told.split())


@pytest.mark.parametrize(
    ("screen", "told", "now"),
    [
        ("reference_data", "새로고침에는 남습니다", "· 새로고침을 하면 사라집니다"),
        (
            "home",
            "적용 전 편집, 저장하지 않은 설비 편집은 이어집니다",
            "새 세션이라 저장 · 적용하지 않은",
        ),
        (
            "available_equipment_status",
            "탭·화면을 옮겨도 남지만 새로고침하면 사라집니다",
            "탭을 옮기면 사라집니다",
        ),
        ("available_equipment_status", "화면 탭을 닫을 때 묻습니다", "화면 탭을 옮길 때 묻습니다"),
        (
            "home",
            "화면 사이를 옮길 때는 묻지 않습니다",
            "본문 단추로 옮기면 묻지 않고 그 편집이 사라집니다",
        ),
    ],
)
def test_guides_say_what_a_refresh_keeps(screen: str, told: str, now: str) -> None:
    """새 화면은 화면을 살려 두고 편집본을 서버가 탭마다 들어, 탭 · 화면을 옮기거나 새로고침한 뒤
    남는 편집이 지금 앱과 다르다 — 새 화면 판만 그렇게 적고 지금 앱 원문은 그대로다."""
    source = " ".join(_source(screen).split())
    shown = " ".join(react_guide(screen, _source(screen)).split())
    assert told in shown and told not in source
    assert now in source and now not in shown


def test_new_screen_guides_keep_no_renamed_old_name() -> None:
    """새 화면에서 낱말 표대로 바꾼 단추 이름(`react_words.RENAMED` — 2026-12-13 보드 D0-WHEN
    W-WORDS 나, 낱말마다 한 덩이)은 새 화면 판 Guide 모두에서 옛 이름이 남지 않는다(UI-CON-02 —
    바꾼 이름을 가리키던 글도 함께). 원문이 이름 가운데서 줄을 바꾼 자리는 낱말 표가 찾지 못하므로
    줄바꿈을 걷고 본다 — 그 자리는 화면 짝 목록이 갈아 끼운다. 지금 앱 원문은 이 판이 읽기만
    한다. 만드는 중인 기능의 글을 얹은 판도 같다."""
    for path in sorted(GUIDES.glob("*.md")):
        for unfinished in (False, True):
            text = path.read_text(encoding="utf-8")
            shown = " ".join(react_guide(path.stem, text, unfinished=unfinished).split())
            left = [old for old in RENAMED if old in shown]
            assert left == [], f"{path.name} 새 화면 판({unfinished})에 옛 이름 {left}"


def test_react_words_rename_the_longest_name_first(monkeypatch: pytest.MonkeyPatch) -> None:
    """긴 옛 이름부터 갈아 끼운다 — 짧은 이름이 긴 이름의 한 토막을 먼저 갈지 않는다. 낱말 덩이가
    비면 글 그대로다."""
    monkeypatch.setattr(words, "RENAMED", {})
    assert react_words("「가나 다」 · 나 다") == "「가나 다」 · 나 다"
    monkeypatch.setattr(words, "RENAMED", {"나 다": "라", "가나 다": "마"})
    assert react_words("「가나 다」 · 나 다") == "「마」 · 라"


def test_the_guide_tells_of_the_made_up_data_only_to_those_who_see_it() -> None:
    """색 기준 「설비 상태」 · 「효율 차이」 는 「구현 중 화면」 이 열린 사람에게만 선다 — 막힌
    사람의 Guide 와 지금 앱 원문에는 그 이름도 「가상 데이터」 도 없다(없는 선택지를 설명하지
    않는다)."""
    source = _source("space_status")
    shut = react_guide("space_status", source)
    seen = react_guide("space_status", source, unfinished=True)
    for word in ("가상 데이터", "설비 상태", "효율 차이", "들여다볼 설비"):
        assert word not in source and word not in shut, word
        assert word in seen, word
    assert "#### 설비 상태 · 효율 차이 보기 — 색 기준 둘" in seen
    # 설비 상태에서 빈 상자인 호기가 효율 차이에서는 빗금인 까닭 — 실적 있는 날이 모자란다.
    assert "20일에 못 미치거나(셋업 진행중 · 보관 · 오래 멈춘 호기가 여기 듭니다)" in seen
    assert "`필요 단축` · `설비 상태` · `효율 차이`. 앞의 둘은" in seen
    # 갈아 끼운 두 자리 말고는 두 판이 같다.
    rest = seen
    for old, new in screen_edits("space_status", EDITS_DIR / UNFINISHED):
        rest = rest.replace(react_words(new), react_words(old))
    assert rest == shut


def test_unfinished_edits_match_the_source_once_and_stay_off_the_open_ones() -> None:
    """만드는 중인 기능의 짝도 원문 조각이 원문에 꼭 한 번이고, 먼저 얹는 공개 짝과 겹치지 않는다
    (겹치면 앞 짝이 글을 바꿔 뒤 짝이 조용히 빠진다). 원문이 있는 화면에만 둔다."""
    folder = EDITS_DIR / UNFINISHED
    assert [path.stem for path in sorted(folder.glob("*.md"))] == ["space_status"]
    for path in folder.glob("*.md"):
        source = _source(path.stem)
        pairs = screen_edits(path.stem, folder)
        assert len(pairs) == path.read_text(encoding="utf-8").count("\n<<<< 원문\n") > 0
        spans = []
        for old, new in [*screen_edits(path.stem), *pairs]:
            assert source.count(old) == 1 and old != new, old
            begin = source.index(old)
            spans.append((begin, begin + len(old)))
        spans.sort()
        assert all(left[1] <= right[0] for left, right in zip(spans, spans[1:], strict=False))


def test_the_space_guide_tells_what_the_3d_view_now_shares_with_the_drawing() -> None:
    """「3D 보기」 절 — 면 색과 덧표시가 도면과 같고, 고른 설비로 다가서며, 필요 단축의
    공정 칩은 3D 에서도 누른다. 데이터 창은 설비를 덮지 않게 곁에 서고, 큰 지도 풍선은 덧표시도
    말한다. 새 화면 판 Guide 의 절이고 막힌 사람 · 개발자 판 모두에 선다."""
    source = _source("space_status")
    for unfinished in (False, True):
        shown = react_guide("space_status", source, unfinished=unfinished)
        part = " ".join(
            shown[shown.index("#### 3D 보기") : shown.index("#### 레이아웃 인쇄")].split()
        )
        for told in (
            "면 색 · 지연 · 보관 · 필요 단축 색과 흐림은 도면 그대로",
            "**정지 중** 은 상자에 빗금, **운영 비가동** `II` · **미확인** `!`",
            "도면에서 설비를 고른 채 켜면 걷기는 그 설비 앞에 서고",
            "맨 위 `필요 단축` 줄이 당길 날수와 남은 날입니다",
            "정지 중은 빗금으로 그리고(큰 지도에는 `II` · `!` · 날수 글도)",
            "「호기 정보」 창은 도면에서 씁니다",
            "필요 단축의 `이 층 공정` 칩은 3D 에서도 누릅니다",
            "그 위에 필요 단축의 범례 줄과 순회 중의 순회 띠",
            "누른 설비 곁에 뜹니다",
            "단계(와 테 · 덧표시 이름)",
        ):
            assert told in part, (unfinished, told)
        assert "필요 단축 강조는 도면에서" not in part


def test_only_the_new_screen_guide_tells_the_3d_view() -> None:
    """「3D 보기」 는 새 화면에만 있는 토글이다 — 지금 앱이 함께 읽는 원문에는 「3D」 가 한
    곳도 없고(없는 토글 · 없는 절을 말하지 않는다 — 연결 층은 「→ C1 2F」 가 붙는 데까지),
    새 화면 판 Guide 는 막힌 사람 · 개발자 판 모두 사이드바 토글 · 절 · 3D 기준일 칸 · 통로로
    층 옮기기를 말한다(짝 목록이 더한다)."""
    source = _source("space_status")
    assert source.count("3D") == 0
    # 「3D」 낱말 없이 3D 에만 있는 것을 말하는 글도 원문에 두지 않는다.
    for only_3d in ("걷기", "둘러보기", "순회", "통로", "데이터 창", "이름판"):
        assert only_3d not in source, only_3d
    assert "이은 반입구·문\n    곁에 「→ C1 2F」 가 붙습니다.\n" in source
    for unfinished in (False, True):
        shown = react_guide("space_status", source, unfinished=unfinished)
        for told in (
            "- **3D 보기** — 켜면 층 도면 자리에 그 층이 3D 로 섭니다(아래 「3D 보기」).",
            "(아래 「기준일 페이더」 — 3D 보기에서는 칸 왼쪽 아래 기준일 칸, 아래 「3D 보기」)",
            "줄이 서고(3D 보기에서는\n  기준일 칸이 「… · 오늘 고정」 한 칸으로 잠깁니다)",
            "3D 보기에서 그리로 들어서면 그 층으로 옮깁니다(위 「3D 보기」).",
        ):
            assert told in shown, (unfinished, told)
        assert shown.index("#### 3D 보기 — 사이드바 「Space 도면」 상자의 토글") < shown.index(
            "#### 레이아웃 인쇄 — 층 도면 도구 줄"
        )
