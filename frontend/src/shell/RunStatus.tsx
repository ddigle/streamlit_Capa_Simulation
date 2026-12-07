// Purpose: 회차 표지 — 지금 Streamlit 상태 표지(stStatusWidget: 달리는 사람 + 「Stop」)를 같은 때 · 자리에 세운다.
// 지금 앱은 회차가 0.5초 넘게 돌면 툴바 맨 앞(공정 칩 왼쪽 — 칩이 없으면 Guide 왼쪽)에 0.2초마다 바뀌는 운동 아이콘 여섯과 머리 단추
// 「Stop」 을 0.2초에 걸쳐 띄우고, 회차가 끝나면 0.2초에 걸쳐 걷는다. 새 앱의 회차는 보이는 화면 몫 질의가 도는 동안(ScreenHost
// screenOwns — 껍데기 질의 · 숨은 화면 · 바탕 확인은 아님)과 이 문서가 보낸 창구 쓰기가 도는 동안이다(편집 표 칸 고침은 지금 편집기
// 구역 회차라 아님 — api/writeWatch lightsRun). HOME 이 제 화면 값을 받는 동안은 지금 HOME 진행 막대가 그 자리를 써 표지를 감춘다.
// 「Stop」 은 보이는 화면 몫 질의를 걷어(cancelQueries) 앞 답을 남긴다 — 지금 회차 멈춤의 가까운 짝(돌던 쓰기는 서버에서 끝난다).
// HOME 단계 막대(shell/HomeProgress — 개편 progress-stop)가 선 동안은 서지 않는다(지금 앱 — 막대와 Stop 은 함께 서지 않음).
// 「Stop」 은 누른 때의 리비전 · 조회기간을 그 화면에 적어 둔다 — 사이드바가 화면에 남은 앞 결과의 조회 조건 줄을 보인다(개편 progress-stop ⑥).
import { useIsFetching, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useStore } from 'zustand'
import { writeStore } from '../api/writeWatch.ts'
import { HOME_SCREEN } from '../router/router.ts'
import { appStore, useApp } from '../state/app.ts'
import { screenOwns } from './ScreenHost.tsx'

/** 표지가 서기까지(지금 StatusWidget — 회차 시작 뒤 500ms). */
export const RUN_DELAY_MS = 500
/** 아이콘이 바뀌는 간격(지금 200ms). */
export const ICON_MS = 200
/** 걷힐 때 흐려지는 시간(지금 StatusWidget-exit 200ms). */
export const LEAVE_MS = 200

type Glyph = { paths: readonly string[]; circles?: readonly (readonly [number, number, number])[] }

/** 지금 운동 아이콘 여섯(Material — accessible-forward · accessibility-new · directions-bike · directions-run · pool · rowing, 24 단위). */
export const RUNNING_GLYPHS: readonly Glyph[] = [
  {
    paths: [
      'M15 17h-2c0 1.65-1.35 3-3 3s-3-1.35-3-3 1.35-3 3-3v-2c-2.76 0-5 2.24-5 5s2.24 5 5 5 5-2.24 5-5zm3-3.5h-1.86l1.67-3.67C18.42 8.5 17.44 7 15.96 7h-5.2c-.81 0-1.54.47-1.87 1.2L8.22 10l1.92.53.65-1.53H13l-1.83 4.1c-.6 1.33.39 2.9 1.85 2.9H18v5h2v-5.5c0-1.1-.9-2-2-2z',
    ],
    circles: [[18, 4.54, 2]],
  },
  {
    paths: [
      'M20.5 6c-2.61.7-5.67 1-8.5 1s-5.89-.3-8.5-1L3 8c1.86.5 4 .83 6 1v13h2v-6h2v6h2V9c2-.17 4.14-.5 6-1l-.5-2zM12 6c1.1 0 2-.9 2-2s-.9-2-2-2-2 .9-2 2 .9 2 2 2z',
    ],
  },
  {
    paths: [
      'M15.5 5.5c1.1 0 2-.9 2-2s-.9-2-2-2-2 .9-2 2 .9 2 2 2zM5 12c-2.8 0-5 2.2-5 5s2.2 5 5 5 5-2.2 5-5-2.2-5-5-5zm0 8.5c-1.9 0-3.5-1.6-3.5-3.5s1.6-3.5 3.5-3.5 3.5 1.6 3.5 3.5-1.6 3.5-3.5 3.5zm5.8-10l2.4-2.4.8.8c1.3 1.3 3 2.1 5.1 2.1V9c-1.5 0-2.7-.6-3.6-1.5l-1.9-1.9c-.5-.4-1-.6-1.6-.6s-1.1.2-1.4.6L7.8 8.4c-.4.4-.6.9-.6 1.4 0 .6.2 1.1.6 1.4L11 14v5h2v-6.2l-2.2-2.3zM19 12c-2.8 0-5 2.2-5 5s2.2 5 5 5 5-2.2 5-5-2.2-5-5-5zm0 8.5c-1.9 0-3.5-1.6-3.5-3.5s1.6-3.5 3.5-3.5 3.5 1.6 3.5 3.5-1.6 3.5-3.5 3.5z',
    ],
  },
  {
    paths: [
      'M13.49 5.48c1.1 0 2-.9 2-2s-.9-2-2-2-2 .9-2 2 .9 2 2 2zm-3.6 13.9l1-4.4 2.1 2v6h2v-7.5l-2.1-2 .6-3c1.3 1.5 3.3 2.5 5.5 2.5v-2c-1.9 0-3.5-1-4.3-2.4l-1-1.6c-.4-.6-1-1-1.7-1-.3 0-.5.1-.8.1l-5.2 2.2v4.7h2v-3.4l1.8-.7-1.6 8.1-4.9-1-.4 2 7 1.4z',
    ],
  },
  {
    paths: [
      'M10 8l-3.25 3.25c.31.12.56.27.77.39.37.23.59.36 1.15.36s.78-.13 1.15-.36c.46-.27 1.08-.64 2.19-.64s1.73.37 2.18.64c.37.22.6.36 1.15.36.55 0 .78-.13 1.15-.36.12-.07.26-.15.41-.23L10.48 5C8.93 3.45 7.5 2.99 5 3v2.5c1.82-.01 2.89.39 4 1.5l1 1zm12 8.5h-.02.02zm-16.65-1c.55 0 .78.14 1.15.36.45.27 1.07.64 2.18.64s1.73-.37 2.18-.64c.37-.23.59-.36 1.15-.36.55 0 .78.14 1.15.36.45.27 1.07.64 2.18.64s1.73-.37 2.18-.64c.37-.23.59-.36 1.15-.36.55 0 .78.14 1.15.36.45.27 1.06.63 2.16.64v-2c-.55 0-.78-.14-1.15-.36-.45-.27-1.07-.64-2.18-.64s-1.73.37-2.18.64c-.37.23-.6.36-1.15.36s-.78-.14-1.15-.36c-.45-.27-1.07-.64-2.18-.64s-1.73.37-2.18.64c-.37.23-.59.36-1.15.36-.55 0-.78-.14-1.15-.36-.45-.27-1.07-.64-2.18-.64s-1.73.37-2.18.64c-.37.23-.59.36-1.15.36v2c1.11 0 1.73-.37 2.2-.64.37-.23.6-.36 1.15-.36zM18.67 18c-1.11 0-1.73.37-2.18.64-.37.23-.6.36-1.15.36-.55 0-.78-.14-1.15-.36-.45-.27-1.07-.64-2.18-.64s-1.73.37-2.19.64c-.37.23-.59.36-1.15.36s-.78-.13-1.15-.36c-.45-.27-1.07-.64-2.18-.64s-1.73.37-2.19.64c-.37.23-.59.36-1.15.36v2c1.11 0 1.73-.37 2.19-.64.37-.23.6-.36 1.15-.36.55 0 .78.13 1.15.36.45.27 1.07.64 2.18.64s1.73-.37 2.19-.64c.37-.23.59-.36 1.15-.36.55 0 .78.14 1.15.36.45.27 1.07.64 2.18.64s1.72-.37 2.18-.64c.37-.23.59-.36 1.15-.36.55 0 .78.14 1.15.36.45.27 1.07.64 2.18.64v-2c-.56 0-.78-.13-1.15-.36-.45-.27-1.07-.64-2.18-.64z',
    ],
    circles: [[16.5, 5.5, 2.5]],
  },
  {
    paths: [
      'M8.5 14.5L4 19l1.5 1.5L9 17h2l-2.5-2.5zM15 1c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2zm6 20.01L18 24l-2.99-3.01V19.5l-7.1-7.09c-.31.05-.61.07-.91.07v-2.16c1.66.03 3.61-.87 4.67-2.04l1.4-1.55c.19-.21.43-.38.69-.5.29-.14.62-.23.96-.23h.03C15.99 6.01 17 7.02 17 8.26v5.75c0 .84-.35 1.61-.92 2.16l-3.58-3.58v-2.27c-.63.52-1.43 1.02-2.29 1.39L16.5 18H18l3 3.01z',
    ],
  },
]

/** 회차 표지 단계 — 회차가 시작하면 RUN_DELAY_MS 뒤 shown, 끝나면 LEAVE_MS 동안 leaving 뒤 hidden(시작 앞에 끝나면 서지 않음). */
export type RunPhase = 'hidden' | 'shown' | 'leaving'

/** 보이는 화면이 회차 중인가 — 그 화면 몫 질의 · 이 문서 쓰기(HOME 이 제 값을 받는 동안은 지금 진행 막대 자리라 아님). */
export function useRunBusy(active: string): boolean {
  const reading = useIsFetching({ predicate: (query) => screenOwns(query.queryKey, active) }) > 0
  const writing = useStore(writeStore, (state) => state.pending) > 0
  const staged = useApp((state) => state.homeStage !== null)
  if (active === HOME_SCREEN && (reading || staged)) return false
  return reading || writing
}

export function useRunPhase(busy: boolean): RunPhase {
  const [phase, setPhase] = useState<RunPhase>('hidden')
  useEffect(() => {
    if (busy) {
      const timer = window.setTimeout(() => setPhase('shown'), RUN_DELAY_MS)
      return () => window.clearTimeout(timer)
    }
    // 서 있던 표지만 흐리며 걷는다 — 서기 전에 끝난 회차는 그대로 숨은 채.
    const leave = window.setTimeout(() => setPhase((before) => (before === 'shown' ? 'leaving' : before)), 0)
    const hide = window.setTimeout(() => setPhase('hidden'), LEAVE_MS)
    return () => {
      window.clearTimeout(leave)
      window.clearTimeout(hide)
    }
  }, [busy])
  return phase
}

function RunningIcon() {
  const [index, setIndex] = useState(0)
  useEffect(() => {
    const timer = window.setInterval(() => setIndex((before) => (before + 1) % RUNNING_GLYPHS.length), ICON_MS)
    return () => window.clearInterval(timer)
  }, [])
  const glyph = RUNNING_GLYPHS[index] ?? RUNNING_GLYPHS[0]
  return (
    <span className="capa-run-status-icon" data-testid="capa-run-status-icon">
      <svg viewBox="0 0 24 24" role="img" aria-label="Running..." focusable="false">
        {glyph?.paths.map((d) => (
          <path key={d} d={d} />
        ))}
        {glyph?.circles?.map(([cx, cy, r]) => (
          <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={r} />
        ))}
      </svg>
    </span>
  )
}

export function RunStatus(props: { active: string }) {
  const client = useQueryClient()
  const busy = useRunBusy(props.active)
  const phase = useRunPhase(busy)
  const [stopping, setStopping] = useState(false)
  // 회차가 끝나면 「Stopping...」 을 푼다(지금 STOP_REQUESTED → NOT_RUNNING).
  if (!busy && stopping) setStopping(false)
  if (phase === 'hidden') return null
  return (
    // 글자 언어는 문서(en)를 따른다 — 지금 표지는 Streamlit 문서(<html lang="en">) 안이다.
    <div className="capa-run-status" data-testid="capa-run-status" data-phase={phase}>
      <div className="capa-run-status-box">
        <RunningIcon />
        <span className="capa-run-status-stop">
          <button
            type="button"
            className="capa-run-status-button"
            data-key="capa_run_stop"
            disabled={stopping}
            onClick={() => {
              setStopping(true)
              appStore.getState().noteStopped(props.active)
              void client.cancelQueries({ predicate: (query) => screenOwns(query.queryKey, props.active) })
            }}
          >
            {stopping ? 'Stopping...' : 'Stop'}
          </button>
        </span>
      </div>
    </div>
  )
}
