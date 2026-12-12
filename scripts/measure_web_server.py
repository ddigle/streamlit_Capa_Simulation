# Purpose: 새 서버를 DB 사본으로 띄워(또는 떠 있는 서버에 붙어) 가장 긴 요청 · 동시 HOME · 상태
# 검사 · 메모리를 재어 화면에 표로 낸다.

"""새 서버 시간 · 메모리 재기(장부 J8 — 사내는 사내 에이전트가 사본으로 친다, 런북 0장).

    python scripts/measure_web_server.py --data-dir <DB 사본 폴더> --port 8790
    python scripts/measure_web_server.py --base http://127.0.0.1:8790 --pid <서버 pid>

- **띄우는 판**(`--data-dir`): 두 DB 파일을 임시 폴더로 복사하고 그 복사로
  `scripts/run_web_server.py` 를 띄운다 — 준 폴더는 열지 않는다. 지금 앱 DB 자리(저장소 `data/`)는
  받지 않는다(쓰는 중인 DuckDB 를 복사하면 깨진 사본이 될 수 있다). 통합인증 · 운영 표지 ·
  모듈 칸은 띄우는 서버 환경에서 뺀다(새 서버 시험 빌드는 그 설정으로 뜨지 않는다). 공식버전 자동
  갱신 예약의 허락 칸(`CAPA_AUTO_OFFICIAL_UPDATE`)도 뺀다 — 새 서버는 첫 계산 요청에서 예약을
  세우므로, 사용자 앱을 띄운 창(그 칸이 남은 창)에서 돌려도 사본 위에 예약 스레드가 서지 않게
  (`check_deploy_screens.app_environment` · `benchmark_home` 과 같다). 끝나면 끄고 임시 폴더를
  지운다.
- **붙는 판**(`--base` · `--pid`): 이미 떠 있는 새 서버를 잰다. `--pid` 를 주면 메모리도 잰다.
  그 서버의 환경은 이 도구가 고르지 못한다 — 사본 서버는 자동 갱신 허락 칸이 없는 창에서 띄운다.
- **장면**(차례대로): 뜨는 시간 → 첫 껍데기 상태 → 첫 HOME(차가움) · 다시 HOME → 무거운 화면 값
  창구 첫 요청 → 새 편집본 HOME → 같은 리비전 HOME 동시 N(늘 있는 장면) → 탭마다 다른 편집본 HOME
  동시 N(가장 나쁜 장면). 동시 장면 동안 상태 검사(`/_stcore/health`) · 껍데기 상태
  (`/shell/status`) 응답 시간과 서버 메모리(RSS — 리눅스 `/proc`)를 0.5초마다 잰다.
- **편집본**은 기준 정보 표(`RQ_RUN_RATE`) 첫 줄 첫 값 칸을 탭마다 조금씩 다르게 고쳐 적용한
  서버 편집본이다(서버 메모리 — DB 에 쓰지 않는다).
- **앞단 끊김 어림**(`--cut 60,120`): 장면마다 그 초를 넘은 답의 수를 센다(실제로 끊지는 않는다).
- **결과는 화면에만** 낸다. `--json <파일>` 을 주면 같은 값을 그 파일에도 쓴다 — 사내 자리에 두고
  사외로 옮기지 않는다.
"""

from __future__ import annotations

import argparse
import concurrent.futures as futures
import gzip
import json
import os
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SERVER_SCRIPT = PROJECT_ROOT / "scripts" / "run_web_server.py"
LIVE_DATA_DIR = PROJECT_ROOT / "data"
DB_FILES = ("capa_simulation.duckdb", "equipment_availability.duckdb")
# 사람이 쓰는 앱 자리(8501 ~ 8519)는 받지 않는다.
RESERVED_PORTS = range(8501, 8520)
# 띄우는 서버 환경에서 빼는 칸 — 통합인증 · 운영 표지(새 서버 시험 빌드는 그 설정으로 뜨지 않는다)와
# 공식버전 자동 갱신 예약의 실행 줄 허락(`capa_simulation.auto_update_scheduler.ENV_VAR` — 사본 위에
# 예약 스레드가 서지 않게).
DROPPED_ENV = ("ADFS_CLIENT_ID", "CAPA_SSO", "APP_ENV", "CAPA_AUTO_OFFICIAL_UPDATE")
MODULES_ENV = "CAPA_MODULES_ROOT"
HEAVY_LIMIT_ENV = "CAPA_WEB_HEAVY_LIMIT"
TAB_HEADER = "X-Capa-Tab"
# 재는 서버는 루프백이다 — 환경변수 프록시를 지나지 않게 프록시 없는 요청기로 보낸다.
_DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))
API = "/api/v1"
EDIT_TABLE = "RQ_RUN_RATE"
BOOT_SECONDS = 180.0
POLL_SECONDS = 0.5
# 무거운 화면 값 창구 — 첫 요청 시간(합성 표본 perf-mem 에서 오래 걸린 차례).
HEAVY_VIEWS = (
    "/views/process-capa-detail",
    "/views/required-shortening",
    "/views/constraint-simulation",
    "/views/home/summary.xlsx",
    "/views/available-equipment?tab=summary",
    "/views/calculation-result/required",
    "/views/static-capa",
    "/intro/summary",
)


# --------------------------------------------------------------------------- 손님
@dataclass
class Answer:
    path: str
    status: int | None
    seconds: float
    wire: int = 0
    size: int = 0
    data: Any = None
    error: str | None = None


def call(
    base: str,
    method: str,
    path: str,
    *,
    tab: str,
    body: Any = None,
    timeout: float = 600.0,
    keep: bool = False,
) -> Answer:
    """창구 하나(`/api/v1` 아래 경로) — 걸린 초 · 선 위 바이트 · 푼 바이트 · (keep) JSON data."""
    url = base.rstrip("/") + (path if path.startswith("/_stcore") else API + path)
    payload = None if body is None else json.dumps(body).encode("utf-8")
    headers = {"Accept": "application/json", "Accept-Encoding": "gzip", TAB_HEADER: tab}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=payload, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with _DIRECT.open(request, timeout=timeout) as response:
            status, wire, encoding = response.status, response.read(), response.headers
    except urllib.error.HTTPError as error:
        status, wire, encoding = error.code, error.read(), error.headers
    except OSError as error:  # 끊김 · 시간 넘김
        return Answer(path, None, time.perf_counter() - started, error=str(error)[:200])
    seconds = time.perf_counter() - started
    raw = gzip.decompress(wire) if encoding.get("Content-Encoding") == "gzip" else wire
    data = None
    if keep:
        try:
            data = json.loads(raw).get("data")
        except (ValueError, AttributeError):
            data = None
    return Answer(path, status, seconds, len(wire), len(raw), data)


# --------------------------------------------------------------------------- 메모리
def tree_pids(pid: int) -> list[int]:
    """그 프로세스와 자식(리눅스 `/proc` — 없으면 그 하나)."""
    found = [pid]
    children = Path(f"/proc/{pid}/task/{pid}/children")
    try:
        found += [
            child
            for text in children.read_text(encoding="utf-8", errors="replace").split()
            for child in tree_pids(int(text))
        ]
    except (OSError, ValueError):
        pass
    return found


def memory_mb(pid: int | None, proc: Path = Path("/proc")) -> dict[str, float | None]:
    """RSS(자식 포함)와 최고(VmHWM — 그 프로세스) MB. 잴 수 없으면 None."""
    if pid is None:
        return {"rss": None, "peak": None}
    rss = 0
    peak: float | None = None
    seen = False
    for each in tree_pids(pid) if proc == Path("/proc") else [pid]:
        try:
            lines = (
                (proc / str(each) / "status")
                .read_text(encoding="utf-8", errors="replace")
                .splitlines()
            )
        except OSError:
            continue
        for line in lines:
            name, _, value = line.partition(":")
            if name == "VmRSS":
                rss += int(value.split()[0])
                seen = True
            elif name == "VmHWM" and each == pid:
                peak = round(int(value.split()[0]) / 1024, 1)
    return {"rss": round(rss / 1024, 1) if seen else None, "peak": peak}


# --------------------------------------------------------------------------- 셈
def spread(values: Sequence[float]) -> dict[str, float | None]:
    if not values:
        return {"first": None, "median": None, "last": None}
    ordered = sorted(values)
    return {
        "first": round(ordered[0], 2),
        "median": round(statistics.median(ordered), 2),
        "last": round(ordered[-1], 2),
    }


def over_cut(seconds: Sequence[float], cuts: Sequence[float]) -> dict[str, int]:
    """앞단 끊김 값마다 그것을 넘은 답의 수."""
    return {f"{cut:g}": sum(1 for value in seconds if value > cut) for cut in cuts}


@dataclass
class Watch:
    """동시 장면 동안 상태 검사 · 껍데기 상태 · 메모리를 0.5초마다 잰다."""

    base: str
    pid: int | None
    shell_query: str
    health: list[float] = field(default_factory=list)
    health_fail: int = 0
    shell: list[float] = field(default_factory=list)
    rss: list[float] = field(default_factory=list)
    _stop: threading.Event = field(default_factory=threading.Event)
    _thread: threading.Thread | None = None

    def __enter__(self) -> Watch:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=30)

    def _run(self) -> None:
        while not self._stop.is_set():
            health = call(self.base, "GET", "/_stcore/health", tab="watch", timeout=60)
            if health.status == 200:
                self.health.append(health.seconds)
            else:
                self.health_fail += 1
            self.shell.append(
                call(self.base, "GET", f"/shell/status?{self.shell_query}", tab="watch").seconds
            )
            rss = memory_mb(self.pid)["rss"]
            if rss is not None:
                self.rss.append(rss)
            self._stop.wait(POLL_SECONDS)

    def summary(self) -> dict[str, Any]:
        return {
            "health_max": round(max(self.health), 2) if self.health else None,
            "health_fail": self.health_fail,
            "shell_max": round(max(self.shell), 2) if self.shell else None,
            "rss_peak_seen": max(self.rss) if self.rss else None,
        }


# --------------------------------------------------------------------------- 장면
def edited_value(value: Any, index: int) -> float:
    """편집본 값 — 원래 값에서 편집본마다 조금씩(0.1% 씩) 줄인다(범위 안 · 서로 다른 내용)."""
    base = float(value) if isinstance(value, (int, float)) else 0.0
    if base == 0.0:
        return round(0.001 * (index + 1), 6)
    return round(base * (1 - 0.001 * (index + 1)), 6)


def make_draft(base: str, tab: str, revision_source: str, index: int) -> str | None:
    """그 탭에 편집 1칸을 적용한 서버 편집본 번호(실패하면 None)."""
    opened = call(
        base, "POST", "/reference-data/grids", tab=tab, keep=True,
        body={"table": EDIT_TABLE, "source": revision_source},
    )  # fmt: skip
    data = opened.data or {}
    shell = data.get("shell") or {}
    keys, columns, values = shell.get("keys"), shell.get("valueCols"), shell.get("values")
    if not (data.get("draft_id") and keys and columns and values):
        return None
    draft = data["draft_id"]
    op = {
        "seq": 1,
        "at": 1,
        "gen": data.get("gen"),
        "op": "write",
        "rows": [keys[0]],
        "cols": [columns[0]],
        "values": [[edited_value(values[0][0], index)]],
    }
    sent = call(
        base, "POST", f"/grid-drafts/{draft}/ops", tab=tab, keep=True,
        body={"mount": "m1", "known_rev": data.get("rev"), "ops": [op]},
    )  # fmt: skip
    applied = call(
        base, "POST", f"/reference-data/grids/{draft}/apply", tab=tab, keep=True,
        body={"expected_rev": (sent.data or {}).get("rev")},
    )  # fmt: skip
    edit = (applied.data or {}).get("edit_id")
    return None if edit is None else str(edit)


def burst(
    base: str,
    pid: int | None,
    targets: Sequence[tuple[str, str]],
    shell_query: str,
    cuts: Sequence[float],
    timeout: float,
) -> dict[str, Any]:
    """(탭, 경로) 여럿을 한꺼번에 부르고 그동안 상태 검사 · 메모리를 잰다."""
    with Watch(base, pid, shell_query) as watch:
        time.sleep(1.0)
        started = time.monotonic()
        with futures.ThreadPoolExecutor(max_workers=len(targets)) as pool:
            answers = list(
                pool.map(
                    lambda pair: call(base, "GET", pair[1], tab=pair[0], timeout=timeout), targets
                )
            )
        wall = time.monotonic() - started
        time.sleep(1.0)
    seconds = [answer.seconds for answer in answers]
    return {
        "n": len(targets),
        "wall": round(wall, 2),
        **spread(seconds),
        "statuses": sorted({str(answer.status) for answer in answers}),
        "over_cut": over_cut(seconds, cuts),
        **watch.summary(),
        "memory_after": memory_mb(pid),
    }


@dataclass
class Plan:
    base: str
    pid: int | None
    steps: tuple[int, ...]
    cuts: tuple[float, ...]
    timeout: float
    log: Callable[[str], None] = print


def measure(plan: Plan) -> dict[str, Any]:
    """장면을 차례대로 잰다(머리말 「장면」)."""
    base, pid, log = plan.base, plan.pid, plan.log
    out: dict[str, Any] = {"memory_idle": memory_mb(pid)}
    first = call(base, "GET", "/shell/status", tab="m0", keep=True)
    meta = (first.data or {}).get("meta") or {}
    revision, period = meta.get("revision"), meta.get("period") or []
    out["shell_first"] = round(first.seconds, 2)
    if first.status != 200 or not revision or len(period) != 2:
        out["stopped"] = (
            f"껍데기 상태를 읽지 못했습니다(상태 {first.status}) — 공식버전이 있나 봅니다."
        )
        return out
    source = f"revision:{revision}"
    query = urllib.parse.urlencode({"source": source, "from": period[0], "to": period[1]})
    log(f"리비전 {revision} · 조회기간 {period[0]}–{period[1]}")
    home = call(base, "GET", f"/views/home?{query}", tab="m0")
    again = [call(base, "GET", f"/views/home?{query}", tab="m0").seconds for _ in range(3)]
    out["home_first"] = {"seconds": round(home.seconds, 2), "status": home.status,
                         "wire": home.wire, "size": home.size}  # fmt: skip
    out["home_again"] = spread(again)
    log(f"첫 HOME {home.seconds:.2f}초 · 다시 {min(again):.2f}초")
    views: list[dict[str, Any]] = []
    for path in HEAVY_VIEWS:
        joiner = "&" if "?" in path else "?"
        answer = call(base, "GET", f"{path}{joiner}{query}", tab="m0", timeout=plan.timeout)
        views.append({"path": path, "seconds": round(answer.seconds, 2), "status": answer.status,
                      "wire": answer.wire, "size": answer.size})  # fmt: skip
        log(f"  {path} {answer.seconds:.2f}초({answer.status})")
    out["views_first"] = views
    draft = make_draft(base, "m-draft", source, 0)
    if draft is None:
        out["draft_home"] = None
        log("새 편집본을 짓지 못해 편집본 장면을 건너뜁니다.")
    else:
        dq = urllib.parse.urlencode(
            {"source": f"draft:{draft}", "from": period[0], "to": period[1]}
        )
        answer = call(base, "GET", f"/views/home?{dq}", tab="m-draft", timeout=plan.timeout)
        out["draft_home"] = {"seconds": round(answer.seconds, 2), "status": answer.status}
        log(f"새 편집본 HOME {answer.seconds:.2f}초")
    out["same_revision"] = []
    for n in plan.steps:
        targets = [(f"s{n}x{i}", f"/views/home?{query}") for i in range(n)]
        row = burst(base, pid, targets, query, plan.cuts, plan.timeout)
        out["same_revision"].append(row)
        log(f"같은 리비전 HOME 동시 {n}: 마지막 {row['last']}초 · 상태 최장 {row['shell_max']}초")
    out["own_drafts"] = []
    serial = 0
    if draft is not None:
        for n in plan.steps:
            targets = []
            for i in range(n):
                tab = f"d{n}x{i}"
                # 차례마다 처음 보는 내용이어야 계산 칸이 적중하지 않는다(가장 나쁜 장면).
                serial += 1
                edit = make_draft(base, tab, source, serial)
                if edit is None:
                    continue
                dq = urllib.parse.urlencode(
                    {"source": f"draft:{edit}", "from": period[0], "to": period[1]}
                )
                targets.append((tab, f"/views/home?{dq}"))
            if not targets:
                continue
            row = burst(base, pid, targets, query, plan.cuts, plan.timeout)
            out["own_drafts"].append(row)
            log(f"다른 편집본 HOME 동시 {len(targets)}: 마지막 {row['last']}초")
    out["memory_end"] = memory_mb(pid)
    return out


# --------------------------------------------------------------------------- 표
HEAD_LINE = (
    "  N   첫 답    가운데   마지막   껍데기 상태 최장  상태 검사 최장  메모리 최고  끊김 넘음"
)


def _mb(value: float | None) -> str:
    return "—" if value is None else f"{value:,.0f}MB"


def _s(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}초"


def report(result: dict[str, Any]) -> list[str]:
    """결과 표(화면에 낼 줄)."""
    lines = ["", "== 새 서버 재기 결과(이 값은 이 자리에만 둔다) =="]
    if "boot_seconds" in result:
        lines.append(f"뜨는 시간 {_s(result['boot_seconds'])}")
    idle = result.get("memory_idle") or {}
    lines.append(f"뜬 뒤 메모리 {_mb(idle.get('rss'))}")
    if result.get("stopped"):
        lines.append(f"멈춤: {result['stopped']}")
        return lines
    lines.append(f"첫 껍데기 상태 {_s(result.get('shell_first'))}")
    home = result.get("home_first") or {}
    lines.append(
        f"첫 HOME {_s(home.get('seconds'))}(상태 {home.get('status')} · 선 위 "
        f"{home.get('wire', 0) / 1024:,.0f}KB · 푼 {home.get('size', 0) / 1024:,.0f}KB)"
        f" · 다시 HOME 가장 짧게 {_s((result.get('home_again') or {}).get('first'))}"
    )
    draft = result.get("draft_home")
    lines.append("새 편집본 HOME " + ("건너뜀" if draft is None else _s(draft["seconds"])))
    lines.append("")
    lines.append("가장 긴 첫 요청(무거운 화면 값):")
    for row in sorted(result.get("views_first") or [], key=lambda item: -item["seconds"])[:5]:
        lines.append(f"  {row['seconds']:6.2f}초  {row['status']}  {row['path']}")
    for title, key in (
        ("같은 리비전 HOME 동시(늘 있는 장면)", "same_revision"),
        ("탭마다 다른 편집본 HOME 동시(가장 나쁜 장면)", "own_drafts"),
    ):
        rows = result.get(key) or []
        if not rows:
            continue
        lines.append("")
        lines.append(title + ":")
        lines.append(HEAD_LINE)
        for row in rows:
            over = " · ".join(f"{cut}초 {count}" for cut, count in row["over_cut"].items())
            lines.append(
                f"  {row['n']:<3} {_s(row['first']):>7} {_s(row['median']):>7} {_s(row['last']):>7}"
                f"  {_s(row['shell_max']):>14}  {_s(row['health_max']):>12}"
                f"  {_mb(row['rss_peak_seen']):>10}  {over}"
                + ("" if row["statuses"] == ["200"] else f"  상태 {','.join(row['statuses'])}")
            )
    end = result.get("memory_end") or {}
    lines.append("")
    lines.append(
        f"끝 메모리 {_mb(end.get('rss'))} · 프로세스 최고(VmHWM) {_mb(end.get('peak'))}"
        " — pod 한도와 견줄 값은 최고다(지금 앱 Admin 「서버 시작 점검」 의 cgroup 한도 칸)."
    )
    return lines


# --------------------------------------------------------------------------- 띄우기
def _free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", port)) != 0


def check_launch(data_dir: Path, port: int) -> str | None:
    """띄우는 판에서 멈출 까닭(없으면 None)."""
    if port in RESERVED_PORTS:
        return (
            f"사람이 쓰는 앱 자리(8501 ~ 8519)의 포트입니다 — 다른 포트를 줍니다(받은 포트 {port})."
        )
    folder = data_dir.expanduser().resolve()
    if folder == LIVE_DATA_DIR.resolve():
        return "지금 앱 DB 자리(data/)는 받지 않습니다 — 사본 폴더를 줍니다."
    if not (folder / DB_FILES[0]).is_file():
        return f"DB 폴더에 시뮬레이션 DB 파일이 없습니다(찾은 이름 {DB_FILES[0]}): {folder}"
    return None


def server_env(base_env: dict[str, str], work: Path, heavy_limit: str | None) -> dict[str, str]:
    """띄우는 서버의 환경 — 통합인증 · 운영 표지 · 자동 갱신 허락을 빼고 모듈 칸을 끈다."""
    env = {name: value for name, value in base_env.items() if name not in DROPPED_ENV}
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    env["TMPDIR"] = str(work / "tmp")
    env[MODULES_ENV] = "off"
    if heavy_limit is not None:
        env[HEAVY_LIMIT_ENV] = heavy_limit
    return env


def launch(
    data_dir: Path, port: int, heavy_limit: str | None, log: Callable[[str], None]
) -> tuple[subprocess.Popen[bytes], Path, float]:
    work = Path(tempfile.mkdtemp(prefix="capa-measure-"))
    (work / "db").mkdir()
    (work / "tmp").mkdir()
    for name in DB_FILES:
        if (data_dir / name).is_file():
            shutil.copy2(data_dir / name, work / "db" / name)
    copied = sum(item.stat().st_size for item in (work / "db").iterdir()) / 2**20
    log(f"DB 사본 {copied:,.0f}MB 를 임시 자리로 복사함")
    server = subprocess.Popen(
        [sys.executable, str(SERVER_SCRIPT), "--port", str(port), "--data-dir", str(work / "db")],
        cwd=PROJECT_ROOT,
        env=server_env(dict(os.environ), work, heavy_limit),
        stdout=(work / "server.log").open("wb"),
        stderr=subprocess.STDOUT,
    )
    started = time.monotonic()
    base = f"http://127.0.0.1:{port}"
    while time.monotonic() - started < BOOT_SECONDS:
        if server.poll() is not None:
            break
        if call(base, "GET", "/_stcore/health", tab="boot", timeout=2).status == 200:
            return server, work, time.monotonic() - started
        time.sleep(0.25)
    tail = (work / "server.log").read_text(encoding="utf-8", errors="replace")[-2000:]
    stop(server, work)
    raise SystemExit(f"새 서버가 뜨지 않았습니다 — 서버 기록 끝:\n{tail}")


def stop(server: subprocess.Popen[bytes], work: Path) -> None:
    server.terminate()
    try:
        server.wait(timeout=15)
    except subprocess.TimeoutExpired:
        server.kill()
        server.wait(timeout=15)
    shutil.rmtree(work, ignore_errors=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="새 서버 가장 긴 요청 · 동시 HOME · 메모리를 잰다."
    )
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--data-dir", type=Path, help="DB 사본 폴더(복사해서 띄운다)")
    where.add_argument("--base", help="떠 있는 새 서버 주소(예 http://127.0.0.1:8790)")
    parser.add_argument("--port", type=int, help="띄우는 판의 포트(꼭 준다 — 8501 ~ 8519 밖)")
    parser.add_argument("--pid", type=int, help="붙는 판의 서버 pid(메모리를 잴 때)")
    parser.add_argument("--steps", default="5,10,20", help="동시 탭 수(쉼표)")
    parser.add_argument("--cut", default="60,120", help="앞단 끊김 어림 초(쉼표)")
    parser.add_argument("--timeout", type=float, default=600.0, help="요청 하나의 손님 쪽 한도(초)")
    parser.add_argument(
        "--heavy-limit", help=f"띄우는 서버의 {HEAVY_LIMIT_ENV}(무거운 계산 동시 상한)"
    )
    parser.add_argument("--json", type=Path, help="같은 값을 이 파일에도 쓴다(사내 자리에만)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        steps = tuple(int(part) for part in str(args.steps).split(",") if part.strip())
        cuts = tuple(float(part) for part in str(args.cut).split(",") if part.strip())
    except ValueError:
        print("--steps · --cut 은 쉼표로 이은 수입니다.", file=sys.stderr)
        return 2
    if any(step < 1 for step in steps):
        print("--steps 는 1 이상입니다.", file=sys.stderr)
        return 2
    server: subprocess.Popen[bytes] | None = None
    work: Path | None = None
    result: dict[str, Any] = {}
    if args.data_dir is not None:
        if args.port is None:
            print("띄우는 판은 --port 를 꼭 줍니다.", file=sys.stderr)
            return 2
        reason = check_launch(args.data_dir, args.port)
        if reason is None and not _free(args.port):
            reason = f"이미 열린 포트입니다: {args.port}"
        if reason is not None:
            print(reason, file=sys.stderr)
            return 2
        server, work, boot = launch(
            args.data_dir.expanduser().resolve(), args.port, args.heavy_limit, print
        )
        result["boot_seconds"] = round(boot, 2)
        base, pid = f"http://127.0.0.1:{args.port}", server.pid
    else:
        base, pid = str(args.base), args.pid
    try:
        result.update(measure(Plan(base, pid, steps, cuts, float(args.timeout))))
    finally:
        if server is not None and work is not None:
            stop(server, work)
    for line in report(result):
        print(line)
    if args.json is not None:
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
