// 열린 탭마다 하나 — 떠난 화면은 <Activity hidden> 으로 상태 · DOM 을 지킨다(effect 는 정리, 갱신은 미룸).
// 화면마다 오류 울타리 · 늦게 받기 칸을 둔다. 화면이 넘어져도 그 화면만 멈춤 판(StopPanel — 지금 page_failure_card)으로 바뀐다.
// 화면 칸은 제 스크롤을 갖고, 스크롤 자리를 화면 값 칸에 적었다가 다시 보일 때 되돌린다 —
// display:none 이 스크롤 자리를 지키는지에 기대지 않는다(frontend 4-2).
import {
  Activity,
  Component,
  Suspense,
  useLayoutEffect,
  useRef,
  type ErrorInfo,
  type ReactNode,
} from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { readScreenValue, writeScreenValue } from '../state/screenValues.ts'
import { StopPanel, failureOf, type ScreenFailure } from './StopPanel.tsx'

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

export function ScreenHost(props: { tabKey: string; label: string; active: boolean; children: ReactNode }) {
  const section = useRef<HTMLElement>(null)
  const client = useQueryClient()
  // 그 화면 몫 질의만 처음 꼴로 되돌린다 — 키 첫 칸이 화면 id(['voc', 'view', …])이거나 키에 화면 id 가 든 것(자리 상자
  // ['pending', 'view', <화면>]), 첫 칸이 화면 id 와 다른 화면은 그 뿌리(QUERY_ROOTS). 껍데기 질의(['shell', …])는 두다.
  const roots = QUERY_ROOTS[props.tabKey] ?? []
  const resetScreen = () =>
    void client.resetQueries({
      predicate: (query) => query.queryKey.includes(props.tabKey) || roots.includes(String(query.queryKey[0])),
    })

  useLayoutEffect(() => {
    if (!props.active || !section.current) return
    const held = readScreenValue(props.tabKey, SCROLL, 0)
    if (section.current.scrollTop !== held) section.current.scrollTop = held
  }, [props.active, props.tabKey])

  return (
    <Activity mode={props.active ? 'visible' : 'hidden'}>
      <section
        ref={section}
        className="capa-screen"
        data-testid={`capa-screen-${props.tabKey}`}
        aria-label={props.label}
        onScroll={(event) => writeScreenValue(props.tabKey, SCROLL, event.currentTarget.scrollTop)}
      >
        <ScreenBoundary screen={props.tabKey} onRetry={resetScreen}>
          <Suspense fallback={null}>{props.children}</Suspense>
        </ScreenBoundary>
      </section>
    </Activity>
  )
}
