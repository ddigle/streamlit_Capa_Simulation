# Purpose: 첫 로딩을 입장 화면으로 덮고, 다 그려지면 Home(원래 화면)·Summary(요약)로 들인다.

"""첫 접속 입장 화면(인트로 오버레이)과 Summary 요약 화면.

HOME 첫 로딩은 몇 초가 걸린다. 그동안 빈 화면이 반쯤 그려지는 대신 메인 심볼(C 링 + 3×3 다이)과
`S.PKG CAPA` 워드마크가 나타나 원형으로 화면 전체로 펼쳐지고, 입장 화면이 단계 막대로 진행을 보여
준다. 앱이 다 그려지면 단추 둘이 켜진다. 머리 줄의 작은 심볼은 떠오르며 그려지고(그리며 모이기),
아직 읽는 동안 C 의 틈이 돌며 다이를 켜다가(검사 스캔) 준비되면 한 번 돌고 멈춘다(반동 스핀).

- **Home** — 원래 화면(HOME 등)으로 들어간다. 누른 단추에서 원이 퍼지며 앱이 드러난다.
- **Summary** — 같은 오버레이 안에서 **최신 공식버전의 여섯 달 요약**을 모션으로 그린다(역할
  분리: 앱 안은 상세, 이 화면은 요약 — 2026-10-02 사용자 결정). 타이틀·로딩 막대가 위로 빠지고,
  Summary 는 Home 밑으로 접히고, Home 은 심볼·라벨(앱 이름 두 줄) 옆으로 옮겨 라벨 위 줄과 같은
  글자가 되며, 웨이퍼는 제자리·같은 속도로 돌면서 20% 무채색으로 흐려진다. 그 위에 생산계획 선·B/N
  확보율 막대(부족 대수)·월별 시트(Density·Wafer 계획·제품 비중 도넛)가 차례로 조립된다. 값은
  `components/intro_summary.py` 가 따로 보낸다 — 공식버전의 모든 달이고 화면은 여섯 달 창(기본은
  지난달부터)을 그린다. 머리 칩 오른쪽 기간 글자 옆 −·+ 가 창을 한 달씩 옮긴다(2026-11-02 사용자
  요청(검수표) home-02 — rerun 없이 브라우저 안에서, 고른 창은 이 탭의 sessionStorage).
- **바탕 영상** — 런치 영상 여러 편(`static/intro/` — `INTRO_VIDEOS`)이 커버 바탕 전체에 소리 없이
  깔린다(2026-12-01 영상으로 바꿈 · 2026-12-02 여러 편 무작위 · 2026-12-03 사용자 요청 — 오른쪽
  카드가 아니라 바탕에). 인트로 장면의 원형 펼침이 웨이퍼 맵 대신 영상을 열고, 장면이 글자 자리에
  그늘을 얹어 타이틀 · 단계 막대 · 단추가 읽힌다. 넓은 화면의 커버 배치 · 모양은 편마다 다르다(꼴 —
  `INTRO_VIDEOS` 셋째 칸, 2026-12-04 사용자 요청) — 편이 바뀌면 커버가 잠깐 옅어졌다가 새 꼴로 다시
  선다. 펠트 · 픽셀은 같은 편의 커버 판(`INTRO_COVER_CUTS`, 2026-12-05 사용자 요청)이 커버 자리를
  비워 두고 둘레를 그려 글자가 영상의 한 부분처럼 선다 — 넓은 화면의 바탕에만 깔고 전체 화면 틀은
  원래 판이다. 펠트 커버 판은 꼴이 서는 창(폭 1024 · 높이 576px 이상)에서 잘리지 않게 통째로 보이고
  남는 띠는 영상 가장자리 색으로 잇는다(2026-12-16 사용자 요청 — 편집기가 가장자리까지 차 있어 창
  비율 따라 머리 줄 · 타임라인이 잘렸다). 첫 장면 그림은 바탕이 처음 도는 장면이다 — 검은 화면에서
  밝아지며 여는 지평선 둘은 다 밝아진 장면부터 돈다(`INTRO_START_AT`). 처음 고르는 편은 무작위이되
  이 브라우저가 바로 전에 띄운 편(`localStorage`)은 빼고, 한 편이 엔드 카드(앱 이름 · 심볼 — 커버
  타이틀이 같은 일을 한다) 앞에 닿으면 로딩 중에는 목록 차례로 다음 편으로 넘어가고, 들어갈 수 있게
  된 뒤(`Home` 이 켜진 뒤)에는 그 편을 처음부터 다시 돈다 — 다른 편은 `다음 영상` 으로 목록 차례대로
  본다(끝에서는 처음으로, 2026-12-16 사용자 요청). 단추 줄(자리는 꼴마다)은 몇째 편인지(점) ·
  `소리 켜기` · `다음 영상` · `크게 보기`이고, `크게 보기`(와 셋째 단추 `Introduce`)는 같은 오버레이
  안 전체 화면 틀에 지금 편을 소리와 함께 끝까지 띄운다 — 누른 단추에서 원이 퍼지고, 머리 `←`·`Esc`
  는 원이 그 단추로 접히며 커버로, `Home` 은 곧장 앱으로 간다. 커버를 떠나면(Home · Summary · 감춤)
  멈추고 소리를 끈다 — 오버레이는 걷지 않고 감추므로 두면 앱 뒤에서 계속 돈다. Summary 에서는 바탕이
  멈춘 채 무채색으로 가라앉고, 커버로 돌아오면 소리 없이 이어 돈다. 동작 줄이기를 켠 브라우저는 그림
  한 장(첫 장면 그림 — 첫 장면이 어두운 픽셀은 따로 둔 정지 그림)에서 기다리고, 영상을 하나도 받지
  못하면 바탕은 웨이퍼 맵으로 돌아간다. 목록은 처음 뜰 때의 값(`videos` — 있는 파일의 정적 서빙
  주소와 끝으로 보는 초)에 실려 로딩 내내 바탕에 선다. 주소 끝에는 내용 지문(`?v=` — sha256 앞
  8자)이 붙는다 — 두 서버 모두 정적 파일에 캐시 기한 없이 ETag 만 주어, 이름은 같고 내용만
  바뀐 파일을 전에 본 브라우저가 묻지 않고 옛 캐시에서 꺼냈다. 운영 서버에서도 누구에게나
  선다(2026-12-02 사용자 결정 — 2026-11-24 의 「개발자에게만」 을 거뒀다. 펠트 영상 속 앱 화면은
  합성 표본 수치이고 영상 안에 그 표지가 늘 떠 있다).

원래 화면으로 들어간 뒤에는 사이드바 머리칸의 앱 이름 라벨(`S.PKG CAPA` / `AX Management` 두 줄 —
`intro_summary.summary_label_script`)이 같은 요약을 다시 연다 — 화면이 그 라벨 속으로 접히며
요약이 드러난다. 오버레이는 걷지 않고 감춰 둔다(워커는 멈추고 캔버스는 1px 로 줄인다).

**어떻게 덮는가.** Components v2 하나를 `app.py` 맨 앞(부트스트랩 전)에 그린다. 그 JS 가
`document.body` 에 자기 호스트를 붙여 거기에 그린다 — 컴포넌트 칸 안에 그리면 Streamlit 머리말·
사이드바의 쌓임 맥락 아래에 깔린다. 칸 자체는 `_HIDE_STYLE` 로 접어 본문에 틈을 남기지 않는다.

**로딩에 끊기지 않게.** 첫 로딩 동안 메인 스레드는 Streamlit 이 HOME 의 표·그림을 그리느라
수백 ms 씩 막힌다(8514 실측 최대 0.5초). 그래서 심볼·워드마크·원형 펼침·웨이퍼 맵과 **Summary 의
차트(선·막대·시트·도넛·숫자 세기)** 는 JS 의 `scene()` 이 **워커의 OffscreenCanvas** 에 그린다.
HTML 로 둔 글자·단추·행 이름은 합성기가 돌리는 투명도·이동만 쓰고 시작 시각을 미리 예약한다(같은
부하에서 장면 프레임 최대 간격 0.48초 → 66ms). 요약 값은 로딩 중에 미리 받아 워커가 글꼴·배치까지
마쳐 둔다 — 누른 뒤에는 그리기만 한다. 워커를 못 쓰면 같은 장면을 메인 스레드에서 돌린다.

**언제 켜는가.** 파이썬은 「다 그렸다」를 알릴 수 없다. `st.stop()` 뒤로는 어떤 요소도 브라우저에
닿지 않고(13개 화면이 멈춘다), 오류로 끝난 실행도 마찬가지다. 그래서 JS 가 앱 뿌리의
`data-test-script-state` 가 `notRunning` 이 되는 것을 본다. 단계 막대는 요약 데이터가 닿은 것과
HOME 본문의 `LoadingProgress` 막대 퍼센트를 읽어 채운다(`_steps`). 둘 다 비공식 화면 속성이라
Streamlit 을 올릴 때 브라우저로 확인한다 — 속성이 사라져도 인트로 뒤 바로 단추가 켜질 뿐 앱을
가두지 않는다.

**한 탭에 한 번.** Home 로 들어가면 `sessionStorage` 에 적는다. 테마 버튼·새로고침은 새 세션을
만들지만 같은 탭이라 다시 띄우지 않는다. 주소의 테마 인자가 고른 테마와 다르거나 없을 때(첫 방문·옛
북마크·남이 보낸 링크)와 지금 경로의 Streamlit 테마 키가 앱 키와 다를 때 `theme_toggle` 이 한 번
새로고침한다. JS 가 그 스크립트와 **같은 규칙**(등록 JS 앞에 붙인 `THEME_RULE_SCRIPT`)으로 미리
알아채고 — 그 스크립트가 먼저 돌아 이미 새로고침을 걸었으면 창에 남긴 표지(`__capaThemeReloading`)로
알아챈다 — 그 사이에는 앱 바탕색 한 장만 보여 주며 인트로를 아낀다. 끊겨 보이지 않게. 헤더에 테마
버튼이 서면(새로고침이 없다는 뜻) 바로, 실행이 끝나고 2초가 조용하거나 10초가 지나도 시작한다.

**회차마다 같은 것을 보낸다.** 등록한 HTML·CSS·JS(글꼴 포함)와 `data` 가 매 회차 같아야 Streamlit
이 같은 메시지를 다시 보내지 않고, JS 도 다시 불리지 않는다. 색은 테마와 무관한
`tokens.INTRO_PALETTE` 한 벌이고, 첫 프레임만 브라우저가 칠한 앱 바탕색을 쓴다.

**글꼴.** 워드마크·타이틀·단추·시트의 달은 Archivo 800·폭 75%, 차트 숫자는 Archivo 700·폭 100% 다.
사내망에는 외부 글꼴이 없어 이 화면이 쓰는 글자만 담은 부분 글꼴 둘(`archivo-capa.woff2`·
`archivo-capa-number.woff2`, SIL OFL 1.1 — 같은 폴더 `OFL.txt`)을 저장소에 두고, 등록 때 base64 로
JS 에 싣는다. **`BRAND`·`TITLE_LINES`·단추 이름의 글자를 바꾸면 그 글자가 부분 글꼴에 있는지
확인한다** — 없으면 그 글자만 본문 글꼴로 떨어진다. 한글(단계·상태·차트 이름표)은 본문
글꼴(`tokens.FONT_FAMILY`)이고, 워커 캔버스도 같은 시스템 글꼴로 그린다.

HTML·CSS·JS 는 `intro_overlay_assets/` 의 파일이다(파이썬 문자열에 넣으면 줄 길이 검사와
이스케이프가 JS 를 망가뜨린다). AppTest 는 JS 를 돌리지 못하고, 모듈 로드 때 등록한 컴포넌트는
AppTest 인스턴스마다 살아 있지 않아 `app.py` 를 여는 테스트는 `render_intro_overlay` 와
`render_intro_summary` 를 바꿔 끼운다.
"""

from __future__ import annotations

import base64
import functools
import hashlib
import json
from pathlib import Path
from typing import Any

import streamlit as st

from capa_simulation.components.history_guard import history_guard_script
from capa_simulation.components.home_rendering import HOME_LOADING_STAGES
from capa_simulation.components.theme_toggle import THEME_BUTTON_ID, THEME_RULE_SCRIPT
from capa_simulation.design import tokens
from capa_simulation.design.theme import THEME_QUERY_PARAM
from capa_simulation.page_tabs_state import PAGE_TABS_COMPONENT_KEY
from capa_simulation.settings import APP_LABEL, APP_NAME, APP_SUBTITLE, PROJECT_ROOT

_ASSETS = Path(__file__).with_name("intro_overlay_assets")

# 컴포넌트 칸의 key 이자 숨김 규칙의 훅(`st-key-…`).
INTRO_OVERLAY_KEY = "capa_intro_overlay"

# 앱 이름의 두 덩이 — 메인 라벨과 부제(`settings.APP_LABEL`·`APP_SUBTITLE`, 2026-10-17 사용자 결정).
# 머리 줄과 사이드바 라벨은 심볼 옆에 두 줄로 쌓는다 — 위 줄 워드마크(Archivo 800 · 폭 75% · 18px),
# 아래 줄 작은 부제(본문 글꼴 500 · 11px · 옅은 글자색). 가운데 장면의 워드마크는 메인 라벨뿐이다.
BRAND = APP_LABEL
BRAND_SUBTITLE = APP_SUBTITLE
# 메인 심볼 — C 링 + 3×3 다이(2026-10-07 사용자 결정, 뷰박스 100). 반지름 41 링의 오른쪽 ±35° 를
# 열어 「C」로 두고(굵기 9 · 둥근 끝), 크기 12 · 모서리 2 다이 아홉을 아래 세 자리의 곱에 둔다.
# 입장 화면(`intro.js` 의 `MARK_RING` · `MARK_DIES`)·사이드바 라벨(`intro_summary`)·탭 아이콘
# (`static/icons/capa_mark.svg`)이 같은 모양이다 — `tests/test_intro_overlay.py` 가 셋을 맞춰 본다.
MARK_RING_PATH = "M83.59 26.48 A41 41 0 1 0 83.59 73.52"
MARK_DIE_ORIGINS = (28, 44, 60)
# 타이틀 두 줄 — 앱 이름의 메인 라벨과 부제다(2026-10-17 사용자 결정). 화면에는 CSS 가 대문자로
# 바꿔 「S.PKG CAPA / AX MANAGEMENT」 로 보인다(2026-10-18 사용자 결정 — 소문자는 어울리지
# 않았다). 입장 단계에서는 머리 줄 라벨 글자를 띄우지 않고 타이틀이 이름을 맡는다(`intro.js` 의
# `handOffTitle`).
TITLE_LINES = (BRAND, BRAND_SUBTITLE)
DETAIL_LABEL = "Home"
SUMMARY_LABEL = "Summary"
# 커버의 셋째 단추 — 바탕 영상을 입장 화면 안 전체 화면 틀에 띄운다(단추 줄의 `크게 보기` 와 같다).
INTRODUCE_LABEL = "Introduce"
# 소개 영상 목록. 이름마다 `<이름>.mp4` 와 첫 장면 그림 `<이름>-poster.jpg` 한 쌍이다 — 펠트 캐릭터
# 런치 영상 · 지평선 티저 둘(저녁 바다 · 밤 능선) · 픽셀 아트 영상. `static/` 은 Streamlit 이 진입
# 스크립트 옆에서 찾는 정적 서빙 자리이고(`.streamlit/config.toml` `enableStaticServing`), 주소는
# 문서 기준 상대 경로라 사내 기본 경로 밑에서도 같다(`typography.FONT_URL_PREFIX` 와 같은 꼴). 외부
# 요청 없이 사내 오프라인에서 선다. 영상은 웹용으로 다시 묶은 1080p H.264 + AAC MP4(`+faststart` —
# 다 받기 전에 재생이 시작된다)이고, 원본 작업 폴더는 저장소 밖이다. 목록에 있어도 파일이 없으면
# 보내지 않는다.
INTRO_VIDEO_DIR = PROJECT_ROOT / "static" / "intro"
INTRO_VIDEO_URL_PREFIX = "app/static/intro/"
# 이름마다 (커버 바탕에서 그 편이 끝난 것으로 보는 초, 커버 꼴). 초는 각 편 끝의 엔드 카드(앱 이름 ·
# 심볼) 앞이다 — 커버 타이틀이 같은 이름을 맡으므로 바탕에서는 건너뛰고(로딩 중에는 다음 편으로,
# 들어갈 수 있게 된 뒤에는 그 편의 처음으로), 전체 화면 틀(Introduce)은 끝까지 본다. 꼴은 넓은
# 화면에서 그 편 위에 서는 커버의 배치 · 모양이다(2026-12-04 사용자 요청 — 편마다 어울리게, 타이틀과
# 단추 구성만 지킴). `intro.css` 의 `.stage[data-look]` 과 장면(워커)의 그늘이 꼴마다 다르다 —
# `dusk` 는 화면 가득한 영상 가운데(지평선 위 타이틀 · 아래 단추), `night` 는 지평선 아래 땅에 선
# 줄, `felt` 는 영상 속 편집기의 빈 미리보기 칸, `pixel` 은 영상 속 타이틀 화면의 왼쪽 빈자리. 좁은
# 화면(760px 이하)은 꼴과 상관없이 한 배치다.
#
# 새 편 넷(2026-12-15 사용자 요청 「칩, 윤곽, 망점, Topographic 이렇게 4개 진행해보자」)은 엔드
# 카드가 없고 끝이 처음으로 이어진다 — 초가 0 이면 끝까지 돌고, 들어갈 수 있게 된 뒤에는 이음매
# 없이 이어 돈다. `chip` 은 왼쪽 밝은 면, `topo` 는 골짜기 위 안개에 먹색 타이틀이 서고, `contour` ·
# `dots` 는 타이틀을 영상이 그려 커버는 단계 · 단추만 얹는다.
LOOPS = 0.0
INTRO_VIDEOS: tuple[tuple[str, float, str], ...] = (
    ("capa-launch", 34.0, "felt"),
    ("capa-fable-dusk", 13.1, "dusk"),
    ("capa-fable-night", 13.0, "night"),
    ("capa-pixel", 26.4, "pixel"),
    ("capa-chip", LOOPS, "chip"),
    ("capa-contour", LOOPS, "contour"),
    ("capa-dots", LOOPS, "dots"),
    ("capa-topo", LOOPS, "topo"),
)
# 커버 판 — 넓은 화면의 바탕에만 까는 같은 편의 다른 판(2026-12-05 사용자 요청 — 「인터페이스가 영상
# 내 구성요소처럼 배치되서 어우러지게끔 영상부터 다시 제작」). 영상이 커버 글자 · 단추 자리를 비워
# 두고 둘레를 그린다 — 펠트는 편집기의 미리보기 칸이 비고, 픽셀은 타이틀 화면의 왼쪽이 비고 오른쪽
# 창에서 원래 장면이 돈다. 원래 판과 시각이 같아(같은 박자 · 같은 장면 시각) 전체 화면 틀(원래 판)과
# 자리를 주고받는다. 좁은 화면 · 가로세로 5:4~12:5 밖의 창(`intro.js` `WIDE_QUERY`) · 커버 판을 받지
# 못한 브라우저는 원래 판에 기본 배치(꼴 없음)로 선다. 펠트 커버 판은 통째로 맞추므로 12:5 보다
# 납작한 창에도 깔고, 판이 폭 1024px · 높이 576px 아래로 줄어드는 창(`FIT_QUERY` 밖)에서는 꼴 없이
# 덮어 맞춘다(기본 배치의 바탕일 뿐이라 잘려도 된다). `<커버 판>.mp4` 와 `<커버 판>-poster.jpg` 한
# 쌍이다.
INTRO_COVER_CUTS: dict[str, str] = {
    "capa-launch": "capa-launch-cover",
    "capa-pixel": "capa-pixel-cover",
}
# 글자 없는 판 — 타이틀을 영상이 그리는 편(윤곽 · 망점, 2026-12-15 사용자 요청 「영상내의 텍스트를
# S.PKG CAPA로 반영하여 영상화 타이틀 배너를 합쳐서」)과 부품 이름표가 있는 칩 편에 있다. 꼴이
# 서지 않는 창(좁은 화면 · 가로세로 5:4~12:5 밖)에서는 커버가 타이틀을 글자로 세우므로 이 판을
# 깐다 — 영상 속 글자와 겹치지 않게. 칩은 이름표가 창 끝에 걸리는 7:5 보다 좁은 창에서도 깐다.
# 시각은 원래 판과 같다.
INTRO_PLAIN_CUTS: dict[str, str] = {
    "capa-chip": "capa-chip-plain",
    "capa-contour": "capa-contour-plain",
    "capa-dots": "capa-dots-plain",
}
# 바탕에서 처음 돌기 시작하는 초 — 검은 화면에서 밝아지며 여는 편(지평선 둘 — 0.23초)은 다 밝아진
# 장면부터 돈다. 첫 장면 그림이 그 장면이라, 그림이 보이다 재생이 시작될 때 검게 꺼졌다 밝아지지
# 않는다(2026-12-16 사용자 지적 「처음 시작할때 … 나타났다가 사라지는데」). 처음으로 되감을 때도 이
# 초다. 전체 화면 틀(Introduce)은 처음부터 본다. 없는 편은 0초부터.
INTRO_START_AT: dict[str, float] = {
    "capa-fable-dusk": 8 / 30,
    "capa-fable-night": 8 / 30,
}
INTRO_VIDEO_NAMES = tuple(name for name, _, _ in INTRO_VIDEOS)


def intro_video_path(name: str) -> Path:
    """소개 영상 한 편(또는 커버 판)의 MP4 자리."""
    return INTRO_VIDEO_DIR / f"{name}.mp4"


def intro_poster_path(name: str) -> Path:
    """소개 영상 한 편의 첫 장면 그림 자리."""
    return INTRO_VIDEO_DIR / f"{name}-poster.jpg"


def intro_still_path(name: str) -> Path:
    """동작 줄이기 정지 그림 자리 — 첫 장면이 어두워(픽셀 — 빈 웨이퍼부터 그린다) 멈춰 두면 영상을
    받지 못한 것처럼 보이는 판만 둔다. 없으면 첫 장면 그림이 정지 그림이다."""
    return INTRO_VIDEO_DIR / f"{name}-still.jpg"


@functools.lru_cache(maxsize=128)
def _content_digest(path: Path, mtime_ns: int, size: int) -> str:
    """파일 내용의 sha256 앞 8자. 고친 때 · 크기가 열쇠라 한 파일은 바뀌기 전까지 한 번만 센다."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()[:8]


def intro_static_url(path: Path) -> str:
    """정적 서빙 주소에 내용 지문(`?v=`)을 붙인다 — 이름은 같고 내용만 바뀐 파일을 브라우저가 옛
    캐시에서 꺼내지 않게. 두 서버(Streamlit `app/static` · 새 화면 `/app/static`) 모두 질의는 보지
    않고 파일을 내준다(범위 요청도 그대로). 파일이 없으면 지문 없이 낸다."""
    url = f"{INTRO_VIDEO_URL_PREFIX}{path.name}"
    if not path.is_file():
        return url
    stat = path.stat()
    return f"{url}?v={_content_digest(path, stat.st_mtime_ns, stat.st_size)}"


def intro_video_entry(name: str) -> dict[str, Any]:
    """입장 화면 JS 가 받는 한 편 — 정적 서빙 주소(영상 · 첫 장면 그림 — 내용 지문 붙음), 끝으로
    보는 초, 커버 꼴, 처음 도는 초, 있으면 정지 그림과 커버 판 · 글자 없는 판(영상 · 첫 장면 그림 ·
    정지 그림)."""
    until, look = next((u, k) for n, u, k in INTRO_VIDEOS if n == name)
    entry: dict[str, Any] = {
        "video": intro_static_url(intro_video_path(name)),
        "poster": intro_static_url(intro_poster_path(name)),
        "until": until,
        "look": look,
        "start": INTRO_START_AT.get(name, 0.0),
    }
    if intro_still_path(name).is_file():
        entry["still"] = intro_static_url(intro_still_path(name))
    cut = INTRO_COVER_CUTS.get(name)
    if cut and intro_video_path(cut).is_file():
        entry["cover"] = intro_static_url(intro_video_path(cut))
        entry["cover_poster"] = intro_static_url(intro_poster_path(cut))
        if intro_still_path(cut).is_file():
            entry["cover_still"] = intro_static_url(intro_still_path(cut))
    plain = INTRO_PLAIN_CUTS.get(name)
    if plain and intro_video_path(plain).is_file():
        entry["plain"] = intro_static_url(intro_video_path(plain))
        entry["plain_poster"] = intro_static_url(intro_poster_path(plain))
    return entry


def intro_videos() -> list[dict[str, Any]]:
    """파일이 있는 편만 `INTRO_VIDEOS` 차례로. 입장 화면이 처음 뜰 때의 값에 실린다."""
    return [
        intro_video_entry(name) for name in INTRO_VIDEO_NAMES if intro_video_path(name).is_file()
    ]


# 원래 화면에서 Summary 를 다시 여는 사이드바 머리칸의 앱 이름 라벨(`intro_summary`). id 는
# `intro.js` 의 `SUMMARY_LABEL_ID` 와 같아야 한다(테스트가 잡는다). 읽는 이름은 앱 이름 전체다.
# 풍선 글은 라벨 스크립트(입장 화면 JS 가 뜨기 전)와 입장 화면 JS 가 같이 쓴다.
SUMMARY_LABEL_ID = "capa-brand-label"
SUMMARY_LABEL_ARIA = f"{APP_NAME} — Summary 열기"
SUMMARY_LABEL_OPEN = "공식버전 요약 보기"
SUMMARY_LABEL_WAITING = "공식버전 요약을 준비하는 중입니다"
SUMMARY_LABEL_OFF = "공식버전 요약을 열 수 없습니다"
# 연 단추가 없는 입장(처음 입장 화면·거기서 연 Summary·티저)에서 앱으로 들어갈 때 초점을 둘 자리 —
# 화면 탭 줄(`components/page_tabs.py` — 그림자 DOM 안)의 지금 탭, 탭 줄이 없으면 본문 첫 제목.
# 두지 않으면 초점이 body 에 남아 키보드 사용자가 처음부터 다시 찾았다(E2E). 지금 탭 선택자는 탭 줄
# JS 가 다는 `aria-current="page"` 다.
LANDING_FOCUS = {
    "tabs": f".st-key-{PAGE_TABS_COMPONENT_KEY}",
    "current": '.capa-tabs-tab[aria-current="page"]',
    "heading": '[data-testid="stMain"] h1',
}
# `archivo-capa.woff2` 를 만든 글자 목록. 위 넷과 시트의 달(`26.10`)에 새 글자를 쓰면 이 목록을
# 고치고 글꼴을 다시 만든다 — `tests/test_intro_overlay.py` 는 목록에 빠진 글자만 잡고 woff2 안은
# 보지 않는다. 타이틀은 CSS 가 대문자로 바꾸므로 대문자도 들어 있어야 한다. 만드는 길은 둘이고
# 어느 쪽이든 된다. 지금 파일은 둘째 길로 만들었다.
# - Google Fonts `css2?family=Archivo:wdth,wght@75,800` 에 `text=` 로 이 목록을 넘겨 받는다.
# - Google Fonts 에 나가지 못하는 자리(사외 WSL 샌드박스)에서는 같은 원본인 google/fonts 저장소의
#   `ofl/archivo/Archivo[wdth,wght].ttf` 를 fontTools 로 `wdth=75`·`wght=800` 인스턴스로 고정하고
#   (`varLib.instancer`) 이 목록으로 줄여 woff2 로 쓴다(`subset` — 레이아웃 기능 `dnom frac locl
#   numr pnum tnum kern`, 이름 레코드 0~6 과 라이선스 글·주소 13·14, `.notdef` 윤곽 남김, 힌팅
#   없음). 이 길로 옛 목록을 다시 만들면 Google Fonts 응답과 글리프 수·윤곽·폭·커닝이 같다.
FONT_SUBSET_TEXT = "S.PKG CAPA AX MANAGEMENT AX Management Home Summary Introduce 0123456789."
# `archivo-capa-number.woff2`(`wdth,wght@100,700`) — Summary 차트의 숫자·단위. 한글(`억`)은 이
# 글꼴에 없어 본문 글꼴로 그린다.
NUMBER_FONT_SUBSET_TEXT = "0123456789.,%+-–KGb"


def _asset_text(name: str) -> str:
    return (_ASSETS / name).read_text(encoding="utf-8")


def _registered_js() -> str:
    """intro.js 앞에 기록 지킴이·화면 틀·스타일·글꼴과 테마 키 규칙을 붙인다. 등록 때 한 번
    만든다.

    테마 키 규칙(`theme_toggle.THEME_RULE_SCRIPT`)은 테마 버튼이 쓰는 것과 **같은 문자열**이다 —
    새로고침할지를 같은 규칙으로 미리 보려는 것이고, 입장 화면의 색과는 상관이 없다. 서식은
    컴포넌트 `css=` 로 주지 않는다 — 칸의 shadow root 에만 들어가 `document.body` 에 붙인 호스트에
    닿지 않는다.
    """
    font = base64.b64encode((_ASSETS / "archivo-capa.woff2").read_bytes()).decode("ascii")
    number = base64.b64encode((_ASSETS / "archivo-capa-number.woff2").read_bytes()).decode("ascii")
    prelude = (
        # 브라우저 기록 지킴이 — 모듈을 읽는 순간 건다(`history_guard`). 이 요소가 회차 맨
        # 앞이라 링크 인자 화면이 첫 회차에 인자를 지우는 주소 메시지보다 먼저다.
        history_guard_script(),
        f"const OVERLAY_HTML = {json.dumps(_asset_text('intro.html'))};",
        f"const OVERLAY_CSS = {json.dumps(_asset_text('intro.css'))};",
        f'const FONT_DATA = "{font}";',
        f'const NUMBER_FONT_DATA = "{number}";',
        THEME_RULE_SCRIPT,
    )
    return "\n".join((*prelude, _asset_text("intro.js")))


_INTRO = st.components.v2.component("capa_intro_overlay", js=_registered_js())

# 컴포넌트 칸을 접는다. 스타일만 든 `st.html` 은 본문 자리를 먹지 않는다. 칸이 그려지기 **전**에
# 보내야 한 프레임이라도 틈이 생기지 않는다.
_HIDE_STYLE = (
    "<style>"
    f'[data-testid="stLayoutWrapper"]:has(> .st-key-{INTRO_OVERLAY_KEY}),'
    f".st-key-{INTRO_OVERLAY_KEY}"
    "{display:none !important;}"
    "</style>"
)


def _steps() -> list[dict[str, Any]]:
    """입장 화면의 여섯 단계와 각 단계를 끝냈다고 볼 신호.

    차례는 실제로 끝나는 차례다. `app.py` 는 부트스트랩 뒤·페이지 앞에서 요약을 보내므로 요약이
    HOME 계산보다 먼저 닿는다.

    - `boot` — 앱이 부트스트랩을 지나 무언가를 보냈다(요약 데이터나 HOME 막대가 보였다).
    - `summary` — 요약 데이터가 닿았다(만들지 못했다는 값도 닿은 것이다).
    - `until` — HOME `LoadingProgress` 막대의 누적 퍼센트(`HOME_LOADING_STAGES`)가 이 값을 넘었다.
      기준정보 확인(0번), Capa 계산(1번), B/N 집계·차트(2·3번 → 3번까지).
    - `end` — 실행이 끝났다. HOME 이 아닌 화면에는 막대가 없으므로 남은 단계가 이때 한꺼번에 찬다.
    """
    return [
        {"label": "시나리오", "signal": "boot"},
        {"label": "요약", "signal": "summary"},
        {"label": "기준정보", "until": HOME_LOADING_STAGES[0].percent},
        {"label": "부하량·Capa", "until": HOME_LOADING_STAGES[1].percent},
        {"label": "확보율", "until": HOME_LOADING_STAGES[3].percent},
        {"label": "HOME", "signal": "end"},
    ]


def _data() -> dict[str, Any]:
    return {
        "palette": dict(tokens.INTRO_PALETTE),
        "font_body": tokens.FONT_FAMILY,
        "brand": BRAND,
        "subtitle": BRAND_SUBTITLE,
        "title": list(TITLE_LINES),
        # theme_toggle 이 새로고침할지를 같은 규칙으로 미리 보려고 넘긴다(그 모듈의 상수 그대로).
        # 저장 키는 등록 JS 앞에 붙인 `capaTheme` 규칙이 안다.
        "theme": {
            "param": THEME_QUERY_PARAM,
            "button_id": THEME_BUTTON_ID,
        },
        "steps": _steps(),
        "landing": dict(LANDING_FOCUS),
        # 커버 바탕 영상 목록 — 처음 뜰 때 함께 실어 로딩 내내 바탕에 선다.
        "videos": intro_videos(),
        "text": {
            "boot": "시나리오와 기준정보를 불러오는 중",
            "waiting": "준비 중",
            "detail": DETAIL_LABEL,
            "summary": SUMMARY_LABEL,
            "detail_title": "원래 화면으로 들어갑니다",
            "summary_title": "공식버전 요약을 봅니다",
            "introduce": INTRODUCE_LABEL,
            "introduce_title": "소개 영상을 크게 봅니다",
            "introduce_failed": "소개 영상을 불러오지 못했습니다",
            "teaser_back_title": "입장 화면으로 돌아갑니다",
            "teaser_detail_title": "원래 화면으로 들어갑니다",
            # 커버 바탕 영상의 단추 줄. 소리 단추는 지금 상태가 아니라 누르면 할 일을 쓴다.
            "film": {
                "label": "S.PKG CAPA 소개 영상",
                "sound_on": "소리 켜기",
                "sound_off": "소리 끄기",
                "next": "다음 영상",
                "next_title": "다른 소개 영상으로 바꿉니다",
                "expand": "크게 보기",
            },
            # Summary 머리 줄 Home 왼쪽 ← 단추의 풍선·읽는 이름 — 입장 화면으로 돌아간다.
            "back_title": "입장 화면으로 돌아갑니다",
            # 사이드바 라벨의 풍선. 누를 수 없으면 요약이 보낸 까닭을 먼저 쓴다.
            "label_open": SUMMARY_LABEL_OPEN,
            "label_waiting": SUMMARY_LABEL_WAITING,
            "label_off": SUMMARY_LABEL_OFF,
            "ready": "준비 완료",
            # 앱이 데이터를 열지 못해 멈춘 회차(`boot_stop` 표지) — 상태 낱말과 멈춘 단계 칸의 낱말.
            "failed": "열지 못함",
            "failed_step": "멈춤",
            "hint": "처음 접속하면 계산 결과를 새로 만드느라 조금 더 걸립니다.",
            "slow": "계산이 길어지고 있습니다. 들어가면 HOME 진행 막대로 이어서 볼 수 있습니다.",
            # 기간 글자 옆 −·+(여섯 달 창을 한 달씩 옮긴다 — 2026-11-02 사용자 요청(검수표)
            # home-02). 풍선·읽는 이름은 「한 달 이전으로 — 26.09–27.02」 꼴이고, 끝에 닿으면
            # 까닭(`first`·`last`)을 단다. `moved` 는 옮긴 뒤 낭독기에 알리는 말의 머리다.
            "window": {
                "group": "요약 기간 옮기기",
                "prev": "한 달 이전으로",
                "next": "한 달 다음으로",
                "first": "요약할 수 있는 첫 달({month})부터 보고 있습니다",
                "last": "요약할 수 있는 마지막 달({month})까지 보고 있습니다",
                "moved": "요약 기간",
            },
            # 과거 구간 입력으로 채운 달 — 시트 도넛 자리(`past`)와 풍선·낭독 표(`past_note`).
            "past": "과거 구간",
            "past_note": "과거 구간 입력값",
            # 행 이름 아래 설명은 단위가 필요한 생산계획 하나만 둔다. 나머지 둘은 범례가
            # 뜻을 나른다(2026-10-03 사용자 결정 — 설명 문구를 뺐다).
            "rows": [
                {"title": "생산계획", "sub": "Density · 억Gb"},
                {"title": "B/N 확보율"},
                {"title": "월별 시트"},
            ],
            "status": {"secure": "확보", "warning": "경고", "shortage": "부족"},
            # B/N 확보율 행 범례. HOME 범례와 같은 세 이름이고 숫자를 적지 않는다
            # (2026-10-06 사용자 결정). 막대 밑 상태 글자(`status`)와 따로 둔다.
            "legend": {"secure": "확보", "warning": "경고", "shortage": "부족"},
            "lowest": "최저",
            # Summary 머리 줄의 보는 조건 토글 셋(Home 오른쪽). 브라우저 안에서만 켜고 끈다 —
            # 값은 요약이 미리 보낸 `toggles` 다(`intro_summary`). `short` 는 머리 줄이 좁을 때의
            # 이름이다. 라벨은 본문 글꼴로 쓴다 — 부분 글꼴에 한글·`B`·`/` 가 없다.
            "toggles": [
                {
                    "key": "advance",
                    "label": "선행 B/O",
                    "short": "B/O",
                    "title": "계획 밖 B/O 재공을 부하에 더합니다 — HOME 「선행 B/O」와 같은 계산",
                },
                {
                    "key": "shipment",
                    "label": "선행 입고",
                    "short": "입고",
                    "title": "선행 입고 실적을 Density 값 옆에 적습니다 — 계산은 그대로입니다",
                },
                {
                    "key": "comparison",
                    "label": "GAP",
                    "short": "GAP",
                    "title": "비교 시나리오(HOME 설정 → 비교 · 주요 Case)와의 계획 차이",
                },
            ],
            "toggles_group": "요약 보기 조건",
            # 말풍선·낭독용 표에 쓰는 이름.
            "advance_before": "선행 B/O 전",
            "advance_unapplied": "반영하지 못한 달",
            "shipment_note": "선행 입고 실적",
            "comparison_value": "비교",
        },
    }


def render_intro_overlay() -> None:
    """입장 화면을 건다. `app.py` 가 **매 회차**, 부트스트랩보다 먼저 한 번 부른다.

    매 회차 같은 자리에 같은 내용으로 그려야 첫 실행 도중의 rerun 에도 덮개가 내려가지 않는다.
    이미 들어간 탭이면 JS 가 아무것도 하지 않는다.
    """
    st.html(_HIDE_STYLE)
    _INTRO(key=INTRO_OVERLAY_KEY, data=_data())
