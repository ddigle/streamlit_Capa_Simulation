// Purpose: 새로고침 뒤 편집본 이어 쓰기(상태 설계 3-3 권고) — 탭 표지(sessionStorage)는 새로고침에도 남고 서버 시나리오 편집본 열쇠는 (사람, 탭)이라 편집본은 서버에 그대로다.
// 껍데기 첫 상태 요청(아직 리비전을 세우지 않은 탭)이 질의 resume 을 실으면 서버가 그 탭이
// 버리면 사라지는 편집을 쥔 편집본의 리비전으로 선다(api/scenario_save.resume_source — 판정의 주인은 서버). 이 모듈은 그 요청에 실을
// 이 탭의 마지막 계산 대상 · 조회기간을 탭 저장소에 적어 둔다 — 서버는 그 리비전이 편집본 리비전일 때만 조회기간을 쓴다(바닥 칸 초안 ·
// 붙여넣기 대기는 편집 기간에 묶인다). 탭 목록 · 화면 값은 되살리지 않는다(받은 답 2026-10-24 · 10-26).
import { appStore, type AppState } from './app.ts'

export const RESUME_KEY = 'capa-tab-resume'

type Held = { revision: string; period: readonly [number, number] | null }

function write(state: AppState): void {
  if (!state.resolved || !state.revision) return
  const held: Held = { revision: state.revision, period: state.period }
  try {
    window.sessionStorage.setItem(RESUME_KEY, JSON.stringify(held))
  } catch {
    // 막힌 저장소 — 서버는 리비전 프리셋 조회기간으로 이어 쓴다.
  }
}

function read(): Held | null {
  try {
    const raw = window.sessionStorage.getItem(RESUME_KEY)
    if (!raw) return null
    const value = JSON.parse(raw) as Partial<Held>
    if (typeof value.revision !== 'string' || !value.revision) return null
    const period = Array.isArray(value.period) && value.period.length === 2 && value.period.every(Number.isInteger) ? value.period : null
    return { revision: value.revision, period: period as readonly [number, number] | null }
  } catch {
    return null
  }
}

let installed = false

/** 앱 값(리비전 · 조회기간)이 바뀔 때마다 탭 저장소에 적는다 — 한 번만 단다. */
export function installResumeNote(): void {
  if (installed) return
  installed = true
  appStore.subscribe((state, previous) => {
    if (state.revision === previous.revision && state.period === previous.period && state.resolved === previous.resolved) return
    write(state)
  })
}

/** 껍데기 첫 상태 요청에 싣는 질의 — resume(빈 글이어도 이어 쓰기를 청한다) · 적어 둔 계산 대상 · 조회기간. 리비전을 세운 뒤에는 빈 묶음. */
export function resumeQuery(): Record<string, string> {
  if (appStore.getState().resolved) return {}
  const held = read()
  if (!held) return { resume: '' }
  const out: Record<string, string> = { resume: `revision:${held.revision}` }
  if (held.period) {
    out.resume_from = String(held.period[0])
    out.resume_to = String(held.period[1])
  }
  return out
}
