// Purpose: 입장 화면 섬 붙이기 — 바깥 틀이 들어간 뒤 한 번 선다.
// 등록 글(모듈 주소 · data)을 받아 intro.js 를 부르고, 요약 · 티저 칸은 창구에서 받아
// 창 전역으로 넘긴다(intro.ts). 「다 그렸다」 신호(앱 뿌리 표지)는 AppSignal 이 세운다 — 첫 화면의 창구 받기가 다 끝나 잠깐 조용하면
// notRunning(지금 Streamlit 앱 뿌리의 data-test-script-state 와 같은 낱말 — intro.js 가 그 자리를 그대로 읽는다).
import { useIsFetching, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { deliverSummary, deliverTeaser, fetchIntroShell, fetchSummary, fetchTeaser, installRequests, startIntro } from './intro.ts'

export const INTRO_SHELL_KEY = ['intro', 'shell'] as const
export const INTRO_SUMMARY_KEY = ['intro', 'summary'] as const
// 창구 받기가 다 끝난 뒤 이만큼 조용하면 「다 그렸다」 — 첫 화면이 다음 창구를 부르기 전 틈에 덮개가 단추를 켜지 않게.
const SETTLE_MS = 400

export function useIntroShell() {
  return useQuery({ queryKey: INTRO_SHELL_KEY, queryFn: fetchIntroShell, staleTime: Infinity, retry: false })
}

export function useIntroSummary() {
  return useQuery({ queryKey: INTRO_SUMMARY_KEY, queryFn: fetchSummary, staleTime: Infinity, retry: false })
}

/** 앱 뿌리 표지 — intro.js 가 찾는 [data-testid="stApp"] · data-test-script-state · 앱 바탕색(첫 프레임). 화면에는 서지 않는다. */
export function AppSignal(props: { ready: boolean }) {
  const fetching = useIsFetching()
  const idle = props.ready && fetching === 0
  const [settled, setSettled] = useState(false)
  useEffect(() => {
    if (!idle) return
    const id = window.setTimeout(() => setSettled(true), SETTLE_MS)
    return () => window.clearTimeout(id)
  }, [idle])
  return <div className="capa-app-signal" data-testid="stApp" data-test-script-state={idle && settled ? 'notRunning' : 'running'} hidden />
}

/** 입장 화면을 건다 — 이 탭에서 이미 들어갔으면 intro.js 가 요약만 감춰 둔 채 준비한다(사이드바 라벨이 다시 연다). */
export function IntroIsland() {
  const queryClient = useQueryClient()
  const shell = useIntroShell()
  const summary = useIntroSummary()
  const started = useRef(false)

  useEffect(
    () =>
      installRequests({
        teaser: () => {
          void fetchTeaser().then((html) => deliverTeaser(html ? { available: true, html } : { available: false }))
        },
        refresh: () => {
          void queryClient.refetchQueries({ queryKey: INTRO_SUMMARY_KEY })
        },
      }),
    [queryClient],
  )

  useEffect(() => {
    if (!shell.data || started.current) return
    started.current = true
    startIntro(shell.data).catch(() => {
      // 모듈을 못 부르면 입장 화면 없이 앱이 그대로 선다(지금 화면도 덮개가 앱을 가두지 않는다).
    })
  }, [shell.data])

  useEffect(() => {
    if (!summary.data) return
    deliverTeaser({ available: summary.data.teaser.available })
    deliverSummary(summary.data.summary)
  }, [summary.data])

  return null
}
