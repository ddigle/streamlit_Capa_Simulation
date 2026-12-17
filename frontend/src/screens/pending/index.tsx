// Purpose: 자리 상자 화면 — 원천 미연결 화면(Capa Chatbot · 실적 셋 · Dynamic Capa · 재공 현황)은 지금 「샘플 데이터」 를 끈 모습 (제목 + 풍선 · 점선 「<원천> 연결 대기」), 모듈 화면 자리(생산 진도 · 샘플 페이지 1 ~ 3)는 점선 하나다(계획 D7 — 지우지 않고 자리만).
// 숨긴 구현 중 화면을 주소 · 탭 · 알림으로 열면 서버가 막고(403) 화면은 멈춤 글 + 「HOME 으로」 만 그린다 — 그 멈춤 그림
// (UnfinishedStop)은 같은 403 을 받는 다른 화면(개선 지도 · 카드 목록)도 부른다.
import { useQuery } from '@tanstack/react-query'
import { fetchAnswer } from '../../api/write.ts'
import type { Blocks, Meta } from '../../api/types.ts'
import { useShellNavigate } from '../../shell/navigate.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { Alert, Heading, Slot } from '../../ui/controls.tsx'
import { Icon } from '../../ui/Icon.tsx'

type Slotted = { title: string; text: string; min_height: string; print_min_height?: string }
type PendingView = {
  screen: string
  title: string
  kind: 'pending_source' | 'module_slot'
  heading?: { icon: string; text: string; help: string }
  slot: Slotted
  blocks: Blocks
  meta: Meta
}
export type UnfinishedStopped = { screen: string; stop: { text: string; home: string } }

/** 숨긴 구현 중 화면의 멈춤 — 경고 한 줄 + 「HOME 으로」(서버 403 `unfinished_hidden` 의 data.stop). */
export function UnfinishedStop(props: { stop: UnfinishedStopped['stop'] }) {
  const go = useShellNavigate()
  return (
    <div className="capa-pending-stop" data-key="unfinished_stop">
      <Alert kind="warning" icon="lock">
        {props.stop.text}
      </Alert>
      <a
        className="capa-page-link"
        href="/"
        data-nav="home"
        onClick={(event) => {
          event.preventDefault()
          go('home')
        }}
      >
        <Icon name="home" />
        <span>{props.stop.home}</span>
      </a>
    </div>
  )
}

export function PendingScreen(props: { screen: string }) {
  const query = useQuery({
    queryKey: ['pending', 'view', props.screen],
    queryFn: () => fetchAnswer<PendingView | UnfinishedStopped>(`/views/pending/${props.screen}`),
    staleTime: Infinity,
  })
  const answer = query.data
  const view = answer?.ok ? (answer.data as PendingView) : null
  const stopped = answer && answer.status === 403 ? (answer.data as UnfinishedStopped) : null
  return (
    <div className="capa-pending" data-testid={`pending-${props.screen}`}>
      <h1 className="capa-sr-only">{view?.title ?? props.screen}</h1>
      {query.isError || (answer && !answer.ok && !stopped) ? (
        <div className="capa-data-error" role="alert">
          {answer?.message ?? SHELL_TEXT.failed}
        </div>
      ) : null}
      {stopped ? <UnfinishedStop stop={stopped.stop} /> : null}
      {view?.heading ? <Heading icon={view.heading.icon} text={view.heading.text} help={view.heading.help} /> : null}
      {view ? (
        <Slot
          title={view.slot.title}
          text={view.slot.text}
          minHeight={view.slot.min_height}
          printMinHeight={view.slot.print_min_height}
          dataKey={view.kind === 'module_slot' ? 'pp-module-slot' : 'pending-source-slot'}
        />
      ) : null}
    </div>
  )
}

export function makePending(screen: string) {
  return function Pending() {
    return <PendingScreen screen={screen} />
  }
}
