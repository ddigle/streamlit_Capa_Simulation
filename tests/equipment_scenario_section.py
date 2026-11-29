# Purpose: 설비 시나리오 관리 구획을 시험 설비 DB 로 띄우는 AppTest 를 짓는 시험 도우미다.

"""설비 시나리오 관리 구획 시험이 함께 쓰는 화면 띄우기.

시험 설비 DB 로 세션을 풀고(`resolve_equipment_session`) 그 세션으로 관리 구획
(`render_equipment_scenario_management`)을 그리는 AppTest 다. 회차 한도는 60초다.
"""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest


def scenario_section(path: Path) -> AppTest:
    """시험 설비 DB `path` 로 설비 시나리오 관리 구획을 그리는 AppTest(아직 돌리지 않았다)."""
    return AppTest.from_string(
        f"""
from capa_simulation.components.equipment_scenario_management import (
    render_equipment_scenario_management,
)
from capa_simulation.equipment_scenario_activation import resolve_equipment_session
session = resolve_equipment_session({str(path)!r})
render_equipment_scenario_management({str(path)!r}, session)
""",
        default_timeout=60,
    )
