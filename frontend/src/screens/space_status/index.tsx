// Space 현황 화면 입구(늦게 받는 조각) — 주소의 `?floor=` 로 처음 층을 열고, 층을 바꾸면 주소 낱말 `floor` 만 고친다.
// 조건 칸은 지금 앱 자리 그대로 사이드바에 꽂는다 — 「Space 도면」 상자(조회 조건 패널 밑 · 카드 위)와 「Space 조건」 카드.
// 쓰기 결과 · 섬 알림은 알림 칸(알림창 · Alarm)으로 보낸다.
import { useCallback, type ReactNode } from 'react'
import './space_status.css'
import { hrefFor } from '../../router/router.ts'
import { SidebarCard, SidebarPageBox } from '../../shell/slots.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { SpaceStatusScreen, type SpaceNotice } from './SpaceStatusScreen.tsx'

const SCREEN = 'space_status'
const FLOOR_PARAM = 'floor'
// 지금 화면 상자 · 카드 이름(app_pages/space_status.py SPACE_BOX_TITLE · SPACE_CARD_LABEL) · 알림 칸 제목.
const BOX_TITLE = 'Space 도면'
const CARD_LABEL = 'Space 조건'
const PAGE_TITLE = 'Space 현황'
const LEVELS = { info: 'info', success: 'info', warning: 'check', error: 'error' } as const

function firstFloor(): string | null {
  const word = new URLSearchParams(window.location.search).get(FLOOR_PARAM)
  return word && /^C\d-\d+F$/.test(word) ? word : null
}

function notify(notice: SpaceNotice): void {
  alertsStore.getState().ingest(
    [{ code: notice.code, kind: 'event', level: LEVELS[notice.kind], short: notice.text, full: notice.text }],
    { title: PAGE_TITLE, href: SCREEN },
  )
}

function placeControls(parts: { box: ReactNode; conditions: ReactNode }): ReactNode {
  return (
    <>
      <SidebarPageBox screen={SCREEN} name="space" title={BOX_TITLE} icon="map">
        <div className="capa-space-box st-widgets">{parts.box}</div>
      </SidebarPageBox>
      <SidebarCard screen={SCREEN} name="space" label={CARD_LABEL} icon="tune">
        <div className="capa-space-card st-widgets">{parts.conditions}</div>
      </SidebarCard>
    </>
  )
}

export default function SpaceStatus() {
  const onFloorChange = useCallback((floor: string | null) => {
    // 이 화면이 지금 탭일 때만 주소를 고친다(숨은 탭이 남의 주소를 고치지 않게). 다른 인자(layer · proc · target)는 둔다.
    const url = new URL(window.location.href)
    if (url.pathname !== hrefFor(SCREEN)) return
    if (floor) url.searchParams.set(FLOOR_PARAM, floor)
    else url.searchParams.delete(FLOOR_PARAM)
    window.history.replaceState(window.history.state, '', `${url.pathname}${url.search}${url.hash}`)
  }, [])
  return (
    <div className="st-widgets">
      <SpaceStatusScreen initialFloor={firstFloor()} onFloorChange={onFloorChange} onNotice={notify} placeControls={placeControls} />
    </div>
  )
}
