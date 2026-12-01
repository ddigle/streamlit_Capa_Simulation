# 화면별 점검표 — 생산 진도 (`production_progress`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/production_progress.py` · 주소 `production_progress` · 구현중
- 항목 4(확신 상 1 · 중 3 · 하 0) · 화면에서 찾을 것이 있는 항목 2 · 손으로 볼 항목 1 · 찾을 것 19(화면 글 · 요소 15)
- 기계용: [`production_progress.json`](production_progress.json)

## 규칙 id 없음 — 시험 파일별

### tests/test_app_navigation.py

- [ ] (a screen that reads no common condition shows none) — `tests/test_app_navigation.py::test_a_screen_that_reads_no_common_condition_shows_none` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 안 보임 「sidebar_conditions_box」 (소스 조각)

### tests/test_production_progress_page.py

- [ ] (each page draws one module slot without opening any database) — `tests/test_production_progress_page.py::test_each_page_draws_one_module_slot_without_opening_any_database` · 확신 중
  - 안 보임 button — button
  - 안 보임 selectbox — selectbox
  - 안 보임 toggle — toggle
  - 안 보임 info — info
  - 안 보임 warning — warning
  - 보임 「class="pp-module-slot"」 (소스 조각)
  - 보임 「aria-label="모듈 화면 자리"」
  - 보임 「<strong>모듈 화면 자리</strong>」
  - 보임 「<span>모듈 연결 대기</span>」
  - 보임 「border:2px dashed」
  - 안 보임 caption — caption
  - 안 보임 markdown — markdown
  - 안 보임 「화면 초안」
  - 안 보임 「준비 중」
  - 안 보임 「스크립트」
- [ ] 샘플 셋은 머리 화면 「이대로」 다(prog-02) — 제목을 뺀 머리말 · 자리가 넷 모두 같다. — `tests/test_production_progress_page.py::test_the_sample_pages_look_exactly_like_the_head_but_for_the_name` · 확신 중
  - 보임 「render_module_slot_page("…")」 (틀) (소스 조각)
  - 안 보임 「st.html」
  - 안 보임 「render_page_header」 (소스 조각)
- [ ] 자리 테두리 · 면 · 글 색은 그 회차 테마의 토큰이다 — 색 글자를 적지 않는다. — `tests/test_production_progress_page.py::test_the_slot_colours_follow_the_theme_tokens` · 확신 중
  - 손으로 봄(위 문장으로)
