# Purpose: 새 서버 CSV 등록이 새 데이터셋 프리셋(전 기간 · 전 공정 · 표준 목표 비움)을 싣는지 본다.

"""새 데이터셋 프리셋(4차 shared-rest — 공용 점검 `test_scenario_preset_state` 의 두 항목).

지금 화면은 등록할 때 `capture_full_data_scenario_preset` 로 원천 전 기간 · `RQ_REQB` 전 공정을
켜고 표준 목표 조회 설정을 비운다(세션의 조회기간 · 공정 선택 · 표준 목표 칸을 따르지 않는다). 새
서버 「DB 등록」 CSV 저장(`api.scenario_register`)은 세션이 없어 같은 몸
`full_data_scenario_preset` 을 부른다 — 저장한 리비전을 지금 앱이 불러올 때 읽는 저장소 값
(`load_revision().preset`)으로 다시 읽어 그 꼴인지 본다. 바탕은 `test_web_scenario_register` 의
host(내장 시드를 공식버전으로 세운 빈 저장소)와 합성 원천 CSV(`DEMO_*` 만)다.
"""

from __future__ import annotations

from typing import Any

from source_csv_samples import demo_core_rows, source_csv_bytes
from test_source_csv import _with_custom
from test_web_scenario_register import TAB, _post, _repository, _upload, host

from capa_simulation.persistence.models import (
    DEFAULT_STANDARD_TARGET_DETAIL_LEVEL,
    DEFAULT_STANDARD_TARGET_OUTPUT_METRIC,
)

__all__ = ["host"]


def test_a_csv_registration_activates_every_month_and_process_and_clears_the_target_view(
    host: Any,
) -> None:
    rows = _with_custom(demo_core_rows())
    _status, body = _upload(host, source_csv_bytes(rows), "demo-preset.csv")
    data = body["data"]
    prefill = data["prefill"]["DEMO-SIM-1"]
    status, done = _post(
        host,
        f"{TAB}/csv/save",
        {
            "file_id": data["file_id"],
            "code": "DEMO-SIM-1",
            "source_name": prefill["source_name"],
            "scenario_name": "CSV 프리셋 시험",
            "revision_name": prefill["revision_name"],
            "registered_at": "2026-08-29 14:30:00",
            "note": "합성 견본",
        },
    )
    assert status == 200, done
    saved = done["data"]

    revision = _repository().load_revision(saved["revision_id"])
    preset = revision.preset
    tables = revision.tables
    months = sorted(
        {
            int(month)
            for frame in tables.values()
            if "생산계획년월" in frame.columns
            for month in frame["생산계획년월"].dropna().tolist()
        }
    )
    assert (preset.start_month, preset.end_month) == (months[0], months[-1])
    assert saved["period"] == [months[0], months[-1]]
    processes = sorted(tables["RQ_REQB"]["공정"].astype("string").str.strip().dropna().unique())
    assert list(preset.included_processes) == processes
    assert preset.standard_target_processes == ()
    assert preset.standard_target_start_date is None
    assert preset.standard_target_end_date is None
    assert preset.standard_target_show_detail is False
    assert preset.standard_target_detail_level == DEFAULT_STANDARD_TARGET_DETAIL_LEVEL
    assert preset.standard_target_output_metric == DEFAULT_STANDARD_TARGET_OUTPUT_METRIC
