# Purpose: Admin Area 「운영 탐침」 펼침 — 상태 검사 표 · 서버가 본 기다림과 브라우저 재기 · 한 줄.

"""운영 탐침 화면 — C-DEP 의 값을 담당에게 묻지 않고 운영 앱에서 직접 잰다.

서버 쪽은 `ops_probe`(Streamlit 없음)다. 이 펼침은 `capa_server.py` 로 뜬 서버(문지기 있음 —
창구가 붙은 서버)에서 **실제 개발자**(`sso_identity.viewer_is_developer`)에게만 선다. 그 밖
(개발 `app.py` · WebIDE · 사내 PC · 개발자 아닌 등급 · 통합인증 꺼짐)에는 Streamlit 호출이 없다
— 요소 순번 · 화면이 그대로다. 「서버 시작 점검」 펼침 바로 뒤 접힌 칸 하나다.

- **상태 검사 표** — 서버 메모리 고리(최근 200)를 (경로, UA 꼴)로 묶은 횟수 · 간격 중앙값 ·
  응답 코드 · 실패 응답 · 마지막 시각과 보낸 곳. 보낸 곳(사내 주소)은 화면에만 있고 「복사」
  글과 한 줄에는 없다. UA 꼴도 화면에는 첫 낱말 그대로, 복사 글 · 한 줄에는 알려진 검사기
  이름이 아니면 「기타」(`ops_probe.public_agent`)다. 고리가 비면 그 사실이 답이다(포트
  검사만이거나 검사 없음).
- **서버가 본 기다림** — 기다림 창구가 끝난 꼴(다 기다림 · 연결 끊김 · 밀림)과 그 초. 앞단이
  끊으면 서버는 「연결 끊김」 을 그 초에 본다.
- **브라우저 재기**(컴포넌트 `_RUNNER`) — 단추 셋이 브라우저에서 창구를 부른다. 「끊김 재기」 는
  30 · 60 · 90 · 120 · 180 · 300초를 차례로 기다리고 처음 끊긴 자리에서 멈춘다. 「머리 보기」 는
  머리 창구 · 웹소켓 시험 경로를 한 번 부른다. 「CI/CD 지켜보기」 는 누른 뒤 사용자가 CI/CD 를
  돌리면 2초마다 서버 표지를 물어 겹침 · 빈틈을 보고, 옛 서버에 기다림 하나를 걸어 두어 그
  서버가 신호 뒤 산 초(유예)를 잰다. 한 탭에서는 하나씩만 돈다(도는 동안 세 단추가 잠김). 기다림은
  탭 표지(세션 저장소의 무작위 값)를 달고 가 다른 탭이 재는 중이면 서버가 거절하고 화면이 「다른
  탭에서 재는 중」 을 보인다. 결과는 브라우저 탭에만 있고(세션 저장소 — 새로고침 뒤에도 남음)
  서버로 보내지 않는다. 한 번이 끝나면 트리거 하나로 회차를 돌려 위 두 표를 새로 읽는다. 끝 줄은
  사용자가 터미널로 알려 줄 압축 한 줄이다 — 「검사」 칸은 서버가 data 로 넘긴다.
"""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from typing import Final
from urllib.parse import urlsplit

import pandas as pd
import streamlit as st

from capa_simulation import ops_probe
from capa_simulation.auth import runtime
from capa_simulation.components import sso_identity
from capa_simulation.components.diagnostic_copy import (
    diagnostic_text,
    plain_lines,
    render_diagnostic_copy,
    table_lines,
)
from capa_simulation.korea_time import kst_clock
from capa_simulation.ops_probe import HitGroup, WaitRecord
from capa_simulation.sidebar_status import remembered_expander

TITLE: Final = "운영 탐침"
EXPANDER_KEY: Final = "admin_area_ops_probe"
COPY_KEY: Final = "ops_probe"
RUNNER_KEY: Final = "capa_ops_probe_runner"
# 「끊김 재기」 차례(초) — 처음 끊긴 자리에서 멈춘다.
CUT_PLAN: Final = (30, 60, 90, 120, 180, 300)
# 한 줄 「검사」 칸에 싣는 묶음 수(많이 온 차례).
CHECK_GROUPS: Final = 3
CLOCK: Final = "%m-%d %H:%M:%S"
NO_CHECK_LINE: Final = "**HTTP 상태 검사** · 안 옴"
HIT_COLUMNS: Final = ("경로", "UA 꼴", "횟수", "간격(초)", "응답", "실패", "마지막")
SOURCE_COLUMN: Final = "보낸 곳"
WAIT_COLUMNS: Final = ("시각", "청한 초", "기다린 초", "끝")
# 다른 탭이 재는 중이라 서버가 기다림을 거절했을 때 화면 글.
BUSY_TEXT: Final = "다른 탭에서 재는 중"


def probe_visible() -> bool:
    """창구가 붙은 서버(문지기 있음)의 실제 개발자 회차인가."""
    return runtime.gate_installed() and sso_identity.viewer_is_developer()


def observed_seconds(now: float | None = None) -> int:
    """고리가 본 시간 — 이 프로세스가 뜬 뒤 초."""
    moment = time.time() if now is None else now
    return max(0, round(moment - ops_probe.STARTED_AT))


def interval_text(value: float | None) -> str:
    return "모름" if value is None else f"{value:.0f}초"


def _codes(found: Sequence[ops_probe.ProbeHit], group: HitGroup) -> str:
    codes = sorted(
        {
            "없음" if hit.status is None else str(hit.status)
            for hit in found
            if hit.path == group.path and hit.agent == group.agent
        }
    )
    return "·".join(codes)


def hit_table(
    found: Sequence[ops_probe.ProbeHit], groups: Sequence[HitGroup], *, screen: bool
) -> pd.DataFrame:
    """상태 검사 표 — 화면이 아니면(복사 글) 보낸 곳 칸을 빼고 UA 꼴을 알려진 이름 · 「기타」 로."""
    rows = [
        {
            "경로": group.path,
            "UA 꼴": group.agent if screen else ops_probe.public_agent(group.agent),
            "횟수": group.count,
            "간격(초)": "" if group.interval is None else round(group.interval, 1),
            "응답": _codes(found, group),
            "실패": group.failures,
            "마지막": kst_clock(group.last_at, CLOCK),
            **({SOURCE_COLUMN: " · ".join(group.sources)} if screen else {}),
        }
        for group in groups
    ]
    columns = [*HIT_COLUMNS, *((SOURCE_COLUMN,) if screen else ())]
    return pd.DataFrame(rows, columns=columns)


def wait_table(records: Sequence[WaitRecord]) -> pd.DataFrame:
    rows = [
        {
            "시각": kst_clock(record.at, CLOCK),
            "청한 초": record.asked,
            "기다린 초": round(record.waited, 1),
            "끝": ops_probe.ENDED_LABELS.get(record.ended, record.ended),
        }
        for record in reversed(records)
    ]
    return pd.DataFrame(rows, columns=list(WAIT_COLUMNS))


def _line_path(path: str) -> str:
    return "기타경로" if path == ops_probe.OTHER_PATH else path


def check_fragment(groups: Sequence[HitGroup], observed: int) -> str:
    """한 줄의 「검사」 칸 — `검사 <경로> <간격> <UA 꼴> 실패<n>` (많이 온 차례 셋까지).

    UA 꼴은 알려진 검사기 이름이 아니면 「기타」 다 — 사내 검사기 이름은 화면 표에만 있다."""
    if not groups:
        return f"검사 안 옴(관측 {observed}초)"
    parts = [
        f"{_line_path(group.path)} {interval_text(group.interval)} "
        f"{ops_probe.public_agent(group.agent)} "
        f"실패{group.failures}"
        for group in groups[:CHECK_GROUPS]
    ]
    return "검사 " + ", ".join(parts)


def observed_line(total: int, observed: int) -> str:
    return f"**관측** · 서버가 뜬 뒤 {observed}초 · 상태 검사로 본 요청 {total}건(표는 최근 200)"


def host_line(fragment: str) -> str:
    """이미지 사실 줄 — 한 줄 조각(`glibc …; cgroup …`)을 화면 꼴로."""
    return "**이미지** · " + fragment.replace("; ", " · ")


def copy_text(
    found: Sequence[ops_probe.ProbeHit],
    groups: Sequence[HitGroup],
    records: Sequence[WaitRecord],
    observed: int,
    host: str,
) -> str:
    """「복사」 글 — 보낸 곳(사내 주소)은 싣지 않고 UA 꼴은 알려진 이름 · 「기타」 다."""
    lines = [observed_line(ops_probe.total_hits(), observed), host_line(host)]
    hits_block = table_lines(hit_table(found, groups, screen=False)) if groups else []
    if not groups:
        lines.append(NO_CHECK_LINE)
    waits_block = table_lines(wait_table(records)) if records else []
    return diagnostic_text(
        TITLE, plain_lines(lines), hits_block, waits_block, [check_fragment(groups, observed)]
    )


def public_prefix() -> str:
    """창구 주소의 경로 접두 — 공개 주소의 경로(재연결 띠의 물음과 같은 뿌리)."""
    return urlsplit(runtime.config().public_url).path.rstrip("/")


def _done() -> None:
    """한 번이 끝난 트리거 — 회차가 돌아 위 표를 새로 읽는 것으로 족하다."""


def render_ops_probe() -> None:
    """Admin Area 「운영 탐침」 펼침(모듈 설명). 보일 회차가 아니면 Streamlit 호출이 없다."""
    if not probe_visible():
        return
    found = ops_probe.hits()
    groups = ops_probe.summarize(found)
    records = ops_probe.wait_records()
    observed = observed_seconds()
    host = ops_probe.host_fragment()
    with remembered_expander(TITLE, icon=":material/radar:", key=EXPANDER_KEY):
        render_diagnostic_copy(copy_text(found, groups, records, observed, host), key=COPY_KEY)
        st.caption(observed_line(ops_probe.total_hits(), observed))
        st.caption(host_line(host))
        if groups:
            st.dataframe(
                hit_table(found, groups, screen=True),
                hide_index=True,
                width="stretch",
                placeholder="",
            )
        else:
            st.caption(NO_CHECK_LINE)
        if records:
            st.dataframe(wait_table(records), hide_index=True, width="stretch", placeholder="")
        _RUNNER(
            key=RUNNER_KEY,
            data={
                "prefix": public_prefix(),
                "check": check_fragment(groups, observed),
                "host": host,
            },
            on_done_change=_done,
        )


_HTML: Final = """
<div class="capa-ops-probe">
  <div class="capa-ops-probe-actions">
    <button type="button" data-act="cut">끊김 재기</button>
    <button type="button" data-act="head">머리 보기</button>
    <button type="button" data-act="watch">CI/CD 지켜보기</button>
    <button type="button" data-act="stop" hidden>멈춤</button>
  </div>
  <div class="capa-ops-probe-state" role="status"></div>
  <div class="capa-ops-probe-rows"></div>
  <div class="capa-ops-probe-line">
    <input class="capa-ops-probe-text" type="text" readonly aria-label="알려 줄 한 줄">
    <button type="button" data-act="copy">한 줄 복사</button>
  </div>
</div>
"""

_TITLES: Final = {
    "cut": (
        "응답 없이 30 · 60 · 90 · 120 · 180 · 300초를 차례로 기다려 앞단이 끊는 초를 잽니다"
        "(다 되면 13분). 처음 끊긴 자리에서 멈춥니다. CI/CD 와 겹치지 않게 하세요 — 도는 동안"
        " CI/CD 를 누르면 옛 서버가 그 기다림 끝까지(최대 10분) 늦게 내려가 사용자 접속 끊김이"
        " 길어질 수 있습니다. 한 번에 한 탭에서만 잽니다."
    ),
    "head": (
        "이 요청이 받은 전달 머리 이름 · 응답 머리 X-Capa-Stage · 새 경로 웹소켓이 앞단을"
        " 지나는지 봅니다. 값은 보지 않습니다."
    ),
    "watch": (
        "누른 뒤 CI/CD 를 돌리세요. 2초마다 서버 표지를 물어 겹침 · 빈틈을 보고 옛 서버가 신호 뒤"
        " 산 초를 잽니다. 지켜보는 동안 CI/CD 를 누르면 옛 서버가 그 기다림 끝까지(최대 10분) 늦게"
        " 내려가고, 그동안 사용자 접속 끊김이 길어질 수 있습니다 — 공지한 CI/CD 때만 쓰세요."
        " 한 번에 한 탭에서만 잽니다."
        " 못 잰 칸은 「모름 — 사용자가 C-DEP 화면에서 보는 차례」 입니다."
    ),
    "stop": "지금 재기를 멈춥니다. 잰 데까지는 남습니다.",
    "copy": "터미널로 알려 줄 한 줄을 복사합니다.",
}

# 색은 적지 않는다 — 테마 변수만 쓴다. 단추 치수는 `st.button` 과 같다(진단 복사 단추와 같은 꼴).
_CSS: Final = """
.capa-ops-probe {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  font-size: 0.875rem;
  color: var(--st-text-color);
}
.capa-ops-probe-actions,
.capa-ops-probe-line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
}
.capa-ops-probe button {
  min-height: 2.5rem;
  padding: 0.25rem 0.75rem;
  border: 1px solid var(--st-border-color);
  border-radius: var(--st-button-radius);
  background: var(--st-secondary-background-color);
  color: inherit;
  font: inherit;
  font-size: 1rem;
  cursor: pointer;
}
.capa-ops-probe button:hover:not(:disabled) {
  border-color: var(--st-primary-color);
  color: var(--st-primary-color);
}
.capa-ops-probe button:disabled {
  cursor: default;
  opacity: 0.6;
}
.capa-ops-probe button:focus-visible,
.capa-ops-probe-text:focus-visible {
  outline: 2px solid var(--st-primary-color);
  outline-offset: 1px;
}
.capa-ops-probe-state:empty,
.capa-ops-probe-rows:empty {
  display: none;
}
.capa-ops-probe-rows div {
  line-height: 1.5;
}
.capa-ops-probe-text {
  flex: 1 1 24rem;
  min-height: 2.5rem;
  box-sizing: border-box;
  padding: 0.25rem 0.5rem;
  border: 1px solid var(--st-border-color);
  border-radius: var(--st-base-radius);
  background: var(--st-secondary-background-color);
  color: inherit;
  font-family: var(--st-code-font);
  font-size: 0.875rem;
}
"""

_CONSTANTS: Final = {
    "PLAN": list(CUT_PLAN),
    "PATHS": {
        "wait": ops_probe.WAIT_PATH,
        "headers": ops_probe.HEADERS_PATH,
        "ws": ops_probe.SOCKET_PATH,
        "instance": ops_probe.INSTANCE_PATH,
    },
    "MARK_HEADER": ops_probe.MARK_HEADER,
    "STAGE_HEADER": ops_probe.STAGE_HEADER,
    "BUSY": ops_probe.ENDED_BUSY,
    "BUSY_TEXT": BUSY_TEXT,
    "HOLD_SECONDS": ops_probe.WAIT_LIMIT_SECONDS,
    "RECORD_LAG_MS": int(ops_probe.SLICE_SECONDS * 1000) + 500,
    "FORWARD": list(ops_probe.FORWARD_HEADERS),
    "FETCH_SITE": list(ops_probe.FETCH_SITE_HEADERS),
    "IDENTITY": list(ops_probe.IDENTITY_HEADERS),
    "TITLES": _TITLES,
}

_JS: Final = (
    "".join(
        f"const {name} = {json.dumps(value, ensure_ascii=False)}\n"
        for name, value in _CONSTANTS.items()
    )
    + """
const STORE_KEY = 'capaOpsProbe'
const TAB_KEY = 'capaOpsProbeTab'
const POLL_MS = 2000
const POLL_TIMEOUT_MS = 4000
const HEAD_TIMEOUT_MS = 10000
const SETTLE_MS = 30000
const WATCH_MAX_MS = 2700000
const MAX_SAMPLES = 1500
const SHORT = {
  'x-forwarded-for': 'XFF',
  'x-forwarded-proto': 'XFP',
  'x-forwarded-host': 'XFH',
  'x-forwarded-port': 'XFPort',
  'x-forwarded-prefix': 'XFPrefix',
  'forwarded': 'Forwarded',
  'x-real-ip': 'XRealIP',
  'x-forwarded-user': 'XFUser',
  'x-forwarded-email': 'XFEmail',
  'x-auth-request-user': 'XAuthUser',
  'x-auth-request-email': 'XAuthEmail',
  'remote-user': 'RemoteUser',
  'x-remote-user': 'XRemoteUser',
  'authorization': 'Authorization',
}

// <ops-probe>
function seconds(ms) {
  return Math.round(ms / 1000)
}
function waitPath(deps, asked) {
  return PATHS.wait + '?s=' + asked + (deps.tab ? '&tab=' + encodeURIComponent(deps.tab) : '')
}
function busyAnswer(answer) {
  return answer.status === 409 && Boolean(answer.json) && answer.json.ended === BUSY
}
function stepOk(step) {
  return !step.error && step.status === 200 && step.marked && step.ms >= step.asked * 1000 - 1500
}
function stepText(step) {
  if (stepOk(step)) return '됨'
  if (step.error) return '연결 끊김'
  if (step.busy) return BUSY_TEXT
  if (step.status === 409) return '밀림 409'
  if (!step.marked) return '앞단 답 ' + step.status
  if (step.status === 200) return '일찍 끝남'
  return '답 ' + step.status
}
function cutToken(steps, planned) {
  if (!steps || !steps.length) return '안 잼'
  let lastOk = 0
  for (const step of steps) {
    if (stepOk(step)) {
      lastOk = step.asked
      continue
    }
    if (step.busy) return '모름(다른 탭)'
    if (step.status === 409) return '모름(밀림)'
    return seconds(step.ms) + '초(' + stepText(step) + ')'
  }
  if (steps.length >= planned) return '넘음(' + lastOk + '초까지)'
  return '안 끊김(' + lastOk + '초까지 · 멈춤)'
}
function cutSeconds(steps) {
  for (const step of steps || []) {
    if (!stepOk(step) && step.status !== 409) return seconds(step.ms)
  }
  return null
}
function headTokens(head) {
  if (!head) return null
  if (!head.json) return { present: [], absent: [], error: head.error || '답 ' + head.status }
  const seen = new Set(head.json.present || [])
  const present = []
  const absent = []
  for (const name of FORWARD) (seen.has(name) ? present : absent).push(SHORT[name] || name)
  const sf = FETCH_SITE.filter((name) => seen.has(name)).length
  if (sf === FETCH_SITE.length) present.push('SF')
  else if (sf === 0) absent.push('SF')
  else present.push('SF일부')
  const ids = IDENTITY.filter((name) => seen.has(name))
  if (ids.length) present.push('신원:' + ids.map((name) => SHORT[name] || name).join('+'))
  else absent.push('신원')
  ;(head.stage ? present : absent).push('Stage')
  if (head.ws && head.ws.opened) {
    present.push('WS')
    const got = new Set(head.ws.present || [])
    if (!got.has('upgrade') || !got.has('connection')) absent.push('WS머리')
  } else {
    absent.push('WS')
  }
  return { present, absent, error: null }
}
function headToken(head) {
  const tokens = headTokens(head)
  if (!tokens) return '안 잼'
  if (tokens.error) return '모름(' + tokens.error + ')'
  return '있음 ' + (tokens.present.join('·') || '-') + ' 없음 ' + (tokens.absent.join('·') || '-')
}
function lastOldAt(watch) {
  let last = watch.t0
  for (const sample of watch.samples || []) if (sample[1] === watch.inst0) last = sample[0]
  return last
}
function firstNewSample(watch) {
  return (watch.samples || []).find((sample) => sample[1] && sample[1] !== watch.inst0) || null
}
function watchVerdict(watch, cutS) {
  const out = { overlap: '모름', gap: null, grace: '모름' }
  if (!watch || !watch.inst0) return out
  const cut = cutS != null ? cutS : watch.cutSeen != null ? watch.cutSeen : null
  const firstNew = firstNewSample(watch)
  const lastOld = lastOldAt(watch)
  if (firstNew) {
    const overlapped = (watch.samples || []).some(
      (sample) => sample[1] === watch.inst0 && sample[0] > firstNew[0]
    )
    out.overlap = overlapped ? '있음' : '없음'
    out.gap = overlapped ? 0 : Math.max(0, seconds(firstNew[0] - lastOld))
  }
  const held = watch.held
  if (held && held.busy) out.grace = '모름(다른 탭)'
  else if (firstNew && held && held.end != null) {
    const after = seconds(held.end - lastOld)
    const span = seconds(held.end - held.start)
    const gone = (watch.samples || []).find((sample) => sample[0] > lastOld)
    if (held.end <= (gone ? gone[0] : lastOld)) out.grace = '모름(신호 전 끝남)'
    else if (held.mark && held.mark !== watch.inst0) out.grace = '모름(새 서버가 받음)'
    else if (held.aborted || (held.status === 200 && held.marked)) out.grace = after + '초 넘음'
    else if (span < 3) out.grace = '모름(기다림을 못 걺)'
    else if (cut != null && Math.abs(span - cut) <= 3) out.grace = '모름(앞단 끊김과 같음)'
    else out.grace = '약 ' + after + '초'
  }
  return out
}
function settled(watch, now) {
  if (!watch.inst0 || !firstNewSample(watch)) return false
  return Boolean(watch.held && watch.held.end != null) && now - lastOldAt(watch) >= SETTLE_MS
}
function overlapToken(verdict) {
  if (verdict.overlap === '없음' && verdict.gap != null) return '없음(빈틈 ' + verdict.gap + '초)'
  return verdict.overlap
}
function oneLine(check, state, host) {
  const verdict = watchVerdict(state.watch, cutSeconds(state.cut))
  const parts = [
    '탐침 끊김 ' + cutToken(state.cut, PLAN.length),
    check || '검사 모름',
    '머리 ' + headToken(state.head),
    '유예 ' + verdict.grace,
    '겹침 ' + overlapToken(verdict),
  ]
  if (host) parts.push(host)
  return parts.join('; ')
}
async function probeFetch(deps, path, timeoutMs) {
  const started = deps.now()
  try {
    const answer = await deps.fetch(deps.root + path, timeoutMs)
    const marked = answer.headers.get(MARK_HEADER) === '1'
    let json = null
    if (marked) {
      try {
        json = JSON.parse(await answer.text())
      } catch (error) {
        json = null
      }
    }
    return {
      status: answer.status,
      marked: Boolean(marked && json && json.probe),
      json,
      stage: answer.headers.get(STAGE_HEADER) !== null,
      error: null,
      ms: deps.now() - started,
    }
  } catch (error) {
    const name = (error && error.name) || 'error'
    const ms = deps.now() - started
    return { status: null, marked: false, json: null, stage: false, error: name, ms }
  }
}
async function runCut(deps, plan, onStep) {
  const steps = []
  for (const asked of plan) {
    if (deps.stopped()) break
    onStep(steps, asked)
    const answer = await probeFetch(deps, waitPath(deps, asked), 0)
    if (deps.stopped()) break
    const step = {
      asked,
      ms: answer.ms,
      status: answer.status,
      marked: answer.marked,
      error: answer.error,
      busy: busyAnswer(answer),
    }
    steps.push(step)
    onStep(steps, null)
    if (!stepOk(step)) break
  }
  return steps
}
async function runHead(deps) {
  const answer = await probeFetch(deps, PATHS.headers, HEAD_TIMEOUT_MS)
  const ws = await deps.socket(PATHS.ws, HEAD_TIMEOUT_MS)
  return {
    status: answer.status,
    json: answer.marked ? answer.json : null,
    stage: answer.stage,
    error: answer.error,
    ws,
  }
}
function rearm(watch, mark) {
  const held = watch.held
  if (!held || held.end == null || firstNewSample(watch) || mark !== watch.inst0) return false
  if (held.aborted || [401, 403, 409].includes(held.status)) return false
  return !(held.mark && held.mark !== watch.inst0)
}
function holdSeconds(cutS) {
  return cutS == null ? HOLD_SECONDS : Math.max(5, Math.min(HOLD_SECONDS, cutS - 5))
}
function learnCut(watch) {
  const held = watch.held
  if (held.marked || held.aborted) return
  const span = seconds(held.end - held.start)
  if (span >= 10) watch.cutSeen = span
}
async function runWatch(deps, watch, onChange, cutS) {
  const first = await probeFetch(deps, PATHS.instance, POLL_TIMEOUT_MS)
  watch.t0 = deps.now()
  if (!first.marked) {
    watch.error = first.error || '답 ' + first.status
    watch.done = true
    onChange()
    return watch
  }
  watch.inst0 = String(first.json.mark)
  const arm = () => {
    const held = { start: deps.now(), end: null }
    watch.held = held
    watch.arms = (watch.arms || 0) + 1
    const cut = cutS != null ? cutS : watch.cutSeen != null ? watch.cutSeen : null
    deps.hold(waitPath(deps, holdSeconds(cut))).then((answer) => {
      held.end = deps.now()
      held.status = answer.status
      held.marked = answer.marked
      held.mark = answer.json && answer.json.mark ? String(answer.json.mark) : null
      held.aborted = answer.error === 'AbortError'
      held.busy = busyAnswer(answer)
      onChange()
    })
  }
  arm()
  while (!deps.stopped()) {
    const answer = await probeFetch(deps, PATHS.instance, POLL_TIMEOUT_MS)
    if (deps.stopped()) break
    const mark = answer.marked && answer.json ? String(answer.json.mark) : ''
    watch.samples.push([deps.now(), mark, answer.status === null ? 0 : answer.status])
    if (watch.samples.length > MAX_SAMPLES) {
      watch.samples.splice(1, watch.samples.length - MAX_SAMPLES)
    }
    if (rearm(watch, mark)) {
      learnCut(watch)
      arm()
    }
    if (watch.arms === 1 && watch.held.busy) {
      // 첫 기다림부터 다른 탭에 막혔다 — 유예를 못 재니 CI/CD 를 누르기 전에 곧바로 알린다.
      watch.error = BUSY_TEXT
      break
    }
    onChange()
    if (settled(watch, deps.now())) break
    if (deps.now() - watch.t0 > WATCH_MAX_MS) break
    await deps.sleep(POLL_MS)
  }
  deps.release()
  watch.done = true
  onChange()
  return watch
}
function refused(state, kind) {
  if (kind === 'cut') return (state.cut || []).some((step) => step.busy)
  if (kind === 'watch') return Boolean(state.watch && state.watch.held && state.watch.held.busy)
  return false
}
// </ops-probe>

function store(win) {
  try {
    return win.sessionStorage || null
  } catch (error) {
    return null
  }
}
function tabToken(win) {
  const box = store(win)
  try {
    const saved = box ? box.getItem(TAB_KEY) : null
    if (saved && /^[A-Za-z0-9_-]{8,64}$/.test(saved)) return saved
  } catch (error) {
    // 막힌 저장 — 새로 짓는다.
  }
  let token = ''
  try {
    const bytes = new Uint8Array(16)
    win.crypto.getRandomValues(bytes)
    token = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
  } catch (error) {
    const rough = Date.now().toString(36) + Math.random().toString(36).slice(2)
    token = rough.replace(/[^a-z0-9]/g, '')
  }
  try {
    if (box) box.setItem(TAB_KEY, token)
  } catch (error) {
    // 저장이 막혀도 이 창 동안은 같은 표지다.
  }
  return token
}
function shared(win) {
  if (win.__capaOpsProbe) return win.__capaOpsProbe
  const G = { run: null, cut: null, head: null, watch: null, renders: new Set(), trigger: null }
  G.tab = tabToken(win)
  const box = store(win)
  try {
    const saved = box ? JSON.parse(box.getItem(STORE_KEY) || 'null') : null
    if (saved && typeof saved === 'object') {
      G.cut = Array.isArray(saved.cut) ? saved.cut : null
      G.head = saved.head && typeof saved.head === 'object' ? saved.head : null
      G.watch = saved.watch && typeof saved.watch === 'object' ? saved.watch : null
      if (G.watch && !G.watch.done) {
        G.watch.done = true
        G.watch.interrupted = true
      }
    }
  } catch (error) {
    // 깨진 저장은 버린다.
  }
  win.__capaOpsProbe = G
  return G
}
function save(win, G) {
  const box = store(win)
  if (!box) return
  try {
    box.setItem(STORE_KEY, JSON.stringify({ cut: G.cut, head: G.head, watch: G.watch }))
  } catch (error) {
    // 저장이 막혀도 화면 값은 남는다.
  }
}
function browserDeps(win, G, root) {
  const controllers = new Set()
  G.controllers = controllers
  const fetchWith = (url, timeoutMs, keep) => {
    const control = typeof win.AbortController === 'function' ? new win.AbortController() : null
    if (control) controllers.add(control)
    const timer = control && timeoutMs ? win.setTimeout(() => control.abort(), timeoutMs) : null
    const done = () => {
      if (timer) win.clearTimeout(timer)
      if (control) controllers.delete(control)
    }
    const request = win.fetch(url, {
      credentials: 'same-origin',
      cache: 'no-store',
      redirect: 'manual',
      signal: control ? control.signal : undefined,
    })
    if (keep) G.holdControl = control
    return request.then(
      (answer) => {
        done()
        return answer
      },
      (error) => {
        done()
        throw error
      }
    )
  }
  return {
    root,
    tab: G.tab,
    now: () => Date.now(),
    stopped: () => Boolean(G.stop),
    sleep: (ms) => new Promise((resolve) => win.setTimeout(resolve, ms)),
    fetch: (url, timeoutMs) => fetchWith(url, timeoutMs, false),
    hold: (path) => {
      const deps = { now: () => Date.now(), root, fetch: (url) => fetchWith(url, 0, true) }
      return probeFetch(deps, path, 0)
    },
    release: () => {
      if (G.holdControl) G.holdControl.abort()
      G.holdControl = null
    },
    socket: (path, timeoutMs) =>
      new Promise((resolve) => {
        let sock = null
        let timer = null
        let finished = false
        const finish = (value) => {
          if (finished) return
          finished = true
          if (timer) win.clearTimeout(timer)
          try {
            if (sock) sock.close()
          } catch (error) {
            // 이미 닫혔다.
          }
          resolve(value)
        }
        try {
          sock = new win.WebSocket(root.replace(/^http/, 'ws') + path)
        } catch (error) {
          finish({ opened: false, present: [], error: 'open' })
          return
        }
        const late = () => finish({ opened: false, present: [], error: 'timeout' })
        timer = win.setTimeout(late, timeoutMs)
        sock.onmessage = (event) => {
          let body = null
          try {
            body = JSON.parse(event.data)
          } catch (error) {
            body = null
          }
          finish({ opened: true, present: (body && body.present) || [], error: null })
        }
        sock.onerror = () => finish({ opened: false, present: [], error: 'error' })
        sock.onclose = (event) =>
          finish({ opened: false, present: [], error: 'close ' + event.code })
      }),
  }
}
function line(rows, label, value) {
  const row = document.createElement('div')
  row.textContent = label + ' · ' + value
  rows.appendChild(row)
}
function paint(root, G, data) {
  const busy = G.run !== null
  for (const act of ['cut', 'head', 'watch']) {
    const button = root.querySelector('[data-act="' + act + '"]')
    if (button) button.disabled = busy
  }
  const stop = root.querySelector('[data-act="stop"]')
  if (stop) stop.hidden = !busy
  const state = root.querySelector('.capa-ops-probe-state')
  if (state) state.textContent = G.status || ''
  const rows = root.querySelector('.capa-ops-probe-rows')
  if (rows) {
    rows.replaceChildren()
    for (const step of G.cut || []) {
      const took = (step.ms / 1000).toFixed(1) + '초'
      line(rows, '기다림 ' + step.asked + '초', stepText(step) + ' · ' + took)
    }
    if (G.head) {
      line(rows, '머리', headToken(G.head))
      const other = (G.head.json && G.head.json.other) || []
      if (other.length) line(rows, '그 밖 머리', other.join(' · '))
    }
    if (G.watch) {
      const verdict = watchVerdict(G.watch, cutSeconds(G.cut))
      const marks = [...new Set((G.watch.samples || []).map((sample) => sample[1]).filter(Boolean))]
      const asked = (G.watch.samples || []).length + '번 물음'
      const arms = ' · 기다림 ' + (G.watch.arms || 0) + '번'
      line(rows, '지켜보기', asked + arms + ' · 서버 표지 ' + (marks.join(' → ') || '-'))
      line(rows, '겹침', overlapToken(verdict) + ' · 유예 ' + verdict.grace)
      if (G.watch.error) line(rows, '지켜보기 못 함', G.watch.error)
      if (G.watch.interrupted) line(rows, '지켜보기', '새로고침으로 끊김')
    }
  }
  const text = root.querySelector('.capa-ops-probe-text')
  if (text) text.value = oneLine(data.check, G, data.host)
}
function copyLine(win, nav, text, state) {
  const manual = () => {
    text.focus()
    text.select()
    state.textContent = 'Ctrl+C 로 복사하세요'
  }
  try {
    if (win.isSecureContext && nav.clipboard && typeof nav.clipboard.writeText === 'function') {
      nav.clipboard.writeText(text.value).then(() => {
        state.textContent = '복사했습니다'
      }, manual)
      return
    }
  } catch (error) {
    // 막힌 클립보드 — 손으로 복사한다.
  }
  manual()
}
function start(win, G, kind, root, data) {
  if (G.run !== null) return
  const prefix = (data && data.prefix) || ''
  const deps = browserDeps(win, G, win.location.origin + prefix)
  const refresh = () => {
    save(win, G)
    for (const render of G.renders) render()
  }
  G.stop = false
  G.run = kind
  let job = null
  if (kind === 'cut') {
    G.cut = []
    job = runCut(deps, PLAN, (steps, asked) => {
      G.cut = steps.slice()
      G.status = asked ? '끊김 재기 — ' + asked + '초 기다리는 중' : ''
      refresh()
    })
  } else if (kind === 'head') {
    G.status = '머리 보기 — 묻는 중'
    job = runHead(deps).then((head) => {
      G.head = head
    })
  } else {
    G.watch = { t0: Date.now(), inst0: null, samples: [], held: null, done: false }
    G.status = 'CI/CD 지켜보는 중'
    job = runWatch(deps, G.watch, refresh, cutSeconds(G.cut))
  }
  refresh()
  job.then(
    () => null,
    () => null
  ).then(() => {
    G.run = null
    G.status = refused(G, kind) ? BUSY_TEXT : ''
    refresh()
    // 서버는 끊김 · 멈춤을 다음 조각(SLICE_SECONDS)에 적어, 그 뒤 회차라야 표에 실린다.
    const lag = kind === 'head' ? 0 : RECORD_LAG_MS
    setTimeout(() => {
      if (G.trigger) G.trigger('done', Date.now())
    }, lag)
  })
}

export default function (component) {
  const { parentElement, data } = component
  const root = parentElement.querySelector('.capa-ops-probe')
  const G = shared(window)
  const S = root.__opsProbe || (root.__opsProbe = { bound: false, data: null, render: null })
  S.data = data || {}
  G.trigger = component.setTriggerValue
  if (!S.bound) {
    S.bound = true
    for (const act of Object.keys(TITLES)) {
      const button = root.querySelector('[data-act="' + act + '"]')
      if (button) button.title = TITLES[act]
    }
    root.addEventListener('click', (event) => {
      const from = event.target
      const target = from && from.closest ? from.closest('[data-act]') : null
      if (!target) return
      const act = target.getAttribute('data-act')
      if (act === 'stop') {
        G.stop = true
        for (const control of G.controllers || []) control.abort()
        return
      }
      if (act === 'copy') {
        copyLine(
          window,
          navigator,
          root.querySelector('.capa-ops-probe-text'),
          root.querySelector('.capa-ops-probe-state')
        )
        return
      }
      start(window, G, act, root, S.data)
    })
    S.render = () => {
      if (root.isConnected) paint(root, G, S.data)
    }
  }
  G.renders.add(S.render)
  paint(root, G, S.data)
  return () => {
    G.renders.delete(S.render)
  }
}
"""
)

_RUNNER = st.components.v2.component("capa_ops_probe", html=_HTML, css=_CSS, js=_JS)
