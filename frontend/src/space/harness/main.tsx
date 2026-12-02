// Purpose: Space 편집기 섬 확인판 — 껍데기 없이 화면 하나만 세운다(브라우저 확인 · 지문 견줌용, 결과물 폴더는 저장소 밖).
// 섬이 보낸 이벤트 · 알림 · 적용 답을 window.spaceTrace 에 쌓아 확인 도구가 읽는다. StrictMode 를 켜 두어 다시 세움도 함께 겪는다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Activity, StrictMode, useState } from 'react'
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

// 껍데기 탭 옮김 흉내 — 화면을 <Activity hidden> 으로 숨겼다 다시 보인다(ScreenHost 와 같은 살려 두기).
function Harness() {
  const [shown, setShown] = useState(true)
  return (
    <>
      <button type="button" data-testid="harness-tab" onClick={() => setShown((value) => !value)}>
        {shown ? '다른 탭' : 'Space 탭'}
      </button>
      <Activity mode={shown ? 'visible' : 'hidden'}>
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
      </Activity>
    </>
  )
}

const root = document.getElementById('root')
if (root) {
  createRoot(root).render(
    <StrictMode>
      <QueryClientProvider client={client}>
        <Harness />
      </QueryClientProvider>
    </StrictMode>,
  )
}
