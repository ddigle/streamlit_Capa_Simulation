// Space 편집기 섬 확인판 — 껍데기 없이 화면 하나만 세운다(브라우저 확인 · 지문 견줌용, 결과물 폴더는 저장소 밖).
// 섬이 보낸 이벤트 · 알림 · 적용 답을 window.spaceTrace 에 쌓아 확인 도구가 읽는다. StrictMode 를 켜 두어 다시 세움도 함께 겪는다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '../../tokens/gen/tokens.css'
import type { IslandEvent } from '../bridge.ts'
import type { ApplyAnswer } from '../api.ts'
import SpaceStatus from '../index.tsx'
import { SpaceScreen, type SpaceNotice } from '../SpaceScreen.tsx'

type Trace = { events: IslandEvent[]; notices: SpaceNotice[]; drafts: ApplyAnswer[] }

const trace: Trace = { events: [], notices: [], drafts: [] }
;(window as unknown as { spaceTrace: Trace }).spaceTrace = trace

const client = new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } })
const floor = new URLSearchParams(window.location.search).get('floor')
const traced = new URLSearchParams(window.location.search).get('trace') !== '0'

const root = document.getElementById('root')
if (root) {
  createRoot(root).render(
    <StrictMode>
      <QueryClientProvider client={client}>
        {traced ? (
          <SpaceScreen
            initialFloor={floor}
            onIslandEvent={(event) => trace.events.push(event)}
            onNotice={(notice) => trace.notices.push(notice)}
            onDraft={(answer) => trace.drafts.push(answer)}
          />
        ) : (
          <SpaceStatus />
        )}
      </QueryClientProvider>
    </StrictMode>,
  )
}
