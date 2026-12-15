# Purpose: 텃밭마을 저장 파일을 loginid 로 찾는다 — 버킷 안 파일 이름 한 줄을 찍는다.

"""loginid → 저장 파일 이름(`community/saves/<열쇠>.json`).

파일 이름은 loginid 에서 셈한 값이라 버킷 목록만 보고는 누구 것인지 모른다. 개발자가 한 사람의
판을 되살리거나 지울 때 이것으로 찾는다. 하루치 앞 판은 같은 열쇠의 `community/days/<열쇠>/` 아래다.
S3 를 부르지 않는다.

    python scripts/village_save_name.py <loginid>
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from capa_simulation.auth.access import normalize_loginid  # noqa: E402
from capa_simulation.io import village_saves  # noqa: E402

REFUSED = 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="텃밭마을 저장 파일 이름 찾기")
    parser.add_argument("loginid")
    loginid: str = parser.parse_args(argv).loginid
    if normalize_loginid(loginid) is None:
        print("loginid 꼴이 아닙니다.", file=sys.stderr)
        return REFUSED
    print(village_saves.save_key(village_saves.object_name(loginid)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
