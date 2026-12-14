// Purpose: 열린 탭마다 하나 — 떠난 화면은 <Activity hidden> 으로 상태 · DOM 을 지킨다(effect 는 정리, 갱신은 미룸).
// 화면마다 오류 울타리 · 늦게 받기 칸을 둔다. 화면이 넘어지거나(렌더 오류) 그 화면 몫 창구(읽기 · 쓰기)가 처리 못 한 오류로 500 을 주면(서버
// UnhandledGate — 지금 앱이라면 화면 본문에서 잡히지 않아 run_core_page 가 카드로 바꾸는 오류) 그 화면만 멈춤 판(StopPanel — 지금
// page_failure_card)으로 바뀐다.
// 화면 칸은 제 스크롤을 갖고, 스크롤 자리를 화면 값 칸에 적었다가 다시 보일 때 되돌린다 —
// display:none 이 스크롤 자리를 지키는지에 기대지 않는다(frontend 4-2).
// 그림 예산(chartRetention — L05): 그린 그림을 든 채 숨은 화면은 최근 숨긴 CHART_KEEP 개만 그림까지 통째로 살고, 그 밖은 그림만
// 걷는다(화면 · 화면 값 · DOM 은 그대로). 이 집은 <Activity> 밖이라 숨은 동안에도 effect 가 돈다.
import {
  Activity,
  Component,
  Suspense,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type ErrorInfo,
  type ReactNode,
} from 'react'
import { useQueryClient, type QueryCache } from '@tanstack/react-query'
import { ApiError, UNHANDLED_CODE } from '../api/client.ts'
import { useStore } from 'zustand'
import { returnFocusTo, takeReturnPlace } from '../state/returnFocus.ts'
import { readScreenValue, writeScreenValue } from '../state/screenValues.ts'
import { lastFailure, releaseScreenFailure, screenFailures } from '../state/screenFailures.ts'
import { chartRetention, holdsCharts, releaseCharts, released } from './chartRetention.ts'
import { StopPanel, failureOf, type ScreenFailure } from './StopPanel.tsx'
import { screenDensity } from './screenDensity.ts'

type BoundaryState = { failed: boolean; failure: ScreenFailure | null }

class ScreenBoundary extends Component<{ screen: string; onRetry: () => void; children: ReactNode }, BoundaryState> {
  override state: BoundaryState = { failed: false, failure: null }

  static getDerivedStateFromError(): Partial<BoundaryState> {
    return { failed: true }
  }

  override componentDidCatch(error: unknown, info: ErrorInfo): void {
    console.error('screen failed', error, info.componentStack)
    // 부품 차례는 여기서만 온다 — 판은 이 값이 선 뒤 서버에 한 번 적는다(참고 번호).
    this.setState({ failure: failureOf(this.props.screen, error, info.componentStack) })
  }

  // 「다시 시도」 — 지금 카드의 회차 하나처럼 이 화면만 처음부터 다시 그린다. 그 화면이 든 창구 값을 비워 다시 받는다(넘어뜨린
  // 값을 그대로 다시 그리지 않게). 다시 넘어지면 새 참고 번호다.
  private readonly retry = (): void => {
    this.props.onRetry()
    this.setState({ failed: false, failure: null })
  }

  override render(): ReactNode {
    if (this.state.failed) {
      // 잡은 바로 그 그림에는 부품 차례가 아직 없다 — 빈 칸으로 두고 componentDidCatch 뒤에 판을 세운다(한 번만 적게).
      if (!this.state.failure) return <div className="capa-stop-panel" data-testid="capa-screen-error" aria-busy="true" />
      return <StopPanel failure={this.state.failure} onRetry={this.retry} />
    }
    return this.props.children
  }
}

const SCROLL = '__scroll'
// 질의 키 첫 칸이 화면 id 와 다른 화면 — 「다시 시도」 가 비울 뿌리(모듈 색인 ['modules', …] · Space ['space', …]).
const QUERY_ROOTS: Readonly<Record<string, readonly string[]>> = { internal_modules: ['modules'], space_status: ['space'] }

/** 그 화면 몫 질의인가 — 키에 화면 id 가 들거나(['voc', 'view', …] · 자리 상자 ['pending', 'view', <화면>]) 첫 칸이 그 화면 뿌리
 *  (QUERY_ROOTS). 껍데기 질의(['shell', …])는 아니다. 「다시 시도」 · 회차 표지(RunStatus)가 함께 쓴다. */
export function screenOwns(queryKey: readonly unknown[], tabKey: string): boolean {
  return queryKey.includes(tabKey) || (QUERY_ROOTS[tabKey] ?? []).includes(String(queryKey[0]))
}

/** 그 화면 몫 질의 가운데 창구가 처리 못 한 오류로 끝난 것(가장 먼저 찾은 하나) — 없으면 null. 화면 api 가 봉투의 failure 를 옮기지 않은
 *  ApiError 면 마지막으로 읽은 봉투의 종류(state/screenFailures — api/writeWatch 가 답을 넘기기 전에 적는다)를 쓴다. */
export function unhandledIn(cache: QueryCache, tabKey: string): { hash: string; failure: { kind: string; line: string } } | null {
  for (const query of cache.findAll({ predicate: (item) => screenOwns(item.queryKey, tabKey) })) {
    const error = query.state.status === 'error' ? query.state.error : null
    if (error instanceof ApiError && error.code === UNHANDLED_CODE) {
      return { hash: query.queryHash, failure: error.failure ?? lastFailure() ?? { kind: 'Exception', line: '' } }
    }
  }
  return null
}

type EndpointFailure = { key: string; failure: ScreenFailure }

const subscribeFailures = (listener: () => void) => screenFailures.subscribe(listener)

/** 그 화면 몫 창구가 처리 못 한 오류로 끝났으면 판에 보낼 꼴 — 한 번 서면 「다시 시도」 까지 붙든다(화면이 내려가 그 질의를 보는 이가
 *  없어 캐시에서 걷혀도(gcTime) 판이 저절로 걷혀 다시 받고 새 참고 번호를 적지 않게 — 지금 카드는 누를 때만 다시 돈다). 쓰기 · POST 읽기의
 *  실패(state/screenFailures — 그 요청을 보낸 탭)가 먼저다 — POST 읽기는 질의 캐시에도 같은 실패가 서지만 그 기록이 먼저 적힌다. 판이 선
 *  동안 다른 실패가 와도 판을 바꾸지 않는다(새 참고 번호를 적지 않게). */
function useEndpointFailure(tabKey: string): [EndpointFailure | null, () => void] {
  const cache = useQueryClient().getQueryCache()
  const subscribe = useCallback((listener: () => void) => cache.subscribe(listener), [cache])
  const hash = useSyncExternalStore(subscribe, () => unhandledIn(cache, tabKey)?.hash ?? null)
  const note = useSyncExternalStore(subscribeFailures, () => screenFailures.getState().notes[tabKey] ?? null)
  const live = useMemo((): EndpointFailure | null => {
    if (note) return { key: `write-${note.seq}`, failure: { screen: tabKey, kind: note.failure.kind, message: note.failure.line, frames: [] } }
    if (hash === null) return null
    const found = unhandledIn(cache, tabKey)
    if (!found) return null
    return { key: hash, failure: { screen: tabKey, kind: found.failure.kind, message: found.failure.line, frames: [] } }
  }, [note, hash, cache, tabKey])
  const [held, setHeld] = useState<EndpointFailure | null>(null)
  if (live && !held) setHeld(live)
  return [
    held ?? live,
    () => {
      releaseScreenFailure(tabKey)
      setHeld(null)
    },
  ]
}

export function ScreenHost(props: { tabKey: string; label: string; active: boolean; children: ReactNode }) {
  const section = useRef<HTMLElement>(null)
  // 숨기면 <Activity> 가 ref 를 뗀다 — 그림 예산은 숨은 동안에도 칸을 봐야 해서 마지막으로 붙은 칸을 따로 쥔다(칸은 문서에 남는다).
  const kept = useRef<HTMLElement | null>(null)
  const client = useQueryClient()
  // 그 화면 몫 질의만 처음 꼴로 되돌린다 — 키 첫 칸이 화면 id(['voc', 'view', …])이거나 키에 화면 id 가 든 것(자리 상자
  // ['pending', 'view', <화면>]), 첫 칸이 화면 id 와 다른 화면은 그 뿌리(QUERY_ROOTS). 껍데기 질의(['shell', …])는 두다.
  const resetScreen = () => void client.resetQueries({ predicate: (query) => screenOwns(query.queryKey, props.tabKey) })
  const [endpoint, releaseEndpoint] = useEndpointFailure(props.tabKey)

  useLayoutEffect(() => {
    if (!props.active || !section.current) return
    const held = readScreenValue(props.tabKey, SCROLL, 0)
    if (section.current.scrollTop !== held) section.current.scrollTop = held
  }, [props.active, props.tabKey])

  // 「← 그 화면」 으로 돌아오면 떠난 줄 · 칸에 초점(개편 views-23 · F38) — 그 단추가 청했을 때만 한 번, 스크롤은 위에서 되돌린 그대로.
  // 앞 답(흐림)을 보이며 새 답을 받는 중이면 새 답이 설 때까지 지켜 본다(state/returnFocus — 숨거나 내려가면 걷음).
  useLayoutEffect(() => {
    const root = section.current
    if (!props.active || !root) return undefined
    const place = takeReturnPlace(props.tabKey)
    return place ? returnFocusTo(root, place) : undefined
  }, [props.active, props.tabKey])

  // 그림 예산 — 보이면 줄에서 빠지고, 그린 그림을 든 채 숨으면 줄 맨 앞에 선다. 탭을 닫으면(이 집이 내려가면) 빠진다.
  const { tabKey, active } = props
  useEffect(() => {
    const retention = chartRetention.getState()
    if (active) retention.forget(tabKey)
    else if (kept.current && holdsCharts(kept.current)) retention.hide(tabKey)
  }, [active, tabKey])
  useEffect(() => () => chartRetention.getState().forget(tabKey), [tabKey])
  const release = useStore(chartRetention, (state) => released(state.hidden, tabKey))
  useEffect(() => {
    if (release && !active && kept.current) releaseCharts(kept.current)
  }, [release, active])

  return (
    <Activity mode={props.active ? 'visible' : 'hidden'}>
      <section
        ref={(element) => {
          section.current = element
          if (element) kept.current = element
        }}
        className="capa-screen"
        data-testid={`capa-screen-${props.tabKey}`}
        data-density={screenDensity(props.tabKey)}
        aria-label={props.label}
        onScroll={(event) => writeScreenValue(props.tabKey, SCROLL, event.currentTarget.scrollTop)}
      >
        <ScreenBoundary screen={props.tabKey} onRetry={resetScreen}>
          {endpoint ? (
            <StopPanel
              key={endpoint.key}
              failure={endpoint.failure}
              onRetry={() => {
                releaseEndpoint()
                resetScreen()
              }}
            />
          ) : (
            <Suspense fallback={null}>{props.children}</Suspense>
          )}
        </ScreenBoundary>
      </section>
    </Activity>
  )
}
