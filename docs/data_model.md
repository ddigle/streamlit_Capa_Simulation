# DuckDB 데이터 모델

마지막 갱신일: 2026-10-15

## 운영 원칙

- 시뮬레이션 운영 파일은 `data/capa_simulation.duckdb`, 설비 운영 파일은
  `data/equipment_availability.duckdb`이며 둘 다 Git과 배포 패키지에 포함하지 않는다.
- `managed` 모드에서는 각 DuckDB 파일 옆에 `<파일명>.sync.json` 동기화 사이드카가 생긴다.
  원격 세대(`base_seq`·`base_sha256`·`base_snapshot_key`), 미반영 변경 표시(`dirty`), 게시하지
  못한 스냅샷 키와 실행 중 인스턴스의 심장박동을 담는다. 그 파일 자체가 동기화 대상이라 상태를
  DuckDB 안에 두면 순환이 되므로 DB 밖에 둔다. 사이드카를 읽지 못하면 변경 있음으로 본다.
  `local` 모드에서는 사이드카를 만들지 않는다.
- `시나리오 1개 = 데이터셋 1개`다. 새 시나리오(원천 등록·복제·연도 이동·월 병합)는 새
  데이터셋과 리비전 1 을 함께 만들고 기존 데이터셋을 덮어쓰지 않는다. RQ 16개는 **두 곳에
  나눠 한 번씩만** 적는다 — 데이터셋 표 둘(`RQ_DISPLAY_ORDER`·`RQ_MODULE`)은 `ref_data` 에,
  리비전 표 14개는 리비전 1 의 `rev_data` 에(`repository.DATASET_TABLES`·`REVISION_TABLES`).
  원천 78컬럼(`raw_data`)은 원천 등록(BigDataQuery·CSV·내장 시드)만 적고, 복제·연도 이동·
  월 병합은 원천 행 없이 RQ 만 적는다.
- 데이터셋 표 둘은 편집·리비전 대상이 아니다. 그 시나리오의 모든 리비전이 같은 데이터셋 표를
  물려받으므로 `RQ_MODULE` 이 모자란 시나리오(예: 덧붙일 쪽에만 있는 공정을 베이스 것만 남긴 월
  병합)는 앱 안에서 고칠 길이 없다 — 데이터셋의 읽기 전용 기준정보를 바꾸려면 새 시나리오를
  만든다(원천 다시 등록, 방향을 바꾼 머지). `RQ_DISPLAY_ORDER` 는 화면 정렬에 공용 프로필이
  앞서므로 데이터셋 사본은 사실상 읽히지 않는다.
- 계획·수율·Capa·설비대수·Chip 기준 입력 14개는 불변 전체 리비전으로 저장한다.
- 표시순서는 시나리오와 분리된 단일 공용 프로필로 저장하고 모든 시나리오에 적용한다.
  정렬우선순위는 행 정렬과 분류컬럼 배치에 함께 사용하며, 경로 상세 범위의
  `STEP_SEQ → MCP_SEQ`는 마지막 계층으로 자동 보강한다.
- 공정 표시명(Proc Rename)도 시나리오와 분리된 단일 공용 프로필이다. 원본 공정과
  표시명은 항상 1:1이며 **화면 표기에만** 적용한다. `RQ_*` 저장값, 보고용 CSV와
  붙여넣기 왕복 양식은 원본 공정명을 그대로 유지한다. 프로필이 없는 상태(버전 0)가
  정상이고, 규칙 0건으로 저장하면 지정을 전부 해제한다.
- 리비전은 조회기간, B/N 포함 공정, 표준 목표 Capa 공정 기본값, 확보·경고 기준
  프리셋을 함께 소유한다.
- 공식버전은 특정 리비전(내용 불변)을 가리키는 append-only 발행 이력이며 최신 발행을 새 웹
  세션의 기본값으로 사용한다. 리비전의 내용(표·프리셋·가상 제품·해시·부모·메모)은 갱신하지 않고, 이름표인
  `revision_name` 만 비교 후 쓰기로 고칠 수 있다(이력 없음 — AGENTS 5장 8).
- 저장과 삭제는 Repository의 쓰기 잠금과 DuckDB 트랜잭션 안에서 실행한다.
- 기존 보유대수, 설비 마스터와 비가동 일정은 시뮬레이션 DB·시나리오·`RQ_*`와
  독립된 불변 전체 스냅샷 리비전으로 저장한다.
- 앱은 단일 Streamlit 서버 프로세스와 서로 독립된 로컬 DuckDB 두 개를 전제로 한다.
- 시나리오 DB가 완전히 비어 있으면 Git에 포함된 비민감 표시순서와 합성 78컬럼 Core
  Data로 초기 데이터셋·리비전·공식버전을 만든다. 공식버전이나 사용자 시나리오가 있으면
  자동 부트스트랩은 상태를 변경하지 않는다.

## 스키마 관계

```text
# data/capa_simulation.duckdb — 시나리오가 소유하는 것(소유 컬럼 scenario_id·dataset_id·revision_id)
app_meta.scenario 1 ── 1 app_meta.dataset                 (status ACTIVE·ARCHIVED — 보관은 숨김일 뿐)
       │                       │
       │                       ├── N raw_data.core_data            (원천 등록만 — 복제·파생은 0행)
       │                       ├── 78 raw_data.source_column_profile
       │                       ├── N app_meta.dataset_extra_process  (0037 — 합친 부대공정 판의 출처, 공정 · 판 차례마다)
       │                       └── N ref_data.rq_display_order · rq_module   (데이터셋 표 2 — 편집 대상 아님)
       │                           ref_data.rq_* 나머지 14 는 0033 이 남긴 옛 사본뿐(읽는 코드 없음)
       │
       └── N app_meta.scenario_revision (내용 append-only — revision_name 만 고침, parent_revision_id 로 분기)
                    │
                    ├── N rev_data.rq_* (리비전 표 14 — 편집·저장 단위)
                    │     rev_data.rq_display_order 는 0001 의 옛 자리(쓰지 않음, 공용 표시순서 첫 이관 때만 읽음)
                    ├── N app_meta.revision_virtual_product
                    ├── 1 app_meta.scenario_preset
                    ├── N app_meta.scenario_preset_process
                    └── N app_meta.scenario_preset_standard_target_process

app_meta.official_release N ── 1 app_meta.scenario_revision
        └── 전역 증가 release_no 의 공식 발행 이력(scenario_id 를 가져 시나리오 삭제가 함께 지운다)

app_meta.extra_process_version N ── 1 app_meta.extra_process_content   (0037 — 부대공정 판 이력 · 내용, 소유 칸 없음)
        └── append-only, 마지막 줄이 지금 상태(APPLY · OFF · RESUME · REVISION — 리비전 · 앱 입력). 내용은 sha256 하나에 ZIP 한 벌
app_meta.extra_process_s3_write N ── 1 app_meta.extra_process_version  (0038 — 판을 S3 Drive 파일로 쓴 결과, 넣기만)
app_meta.route_load_exception_version                                  (0040 — 부하 예외 선언 판 이력, 소유 칸 없음)
        └── append-only, 마지막 줄이 지금 선언(모두 뺀 저장도 비움 판 한 줄). 모든 시나리오에 걸린다

result_data.simulation_run                                 (골격만 — 쓰는 코드 없음)

# data/capa_simulation.duckdb — 공용 프로필(소유 컬럼 없음, 단일 행 머리 profile_id = 1 + 자식 행,
#   교체마다 version+1, 시나리오 삭제·보관이 건드리지 않음)
app_meta.global_display_order        1 ── N global_display_order_rule        표시순서(0010)
app_meta.global_process_rename       1 ── N global_process_rename_rule       공정 표시명(0015, 화면 표기 전용)
app_meta.global_advance_load         1 ── N global_advance_load_month        선행 B/O(0018)
app_meta.global_past_data            1 ── N global_past_month                과거 구간(0019)
                                       ├── N global_past_plan_detail
                                       └── N global_past_securement
app_meta.global_comparison_scenario  1                                       GAP 비교 대상(0020 — 아래 예외)
app_meta.global_execution_capacity   1 ── N global_execution_capacity_row    확보율 보정(0021)
app_meta.global_top5_band            1                                       B/N Top5 구간(0022)
app_meta.global_summary_note         1                                       HOME Capa 요약(0023)
app_meta.global_key_process          1 ── N global_key_process_preset        주요공정 프리셋(0024·0028)
                                       ├── N global_key_process_preset_item
                                       └── N global_key_process_item         (0024 옛 목록 — 0028 뒤 읽지 않음)
app_meta.global_securement_threshold 1 ── N global_securement_threshold_month 확보율 판정 기준(0029)
app_meta.global_advance_shipment     1 ── N global_advance_shipment_month    선행 입고 실적(0031, 계산 밖)
app_meta.global_auto_official_update 1 ── N auto_official_update_setting_log 공식버전 자동 갱신 설정·변경 기록(0035)
app_meta.auto_official_update_run    1 ── N auto_official_update_exclusion   실행·자동 off 공정(0035, run_id·머리 없음)
app_meta.global_main_cases           1                                       HOME 주요 Case(0036 — 아래 예외)
app_meta.global_process_group        1 ── N global_process_group_item        라인 그룹(0041, HOME 그룹 단추 · 선행 B/O FRONT)
app_meta.voc_post                    1 ── N voc_reply (post_id)              VOC 게시판(0025, 머리 없음)

app_meta.schema_migration · (옛 개발 DB 에만) 빈 equipment_ops 스키마(결번 2·3 의 흔적 — migration_catalog.md)

# data/equipment_availability.duckdb — 리비전(append-only 전체 스냅샷)
equipment_ops.revision                          공통 호기 대장 리비전(번호 전역 · 0027 + saved_by)
       ├── N equipment_ops.baseline_snapshot             기존 보유대수 — 공통(F3)
       ├── N equipment_ops.equipment_master_snapshot     공통 칸 + unit_key(0027). 계약 v4 는 일정 칸 NULL(읽지 않음),
       │                                                 v3 이하(이관 리비전)는 옛 일정 칸이 「운영 일정」 이관 리비전의 원천
       ├── N equipment_ops.downtime_schedule_snapshot    v3 이하만 — 이관 리비전의 비가동 원천. v4 는 쓰지 않는다
       └── (레거시 — 쓰지 않음) schedule_snapshot(0001) · equipment_snapshot · downtime_snapshot(0002)   v2 이하 원천(읽기만)
       (위 자식 6표의 FK 는 그대로 — 공통 리비전은 지우지 않는다)

# data/equipment_availability.duckdb — 설비 시나리오(0027, 표끼리 FK 없음 — 아래 「설비 시나리오의 가리킴」)
equipment_ops.equipment_scenario                설비 시나리오(이름 고칠 수 있음 · status ACTIVE/ARCHIVED)
equipment_ops.equipment_schedule_revision       시나리오 일정 리비전(번호는 시나리오마다 r1… · UNIQUE (시나리오, 번호))
                                                + layout_hash(0031 — 배치 차이 지문, 0031 뒤 코드가 늘 채움)
                                                + manual_downtime_hash · manual_downtime_shared_version(0039 — 입력 비가동
                                                  지문 · 이관이 복사해 온 공용 version)
       ⋯ equipment_schedule_snapshot            호기 키마다 날짜 여섯 + 시나리오 메모(PK 리비전·키)
       ⋯ equipment_schedule_downtime_snapshot   비가동 일정 전체(F2 — UNIQUE 리비전·키·유형·시작일)
       ⋯ equipment_schedule_layout_unit   (0031) 호기 키마다 배치 일곱 칸 + 저장 당시 Main 설비 — 공식과 다른 호기만
       ⋯ equipment_schedule_layout_mark   (0031·0033) (층, 요소 id)마다 set/drop — 공식과 다른 요소만
       ⋯ equipment_schedule_layout_label  (0031) (층, Main 설비)마다 위치 또는 NULL(공식 행 지움) — 다른 것만
       ⋯ equipment_schedule_manual_downtime  (0039) 그 리비전의 입력 비가동 — 0 아닌 (공정, 생산월)마다 환산 대수
       ⋯ legacy_revision_id  → revision         이관 리비전만: 옛 마스터 일정 칸·비가동을 읽는다
       ⋯ common_revision_id  → revision         저장 때 함께 본 공통 리비전(「그때 그대로」 보기)
equipment_ops.equipment_official_release        공식 발행(append-only · release_no 전역)
equipment_ops.equipment_legacy_boundary         이관 경계 번호(0027 이 1행 · 「이대로 이어 쓰기」 가 덧붙임)
equipment_ops.shortening_baseline (0021)        + 설비 쪽 출처 칸 넷(0027 — 가리키기만) · 현재 일정 기준(0035)
   (⋯ = FK 없는 가리킴. 소유·정합은 저장소가 같은 트랜잭션에서 지킨다)

# data/equipment_availability.duckdb — 리비전 없는 공용 표(설비 리비전을 저장해도 복제되지 않음, 표끼리 FK 없음)
equipment_ops.standard_target_weekly_availability         공정·Weeknum별 수동 가용대수(0005)
equipment_ops.process_cutoff                              공정별 Cut-off 일수(0009, PK 공정·product_scope)
equipment_ops.floor_layout_profile 1 ── N floor_layout_mark   동·층 캔버스와 비설비 요소(0007·0011·0017·0025·0033)
                       (building, floor_name)
equipment_ops.floor_layout_group_label                    층 Main 설비명 위치(0025, 키 동·층·Main 설비, PK 없음)
equipment_ops.floor_layout_stack                          층 겹친 순서(0034, 호기 키 차례·올린 영역/도형 id, PK 없음)
equipment_ops.fab_layout_profile   1 ── N fab_layout_mark     S.PKG FAB 전체 도면과 층 블록(0013·0017·0025·0033, layout_key 'FAB')
equipment_ops.shortening_filter_profile 1 ── N shortening_filter_process   필요 단축 일정 공용 조회 조건(0019)
equipment_ops.floor_state_profile  1 ── N floor_state        Space 층 사용 상태(0029, 행 = 비활성 층, PK 동·층)
equipment_ops.manual_downtime_profile 1 ── N manual_downtime  입력 비가동의 공식 값 거울(0032 — 정본은 일정 리비전 0039)
                                     └── N manual_downtime_save   공식 값이 바뀐 이력(0032, PK version)
equipment_ops.shortening_baseline  1 ── N shortening_baseline_process      진척 비교 기준선(0021 — 고칠 수 없는
                                     └── N shortening_baseline_unit        기록, 새로 저장하거나 통째로 지운다.
                                                                           머리의 현재 일정 기준 0035 — NULL 은 설비 마스터)
equipment_ops.shortening_progress_log                     누적 진척 기록(0036, 행 = ISO 주차 하나의 단축 필요일수, PK 해·주)
equipment_ops.shortening_progress_goal                    누적 진척 최종 목표(0036, 머리 한 행 — 일수·해·주·version)
equipment_ops.shortening_progress_snapshot 1 ── N shortening_progress_snapshot_process   누적 진척 넣기 스냅숏(0037 — 머리 = 기록
                                             └── N shortening_progress_snapshot_unit      주 하나, PK 해·주. 넣기로 저장한 주만)

equipment_meta.schema_migration
```

`app_meta.global_comparison_scenario` 만 공용 프로필인데 `scenario_id`·`revision_id` 를 가진다 — 비교
대상을 **가리키는** 참조다. 그대로 두면 소유 자동 발견(`repository._owned_tables`)이 시나리오 소유로 보고
삭제 때 프로필 행을 통째로 지우므로 자동 발견에서 빼고(`_GLOBAL_PROFILE_TABLES`), 보관·삭제가 그 대상을
명시적으로 비운다(version+1). 공용 프로필을 새로 만들 때는 소유 컬럼을 두지 않는다.
`0035` 공식버전 자동 갱신의 네 표가 그 꼴이다 — 실행이 만든 시나리오·리비전·공식버전을
`created_scenario_id`·`base_revision_id`·`filtered_revision_id`·`official_release_id` 로 가리키기만 하고,
이름이 소유 컬럼과 달라 자동 발견에 걸리지 않으므로 시나리오를 지워도 그날의 기록이 남는다.
`0036` 주요 Case(`app_meta.global_main_cases`)도 가리키는 참조지만 칸 이름이 `case1_scenario_id`·
`case1_revision_id`·`case2_scenario_id`·`case2_revision_id` 라 자동 발견에 걸리지 않는다(`_GLOBAL_PROFILE_TABLES` 에
두지 않는다). 그래서 보관·영구 삭제가 같은 트랜잭션에서 그 시나리오를 가리키는 Case 만 명시적으로 비우고 행은
남긴다(version+1, 출처 칸에 「Case2 지정 비움 — 시나리오 보관」 처럼 까닭). 가리키는 시나리오·리비전의 이름 바꾸기는
version 만 올린다 — HOME 슬롯 글자가 시나리오명·리비전명을 싣는다.

**설비 시나리오의 가리킴(`0027`).** 새 표 여섯에는 외래 키가 없다 — DuckDB 1.5.5 는 FK 부모 행을 자식과 한
트랜잭션에서 지우는 것(2단계 영구 삭제)과 FK 부모의 UNIQUE 칸 UPDATE(시나리오 이름 바꾸기)를 `ConstraintException` 으로
막는다. 시뮬레이션 `scenario`·`scenario_revision`·`official_release` 와 설비 `0021` 기준선도 같은 이유로 FK 가 없다. 소유
칸은 `equipment_scenario_id`·`schedule_revision_id` 이고, 기준선의 설비 쪽 출처는 `equipment_schedule_revision_ref` 처럼
소유 칸과 다른 이름으로 가리키기만 한다(`0036` `case1_scenario_id` 와 같은 까닭). 「시나리오의 최신」 은 칸이 아니라
`MAX(revision_no)` 이고, 차례는 `revision_no`·`release_no`·`boundary_no` 로 정한다(`created_at` 은 트랜잭션 시작 시각이라
한 트랜잭션의 행끼리 같다). `0027` 이 넣는 id 는 결정적 글(`'operations'`·`'legacy-' || revision_id`·`'release-1'`·경계 1)이라
동기화로 받은 DB 를 다른 PC 가 다시 이관해도 같은 행이 나온다. 호기 키 유일 색인은 두지 않는다 — 유일성은 저장소의 키
배정 검사·합치기의 `one_to_one`·새 일정 표 PK 가 지킨다. 옛 행의 키는 NULL 이고 읽을 때 `'n' || md5(equipment_id)` 로 본다.

**가정 설비 시나리오의 배치 차이(`0031`).** **공식 배치** = 공통 대장 최신의 배치 일곱 칸(동·층·X좌표·Y좌표·Xsize·
Ysize·레이아웃표시) + 층 현행값(도면 요소·Main 설비명 위치·캔버스) + FAB + 층 사용(0029)이다. 가정 설비 시나리오는
그 위의 **공식과 다른 것만**을 일정 리비전의 차이 표 셋에 든다(2026-10-24 결정 LY1·LY2 — 손대지 않은 호기·요소는 공식을
따라간다). 층 캔버스·FAB·층 사용은 시나리오마다 갈리지 않는다(공통 — 가정 시나리오에서 고칠 수 없다).

- **차이의 단위**: 호기 하나의 일곱 칸 **통째**(Q5), 모듈 묶음(Main 설비 행 둘 이상)은 **묶음 통째**(한 모듈이라도 다르면 모든
  모듈을 적는다). 요소는 id 마다 `set`(그 요소 통째)·`drop`(공식 요소를 지움), 이름표는 (층, Main 설비)마다 위치·NULL.
- **합치기**(`services/layout_overlay.apply_unit_overlay`): 합친 마스터 위, 읽기 검증 앞에 얹고 **예외를 내지 않는다**(I4).
  공통에서 지운 호기의 차이는 버리고 센다. 공식에서 묶음 소속이 바뀐 모듈(저장 당시 Main 설비 `parent_equipment_id` 로
  가른다)은 그 가정 배치에서 동·층만 묶음의 가정 자리로 맞추고 X·Y 를 비운다 — 늘 「모듈 행 동·층 같음」 을 지난다.
  요소는 공식 차례로 훑어 `drop` 은 빼고 `set` 은 바꾼 뒤 공식에 없는 `set` 을 붙인다. 이름표는 공식에 덮는다. 저장하는
  요소 차이의 차례는 정해져 있다(공식 id 는 공식 차례 → 새 요소) — 같은 뜻의 차이가 같은 `layout_hash` 를 낸다.
- **쓰기 때 정규화**: 그 리비전을 쓰는 모든 길(저장·함께 넣기·되돌리기·복제·배치 차이 지우기·발행 정리)이 그 쓰기의 공통·층
  현행값과 같아진 차이를 지운다. 그래서 **저장된 행 수**(원시)와 **공식과 실제로 다른 수**(실효)가 갈릴 수 있다.
- **불변식**: I1 차이 행은 넣기만 한다(합친 본문 캐시의 (공통, 일정) 쌍 키가 그대로 맞는다 — 지우는 것은 시나리오째 영구 삭제뿐). I2 공식 설비
  시나리오의 최신·최신 공식 발행 리비전에는 차이 행이 없다(원시 기준 — 공식 대상 저장은 차이를 쓰지 않고, 차이가 있는
  시나리오는 공식으로 발행하지 않는다. 남은 행이 공식과 같아졌을 뿐이면 차이를 비운 `layout_clear` 리비전을 써서 그것을
  발행한다). I3 리비전의 차이는 그 리비전 `common_revision_id` 와 그때의 층 현행값 기준 「다른 것만」 이다. I4 합치기는 예외가
  없고, 가정 리비전을 쓴 저장은 커밋 전에 그 쌍을 다시 읽는다. I7 가정 역할의 저장이 쓰는 공통도 읽기 검증을 지나고 공식
  배치를 옮기지 않는다(있던 호기는 공통 대장의 원래 칸 값 그대로 — 견줄 값처럼 반올림하지 않는다. 새 호기는 자리 없이 — 있는
  묶음의 새 모듈과 묶음에 넣은 공식 동·층 미정 호기만 그 묶음 공식 동·층, 공식 층이 다른 호기를 한 묶음으로 묶는 고침은 거부).
- `layout_hash`: 빈 차이는 고정 지문 `empty`, NULL 은 이관 리비전이거나 0031 을 모르는 코드가 쓴 리비전이라 차이 표를 읽지
  않는다. 쓰임 — 가정 배치만 바꾼 저장의 빨리 감기(그 시나리오 최신의 지문이 출발과 같으면 낡아도 최신 일정 위에 받는다),
  옛 코드 흔적(차이가 있던 리비전 뒤 지문 NULL 리비전 — 시나리오 목록 `layout_trace_count`, 저장은 막지 않고 E7 되돌리기로
  되살린다), 질의 생략.
- 일정 리비전 출처 `origin` 에 `layout_clear`(「배치 차이 모두 지우기」·공식 발행 정리)와 `manual`(입력 비가동 저장)이
  더해진다(0027 DDL 주석은 체크섬 때문에 그대로 — 허용값은 `layout_overlay.SCHEDULE_REVISION_ORIGINS`). 일정 리비전이 소유하는 내용 표 목록은
  `equipment_scenario_store.SCHEDULE_REVISION_OWNED_TABLES`(영구 삭제가 자식 먼저 지울 목록)다.

DuckDB 1.5.5는 서로 다른 스키마 사이의 외래 키를 만들 수 없으므로 스키마 간 FK는
DDL에 선언하지 않는다. 대신 Repository가 같은 트랜잭션 안에서 소유 관계, 상위 리비전,
행 수와 필수 테이블을 검증한다. 각 테이블의 PK·UNIQUE·CHECK 제약은 DB에 유지한다.

## 스키마별 책임

### `app_meta`

- `schema_migration`: 적용한 SQL 마이그레이션 버전과 체크섬
- `global_advance_load`·`global_advance_load_month`: 시나리오와 독립된 공용 **선행 B/O**
  프로필(마이그레이션 0018 — 화면 이름은 2026-10-06 에 「선행 투입 물량」에서 「선행 B/O」로
  바꿨고 표·컬럼 이름 `선행 물량` 은 그대로다). 계획 밖으로 앞서 만든 B/O 재공(억Gb)이라 계획에
  더한다. 월이 기본키라 한 달에 한 값이고, 교체마다 version 이 오르며 이전 값은 보존하지
  않는다. 화면 산출 직전에만 곱해지고 어떤 `RQ_*` 표에도 오버레이되지 않는다.
- `global_advance_shipment`·`global_advance_shipment_month`: 시나리오와 독립된 공용 **선행 입고
  실적** 프로필(마이그레이션 0031). 계획보다 앞서 입고한 물량(억Gb, 부호는 입력한 그대로)이고
  생산계획에 이미 들어 있으므로 **계산에 들어가지 않는다** — HOME `Capa LOB 현황` Density 칸
  오른쪽 끝, 값과 같은 높이(값이 길면 겹칠 수 있음 — 2026-10-07 사용자 결정)에 적기만 한다. 모양·교체 규칙은 선행 B/O 와 같다(월 기본키, 0 은 행 없음, 교체마다
  version+1, 소유 컬럼 없음).
- `global_execution_capacity`·`global_execution_capacity_row`: 시나리오와 독립된 공용 실행
  Capa 반영 프로필(마이그레이션 0021). `(생산계획년월, 공정)` 이 기본키라 한 달·한 공정에 한
  값이고, 교체마다 version 이 오르며 이전 값은 보존하지 않는다. `증감 확보율` 의 단위는
  **퍼센트포인트**다. 확보율이 나온 뒤 화면 산출 직전에만 더해지고 어떤 `RQ_*` 표에도
  오버레이되지 않는다. **소유 컬럼(`scenario_id`·`dataset_id`·`revision_id`)을 두지 않는다** —
  두면 `_owned_tables` 자동 발견이 시나리오 소유로 판정해 시나리오 삭제가 이 프로필 행을
  함께 지운다.
- `global_auto_official_update`·`auto_official_update_setting_log`·`auto_official_update_run`·
  `auto_official_update_exclusion`: **공식버전 자동 갱신**(마이그레이션 0035). 설정은 헤더 한 행
  (켜짐·확인 시각·시뮬레이션명 키워드·기준 확보율 비율, version 대조)이고 저장마다 같은 version 의
  변경 기록이 한 행 붙는다. 실행 기록은 회차 하나가 한 행이며 `run_key` 유일 제약이 회차 선점이다
  (예약은 날짜당 하나). 자동 off 기록은 회차·공정마다 한 행(`AUTO` 판정 — 최저 확보율·그 달,
  `INHERITED` 직전 공식버전의 수동 off 이어받음)이다. 실행이 만든 시나리오·리비전·공식버전은
  `created_scenario_id`·`filtered_revision_id` 처럼 가리키기만 한다 — 소유 컬럼이 없어 시나리오를
  지워도 기록이 남는다.
- `scenario`: 이름, 원천 시뮬레이션 코드/명, 상태, 현재 최신 리비전과 목록 관리 화면이
  지정한 누적 순서(`list_order`, 마이그레이션 0017). 목록의 「변경 저장」이 순서를 고쳤을 때만
  적는다(이름만 바꾼 저장은 쓰지 않는다). 한 번도 저장하지 않은 시나리오는 NULL 이며 만든 시각의
  최근 것부터 뒤에 붙는다 — 이름 변경·새 리비전 저장으로 「최근 수정」이 올라도 움직이지 않는다.
  순서를 한 번 저장한 뒤 새로 만든 시나리오는 NULL 이라 맨 아래에 붙는다. `status` 는
  `ACTIVE`·`ARCHIVED`(보관) 둘이다 — 보관은 목록에서 숨길 뿐 행을 그대로 두고(`repository.archive_scenario`·
  `restore_scenario`), 보관한 시나리오에는 새 리비전을 저장할 수 없다. 보관본은 목록 관리의
  오른쪽 「보관함」 칸에서 되살리거나 영구 삭제한다.
- `dataset`: 시나리오 소유 데이터셋, 원천 종류(`source_type` — `BIGDATAQUERY`·`CSV_CORE_DATA…`(스크립트 적재 ·
  DB 등록 탭 원천 CSV 올림 `CSV_CORE_DATA_UPLOAD` — 칸에 CHECK 가 없어 마이그레이션 없이 선다)·
  `BUILTIN_SYNTHETIC_SEED`·`DUCKDB_SCENARIO_CLONE`·`SCENARIO_YEAR_SHIFT`·`SCENARIO_MONTH_MERGE`·
  `SCENARIO_EXTRA_PROCESS`(부대공정 얹기)),
  원천 등록·적재 시각, 원천 행 수·해시, 변환 버전, 상태(`LOADING`→`READY`, 보관이면 `ARCHIVED`)
- `scenario_revision`: 증가하는 리비전 번호, 리비전명(이름표 — 시나리오 관리 리비전 표에서 고칠 수 있다), 부모 리비전,
  입력 해시와 변경 메모(시스템 출처 기록이 들어 고치지 않는다)
- `scenario_preset`: 조회 시작·종료월, 내부 비율의 확보·경고 기준, 프리셋 해시와 표준
  목표 Capa 「조회·집계 설정」(`standard_target_start_date`·`standard_target_end_date`·
  `standard_target_show_detail`·`standard_target_detail_level`·
  `standard_target_output_metric`). 조회·집계 설정 컬럼은 NULL 을 허용하며 값이 없으면
  화면 기본값으로 연다. DuckDB 는 `ADD COLUMN` 에 CHECK 를 받지 않으므로 시작일·종료일
  순서 같은 제약은 `ScenarioPreset.__post_init__` 이 지킨다.
- `scenario_preset_process`: 리비전별 B/N 집계 포함 공정과 저장 순서
- `scenario_preset_standard_target_process`: 리비전별 표준 목표 Capa 공정 공용 기본값과
  저장 순서. 행이 없으면 전체 공정으로 해석한다.
- `revision_virtual_product`: 리비전에 기록된 가상 제품(복제 원본 → 새 제품 키) 목록
- `official_release`: 전역 공식버전 번호, 대상 시나리오·리비전, 공식버전명·메모·발행시각
- `global_display_order`: 공용 표시순서 버전, 변경 출처와 갱신시각
- `global_display_order_rule`: 페이지·탭·분류컬럼별 현재 정렬 규칙과 원본 행 순서
- `global_process_rename`: 공용 공정 표시명 버전, 변경 출처와 갱신시각
- `global_process_rename_rule`: 원본 `공정` → 화면 `표시명` 규칙과 원본 행 순서.
  `(profile_id, 공정)`·`(profile_id, 표시명)` UNIQUE가 1:1을 받친다.
- `global_past_data`·`global_past_month`·`global_past_plan_detail`·`global_past_securement`
  (0019): 적재 시점 이전 과거 구간 — 월별 Density·Wafer Total, 계획 세부수량(제품정보·Stack·
  Customer), 공정별 확보율. HOME Past Data 가 읽고 계산 입력에는 들지 않는다.
- `global_comparison_scenario`(0020): GAP 비교 대상 시나리오·리비전. 고르지 않은 상태는 두 값이
  NULL 이다. 공용 프로필 가운데 유일하게 `scenario_id`·`revision_id` 를 가져 소유 자동 발견에서
  뺀다(위 「스키마 관계」 아래 문단).
- `global_main_cases`(0036): HOME 주요 Case — 슬롯 셋(공식버전·Case1·Case2) 가운데 Preference 에서 지정하는
  Case1·Case2 의 시나리오·리비전 짝(한 행에 Case 마다 칸 둘). 슬롯 1 은 늘 최신 공식버전이라 담지 않는다. 지정
  안 한 Case 는 두 값이 NULL 이고, 리비전만 있는 짝은 Case 마다 `CHECK` 가 막는다. 한 Case 교체는 다른 Case 를
  같은 쓰기 트랜잭션에서 옮겨 적는다(위 「스키마 관계」 아래 문단).
- `global_top5_band`(0022): B/N Top5 막대가 표현하는 확보율 구간(기본 50~200%).
- `global_summary_note`(0023): HOME 상단 Capa 요약. 빈 문자열은 「Capa 요약을 내린 상태」다.
- `global_key_process`(0024)·`global_key_process_preset`·`global_key_process_preset_item`(0028):
  HOME 주요공정 히트맵의 이름 붙은 프리셋 여럿. 머리(version)는 0024 것을 쓰고 `프리셋순서` 0 번이
  새 세션의 기본이다. 0024 의 단일 목록 `global_key_process_item` 은 0028 이 「기본」 프리셋으로 옮긴
  뒤 지우지 않고 남겼고 읽는 코드는 없다.
- `global_process_group`·`global_process_group_item`(0041): HOME 공정 필터 팝업 그룹 단추와 선행 B/O(FRONT 공정에만
  건다)가 쓰는 원본 `공정` → `공정그룹` 대응. 열쇠 `(profile_id, 공정)` 이라 한 공정은 한 그룹에만 들고, 그룹 낱말은 서비스가
  본다(설비 마스터 공정구분 그룹의 표기 — `CHECK` 없음). 계산 캐시 키 · 내용 토큰에는 들지 않고(선행 B/O 는 계산 캐시 뒤에
  얹는다) 저장은 편집 시작 version 과 대조한다.
- `global_securement_threshold`·`global_securement_threshold_month`(0029): 확보율 판정 기준 —
  기본 확보·경고 기준(비율)과 그 달에만 다른 월별 예외. 저장은 편집 시작 version 과 대조한다.
  한 번도 저장하지 않아 행이 없으면 최신 공식버전 프리셋의 `secure_threshold`·
  `warning_threshold`(없으면 코드 기본값 1.10·1.00)를 쓴다 — 리비전 프리셋 열은 그 대체값으로만 읽힌다.
  저장된 비율은 사사오입 정수 % 로 읽는다(2026-11-01 — 옛 1.095·0.995 도 110%·100%, 저장본은 고치지
  않고 새 저장은 T/100, AGENTS 8장 「판정 기준은 정수 %」).
- `extra_process_content`·`extra_process_version`·`dataset_extra_process`(0037): 부대공정(BDQ 밖 공정) 판. 내용은 적용한
  양식 ZIP 바이트(키 = 본문 sha256, 같은 내용은 한 벌), 이력은 넣기만 하고 마지막 줄이 지금 상태다 — `OFF` 줄은 판 번호 · sha 가
  없다(`CHECK`). 이력 · 내용은 소유 칸이 없어 시나리오를 지워도 남고(「이력은 DB 에만」 — S3 옛 판 사본 없음), 출처는
  `dataset_id` 소유라 데이터셋과 함께 지워진다. 출처 한 줄 = (데이터셋, 공정, 판 차례) — 판 번호 · sha · 결과(`MERGED` ·
  `DROPPED` · `GRADUATED`) · 규칙(R-01 ~ R-07) · 까닭 · 표별 행 수(JSON) · 메모(연도 Shift 이동량 · 월 머지 쪽 · 덧붙인 달 범위).
  갈래 `REVISION`(「새 판」)은 앱이 만든 판이고 원천 자리 `source_place` 로 가른다 — 「리비전」(「새 판으로」)은 바탕 시나리오 ·
  리비전을 `base_*_ref` 로 가리키기만 하고, 「앱 입력」(편집기 — 판 이력 갈래 글도 「앱 입력」)은 `base_*_ref` 가 비고 S3 Drive 에 쓸
  몫이 아니다(마이그레이션 없음 — 0037 에 두 칸을 묶는 CHECK 가 없다). 0037 의 `s3_write_result` 칸은
  쓰지 않는다 — 쓰기 결과는 판을 넣은 뒤에야 알아 아래 0038 표에 넣는다.
- `extra_process_s3_write`(0038): 「새 판으로」 · 「S3 에 다시 쓰기」 가 S3 Drive 를 쓴 결과 한 줄씩(넣기만).
  쓴 판(`version_seq` — 판 이력 차례, 가리키기만) · 결과(`WRITTEN` — PUT 이 돌려준 ETag / `KEPT` — 쓰기 직전 HEAD 의 ETag 가 기준과 달라
  덮지 않음, 본 ETag / `FAILED` — 실패한 단계 HEAD · PUT 과 까닭 낱말) · 쓴 사람. 기준 ETag 는 판 이력 줄의 ETag(가져와 적용 · 다시
  켬)와 이 표의 `WRITTEN` 가운데 마지막 것이다(`models.ExtraProcessState.baseline`). 내보내기 자리는 꽂지 않아(놓는 꼴이 낱장 여섯으로
  바뀐 뒤 여섯은 덮지 않기로 함 — 편집기 판은 쓸 몫도 아님) 앱이 덮은 줄은 없다 — 아직 S3 Drive 에 없는 「새 판」 과 같은 파일을 사람이 놓아 가져온 「놓인
  파일 같음」(결과 `WRITTEN` · 까닭 `놓인 파일 같음`) 줄만 생겨 그 ETag 를 기준으로 삼는다(2026-11-20 — 사람은 S3 Drive `extra_process/`
  에 낱장 CSV 여섯을 놓고, 판 이력의 `s3_key` 는 `extra_process/` · `s3_etag` 는 여섯 ETag 를 묶은 값이다).
- `route_load_exception_version`(0040): 공정별 부하 산출 예외 선언(원본 공정명 → 산식 id)의 판 이력. 넣기만 하고 마지막
  줄이 지금 선언이다 — 한 줄 = 판 차례(`seq`) · 시각 · 저장한 사람 · 원천 자리 · 항목 JSON 글(원본 공정명 그대로, 공정명 차례) ·
  항목 수 · 지문(견줌 키 — 앞뒤 공백 · 대소문자 무시 — 로 줄인 선언의 sha256). 모두 뺀 저장도 한 줄(비움 판 — `{}` · 0 · 빈
  지문, `CHECK` 가 항목 수 0 과 빈 지문을 짝짓는다)이다. 산식 id 를 나열한 `CHECK` 는 두지 않는다 — 고칠 수 없는 표라 산식을
  더할 때 막히지 않게 저장소가 쓰기 앞에서 계산 쪽 정규화로 검증한다(모르는 산식 id · 빈 공정 이름은 들지 않는다). 쓰기는
  화면이 본 판 차례와 대조하고 견줌 키로 같은 선언은 쓰지 않는다. 소유 칸이 없어 시나리오를 지워도 남는다(리비전에 딸리지
  않고 모든 시나리오에 걸리는 공용 값 — 2026-11-22 사용자 답 Q3 (가)). 계산은 지금 판을 계산 토큰으로 접어 읽으므로(AGENTS 5장
  44 · 45) 판을 저장하는 순간 공식버전을 포함한 모든 시나리오의 그 공정 소요대수 · 확보율이 바뀐다 — 판이 없거나 비움 판이면
  선언 전 숫자 그대로다.
- `voc_post`·`voc_reply`(0025): VOC 게시판의 글·답글. 머리 행 없이 `post_id` 로 이어지고, 어느
  시나리오에도 매이지 않아 시나리오를 지워도 남는다.

`scenario_revision.parent_revision_id`는 과거 리비전에서 새 리비전을 저장하는 분기 이력을
보존한다. `scenario.active_revision_id`는 가장 최근에 저장한 리비전을 가리키며, 사용자는
드롭다운에서 그보다 오래된 리비전도 별도로 불러올 수 있다.

`official_release`는 과거 행을 수정하지 않는다. 가장 큰 `release_no`의 대상 리비전이 새
세션의 기본값이며, 대상 리비전은 해당 시나리오 소유인지 Repository가 검증한다. 최신 공식
시나리오는 기본 진입점 단절을 막기 위해 다른 공식버전을 먼저 발행하기 전에는 삭제할 수 없다.
그 외 시나리오를 삭제하면 그 시나리오를 가리키던 발행 이력도 함께 사라져 `release_no` 에
구멍이 생긴다. 다음 번호는 남은 최대값 + 1 이라 번호를 다시 쓰지는 않는다.

### `ref_data`

시나리오를 만들 때 데이터셋 소유로 적는 RQ 표다. 표는 16개 모두 있지만(스키마는 그대로) **새
데이터셋은 리비전 표가 아닌 둘만** 적는다(`repository.DATASET_TABLES`).

```text
RQ_DISPLAY_ORDER   RQ_MODULE
```

나머지 14개(아래 `rev_data`)는 리비전 1 에만 적는다(2026-10-06 사용자 결정 B3). 스냅샷은 그
14개를 `rev_data` 에서만 읽고 리비전은 불변이라, 데이터셋 사본은 읽는 곳 없이 행만 늘었다 — 내장
시드를 새로 부트스트랩하면 `ref_data` 649 → 21행, `ref_data`+`rev_data` 1,277 → 649행, 파일
5,189,632 → 4,714,496바이트(−9.2%)다(샘플 관측: `scripts/generate_sample_core_data.py` 리터럴에서
나온 내장 합성 시드 96행).

**이 결정 전에 만든 데이터셋의 14개 사본은 마이그레이션 `0033` 이 지운다**(2026-10-10 사용자 승인).
(데이터셋, 표)마다 그 사본의 모든 행이 데이터셋 시나리오의 **리비전 1** 에 행 단위로(소유 열만 빼고
`source_row_no` 와 값 열 전부, NULL 은 NULL 과 같게) 들어 있을 때만 지운다. 한 행이라도 리비전 1 에
없는 사본, 리비전 1 이 없거나 `app_meta.dataset` 에 없는 데이터셋의 사본은 통째로 남긴다 — 다른 곳에
없는 값일 수 있어서다. 남은 사본도 읽는 코드는 없다. 표를 다시 만들어 지우므로 행은 사라져도 파일은
줄지 않는다(공간 회수는 `scripts/compact_duckdb.py`). 샘플 관측(합성 데모 DB 사본, 3 데이터셋):
14표 사본 337,158행 → 0행, 약 1초, 파일 103,297,024바이트 그대로. 진단 스크립트
(`inspect_top_remigration.py`·`audit_top_remigration.py`·`inspect_wf_division.py`)는 두 스키마를 따로
세면서 사본이 남은 데이터셋 수(읽는 표 가운데 하나라도)를 함께 찍고, `inspect_real_data_checks.py` 의
8-1 은 남은 데이터셋 수와 사본 행 수를 찍는다. `compare_legacy_results.py` 의 대조 기준은 데이터셋
시나리오의 리비전 1 이다. 0014·0026 같은 앞선 마이그레이션은 이 표들에 남아 있던 옛 사본도 함께 고쳤다.

기술 키는 `(dataset_id, source_row_no)`다. `source_row_no`는 DataFrame의 현재 행 순서를
1부터 부여하며, 원본 컬럼명과 순서를 유지한다. 업무 고유 키는
`config/data_contract.json`의 `derived_keys`에 테이블별로 정의한다.
`RQ_UPEH`·`RQ_LOT_RATIO`·`RQ_WF_RATIO`는 생산계획년월·Area·공정·`STEP_SEQ`·
`MCP_SEQ`·양산구분·제품정보·Stack·WF 구분·CUSTOM을 경로 키로 사용한다. `RQ_UPEH` 의 `UPEH` 는 Main 행의
시간당 처리량, `ST` 는 MI 행의 한 개당 분(min/unit)이다(정의 — 계산은 60 ÷ ST, AGENTS.md 6장). 조인 키로 쓰는 `WF 구분`의
값은 EDP-TSV 행에서 `Top`이 아니라 `Top_e`다. 원천에는 없는 값이며 `services/product_type.py`의
규칙에 따라 `build_q_core_data`가 파생 경계에서 한 번만 갈라 붙인다. 0014 이전에 적재한
기준정보·리비전 스냅샷은 마이그레이션이 같은 값으로 맞춘다. `RQ_REQB`와 대당 Capa를 연결할
때도 Area·STEP·MCP를 포함해 정확히 일치시킨다.

### `rev_data`

리비전마다 다음 14개 테이블의 전체 스냅샷을 저장한다.

```text
RQ_PKG_PLAN  RQ_YLD       RQ_UPEH      RQ_RUN_RATE
RQ_VITAL     RQ_RUN_DAY   RQ_LOT_RATIO RQ_WF_RATIO
RQ_REQB      RQ_EQP_OWN   RQ_EQP_LENT   RQ_EQP_AVBL
RQ_CHIP_QTY  RQ_CHIP_EQ
```

`RQ_PKG_PLAN`은 0013 부터 `제품타입`·`Pack Code`를 함께 싣는다. `Pack Code`는 2026-09-12
부터 업무 키(계약 `derived_keys`)이고 `제품타입`은 값 컬럼이다. 컬럼 순서는
DDL 순이라 둘 다 원래 칸 뒤에 있다 — 메모리 프레임 순서를 바꾸면 리비전 왕복 동등성이 깨진다.

제품정보가 든 8표(`RQ_PKG_PLAN`·`RQ_YLD`·`RQ_CHIP_QTY`·`RQ_CHIP_EQ`·`RQ_UPEH`·`RQ_LOT_RATIO`·
`RQ_WF_RATIO`·`RQ_REQB`)는 0039 부터 `CUSTOM` 을 싣는다 — 제품을 가르는 업무 키(`derived_keys` 의
마지막)이고 칸도 맨 끝이다. 빈 값은 표지 `-` 하나이고, 0039 가 `rev_data`·`ref_data` 의 옛 행에 이
표지를 넣었다(원천 `raw_data.core_data` 의 `CUSTOM` 으로 되채우지 않는다). 계산은 이 칸을 합산하지
않고 조인 키로 쓴다(AGENTS.md 4장).

기술 키는 `(revision_id, source_row_no)`다. 리비전을 읽을 때 이 14개는 `rev_data` 에서만 읽고,
나머지 둘(`RQ_DISPLAY_ORDER`·`RQ_MODULE`)은 데이터셋 `ref_data` 를 사용한다. 새 데이터셋은 이
14개를 `ref_data` 에 적지 않으므로 리비전 1 이 원천 변환 결과의 유일한 사본이다.
`RQ_REQB`는 STEP 구성 변경을 리비전별로 재현하기 위해 리비전마다 저장한다.
`rev_data` 에는 이 14개 말고 `rq_display_order` 표도 있다(0001 의 옛 자리). 지금은 아무도 쓰지
않고, 공용 표시순서 프로필이 아직 없을 때 첫 이관(`display_order_store.load_existing_display_order`)이
옛 리비전·데이터셋 사본을 찾느라 읽을 뿐이다. 런타임 화면 정렬은
`app_meta.global_display_order_rule`의 현재 공용 프로필을 우선한다.

### `raw_data`

`core_data`는 `config/data_contract.json`에 정의한 원천 78개 컬럼을 VARCHAR·BIGINT·DOUBLE
타입으로 저장한다. 원천 행은 `(dataset_id, source_row_no)` 기술 키와 `row_hash`로 보존하고,
`source_column_profile`에는 원천/nullable dtype, null 수와 고유값 수를 컬럼 순서대로
저장한다. 원천 null은 보존하며 RQ 변환 단계에서 업무 키의 null·빈값과 동일 키의 값
충돌을 검증한다. CS 가 빈 행도 원천에는 받은 그대로 남고(행 수·컬럼 프로필·원천 코드 불변 해시에
든다), 양산구분을 정할 수 없어 RQ 변환(`derive_q_core_data`)에서만 빠진다 — 뺀 행 수는 리비전 1
메모에 남는다(AGENTS.md 7장).

동일 시뮬레이션 코드는 불변 원천으로 취급한다. 행 순서와 무관한 multiset 데이터 해시가
같으면 같은 코드를 다른 시나리오로 다시 등록할 수 있고(원천 행도 그 데이터셋에 다시 적는다),
해시가 다르면 등록을 거부한다(보관본 포함). 원천 CSV 올림(`CSV_CORE_DATA_UPLOAD`)은 다리라
그 밖 원천을 받을 때는 같은 코드의 CSV 원천 해시와 견주지 않는다 — 한 코드에 CSV · DB 원천 두
벌이 설 수 있다(`services/source_bridge.py` · 사용자 결정 Q-C1 (나)). 복제·연도 이동·월 병합은 원천 행을 적지 않는다 —
이 데이터셋들의 `source_row_count` 는 0 이고, 원천을 읽는 쪽(`repository.load_source_data`)은
「원천 Core Data 가 저장되어 있지 않다」로 알린다.

### `result_data`

`simulation_run` 메타데이터 골격만 준비되어 있다. 계산 결과 테이블과 진단 데이터 저장은
후속 단계이며 Plotly Figure 자체는 저장하지 않는다.

### 설비 전용 DB의 `equipment_meta`, `equipment_ops`

- `equipment_meta.schema_migration`: 설비 DB에만 적용하는 SQL 버전과 체크섬
- `revision`: **공통 호기 대장 리비전** — 증가 리비전 번호(전역 하나), 변경 메모, 입력 해시, 저장 시각과 저장자
  (`saved_by`, `0027` — 선택 입력). 계약 버전(`equipment_contract_version`)이 4 면 마스터의 일정 칸이 NULL 이고 비가동 행이
  없다(일정은 설비 시나리오 표에). 3 이하는 `0027` 전 리비전이라 옛 일정 칸·비가동이 「운영 일정」 이관 리비전의 원천이다.
- `baseline_snapshot`: 공정·분류별 기존 보유대수와 비고의 전체 스냅샷
- `equipment_master_snapshot`: 설비명(`equipment_id`)을 키로 Area Code·공정대/소분류, Maker·Model,
  공정구분·투자Capa·투자구분·사용기준·담당자 등 참고 속성, 동·층, Space X/Y 좌표와 X/Y 크기,
  제진대·물류·반입 일정, 반입실적·반입상태, Qual 일정·Qual실적·Qual상태, 정지·반출/이설 일정,
  반입/Qual 이력·호기이력·설비이력, 보관유무·기존설비여부·레이아웃표시, 환산비·Main 설비, 메모1~3 을
  저장하는 전체 스냅샷(38열, 2026-10-16 사용자 결정 — `0027` 뒤 화면 계약은 `시나리오 메모` 를 더한 39칸이고, 그 가운데
  일정 일곱 칸은 설비 시나리오 표에 둔다. 계약 v4 리비전에서 이 표의 일정 칸은 NULL 이고 `unit_key` 를 싣는다). **`사용기준`(`classification_2`)은 참고 속성이
  아니라 가용대수 대상을 가른다** — 설비 일정 기준 가용대수·필요 단축 일정은 이 값이 `HBM` 또는 `EDP`(앞뒤
  공백·대소문자 무시, 완전 일치)인 행만 한 가용대수로 센다(2026-10-08 사용자 결정,
  `equipment_contract.counts_for_capacity`).
  저장 형식은 바뀌지 않았고 빈 값으로 저장된 옛 리비전의 호기는 그 결정으로 가용대수에서 빠진다.
  `baseline_snapshot` 에는 사용기준이 없어 기존 보유대수는 늘 센다. DB 컬럼은 영문이고 한글 계약 이름과의 매핑은
  `persistence/equipment_repository.py` 의 `EQUIPMENT_MASTER_DB_COLUMNS` 한 곳이다 — 2026-10-06·
  2026-10-16 이름 바꿈은 매핑만 바꿔 기존 리비전이 그대로 이어진다(`classification_1` = Area Code(옛
  구분), `removal_date` = 정지일정(옛 반출일정), `relocation_date` = 반출/이설일정(옛 이설일정),
  `qual_confirmation_status` = Qual상태(옛 확정상태)). 투자Capa·반입/Qual 이력·메모1~3 은 `0015` 의
  nullable 컬럼(`investment_capa`·`arrival_qual_history`·`memo_1~3`), 반입실적·반입상태·Qual실적은
  `0023` 의 nullable 컬럼(`arrival_actual_date` DATE·`arrival_status`·`qual_actual_date` DATE)이다.
  집계 이탈일은 min(`removal_date`, `relocation_date`), 도면 이탈일은 `relocation_date`(없으면
  `removal_date`)다 — 두 칸을 함께 적은 행은 2026-10-16 결정 뒤에만 생긴다.
  `business_unit`·`investment_basis`(옛 `투자기준`)·`classification_3`(옛 `설비가동현황`)은 입력
  계약에 없지만 그 값을 담은 과거 리비전이 남아 있어 컬럼을 유지한다. 신규 리비전에서는 NULL 이다.
  `투자기준` 은 되살리지 않기로 확정했다(2026-10-07 사용자 결정). `설비가동현황` 은 2026-10-16 사용자
  결정으로 빠졌다.
- `downtime_schedule_snapshot`: 설비명·유형·시작일 자연키와 종료일·상세사유·비고의
  전체 스냅샷
- `standard_target_weekly_availability`: 표준 목표 Capa 수동 입력용 공정·Weeknum별
  가용대수 최신값. 리비전을 만들지 않고 같은 키를 갱신하며 명시적 초기화 시 전체 삭제한다.
- `floor_layout_profile`: 동·층별 캔버스 치수. `(building, floor_name)` PK 이고
  `revision_id` 가 없다 — `standard_target_weekly_availability` 와 같은 리비전 무관 공용
  프로필이라 설비 리비전을 저장해도 복제되지 않는다. `image_*` 칸은 옛 판이 올린 배경 도면
  자리다 — 2026-11-05 올리기를 걷어 더 쓰지도 읽지도 그리지도 않고, 남은 행은 지우지 않는다
  (표는 그대로 · 마이그레이션 없음).
  **저장은 append 가 아니라 UPDATE 다.** DuckDB 는 지운 페이지를 회수하지 않아
  옛 도면이 든 행을 DELETE+INSERT 로 다시 쓰면 수정마다 BLOB 한 벌씩 파일이 커진다(실측: 3.8MB
  한 장을 6회 수정하면 51.7MB). 캔버스를 바꿀 때는 치수 두 컬럼만 UPDATE 한다.
- `floor_layout_mark`(마이그레이션 11): 동·층별 비설비 도면 요소(반입구·문·영역·기둥·글자·
  동선·발자국·베이·도형 — 발자국 `footprints`·베이 `bay`·도형 `shape` 는 마이그레이션 없이 종류 값이 하나씩 는 것이고, 베이는 `label` 에 번호만,
  도형은 채우기 색을 `color_key`(영역 색 여섯 + `ink`·`surface`)에, 빗금을 `hatch` 에 둔다). `floor_layout_profile` 처럼 `revision_id` 가 없는 층 현행값이라 설비 리비전을 저장해도
  복제되지 않는다. 저장은 그 층 요소 전체를 DELETE+INSERT 로 갈아 끼우고(BLOB 이 없어 파일
  증가는 미미하다) `source_row_no` 가 그리는 순서다. PK 는 두지 않는다 — 같은 트랜잭션에서
  같은 id 를 지웠다 다시 넣는다. 종류(`mark_kind`)·회전·영역 색 키·캔버스 범위·층 안 id
  유일성은 `services/floor_layout_mark.py` 가 맡는다. 리비전 저장과 같은 트랜잭션에 쓸 수 있다.
  이름표 글자 크기 `font_size`(INTEGER, 9·11·13·16·20·24 — 도면 1칸이 화면 8px 일 때의 기준 크기, 편집기가 배율을 따라 키우고 줄인다)와 글자 색 `font_color`(영역 색 키)는
  마이그레이션 17 의 NULL 허용 컬럼이다 — NULL 은 자동 크기·기본 글자색이다. `fab_layout_mark`
  (마이그레이션 13)도 같은 두 컬럼을 갖는다. 영역의 테두리 모양 `border_style`(`dashed`·`solid`)과
  이름표 정렬 `label_align`(`left`·`center`·`right`)은 마이그레이션 25 의 NULL 허용 컬럼이다(두 표 모두) —
  NULL 은 지금 모습(점선·왼쪽)이고 영역이 아닌 요소는 늘 NULL 이다. 요소 모양 값 `look_json`(마이그레이션 33, 두 표와
  가정 차이 표 `equipment_schedule_layout_mark` 모두)은 처음 값이 아닌 키만 든 정규 JSON 글이다 — 동선은 화살표 머리 크기
  `head`(「너비·길이」 S·M·L 두 글자)·선 색 `line`·굵기 `lineWidth`(화면 px)·모양 `lineStyle`, 베이는 그 넷에 좌우 뒤집기 `flip`
  을 더한다. 도형은 프리셋 `shape`(아홉 — 처음 `rect`)·모양 조절 값 `adj`(프리셋마다 0~2개의 0.01 단위 비율 — 두께·둥글기·머리
  길이는 짧은 변 기준, 삼각형 꼭짓점은 폭 · 블록 화살표 몸통은 높이 기준 — 2026-11-04. ㄴ자 · ㄷ자 팔과 블록 화살표 머리는
  그 축 길이까지 굵어질 수 있어 저장 상한이 상한 × 100 이다 — `SHAPE_ADJUST_BASE` · `SHAPE_STRETCH_MAX`)·채우기
  불투명 `fillAlpha`(0~100 의 5 단위, 처음 20)·선 `line`(`auto`·`none`·`ink`·영역 색)·`lineWidth`·`lineStyle`·`flip` 이다(`fab_layout_mark`
  도 같다). 발자국(`footprints`, 층·FAB — 2026-11-12)은 발 모양 `foot`(`sole`·`toes`·`dots`·`cat`·`bird`·`heel` — 처음 `sole`)·
  걸음 간격 `gap`(`narrow`·`normal`·`wide` — 처음 `normal`)·선 색 `line`(동선과 같은 여덟 — 처음 `accent`)·`flip` 이다. 발자국
  상자는 새 칸 없이 지금 칸에 담는다 — 0·180° 는 `x_size` 가 길이·`y_size` 가 띠, 90·270° 는 그 반대이고, 띠는 3, 길이는 3 이상이다
  (`footprint_box` — 어긋나면 저장 거부. 띠 값은 저장 계약이다). 문(`door`)·반입구(`shutter`)는 연결 층 `link`(층 이름
  「C1 2F」 꼴 24자까지 — 3D 보기 통로, 처음 빈 글)다. NULL 은 모두 처음 값(동선은 지금 모습)이고 그 밖 종류는 늘 NULL
  이다. 검사는 `services/floor_layout_mark.mark_look`.
- `floor_layout_group_label`(마이그레이션 25): 층마다 Main 설비 모듈 묶음 이름표의 위치(`center`·`top`·`bottom`).
  설비 마스터 칸이 아니라 `floor_layout_mark` 처럼 리비전 없는 층 현행값이다. 행이 없는 묶음은 모양의 처음
  위치(한 줄 묶음 — 모듈 2·3 — 은 위, 그 밖은 가운데, `space_layout_edit.default_group_label`)로 서고, 처음 위치를
  고르면 행을 두지 않는다 — 그래서 한 줄 묶음에서 고른 가운데는 `center` 행이다(2026-10-24 결정 (e) 전에는 가운데가
  늘 처음 위치라 `center` 행이 없었다).
  키는 (`building`, `floor_name`, `parent_equipment_id`)이고 층 단위 DELETE+INSERT 라 PK 를 두지 않는다.
  층 저장의 동시성 대조는 요소와 위치를 함께 본 지문(`floor_layout_fingerprint`)이다. 검사는
  `services/floor_layout_mark.prepare_group_labels`, 적용 합치기·이름 바꿈 따라가기는
  `services/space_layout_edit.next_group_labels`.
- `floor_layout_stack`(마이그레이션 34): 층마다 겹친 순서(2026-11-12 Space 요청 7-2 「전부」 의 둘째 몫). 행은
  두 꼴이다 — `item_kind = 'unit'` 은 호기끼리 그리는 차례(`item_ref` 는 설비명이 아니라 **호기 키**라 이름을 바꿔도
  따라간다, `stack_no` 는 아래 → 위 1 부터), `'raised'` 는 호기 위 겹에 그리는 영역 · 도형의 요소 id(`stack_no` 0 —
  위 겹 안 차례는 `floor_layout_mark.source_row_no` 그대로라 요소 차례는 한 곳에만 둔다). 같은 겹 안 요소 차례는 이
  표가 아니라 요소 표다. `floor_layout_group_label` 처럼 리비전 없는 **공식** 층 현행값이고 가정 설비 시나리오의
  배치 차이(마이그레이션 31)에 들지 않는다 — 가정 세션은 공식 순서를 읽기만 하고, 가정 역할 저장이 순서를
  보내면 거부한다(배치 지문 `layout_hash` 는 그대로다). 행이 없는 층은 지금과 같이 그린다(호기는 설비 마스터 행
  차례 · 옮겨 온 호기 맨 위, 영역 · 도형은 호기 아래). 읽을 때 적힌 호기를 적힌 차례로 먼저, 적히지 않은 호기는
  그 위에 그 규칙으로 두고 모듈은 묶음째 붙으며, 지금 그 층에 없는 호기 · 요소의 행은 건너뛴다. 호기 행은 호기
  차례를 바꾼 적용만 쓴다 — 그때 편집기 도면 위 호기를 보낸 차례로 적고, 편집기 기준일에 도면에 없는 호기(보기
  페이더 범위에는 설 수 있다)의 저장된 행은 제자리(숨은 모듈은 형제 곁)에 남긴다. 호기 차례를 손대지 않은 적용(올림만
  바꿈)은 호기 행을 쓰지 않는다(`floor_layout_stack.staged_stack`). 저장은 층 단위
  DELETE+INSERT(PK 없음)이고 설비명은 같은 트랜잭션의 호기 키로 옮겨 쓴다(새 호기 키 포함 — 키가 없는 설비명은
  쓰지 않는다). 요소를 갈아 끼우는 저장은 지운 영역 · 도형의 올림 행을 함께 걷는다. 층 저장의 동시성 대조 지문
  (`floor_layout_fingerprint`)이 이 표를 셋째 값으로 보되 행이 없으면 0034 전 지문 그대로다. 검사 · 줄 세우기는
  `services/floor_layout_stack.py`.
- `fab_layout_profile`·`fab_layout_mark`(마이그레이션 13): Space S.PKG FAB 전체 도면. 머리는
  `layout_key = 'FAB'` 한 행(캔버스, `image_*` 는 옛 도면 자리 — `floor_layout_profile` 처럼 UPDATE 로 고친다)이고,
  요소는 `floor_layout_mark` 와 같은 열(동·층 제외)에 층 블록의 연결 대상 `link_building`·
  `link_floor` 를 더한 것이다(둘 다 있거나 둘 다 NULL, 층 블록은 필수). 층 표에 「FAB」 가짜 키를
  넣지 않으려고 표를 따로 둔다. 요소는 전체 교체(DELETE+INSERT)라 PK 가 없고, 요소 행이 없으면
  화면이 코드의 기본 배치를 그린다. 검사는 `services/fab_layout.py`.
- `floor_state_profile`·`floor_state`(설비 마이그레이션 29): Space 동·층 사용 상태(2026-10-24 결정 S1~S6). 머리는
  `profile_id = 1` 한 행(`version`·`source`·`updated_at` — 저장마다 version+1, 한 번도 저장하지 않았으면 행이 없어
  version 0)이고, 층 표는 **비활성 층만** 한 행(`building`·`floor_name`·`reason` — 직접 적은 사유 글(20자, 앞뒤 공백 뗌 —
  2026-10-26 결정, VARCHAR 에 CHECK 가 없어 마이그레이션 없음) 또는 옛 코드 `UNUSED` 사용 안 함·`NOT_LINE` 생산라인 아님,
  PK (동, 층))이다. 행이 없는 층은 사용이다. 저장은 화면이 편집을 시작할 때 본 version 을 대조하고
  (`require_profile_version(schema="equipment_ops")`) 바뀐 층만 고친다 — 다시 켠 층 DELETE · 사유만 바꾼 층 UPDATE ·
  새로 끈 층 INSERT(`persistence/floor_state_store.py`). 설비 시나리오·리비전과 무관한 공용 현행값이라 소유 칸이 없고,
  설비 마스터의 동·층 값과 저장 검사는 건드리지 않는다(Space 목록·도면과 층 고르기에서 숨길지만 정한다). 사유 길이·글자
  (20자·제어 문자 없음)와 30개 층 범위는 `services/floor_state.prepare_floor_states` 가 보고, 읽기는 30개 밖 행을 버리며
  사유 글은 그대로 그린다(손으로 넣은 빈 사유 — 앞뒤 공백뿐 포함 — 는 저장 입구의 「비우고 끄면 사용 안 함」 과 같이
  `UNUSED` 로 읽고 DB 행은 고치지 않는다, `floor_state.stored_reason`). 짝 없는 서로게이트(브라우저가 20단위에서 자른 이모지 반쪽)는 DuckDB 에
  닿으면 DB 를 무효로 만들므로 저장 입구가 뗀다. 옛 판(배포 `202610260700` 이하)은 옛 코드 둘 밖의 글을 「비활성」 으로
  읽어 화면은 깨지지 않지만, 그 판의 저장 입구는 옛 코드 둘만 받아 직접 적은 층이 남아 있으면 그 층들의 사유를 다시 고르거나
  켜기 전까지 층 사용 저장이 거절된다.
- `equipment_schedule_manual_downtime`(설비 마이그레이션 39): **입력 비가동 대수**(2026-10-27 결정 — 호기에 잇지 않고 공정 ×
  생산월로 넣는 비가동, 가용설비 현황 「Preference」 탭)를 **설비 시나리오마다 따로** 든다 — 일정 리비전이 소유하는 내용 표다.
  칸은 **0 아닌 것만** 한 행(`schedule_revision_id` · `process_name` 원본 공정명 · `production_month` `YYYYMM` 생산월 · `units`
  환산 대수 DOUBLE > 0, PK (리비전, 공정, 달))이고 행이 없는 칸은 0 이다. 저장은 그 시나리오 최신 위의 새 리비전
  (`origin='manual'` — 일정 · 비가동 · 배치 차이는 바로 앞 리비전 그대로)이고, 공식 시나리오면 바로 공식 발행한다. 복제 ·
  되돌리기 · 함께 넣기 · 배치 정리도 값을 싣는다. 리비전 머리의 `manual_downtime_hash` 는 그 값의 지문(빈 벌도 적음)이라 겹친
  저장을 값으로 가른다 — 남이 일정만 저장했으면 겹침이 아니다. 지문이 NULL 인 리비전은 0039 를 모르는 코드가 쓴 것이라
  같은 시나리오의 앞 리비전 → 복제 출처 → 공용 표 차례로 값을 잇는다. 이관은 그때의 공용 값을 모든 일정 리비전에 복사했고
  `manual_downtime_shared_version` 이 그 version 이다.
- `manual_downtime_profile`·`manual_downtime`·`manual_downtime_save`(설비 마이그레이션 32): 0039 전의 공용 입력 비가동이고,
  지금은 **최신 공식 발행의 값을 비추는 거울**이다 — 공식 발행마다 같은 트랜잭션에서 맞춘다(`equipment_repository._publish_revision`,
  값이 같으면 쓰지 않음). 앞 판 코드로 되돌려도 공식 값이 같고, 되돌린 동안 이 표에 고친 값은 다시 올리면 쓰지 않는다(다음 공식
  발행이 덮는다). 지금 앱은 공식 값만 읽고 쓴다(`load_manual_downtime` · `save_manual_downtime` — 값은 공식 리비전, 머리는 이
  표). 머리는 `profile_id = 1` 한 행(`version`·`saved_by`·`note`·`updated_at` — 값이 바뀔 때마다 version+1, 없으면 version 0)이고,
  칸 표는 바뀐 칸만 고친다 — 비운 칸 DELETE · 값만 바꾼 칸 UPDATE · 새 칸 INSERT(`persistence/manual_downtime_store.py`). 값이
  바뀐 때마다 이력 표에 한 행(넣기만)을 더한다. 값 범위(0 이상·상한 9999·달 꼴)는 두 자리 모두
  `services/manual_downtime.prepare_manual_downtime` 이 본다. 계산에서는 실행 쪽 설비 일정 기준 가용(필요 단축 일정 계획
  `가용대수`·가용설비 현황 Static 대비 일정의 설비 일정 기준 가용)에서 그 달 가용까지만 빼고(0 에서 멈춤), 계산 캐시 키는
  계산할 달로 좁힌 칸 자체다(AGENTS 5장 34·6장 「입력 비가동대수」).
- `process_cutoff`(마이그레이션 9): 공정별 Cut-off(그 공정 이후 입고까지의 표준 납기) 일수.
  `(process_name, product_scope)` PK 이고 `product_scope` 는 지금 모두 `'*'`(공정 전체 — 나중
  제품 축 자리)다. TAT·공정 선후관계가 저장소에 없어 파생값이 아니라 사람이 적는 원장이고,
  리비전 없는 현행값이다. `cutoff_days` 는 DOUBLE 로 받되 `services/wd_window.py` 가 내림해 쓴다.
  `필요 단축 일정` 화면·가용설비 현황 월별 가용대수가 읽는다.
- `shortening_filter_profile`·`shortening_filter_process`(마이그레이션 19): `필요 단축 일정` 화면의
  공용 조회 조건 — 머리 한 행(`start_month`·`end_month` `YYYYMM`, 둘 다 있거나 둘 다 NULL,
  version)과 고른 공정(`sort_order` 차례). 기간 NULL 은 「저장 안 함 → 조회기간 전체」, 공정 0행은
  「목표 미달 공정 전체」다. 기간과 공정은 따로 쓰고 쓸 때마다 version+1. 규칙은
  `services/shortening_filter_profile.py`.
- `shortening_baseline`·`shortening_baseline_process`·`shortening_baseline_unit`(마이그레이션 21):
  진척 비교의 **기준선** — 「기준선 저장」을 누른 그때의 필요단축 계획을 얼린 공용 기록이다.
  UPDATE 가 없고 새로 저장하거나 통째로 지운다(지우기는 자식 행부터 한 트랜잭션). 머리는
  `baseline_id`(uuid hex) PK·`baseline_name` UNIQUE 와 그때의 출처(설비 리비전·기준정보 버전·
  시나리오·리비전·`content_token` — 모르면 NULL), 공정 표는 그때 맞댄 공정과 Cut-off, 호기 표는
  목표(90~130%)마다 당긴 호기와 가상 호기(「추가N」)다. 외래키는 없다. SQL 은
  `persistence/shortening_baseline_store.py`, 얼리는 규칙은 `services/shortening_baseline.py`.
- `shortening_progress_log`·`shortening_progress_goal`(마이그레이션 36): 필요 단축 일정 **누적 진척** — 사람이 주마다 적은
  단축 필요일수 기록(`iso_year`·`iso_week` PK — 해 넘김 차례가 (해, 주)로 맞음, `shortening_days` 0 이상, 마지막 저장자 · 시각)과
  최종 목표 머리 한 행(`goal_days`·`goal_year`·`goal_week` 함께 있거나 함께 NULL, `version`). 기록은 주 한 줄만 넣기 · 고치기 ·
  지우기(화면이 본 값과 대조), 목표는 version 대조로 갈아 쓴다(지우기는 칸을 비우고 version+1). 화면 계산과 잇지 않는 손
  기록이고 리비전 · 설비 시나리오와 무관한 공용 값이라 소유 칸 · 외래키가 없다. SQL 은
  `persistence/shortening_progress_log_store.py`, 규칙은 `services/shortening_progress_log.py`.
- `shortening_progress_snapshot`·`shortening_progress_snapshot_process`·`shortening_progress_snapshot_unit`(마이그레이션 37):
  누적 진척 **넣기 스냅숏** — 「이번 주 값 넣기」 로 그 주 기록을 저장할 때 그 화면이 보던 고른 목표의 호기 표(범위 공정 · Cut-off ·
  당긴 호기와 추가N — 진척 비교 짝짓기가 읽는 칸)를 기록 줄과 같은 쓰기 트랜잭션에서 남긴다. 머리 PK 는 기록과 같은 해·주이고
  `log_updated_at` 이 그 기록 줄의 `updated_at` 과 같을 때만 읽는다(옛 코드가 그 주를 고치면 버림). 기록 값은 0036 그대로 사람이
  적은 수이고 손으로 적은 주는 스냅숏이 없다. 갈아 쓰기는 새 `snapshot_id`(머리 제자리 UPDATE · 새 자식 INSERT · 옛 자식 DELETE),
  기록 지우기는 같은 트랜잭션에서 셋 다 지운다. 「주차별」 그림의 까닭 항목은 저장하지 않고 그릴 때 바로 앞 기록 주의 스냅숏과
  견줘 센다. SQL 은 `persistence/shortening_progress_snapshot_store.py`, 가름은 `services/shortening_progress_reasons.py`.
- `equipment_scenario`·`equipment_schedule_revision`·`equipment_schedule_snapshot`·`equipment_schedule_downtime_snapshot`·
  `equipment_official_release`·`equipment_legacy_boundary`(마이그레이션 27): **설비 시나리오**. 설비 마스터의 일정 일곱 칸
  (제진대·물류·반입·Qual·정지·반출/이설 일정 — 정지·반출/이설의 DB 이름은 `removal_date`·`relocation_date` 그대로 — 과
  `scenario_memo`)과 비가동 일정 전체가 시나리오 일정 리비전에 매달리고 공통 칸은 공통 대장 리비전에 남는다. 일정·비가동은
  설비명이 아니라 호기 키(`unit_key`)에 매달린다 — 공통에서 이름을 바꿔도 다른 시나리오의 일정이 고아가 되지 않는다.
  이관 리비전(`origin='legacy'`)은 스냅샷 행 없이 `legacy_revision_id` 가 옛 행을 가리킨다(읽기 투영·레거시 변환째 읽는다).
  리비전 머리는 `origin`(legacy·save·clone·propagate·restore — 허용값은 서비스가 본다)·`common_revision_id`(저장 때 함께 본
  공통)·`saved_by`·`revision_name`(E7 — 나중에 고칠 수 있는 이름표, 이 한 칸만 UPDATE 한다. 40자까지는 저장소가 지킨다)·내용
  해시를 갖는다. 「이 리비전으로 되돌리기」 는 옛 리비전을 고치지 않고 그 일정을 지금 공통과 합쳐 같은 시나리오의 새
  리비전(`origin='restore'`)으로 넣는다. 시나리오의 `status` 는 `ACTIVE` · `ARCHIVED`(보관 — 행은 그대로, 화면 목록 · 함께 넣기 · 교차
  검증에서 빠짐)이고, 영구 삭제는 보관본의 내용 표 여섯 → 일정 리비전 · 공식 발행 → 시나리오를 한 트랜잭션에서 지운다(이관 리비전이
  가리키는 옛 공통 행은 남는다). 공식 발행은 append-only 이고 「옛 배포로 저장한 흔적」 은 마지막 경계 행의
  `through_revision_no` 뒤 계약 v3 이하 공통 리비전이다(있으면 설비 마스터 저장과 되돌리기를 막는다).
  `shortening_baseline` 에는 설비 쪽 출처 칸 넷(`equipment_schedule_revision_ref`·`equipment_schedule_revision_no`·
  `equipment_scenario_name`·`equipment_release_no`)이 붙는다. SQL 은 `persistence/equipment_scenario_store.py`, 나누기·합치기
  규칙은 `services/equipment_scenario.py`.
- `equipment_schedule_layout_unit`·`equipment_schedule_layout_mark`·`equipment_schedule_layout_label`과
  `equipment_schedule_revision.layout_hash`(마이그레이션 31): **가정 설비 시나리오의 Space 배치 차이**(위 「가정 설비 시나리오의
  배치 차이」). PK 가 있고 FK 가 없으며 넣기만 한다. 칸 이름은 공통 대장 마스터 표·층 요소 표(`floor_layout_mark`)와 같다.
  얹기·나누기·정규화는 `services/layout_overlay.py`, 역할 나누기·발행 막기는 `persistence/equipment_repository.py`.
- `schedule_snapshot`: 마이그레이션 1에서 생성한 기존 입고·셋업 일정 보존용 레거시 테이블.
- `equipment_snapshot`, `downtime_snapshot`: 마이그레이션 2 계약의 과거 리비전
  보존용 레거시 테이블. 신규 저장은 마이그레이션 3의 두 스냅샷 테이블을 사용한다.

화면이 보는 한 벌은 **(공통 대장 최신, 설비 시나리오 일정 리비전) 쌍을 합친 스냅샷**이다. 세션은 일정 리비전 하나를
고정해 들고(새 세션은 최신 공식 발행) 그 합친 스냅샷이 가용설비 현황·필요 단축 일정·공정 Capa 상세의 편집 원본·계산 원천이며
제약 시뮬레이션의 계산 원천(읽기만 — 어느 DB 에도 쓰지 않는다)이고,
Space 현황도 그 세션 쌍을 그린다(설비 시나리오 2단계 S3 — 가정 시나리오면 그 리비전의 배치 차이를 얹은 배치).
가정 설비 시나리오의 합친 스냅샷에는 그 리비전의 호기 배치 차이가 얹혀 있다(설비 `0031`) — 위치는 가용대수·확보율 계산에
들지 않지만 계산 프레임은 얹은 그대로라 배치만 바꾼 가정 시나리오도 계산 캐시 칸을 따로 쓴다(값은 같다 — LY6). 저장은
대상이 공식 설비 시나리오면 배치를 공통 대장·층 현행값에, 가정이면 그 시나리오 새 일정 리비전의 배치 차이로 쓴다. 일정 수정, 신규 호기·비가동 추가 또는 행 삭제 후 저장하면 기존
리비전을 갱신하지 않고 **바뀐 쪽만** 새 전체 스냅샷을 추가한다 — 공통 칸·기존 보유대수가 바뀌었으면 공통 대장 리비전, 일정
칸·비가동이 바뀌었으면 그 시나리오의 일정 리비전, 둘 다 그대로면 아무것도 쓰지 않는다(`0027` 뒤 첫 저장만은 공통이 그대로여도
계약 v4 공통 한 벌을 함께 쓴다). 새 호기·새 비가동은 기본으로 다른 시나리오에도 같은 일정으로 넣고(그 시나리오들에 새 일정
리비전), 공식 시나리오에 새 일정 리비전이 생기면 기본으로 공식 발행까지 한다. 그 시나리오에 일정 행이 없는 호기(일정 없음)는
그 시나리오 계산에 들지 않는다. 기존 보유대수는 즉시 가용, 신규 호기는 반입일부터
총대수, Qual일부터 가용대수로 계산한다. 보관유무 Y 와 활성 운영 비가동은 가용에서 제외하고,
정지일정·반출/이설일정 가운데 이른 날부터 보유·가용에서, 반출/이설일정(없으면 정지일정)부터
레이아웃에서 제외한다. 신규 호기의 반입·Qual 일정은 비워도
저장되며(`arrival_date`·`qual_date` NULL) 반입이 비면 입고 예정, Qual 이 비면 셋업 진행중으로
남아 가용대수에 들지 않는다.
Qual상태(옛 확정상태)는 Qual 일정의 계획·확정·완료·지연 모니터링 용도이며 가용 산식에는 사용하지
않는다. Qual일정이 있는 신규 호기에만 필수다. 반입상태도 같은 네 값의 모니터링 값이고 비워도
저장된다. 반입실적·Qual실적은 Space 실물 판정과 일정 확인 알림에만 쓰고 가용 산식에는 쓰지 않는다.
집계형 기존 보유대수는 호기·좌표가 없어 Space 배치에는 포함하지 않는다. 시뮬레이션 DB의
공정·설비 테이블은 읽지 않으며, 공정명은 향후 Dynamic Capa 연결 계층의 호환 키로만 보존한다.

## 실적 이력 확장 원칙

표준 Capa 와 실적(효율·UPEH·생산실적·수율 — 실행 관리가 모으고 Dynamic Capa 가 실현 Capa 로 다시
낸다)은 수명주기가 다르므로 같은 리비전 스냅샷에 넣지 않는다.

```text
Capa 시나리오·리비전
        └─ 표준 Capa 상세 (공정·제품·Stack·WF 속성·소요기준)

실적효율 누적 이력                    생산실적 누적 이력
        └─ 원천일자·배치ID·등록시각           └─ 원천일자·배치ID·등록시각
                   └──────── 조회 시점에 상세 키로 연결 ────────┘
```

- 실적효율과 생산실적은 원천 갱신 주기마다 신규 배치를 적재하고 과거 확정 행을 기본적으로
  덮어쓰지 않는다. 정정 데이터의 식별·최신 유효행 선택 정책은 실제 DB 계약 시 확정한다.
- 실적 이력은 시나리오마다 복제하지 않는다. 분석 실행에는 사용한 표준 `revision_id`, 실적
  원천 기준일, 배치 ID 또는 조회 시각을 기록해 같은 결과를 재현할 수 있게 한다.
- 기본 연결 수준은 `일자 + 공정 + 제품정보 + Stack + WF 구분`이며, 원천이 제공하면
  설비·호기·Shift를 상세 키로 추가한다. 명칭이 다른 원천은 별도 Master 매핑을 거친다.
- 제품 Mix 상세 Capa와 실적은 먼저 같은 상세 키에서 연결한다. 상위 Capa와 생산수량은
  합계, 효율은 계획시간, UPEH는 실가동시간 가중평균으로 집계하며 비율은 집계 합계에서
  다시 산출한다.
- Rundown·실가동·설비 Down·기타 제약시간의 실제 컬럼, 상호배타성 및 하루/설비 기준 시간
  합계 검증은 실적효율 DB 연결 단계에서 확정한다.
- **수율 실적**도 같은 원칙을 따른다 — 시나리오마다 복제하지 않는 누적 이력이고, 기준은 리비전의
  `RQ_YLD`(월·제품정보·Stack·CUSTOM·WF 구분의 `EDS_수율`·`BE_수율`)다. 실적을 `RQ_YLD` 에 덮어쓰지
  않는다. 원천 컬럼·키·집계(투입 가중)·정정 규칙은 아직 계약 전이다(`docs/TODO.md` 「수율 실적
  DB 계약」). 지금 `수율 실적` 화면의 값은 합성 데모(`services/performance_actuals.py`)다.

## 마이그레이션과 복구

- 시뮬레이션 마이그레이션은 `persistence/migrations/`, 설비 전용 마이그레이션은
  `persistence/equipment_migrations/`의 번호순 SQL 파일이다.
- 적용된 파일의 체크섬이 바뀌면 시작을 중단한다. 운영 DB에 적용된 SQL은 수정하지 않고
  다음 번호 파일을 추가한다.
- 신규 시나리오 저장은 메타데이터, RQ 기본 스냅샷, 초기 리비전과 프리셋이 모두 성공해야
  커밋한다. 중간 오류는 전체 롤백한다.
- 설비 운영 저장도 리비전 메타데이터와 세 입력 스냅샷을 단일 트랜잭션으로 커밋한다.
- 목록에서 치우는 기본 수단은 보관이다 — `app_meta.scenario.status` 를 `ARCHIVED` 로
  바꾸고 `app_meta.dataset.status` 도 함께 옮긴다. 상태 컬럼은 `0001_initial.sql` 의
  `CHECK (status IN ('ACTIVE','ARCHIVED'))` 를 그대로 쓰므로 새 마이그레이션이 없다.
  보관 시 공용 GAP 비교 프로필(`app_meta.global_comparison_scenario`)의 대상과 그 시나리오를 가리키는 주요
  Case(`app_meta.global_main_cases`)도 비운다 — 되돌려도 지정은 돌아오지 않는다. 영구 삭제도 같다.
- 영구 삭제는 물리 삭제다. 지울 표는 `information_schema` 에서 소유 컬럼
  (`scenario_id`·`dataset_id`·`revision_id`)으로 찾아 한 트랜잭션에서 지운다. 표 목록을
  손으로 적으면 새 마이그레이션의 표가 빠져 주인 없는 행이 남고, 그 누락은 삭제한 뒤에야
  드러난다. DuckDB는 지운 페이지를 파일에 되돌려주지 않아 파일 크기는 줄지 않는다.
- STEP·MCP 경로 키 도입 전 첫 행 유지 방식으로 저장한 사내 검증 시나리오는 의미를
  추정해 보정하지 않는다. 기존 시나리오를 제거하고 원천 Query로 신규 등록한다.
- 마이그레이션 0015가 만드는 공용 공정 표시명 프로필은 `RQ_*` 어느 표에도 오버레이하지
  않는다. 표시순서와 달리 리비전 스냅샷 캐시를 비울 이유가 없고, 화면 Figure 캐시는
  프로필 버전 정수를 키 원소로 받아 무효화한다. 시나리오 `content_token`은 재발급하지
  않는다.
- 마이그레이션 0039는 `rev_data`·`ref_data` 의 CUSTOM 키 8표에 `CUSTOM` 칸을 기본값 `-` 로 더한 뒤 기본값을 걷는다
  (새 행은 앱이 늘 값을 싣는다). 옛 리비전의 값 칸은 그대로라 계산 결과가 전후 같고(`tests/test_migration_0039_custom.py`),
  되감아 다시 걸어도 같다. 옛 표지 행과 부품을 가른 새 리비전이 만나는 비교 GAP 은 계산이 다시 짝짓는다(AGENTS.md 7장).
- 마이그레이션 0040은 빈 부하 예외 선언 판 이력 표(`app_meta.route_load_exception_version`)만 만들고 다른 표는 건드리지 않는다
  (`tests/test_migration_0040_route_load_exception.py`). 확인 스크립트는 사본을 마이그레이션하지 않으므로 0040 전 사본에는 그
  표가 없다 — 읽기(`route_load_exception_store.read_route_load_exceptions`)는 그때 `None` 이고 표를 만들지 않는다.
- 마이그레이션 0014는 이미 저장된 EDP-TSV 행의 `WF 구분` `Top`을 `Top_e`로 이관해 신규 파생과
  값을 맞춘다. `ref_data`·`rev_data`의 RQ 7개씩을 갱신하고, 판별은 `RQ_PKG_PLAN`의 `제품타입`과
  원천의 제품→타입 매핑을 쓰며 매핑이 갈리는 제품은 건드리지 않는다.
- 두 DuckDB 파일은 한 쌍으로 백업·복원한다 — 세대 포인터 하나가 두 스냅샷을 함께 가리키고 그 PUT 이
  게시다. 스냅샷은 앱을 끈 자리에서 `persistence/snapshot_export.py`의 `ATTACH` +
  `_sql_helpers.copy_database()`, 앱 안에서는 쓰기 잠금 · CHECKPOINT · stat 대조 아래의 바이트 복사다.
  설치할 때 기존 파일과 `.wal`은 지우지 않고 `data/temp/objectstore/superseded/`로 물러난다. 운영 앱은
  시작할 때 받고 저장하면 일꾼(`object_sync_worker.py`)이 올린다. 변경 표시는 `sync_boot.py`가 켠
  `persistence/sync_state.py` 사이드카, 게시 상태는 `sync_generation.json` 이다. 사람이 해야 하는
  절차는 `docs/objectstore_setup.md`에 있다.
- 새 DuckDB 파일은 `persistence/_sql_helpers.py`의 `DUCKDB_BLOCK_SIZE`(16 KiB)로 만든다.
  DuckDB 기본 블록 256 KiB는 행이 2,767개뿐인 첫 부팅 DB도 24.5 MiB로 부풀리며, 16 KiB에서는
  같은 내용이 4.2 MiB이고 리비전 저장당 증가분도 2.5~9.5 MB에서 0.6 MB로 줄어든다. 블록 크기는
  파일 생성 시점에 각인되므로 기존 파일은 영향을 받지 않는다. 같은 파일에 configuration이 다른
  연결이 하나라도 섞이면 DuckDB가 연결을 거부하므로 모든 연결은 `_sql_helpers.connect()`를 쓴다.
- DuckDB는 삭제·재작성으로 생긴 free 블록을 파일 안쪽에 남기고 `CHECKPOINT`·`VACUUM`으로 파일을
  줄이지 않는다. 공간 회수와 기존 파일의 블록 크기 전환은 `scripts/compact_duckdb.py`가 하는
  `ATTACH` + `_sql_helpers.copy_database()` 재구축뿐이며, 교체 전에 표 목록과 행 수 일치를 검증한다.
  `COPY FROM DATABASE` 는 외래 키 자식 행을 부모보다 먼저 넣어 제약 위반으로 멈출 수 있으므로(설비
  DB 의 `equipment_ops.revision` 자식 표들) `copy_database()` 는 구조만 `COPY FROM DATABASE … (SCHEMA)`
  로 옮기고 데이터는 부모 표부터 한 트랜잭션 안에서 `INSERT … SELECT` 한다. 스냅샷 내보내기도 같은 길이다.
  WAL이 남아 있으면 실행을 중단하지만 유휴 상태의 앱은 잠금도 WAL도 남기지 않으므로 반드시
  앱을 정상 종료한 뒤 실행한다. 원본은 행 수를 세는 순간부터 검증이 끝날 때까지 한 연결에서
  READ_ONLY 로 붙들어 그동안 앱의 쓰기 연결을 막고, managed 모드에서는 살아 있는 심장박동을 보면
  시작 전에 중단한다. 심장박동은 rerun 때만 적히므로 최근 90초 안에 rerun 한 앱만 잡히고 유휴
  앱은 managed 모드에서도 보이지 않는다. 교체 직전 닫고 옮기는 수 ms 의 틈은 남는다.
