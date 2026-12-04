// Purpose: Space 현황 화면 입구(늦게 받는 조각) — 주소의 `?floor=` 로 처음 층을 열고, 층을 바꾸면 주소 낱말 `floor` 만 고친다.
// 조건 칸은 지금 앱 자리 그대로 사이드바에 꽂는다 — 「Space 도면」 상자(조회 조건 패널 밑 · 카드 위)와 「Space 조건」 카드.
// 쓰기 결과 · 섬 알림은 알림 칸(알림창 · Alarm)으로 보낸다. 필요 단축 일정 「도면에서 보기」 주소(?layer=short&floor=&proc=&target=)는
// 처음 열 때와 주소가 바뀔 때(popstate) 읽어 화면에 넘기고, 화면이 받으면 그 인자를 걷는다(층 낱말만 남김).
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import './space_status.css'
import { hrefFor } from '../../router/router.ts'
import { shortText } from '../../shell/PageTabs.tsx'
import { SidebarCard, SidebarPageBox } from '../../shell/slots.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { SpaceStatusScreen, type LayerLink, type SpaceNotice } from './SpaceStatusScreen.tsx'

const SCREEN = 'space_status'
const FLOOR_PARAM = 'floor'
// 지금 화면 상자 · 카드 이름(app_pages/space_status.py SPACE_BOX_TITLE · SPACE_CARD_LABEL) · 알림 칸 제목.
const BOX_TITLE = 'Space 도면'
const CARD_LABEL = 'Space 조건'
const PAGE_TITLE = 'Space 현황'
const LEVELS = { info: 'info', success: 'info', warning: 'check', error: 'error' } as const
// 알림창 짧은 글 길이(지금 alerts.SHORT_LIMIT) — 까닭 · 「묶음으로 맞춤」 이 앞에 오도록 서버가 글을 짓는다(UI-NTF-06).
const SHORT_LIMIT = 60

const LINK_PARAMS = ['layer', 'proc', 'target'] as const

function firstFloor(): string | null {
  const word = new URLSearchParams(window.location.search).get(FLOOR_PARAM)
  return word && /^C\d-\d+F$/.test(word) ? word : null
}

/** 주소의 「도면에서 보기」 인자 — 이 화면 주소이고 layer=short 일 때만. 목표는 비율(1.1) · %(110) 모두 받는다(범위 밖은 버림). */
function readLink(nonce: number): LayerLink | null {
  if (window.location.pathname !== hrefFor(SCREEN)) return null
  const params = new URLSearchParams(window.location.search)
  if (params.get('layer') !== 'short') return null
  const raw = Number(params.get('target') ?? '')
  const ratio = Number.isFinite(raw) && raw > 0 ? (raw > 5 ? raw / 100 : raw) : null
  const target = ratio !== null && ratio >= 0.5 && ratio <= 3 ? Math.round(ratio * 10000) / 10000 : null
  const process = (params.get('proc') ?? '').trim()
  return { nonce, floor: firstFloor(), process: process || null, target }
}

function openScreen(path: string, params: Record<string, string>): void {
  const query = new URLSearchParams(params).toString()
  window.history.pushState(null, '', query ? `${path}?${query}` : path)
  window.dispatchEvent(new PopStateEvent('popstate'))
}

function notify(notice: SpaceNotice): void {
  alertsStore.getState().ingest(
    [
      {
        ...(notice.id ? { id: notice.id } : {}),
        code: notice.code,
        kind: 'event',
        level: LEVELS[notice.kind],
        short: notice.short ?? shortText(notice.text, SHORT_LIMIT),
        full: notice.text,
      },
    ],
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
  const [link, setLink] = useState<LayerLink | null>(() => readLink(1))
  const nonce = useRef(1)
  const mounted = useRef(false)
  useEffect(() => {
    const onPop = () => {
      const next = readLink(nonce.current + 1)
      if (!next) return
      nonce.current += 1
      setLink(next)
    }
    // 살려 둔 탭은 숨은 동안 효과가 걷혀(<Activity>) 그 사이 온 주소를 듣지 못한다 — 다시 보일 때 지금 주소를 한 번 읽는다.
    // 받은 인자는 걷으므로 같은 도착을 두 번 받지 않는다(처음 연 회차는 위 첫 값이 이미 읽었다).
    if (mounted.current) onPop()
    mounted.current = true
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])
  const onLinkTaken = useCallback((floor: string | null) => {
    const url = new URL(window.location.href)
    if (url.pathname !== hrefFor(SCREEN)) return
    for (const name of LINK_PARAMS) url.searchParams.delete(name)
    if (floor) url.searchParams.set(FLOOR_PARAM, floor)
    else url.searchParams.delete(FLOOR_PARAM)
    window.history.replaceState(window.history.state, '', `${url.pathname}${url.search}${url.hash}`)
  }, [])
  const onFloorChange = useCallback((floor: string | null) => {
    // 이 화면이 지금 탭일 때만 주소를 고친다(숨은 탭이 남의 주소를 고치지 않게). 다른 인자(layer · proc · target)는 둔다.
    const url = new URL(window.location.href)
    if (url.pathname !== hrefFor(SCREEN)) return
    // 아직 받지 않은 「도면에서 보기」 주소는 두지 않고 그대로 둔다 — 그 층 낱말은 도착이 정한다.
    if (url.searchParams.get('layer') === 'short') return
    if (floor) url.searchParams.set(FLOOR_PARAM, floor)
    else url.searchParams.delete(FLOOR_PARAM)
    window.history.replaceState(window.history.state, '', `${url.pathname}${url.search}${url.hash}`)
  }, [])
  return (
    <div className="st-widgets">
      <SpaceStatusScreen
        initialFloor={firstFloor()}
        onFloorChange={onFloorChange}
        onNotice={notify}
        placeControls={placeControls}
        link={link}
        onLinkTaken={onLinkTaken}
        onOpenScreen={openScreen}
      />
    </div>
  )
}
