# Purpose: 지문 대조 2단(지금 앱 화면) 뜨기를 그 시험 파일만 도는 pytest 프로세스로 부른다.

"""지문 대조 2단 — 지금 앱이 그린 값을 AppTest 로 받아 적는 `tests/test_fp_screen_capture.py` 를
부른다.

    PYTHONPATH=src python scripts/fp_screens.py --sim <사본>/data/capa_simulation.duckdb \\
        --eq <사본>/data/equipment_availability.duckdb --work <임시 폴더> --out <지문.json> \\
        [--today 2026-11-02] [--pages static_capa,home] [--tabs] [--raw] [--keep-values] \\
        [--modules <모듈 뿌리> [--modules-disabled <끌 id 쉼표 | *>]] [--theme dark] \\
        [--round <회차>]

- 등록표(`scripts/fp_registry.json`)에 덩이가 있는 화면을 그려 등록표 id 로 적는다. `--raw` 면
  26화면 전부를
  그려 등록표 밖 덩이도 자리 번호 id(`<화면>/_raw.…`)로 적는다 — 다음 웨이브가 등록표를 채울
  재료이고,
  「오늘」 얼리기를 확인하는 판(같은 날 두 번은 같고 다른 날은 「오늘」 에 기대는 화면만 달라야
  한다)이다.
- **따로 한 프로세스로 돈다**(설계 `fingerprint.md` 5-2) — v2 컴포넌트 대역(`tests/conftest.py`)이
  있어야 하고,
  다른 시험이 진짜 오늘로 채운 캐시 칸을 꺼내 쓰지 않아야 한다. 시험 파일이 시작 때 캐시를 비우고
  「오늘」 을 얼린다(`fp_today`).
- DB 는 `--work` 아래 시험 임시 폴더로 다시 복사한 사본만 연다. 운영 DB 자리 · 저장소 안은 받지
  않는다.
- `--modules` — 모듈 켬 회차. 시험 묶음(`tests/conftest.py`)은 모듈 뿌리를 늘 없는 자리로
  돌리는데, 이 뿌리를 다시 켜 사이드바 「모듈」 상자 · 색인 · Admin 「모듈 상태」 가 선 화면을
  뜬다(모듈 데이터 뿌리는 시험 임시 폴더). 머리 `modules` 에 그 판의 정체를 적는다 — 새 서버
  쪽(`fp_api.py --modules`)과 같아야 견준다. 사외는 합성 견본(`tests/fixtures/modules` 의
  demo_*)만 쓴다.
  `--modules-disabled` 는 끄는 스위치(`CAPA_MODULES_DISABLED`) 값 — 모두 끈 판(`*`) 등.
- `--theme dark` — 어둡게 회차. 화면을 주소 인자 `theme=dark` 로 그리고 머리 `theme` 에 적는다
  (새 서버 쪽 `fp_api.py --theme dark` 와 같아야 견준다). 서버가 테마로 짓는 그림 · 표 색을 어둡게도
  견준다.
- `--round <회차>` — 지문 회차(등록표 `rounds` — 빈 설비 DB 회차 등). 그 회차 세션 값(「샘플
  데이터」 끔 등)을 모든 화면에 넣고 머리 `round` 에 적는다(새 서버 쪽 `fp_api.py --round` 와 같아야
  견준다).

종료 코드는 pytest 의 것(0 통과 · 1 화면 오류 · 위치 어긋남)이다.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fp_service  # noqa: E402
import inspect_revision_calculations as inspect  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CAPTURE_TEST = ROOT / "tests" / "test_fp_screen_capture.py"


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="지문 대조 2단 — 지금 앱 화면의 지문")
    parser.add_argument("--sim", type=Path, required=True, help="합성 시뮬레이션 DB(사본)")
    parser.add_argument("--eq", type=Path, required=True, help="합성 설비 DB(사본)")
    parser.add_argument("--work", type=Path, required=True, help="pytest 임시 폴더를 둘 곳")
    parser.add_argument("--out", type=Path, required=True, help="지문 목록 json")
    parser.add_argument("--today", default=fp_service.DEFAULT_TODAY)
    parser.add_argument("--pages", default="", help="쉼표로 화면 id(비우면 등록표 · --raw 면 전부)")
    parser.add_argument("--tabs", action="store_true", help="stateful 탭을 하나씩 열어 본다")
    parser.add_argument("--raw", action="store_true", help="등록표 밖 덩이도 자리 번호로")
    parser.add_argument("--keep-values", action="store_true", help="합성 표본일 때만 값도 싣는다")
    parser.add_argument(
        "--registry", type=Path, help="등록표 경로(비우면 scripts/fp_registry.json)"
    )
    parser.add_argument("--modules", type=Path, help="모듈 켬 회차 — 켤 모듈 뿌리")
    parser.add_argument("--modules-disabled", default="", help="모듈 켬 회차의 끄는 스위치 값")
    parser.add_argument("--theme", choices=("", "dark"), default="", help="어둡게 회차(dark)")
    parser.add_argument("--round", default="", help="지문 회차(등록표 rounds — 빈 설비 DB 등)")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    places = (Path(args.sim), Path(args.eq), Path(args.work))
    if any(inspect.operational_path(place) for place in places):
        print("멈춤 — 운영 DB 자리나 저장소 안은 받지 않는다(DB 를 열지 않았다)", file=sys.stderr)
        return 2
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    environment = dict(os.environ)
    environment.update(
        {
            "FP_SIM_DB": str(Path(args.sim).resolve()),
            "FP_EQ_DB": str(Path(args.eq).resolve()),
            "FP_OUT": str(Path(args.out).resolve()),
            "FP_TODAY": str(args.today),
            "FP_PAGES": str(args.pages),
            "FP_TABS": "1" if args.tabs else "",
            "FP_RAW": "1" if args.raw else "",
            "FP_KEEP": "1" if args.keep_values else "",
            "FP_REGISTRY": "" if args.registry is None else str(Path(args.registry).resolve()),
            "FP_MODULES_ROOT": "" if args.modules is None else str(Path(args.modules).resolve()),
            "FP_MODULES_DISABLED": str(args.modules_disabled),
            "FP_THEME": str(args.theme),
            "FP_ROUND": str(args.round),
            "PYTHONIOENCODING": "utf-8",
            "PYTHONPATH": os.pathsep.join(
                [str(ROOT / "src"), *filter(None, [os.environ.get("PYTHONPATH", "")])]
            ),
        }
    )
    command = [
        sys.executable,
        "-m",
        "pytest",
        str(CAPTURE_TEST),
        "-q",
        "-p",
        "no:cacheprovider",
        "--basetemp",
        str(work / "pytest"),
        "-x",
    ]
    completed = subprocess.run(command, cwd=ROOT, env=environment, check=False)
    return int(completed.returncode)


if __name__ == "__main__":
    raise SystemExit(main())
