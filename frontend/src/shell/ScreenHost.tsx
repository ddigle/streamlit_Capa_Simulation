// 열린 탭마다 하나 — 떠난 화면은 <Activity hidden> 으로 상태 · DOM 을 지킨다(effect 는 정리, 갱신은 미룸).
// 화면마다 오류 울타리 · 늦게 받기 칸을 둔다. 화면이 넘어져도 그 화면만 「화면 오류」 표지로 바뀐다.
import { Activity, Component, Suspense, type ErrorInfo, type ReactNode } from 'react'

type BoundaryState = { failed: boolean }

class ScreenBoundary extends Component<{ children: ReactNode }, BoundaryState> {
  override state: BoundaryState = { failed: false }

  static getDerivedStateFromError(): BoundaryState {
    return { failed: true }
  }

  override componentDidCatch(error: unknown, info: ErrorInfo): void {
    console.error('screen failed', error, info.componentStack)
  }

  override render(): ReactNode {
    if (this.state.failed) {
      return (
        <div className="capa-screen-error" role="alert" data-testid="capa-screen-error">
          화면 오류
        </div>
      )
    }
    return this.props.children
  }
}

export function ScreenHost(props: { tabKey: string; label: string; active: boolean; children: ReactNode }) {
  return (
    <Activity mode={props.active ? 'visible' : 'hidden'}>
      <section className="capa-screen" data-testid={`capa-screen-${props.tabKey}`} aria-label={props.label}>
        <ScreenBoundary>
          <Suspense fallback={null}>{props.children}</Suspense>
        </ScreenBoundary>
      </section>
    </Activity>
  )
}
