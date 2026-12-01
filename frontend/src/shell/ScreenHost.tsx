// 열린 탭마다 하나 — 떠난 화면은 <Activity hidden> 으로 상태 · DOM 을 지킨다(effect 는 정리, 갱신은 미룸).
// 화면마다 오류 울타리 · 늦게 받기 칸을 둔다. 화면이 넘어져도 그 화면만 「화면 오류」 표지로 바뀐다.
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
import { readScreenValue, writeScreenValue } from '../state/screenValues.ts'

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

const SCROLL = '__scroll'

export function ScreenHost(props: { tabKey: string; label: string; active: boolean; children: ReactNode }) {
  const section = useRef<HTMLElement>(null)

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
        <ScreenBoundary>
          <Suspense fallback={null}>{props.children}</Suspense>
        </ScreenBoundary>
      </section>
    </Activity>
  )
}
