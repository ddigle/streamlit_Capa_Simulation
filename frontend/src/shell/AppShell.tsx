// Purpose: 바깥 틀 — 개발 로그인(통합인증 꺼짐만)을 지나면 머리 띠 · 사이드바 · 탭 줄이 한 번 서고, 본문에는 열린 탭마다 ScreenHost 하나를 둔다(지금 탭만 보임 — 떠난 탭은 살려 둠).
// 세션 · 연결 띠(SessionBand)는 어느 장면에서나 맨 위에 선다.
// 주소는 지금 앱 주소 그대로: 탭을 고르면 pushState,
// 뒤로 · 앞으로는 그 주소의 탭을 다시 고른다(상한 거름 뒤). 껍데기 목록 · 상태 · 화면 값은 서버 창구에서 받는다.
import { useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useStore } from 'zustand'
import { useMe } from '../api/client.ts'
import { endPreviewOnTheme, useGradePreview } from '../state/gradePreview.ts'
import { useManifest, useShellStatus } from '../api/queries.ts'
import type { AlertNote, ConditionRow, Conditions, Manifest } from '../api/types.ts'
import type { ScreenId } from '../router/links.gen.ts'
import { cleanSearch, HOME_SCREEN, parseLocation, screenOf, type Route } from '../router/router.ts'
import { alertsStore, currentPage, notePage, unreadLevel, useAlerts, type AlarmPage } from '../state/alerts.ts'
import { appStore, useApp } from '../state/app.ts'
import { useChanges } from '../state/changes.ts'
import { noteExpiredSeen, setActiveTab, setWriteGate } from '../api/writeWatch.ts'
import { closeAsk, localEditsStore, mergeChanges, useLocalEdits } from '../state/localEdits.ts'
import { conditionClaimed } from '../state/conditionClaims.ts'
import { adoptEquipmentPair, forgetExpiredDrafts, noteRestart } from '../state/draftExpiry.ts'
import { gotoStore, gotoTarget, settleStep } from '../state/goto.ts'
import {
  FOLLOWERS,
  insideOf,
  markOf,
  missingOf,
  screenOrder,
  sharedProcessStore,
  singleApplied,
  useSharedProcess,
  type ScreenMark,
  type SharedProcessState,
} from '../state/sharedProcess.ts'
import { topicParticle } from '../text/particle.ts'
import { headerLines } from './headerLines.ts'
import { useLatestRecheck } from './latestRecheck.ts'
import { withEquipmentUnsaved } from './equipmentUnsaved.ts'
import { adoptPair, useEquipmentUnsaved } from '../api/equipmentScenario.ts'
import { PAIR_MOVED_EVENT, type PairMoved } from '../state/pairMove.ts'
import { shownConditions } from './shownConditions.ts'
import { createShellStore, limitPick, MAX_TABS, useShell, type ShellStore, type TabKey } from '../state/shell.ts'
import { announceLeaving, setTabGate } from './navigate.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import { AlarmPanel, AlertToasts } from './AlertCenter.tsx'
import { useAlarmKey } from './alarmKey.ts'
import { runCloseMany } from './closeMany.ts'
import { ConditionPopups, type ConditionSlug } from './ConditionPopups.tsx'
import { GuideDialog, GuideSettingsTrigger } from './GuideDialog.tsx'
import { openGuideWindow } from './guideWindow.ts'
import { AppSignal, IntroIsland } from './intro/IntroIsland.tsx'
import { HeaderBand } from './HeaderBand.tsx'
import { HomeProgress } from './HomeProgress.tsx'
import { ChangesChip, NoticeChip, ProcessChip, processChipOf } from './HeaderChips.tsx'
import { screenLabelOf } from '../state/processLabels.ts'
import { LoginGate } from './LoginGate.tsx'
import { fill, PageTabs, shortText, type CloseManyMode } from './PageTabs.tsx'
import { limitNotice } from './tabTexts.ts'
import { Placeholder } from './Placeholder.tsx'
import { QueueMark } from './QueueMark.tsx'
import { RunStatus } from './RunStatus.tsx'
import { ScreenHost } from './ScreenHost.tsx'
import { Sidebar } from './Sidebar.tsx'
import { useSidebarFold } from './sidebarFold.ts'
import { ModuleWindow, useModuleTabs, useModuleWip } from '../screens/internal_modules/ModuleBox.tsx'
import { missingModuleNote, ModuleWindows } from '../screens/internal_modules/ModuleWindows.tsx'
import { useModuleBox } from '../screens/internal_modules/api.ts'
import { PENDING_SCREENS } from '../screens/pending/screens.ts'
import { dropVillageBridge } from '../screens/community/bridge.ts'
import { COMMUNITY_ICON, COMMUNITY_LABEL, COMMUNITY_PATH, COMMUNITY_TAB } from '../screens/community/names.ts'
import { useCommunityStatus } from '../screens/community/status.ts'
import { CardSlotContext, PageBoxSlotContext, PageConditionSlotContext, useCardSlot } from './slots.tsx'
import { useScreenReading } from '../ui/stale.ts'
import { noticeWanted, startNoticePoll, useNotice } from '../state/notice.ts'
import { noteSignedOut, useBand } from '../api/sessionBand.ts'
import { AccountStop } from './AccountStop.tsx'
import { SessionBand } from './SessionBand.tsx'
import { refreshWanted, startSsoRefresh } from '../state/ssoRefresh.ts'
import { SESSION } from '../text/gen/session.ts'

// 옮긴 화면(화면 하나 = 폴더 하나 · 늦게 받음). 나머지는 자리 상자다. Space 현황은 화면 폴더가 편집기 섬(지금 editor.js 그대로)을 얹는다.
const SCREENS: Partial<Record<string, ReturnType<typeof lazy>>> = {
  static_capa: lazy(() => import('../screens/static_capa/index.tsx')),
  calculation_result: lazy(() => import('../screens/calculation_result/index.tsx')),
  home: lazy(() => import('../screens/home/index.tsx')),
  // 웨이브 A — VOC · 실행 관리 · 모듈 색인 · 자리 상자(원천 미연결 · 모듈 화면 자리 — D7).
  voc: lazy(() => import('../screens/voc/index.tsx')),
  execution_management: lazy(() => import('../screens/execution_management/index.tsx')),
  internal_modules: lazy(() => import('../screens/internal_modules/index.tsx')),
  ...Object.fromEntries(
    PENDING_SCREENS.map((id) => [id, lazy(() => import('../screens/pending/index.tsx').then((m) => ({ default: m.makePending(id) })))]),
  ),
  standard_target_capa: lazy(() => import('../screens/standard_target_capa/index.tsx')),
  process_capa_detail: lazy(() => import('../screens/process_capa_detail/index.tsx')),
  constraint_simulation: lazy(() => import('../screens/constraint_simulation/index.tsx')),
  required_shortening: lazy(() => import('../screens/required_shortening/index.tsx')),
  reference_data: lazy(() => import('../screens/reference_data/index.tsx')),
  load_conversion: lazy(() => import('../screens/load_conversion/index.tsx')),
  scenario_management: lazy(() => import('../screens/scenario_management/index.tsx')),
  available_equipment_status: lazy(() => import('../screens/available_equipment_status/index.tsx')),
  space_status: lazy(() => import('../screens/space_status/index.tsx')),
  admin_area: lazy(() => import('../screens/admin_area/index.tsx')),
  // 커뮤니티 — 껍데기 목록 밖 바깥 틀 전용 화면(주소 꼴 · 탭 이름 · 아이콘은 이 파일 아래 shellOnly).
  [COMMUNITY_TAB]: lazy(() => import('../screens/community/index.tsx')),
}
// 머리 띠 「VOC」 단추의 새 글 팝업(보드 MB-VOC 나) — 처음 누를 때 싣고 그 뒤로 붙어 있다(적던 글 초안 보관이 이어 돈다).
const VocPostDialog = lazy(() => import('../screens/voc/postDialog.tsx'))
// 첫 쓰기가 껍데기 상태 답을 기다리는 상한(ms) — 넘으면 그냥 보낸다.
const WRITE_GATE_MS = 10_000


export function tabOf(route: Route): TabKey {
  if (route.kind === 'screen') return route.screen
  if (route.kind === 'module' || route.kind === 'community') return route.address
  return HOME_SCREEN
}

/** 모듈 화면 탭(주소 낱말 mod-…). */
function isModuleTab(key: TabKey): boolean {
  return key.startsWith('mod-')
}

/** 코어 화면 탭(화면 표 links.gen.ts 의 id) — 모듈 화면 · 커뮤니티(껍데기 목록 밖)가 아니다. */
export function isScreen(key: TabKey): key is ScreenId {
  return !isModuleTab(key) && key !== COMMUNITY_TAB
}

export function pathOf(key: TabKey): string {
  if (key === COMMUNITY_TAB) return COMMUNITY_PATH
  return isScreen(key) ? screenOf(key).path : `/${key}`
}

/** 껍데기 목록 밖 바깥 틀 화면(커뮤니티)의 탭 이름 · 아이콘 — 서버 선언이 없어 바깥 틀이 쥔다(Guide · 구현중 표지 없음). */
export function shellOnly(key: TabKey): { label: string; icon: string } | null {
  return key === COMMUNITY_TAB ? { label: COMMUNITY_LABEL, icon: COMMUNITY_ICON } : null
}

/** 화면 하나의 알림 화면 칸(지금 alerts.note_page — 탭 이름 · 주소). 모듈 화면은 그 탭 이름(`moduleLabel`) · 주소. 첫 화면(HOME)의
 *  주소는 빈 글이다(지금 navigation.url_path — HOME 화면이 싣는 알림 줄 · Alarm 판의 「지금 화면」 과 같은 값이어야 HOME 에서 HOME
 *  줄의 「그 화면으로」 가 서지 않는다). */
export function alarmPage(manifest: Pick<Manifest, 'screens'>, key: string, moduleLabel?: string): AlarmPage {
  const screen = manifest.screens.find((item) => item.id === key)
  return screen ? { title: screen.tab_label ?? key, href: screen.default ? '' : screen.href } : { title: moduleLabel ?? key, href: key }
}

function firstTab(): TabKey {
  return tabOf(parseLocation(window.location.pathname, window.location.search))
}

type ProcessTabTexts = NonNullable<Manifest['texts']['process_tab']>

/** 화면 탭 깔때기 표지(지금 process_field.tab_mark · tab_title) — 따라가는 화면이고 지금 값이 그 화면에 걸리거나 그 화면에 없는
 *  공정이 있을 때만. 풍선 「공정 Mold · Underfill — 산출 결과 에서」 + 없는 공정이 있으면 둘째 줄 「PMC 는 이 화면에 없음」. */
export function tabProcOf(
  mark: ScreenMark | null,
  state: Pick<SharedProcessState, 'values' | 'origin' | 'labels'>,
  texts: ProcessTabTexts | undefined,
  labelOf?: (value: string) => string,
): { miss: boolean; title: string } | null {
  if (!mark || !mark.follows || !texts) return null
  if (mark.drawn && !mark.on && !mark.missing.length) return null
  // 글자는 그 탭 화면의 글자다(지금 tab_title — 머리 칩 · 판과 같은 _label_of). 주지 않으면 보낸 화면이 실은 글자.
  const label = labelOf ?? ((value: string) => state.labels[value] ?? value)
  const names = mark.inside.map(label).join(' · ') || `${state.values.length}개`
  let head = fill(texts.title, { names })
  if (state.origin) head = `${head} — ${fill(texts.from, { origin: state.origin })}`
  if (!mark.missing.length) return { miss: false, title: head }
  const absent = mark.missing.map(label)
  const line = fill(texts.absent, { names: absent.join(' · '), particle: topicParticle(absent.at(-1) ?? '') })
  return { miss: true, title: `${head}\n${line}` }
}

/** 하나 따라감 화면의 공정 칸 표지(지금 render_process_choice — 강조 · 「HOME 에서」 출처 · 없는 공정 아이콘). 서버는 공용 값을
 *  따라 연 것인지 모르므로 바깥 틀이 그 화면이 적어 둔 그린 선택지 · 지금 공정으로 단다. 여러 개 따라감 화면은 서버 줄 그대로. */
export function decorateProcessRow(
  conditions: Conditions | undefined,
  screenId: string,
  state: Pick<SharedProcessState, 'values' | 'origin' | 'drawn' | 'followed'>,
  fromText: string,
): Conditions | undefined {
  const follower = FOLLOWERS[screenId]
  if (!conditions || !follower || follower.mode !== 'single') return conditions
  const drawn = state.drawn[follower.name]
  if (!drawn) return conditions
  const on = singleApplied(state, follower.name, drawn.selected)
  const gone = insideOf(state.values, drawn.options).length ? [] : missingOf(state.values, drawn.options)
  const origin = on && state.origin && state.origin !== follower.name ? state.origin : ''
  const rows = conditions.rows.map((row): ConditionRow => {
    if (row.slug !== 'process') return row
    return {
      ...row,
      accent: on,
      status: origin ? { text: fill(fromText, { origin }) } : row.status,
      icon: gone.length ? 'filter_alt_off' : 'filter_alt',
    }
  })
  return { ...conditions, rows }
}

function Body(props: { manifest: Manifest; tabKey: string }): ReactNode {
  const decl = props.manifest.screens.find((screen) => screen.id === props.tabKey)
  const Screen = SCREENS[props.tabKey]
  if (Screen) return <Screen />
  if (!isScreen(props.tabKey)) return <ModuleWindow address={props.tabKey} />
  return <Placeholder screen={props.tabKey} title={decl?.title ?? props.tabKey} icon={decl?.icon ?? null} />
}

function Shell(props: { manifest: Manifest; store: ShellStore }) {
  const { manifest, store } = props
  const queryClient = useQueryClient()
  const tabs = useShell(store, (state) => state.tabs)
  const pinned = useShell(store, (state) => state.pinned)
  const active = useShell(store, (state) => state.active)
  const refused = useShell(store, (state) => state.refused)
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  const theme = useApp((state) => state.theme)
  const screenConditions = useApp((state) => state.screenConditions)
  const screenCommon = useApp((state) => state.screenCommon)
  const status = useShellStatus({ revision, period })
  // 공지 받기(장부 D2 — 지금 툴바 공지 물음): 통합인증이 켜진 서버면 열린 탭마다 곧바로 한 번 · 그 뒤 10초마다 `/capa/notice` 를 묻고
  // 판이 오른 공지를 알림 칸(GL-09) · 공지 칩에 싣는다(state/notice).
  const meData = useMe().data
  const polls = noticeWanted(meData)
  // 공지 물음의 401 은 세션 끝이다 — 세션 띠가 그 까닭 글로 선다(api/sessionBand).
  useEffect(() => (polls ? startNoticePoll({
            onEnded: (code, reason) => {
              if (code === 401) noteSignedOut(reason)
            },
          }) : undefined), [polls])
  const notice = useNotice()
  // 쓰는 동안 로그인 늘리기(장부 D1 — 지금 sso_refresh): 통합인증 켜짐이면 사람 입력 뒤 다음 차례에 POST /auth/sso/refresh.
  const refreshes = refreshWanted(meData)
  useEffect(() => (refreshes ? startSsoRefresh() : undefined), [refreshes])
  // 서버 변경에 브라우저만 아는 적용 전 편집(작은 편집표)을 더한 한 벌 — 칩 · 탭 점 · 떠나기가 함께 읽는다.
  const serverChanges = useChanges()
  const localEdits = useLocalEdits()
  const changes = useMemo(() => mergeChanges(serverChanges, localEdits), [serverChanges, localEdits])
  // 상한 알림이 닫을 후보를 고를 때 읽는 주황 점 · 탭 이름(그린 뒤 적어 둠 — 개편 shell-01).
  const tabMarks = useRef<Readonly<Record<string, string | undefined>>>({})
  const tabLabel = useRef<(key: string) => string>((key) => key)
  const shared = useSharedProcess((state) => state)
  useLatestRecheck(status.dataUpdatedAt, status.isFetching)
  const unread = useAlerts((state) => state.rows.filter((row) => !row.read).length)
  const badgeLevel = useAlerts((state) => unreadLevel(state.rows))
  const [alarmOpen, setAlarmOpen] = useState(false)
  // 「정본 아님」 표지가 연 Alarm 판의 찾을 줄(코드 · 누른 차례 — 지금 openAlarmAt).
  const [alarmFocus, setAlarmFocus] = useState<{ code: string; serial: number } | null>(null)
  // F8 — 어느 화면에서든 판을 열고 가장 새 줄에 초점(줄 초점 차례), F8 로 연 판은 Esc 면 F8 앞 자리로(개편 shell-15 · shell/alarmKey).
  const [alarmRow, setAlarmRow] = useState(0)
  const alarmClosed = useAlarmKey(
    alarmOpen,
    () => setAlarmOpen(true),
    () => setAlarmRow((serial) => serial + 1),
  )
  const [guide, setGuide] = useState<string | null>(null)
  // VOC 새 글 팝업 — 열림 · 처음 누름 뒤로 붙임(재료는 그때부터 받는다).
  const [vocOpen, setVocOpen] = useState(false)
  const [vocAsked, setVocAsked] = useState(false)
  const [condition, setCondition] = useState<ConditionSlug | null>(null)
  const [cardSlot, setCardSlot] = useCardSlot()
  const [pageBoxSlot, setPageBoxSlot] = useCardSlot()
  const [pageConditionSlot, setPageConditionSlot] = useCardSlot()
  // 사이드바 — auto 는 넓은 창 펼침 · 좁은 창 접힘(CSS 가 가른다). 좁은 창에서 화면을 고르면 서랍을 닫는다. 넓은 창에서 접은 것은
  // 이 브라우저가 기억해 다음에도 접힌 채로 연다(shell/sidebarFold — D3-Q6).
  const sidebarFold = useSidebarFold()
  const sidebar = sidebarFold.fold
  const settleSidebar = sidebarFold.settle

  // 서버 편집본 수명 몫(state/draftExpiry.ts) — 새로고침 뒤 서버가 이어 쓴 설비 쌍을 리비전을 세우기 전에 들고, 오래 고치지 않아
  // 서버가 버린 편집본 번호를 쥔 질의를 버린다(알림은 shell/alerts 의 GL-08).
  useEffect(() => {
    const drafts = status.data?.drafts
    adoptEquipmentPair(drafts)
    forgetExpiredDrafts(queryClient, drafts?.expired)
    noteExpiredSeen(drafts?.expired?.id)
  }, [status.data, queryClient])

  // 껍데기 알림 줄 · 서버 재시작(GL-07) — 이 탭이 앞서 받은 부트 표지와 다르면 그 알림을 함께 내고(지금 알림 칸 JS 의 boot 칸과 같은 뜻),
  // 서버가 비운 편집본 번호를 버려 열린 편집 표를 저장된 값으로 새로 연다(state/draftExpiry noteRestart — 알림 · 머리 · 표가 같은 말).
  // 리비전을 세우는 효과보다 앞에 둔다 — 재시작 뒤 새로고침한 첫 상태는 쥔 번호가 없어 알림만 낸다(수명 몫과 같은 판정).
  useEffect(() => {
    const notes = (status.data?.blocks['shell/alerts'] as { items: AlertNote[] } | undefined)?.items ?? []
    alertsStore.getState().ingest([...notes, ...noteRestart(queryClient, status.data?.boot)], currentPage())
  }, [status.data, queryClient])

  // 오래 둔 탭의 첫 쓰기 문(api/writeWatch) — 첫 손길이 다시 받는 껍데기 상태가 도는 동안 나간 쓰기는 그 답을 기다려, 그 답에 새로 실린
  // 버린 기록이 있으면 그 기록의 버린 편집본 번호(drafts)를 실은 쓰기를 망에 내지 않는다(서버 404 한 번 · 콘솔 오류 대신 — R3 틈).
  useEffect(
    () =>
      setWriteGate(async () => {
        const busy = () => queryClient.isFetching({ queryKey: ['shell', 'status'] }) > 0
        if (!busy()) return undefined
        const began = Date.now()
        while (busy() && Date.now() - began < WRITE_GATE_MS) await new Promise((done) => window.setTimeout(done, 30))
        const { revision: held, period: span } = appStore.getState()
        return queryClient.getQueryData<{ drafts?: { expired?: { id: string; drafts?: string[] } | null } }>(['shell', 'status', held, span])?.drafts?.expired ?? null
      }),
    [queryClient],
  )

  // 쓰기 · POST 읽기가 처리 못 한 오류 봉투를 받으면 그 요청을 보낸 화면 탭이 멈춤 판으로 바뀐다(api/writeWatch → state/screenFailures —
  // 지금 page_failure_card). 요청이 나갈 때의 지금 탭을 묻는 문.
  useEffect(() => setActiveTab(() => store.getState().active), [store])

  // 고른 설비 시나리오 쌍이 남의 저장 뒤 지금 공통 대장과 합쳐지지 않아 서버가 그 요청을 옮긴 쌍으로 읽었다(state/pairMove.ts —
  // 지금 앱 세션 이동 · SB-14). 이 탭의 쌍을 옮기고 쌍을 읽는 질의(미저장 표지 포함)를 다시 받으며 알림을 한 번 띄운다(버린
  // 설비 편집이 있었으면 그 말이 든다).
  useEffect(() => {
    const onMoved = (event: Event) => {
      const moved = (event as CustomEvent<PairMoved>).detail
      adoptPair(queryClient, { scenario: moved.scenario, revision: moved.revision })
      if (moved.note) alertsStore.getState().ingest([moved.note], currentPage())
    }
    window.addEventListener(PAIR_MOVED_EVENT, onMoved)
    return () => window.removeEventListener(PAIR_MOVED_EVENT, onMoved)
  }, [queryClient])

  // 첫 상태 응답(최신 공식버전 + 리비전 프리셋)으로 이 탭의 리비전 · 조회기간을 세운다. 같은 답을 새 키에도
  // 심어 두어 다시 묻지 않는다. 공식버전이 없으면(「올라온 리비전 없음」) 리비전은 null 인 채 세운다 —
  // 화면은 그 장면(빈 상태 회색 줄 · SC-01)을 서버에서 받아 그린다.
  useEffect(() => {
    const data = status.data
    if (!data || resolved || !data.meta.period) return
    queryClient.setQueryData(['shell', 'status', data.meta.revision, data.meta.period], data)
    appStore.getState().resolve(data.meta.revision, data.meta.period)
  }, [status.data, resolved, queryClient])

  // 탭 상한 — 열지 못한 화면을 알림 칸에 사건 알림 TAB-01(조치 필요)로 낸다. 화면 칸은 지금 탭(지금 탭 줄
  // flash('limit') — 알림창이 뜨고 Alarm 에 줄이 남는다, 2026-11-03 보드 D3). 글은 닫을 후보 하나를 짚는다 — 고정 · 지금 탭 · 주황 점
  // 탭을 뺀 가장 오래 안 본 탭, 모두 빠지면 지금 글 그대로(개편 shell-01 · tab-limit (가)). 후보가 바뀌면 짧은 글이 달라 「×2」 대신 새 칸.
  useEffect(() => {
    if (!refused) return
    const spec = manifest.texts.tab_limit
    const label = manifest.screens.find((screen) => screen.id === refused)?.tab_label ?? shellOnly(refused)?.label ?? refused
    const pick = limitPick(store.getState(), (key) => Boolean(tabMarks.current[key]))
    const full = limitNotice(manifest.texts.tabs, {
      label,
      max: manifest.max_tabs,
      pick: pick === null ? null : tabLabel.current(pick),
    })
    const current = store.getState().active
    const here = manifest.screens.find((screen) => screen.id === current)
    alertsStore.getState().ingest(
      [{ code: spec.code, kind: 'event', level: spec.level, short: shortText(full, spec.short_limit), full }],
      { title: tabLabel.current(current), href: here ? here.href : current },
    )
    store.getState().clearRefused()
  }, [refused, store, manifest])

  useEffect(() => {
    const { pathname, search, hash } = window.location
    const route = parseLocation(pathname, search)
    if (route.kind === 'unknown') {
      // 없는 화면 주소 — HOME 을 열고 사건 알림 한 번(지금 앱 missing_page — 같은 주소는 이 탭에서 한 번).
      const missing = manifest.texts.missing
      alertsStore.getState().ingest(
        [
          {
            code: missing.code,
            kind: 'event',
            level: missing.level,
            short: missing.short.replace('{path}', route.address),
            full: missing.full.replace('{path}', route.address),
            scope: `missing:${route.address}`,
          },
        ],
        currentPage(),
      )
    }
    const cleaned = route.kind === 'unknown' ? '/' : `${pathname}${cleanSearch(search)}${hash}`
    if (cleaned !== `${pathname}${search}${hash}`) window.history.replaceState(null, '', cleaned)
    const onPop = () => {
      const key = tabOf(parseLocation(window.location.pathname, window.location.search))
      if (!store.getState().open(key)) window.history.replaceState(null, '', pathOf(store.getState().active))
    }
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [store, manifest])

  // 화면 링크(HOME 칸 · 화면 안 링크)가 주소를 쌓기 전에 상한을 묻는 문(shell/navigate mayOpen) — 열린 탭이거나 자리가 있으면 참, 상한이면
  // 그 화면을 refused 로 적어 TAB-01 을 내고 거짓(지금 page_tabs 「상한 10 은 옮기기 전에 막는다」).
  useEffect(
    () =>
      setTabGate((key) => {
        const state = store.getState()
        if (state.tabs.includes(key) || state.tabs.length < MAX_TABS) return true
        return state.open(key)
      }),
    [store],
  )

  // 문서를 떠날 때의 브라우저 확인 창(지금 page_tabs <tabs-unload>) — 이 탭에 저장 · 적용하지 않은 것(가정 묶음 밖 변경 줄)이 있을
  // 때만 묻는다. 창의 글은 브라우저가 정한다. 탭을 옮길 때는 묻지 않는다(살려 두어 잃을 것이 없다 — UI-STA-02).
  const leave = changes?.leave ?? false
  useEffect(() => {
    if (!leave) return
    const onLeave = (event: BeforeUnloadEvent) => {
      event.preventDefault()
      event.returnValue = ''
    }
    window.addEventListener('beforeunload', onLeave)
    return () => window.removeEventListener('beforeunload', onLeave)
  }, [leave])

  // 「그 화면으로」 가 맡긴 안쪽 탭 — 그 화면이 보이면 이름이 맞는 탭 · 전환 단추를 바깥부터 한 칸씩 누른다(지금 settleTab). 누른
  // 칸이 그린 다음 칸을 찾도록 짧게 거듭 본다 · 시간을 넘기면 버린다.
  const pendingGoto = useStore(gotoStore, (state) => state.pending)
  useEffect(() => {
    if (!pendingGoto || pendingGoto.key !== active) return
    const timer = window.setInterval(() => {
      const root = document.querySelector(`[data-testid="capa-screen-${CSS.escape(pendingGoto.key)}"]`)
      const step = settleStep(root)
      if (step === 'done' || step === 'lost') window.clearInterval(timer)
    }, 120)
    return () => window.clearInterval(timer)
  }, [pendingGoto, active])

  // 화면을 떠나는 누름(탭 줄 고르기 · 사이드바 화면 링크 · 알림 칸 「그 화면으로」 · 조건 팝업의 화면 링크)은 옮기기 전에 떠나기 신호를 쏜다
  // (shell/navigate announceLeaving — 지금 leave.js, 머무는 누름 · 상한에 막힌 누름도 쏜다).
  const go = useCallback(
    (key: TabKey) => {
      announceLeaving()
      const before = store.getState().active
      if (!store.getState().open(key)) return
      if (key !== before) window.history.pushState(null, '', pathOf(key))
      settleSidebar()
    },
    [store, settleSidebar],
  )

  // 화면 탭 × — 그 화면에만 있는 적용 전 편집(작은 편집표)이 있으면 한 번 묻고(지금 탭 줄 leaveOk — UI-STA-02), 취소면 그대로
  // 둔다. 닫을 수 없는 탭(고정 · 마지막)은 묻지 않는다. 확인해 닫으면 그 편집 표지를 곧바로 걷는다(칩 · 탭 점 · 떠나기).
  const close = useCallback(
    (key: TabKey) => {
      const state = store.getState()
      if (!state.tabs.includes(key) || state.pinned.includes(key) || state.tabs.length <= 1) return
      // 지금 탭 닫기는 떠나는 누름 — 붙들기(떠나기 확인) 판정 전에 떠나기 신호(지금 page_tabs.js).
      if (key === state.active) announceLeaving()
      const ask = closeAsk(key, manifest.texts.tabs.leave)
      if (ask !== null && !window.confirm(ask)) return
      const before = state.active
      store.getState().close(key)
      if (ask !== null) localEditsStore.getState().set(key, null)
      const after = store.getState().active
      if (after !== before) window.history.replaceState(null, '', pathOf(after))
    },
    [store, manifest],
  )

  // 탭 메뉴 여럿 닫기(개편 shell-03 · close-many (가) — shell/closeMany.ts): 닫을 탭들에 적용 전 편집이 있으면 한 번만 묻고, 지금 탭이
  // 바뀌었으면 주소를 그 탭으로.
  const closeMany = useCallback(
    (target: TabKey, mode: CloseManyMode) => {
      const before = store.getState().active
      if (!runCloseMany(store, target, mode, manifest.texts.tabs.leave)) return
      const after = store.getState().active
      if (after !== before) window.history.replaceState(null, '', pathOf(after))
    },
    [store, manifest],
  )

  // 알림 줄 · 변경 칩 줄의 「그 화면으로」 — 그 화면을 탭 길로 열고(상한 거름), 줄이 든 안쪽 탭 · 대상을 맡긴다. 열지 못하면
  // (상한) 맡기지 않는다 — 뒤에 손으로 그 화면에 가도 탭을 누르지 않는다.
  const goWithTab = useCallback(
    (href: string, tab: string, target: unknown) => {
      const key = tabOf(parseLocation(`/${href}`, ''))
      gotoStore.getState().clear()
      go(key)
      if (store.getState().active === key) gotoStore.getState().start(key, tab, gotoTarget(target))
    },
    [go, store],
  )

  const byId = new Map(manifest.screens.map((screen) => [screen.id, screen]))
  const { labels: moduleLabels, icons: moduleIcons, titles: moduleTitles } = useModuleTabs()
  useEffect(() => {
    tabMarks.current = changes?.marks ?? {}
    tabLabel.current = (key) =>
      manifest.screens.find((screen) => screen.id === key)?.tab_label ?? moduleLabels.get(key) ?? shellOnly(key)?.label ?? key
  })
  const moduleWip = useModuleWip()
  const moduleBox = useModuleBox().data
  // 지금 보는 화면을 적는다 — 바깥 틀이 넣는 알림(쌍 옮김 · 껍데기 상태 · 사이드바 팝업 · 표 도구 막대 · 없는 화면)이 그 화면에 달려 Alarm
  // 화면 거르기에 남는다(지금 앱은 그 회차 화면에 단다). 화면 · 바깥 틀의 알림 효과보다 먼저 적히게 레이아웃 효과로 둔다.
  const shownTitle = alarmPage(manifest, active, moduleLabels.get(active) ?? shellOnly(active)?.label).title
  const shownHref = alarmPage(manifest, active).href
  useLayoutEffect(() => notePage({ title: shownTitle, href: shownHref }), [shownTitle, shownHref])

  // 켜진 모듈 화면이 아닌 모듈 주소(꺼짐 · 실패 · 모르는 화면)로 연 탭 — 지금 앱처럼 HOME 을 열고 사건 알림 한 번(missing_page:
  // 꺼지거나 실패한 모듈은 그 이름 · 담당, 아니면 「없는 화면 주소」). 모듈 창을 띄우지 않는다.
  useEffect(() => {
    if (!moduleBox) return
    const live = new Set((moduleBox.box?.pages ?? []).map((page) => page.href))
    for (const key of tabs) {
      if (!isModuleTab(key) || live.has(key)) continue
      const route = parseLocation(`/${key}`, '')
      const moduleId = route.kind === 'module' ? route.moduleId : null
      const wasActive = store.getState().active === key
      // 그 탭을 보던 회차면 HOME 을 여는 회차의 알림이다(지금 missing_page — HOME 회차가 담는다).
      const page = wasActive ? alarmPage(manifest, manifest.home) : currentPage()
      alertsStore.getState().ingest([missingModuleNote(key, moduleId, moduleBox.off, manifest.texts.missing)], page)
      if (wasActive) store.getState().open(manifest.home)
      store.getState().close(key)
      if (wasActive) window.history.replaceState(null, '', pathOf(store.getState().active))
    }
  }, [moduleBox, tabs, store, manifest])

  // 커뮤니티가 꺼졌거나 없는 서버(상태 창구가 켜짐이 아님)에서 연 커뮤니티 탭 — 모듈 주소와 같이 HOME 을 열고 「없는 화면 주소」 사건 알림
  // 한 번(FL-02 — 새 글 없음). 상태 창구가 답하지 못한 것(질의 오류)은 꺼짐이 아니라 탭을 둔다. 커뮤니티 탭이 닫히면 게임 다리
  // (window.capaVillage)를 걷는다.
  const communityOn = useCommunityStatus()
  const communityOff = communityOn.isSuccess && communityOn.data === null
  useEffect(() => {
    if (!tabs.includes(COMMUNITY_TAB)) {
      dropVillageBridge(window)
      return
    }
    if (!communityOff) return
    const wasActive = store.getState().active === COMMUNITY_TAB
    const page = wasActive ? alarmPage(manifest, manifest.home) : currentPage()
    alertsStore.getState().ingest([missingModuleNote(COMMUNITY_TAB, null, {}, manifest.texts.missing)], page)
    if (wasActive) store.getState().open(manifest.home)
    store.getState().close(COMMUNITY_TAB)
    if (wasActive) window.history.replaceState(null, '', pathOf(store.getState().active))
  }, [communityOff, tabs, store, manifest])
  const decl = byId.get(active)
  const vocDecl = byId.get('voc')
  const vocShown = Boolean(vocDecl && !(manifest.hide_unfinished && vocDecl.unfinished))
  // 지금 화면이 다시 읽는 중인가 — 사이드바 화면 줄을 남기고 · 흐린다(ui/stale.ts 「다시 읽는 중」).
  const reading = useScreenReading(active)
  // 숨긴 구현 중 화면을 주소 · 탭 · 알림으로 연 회차는 화면 파일이 돌지 않는 멈춤이라 사이드바 조회 조건 구역이 서지 않는다
  // (지금 test_an_unfinished_screen_opened_by_address_stops_like_the_admin_area — 서버 창구도 403).
  const stopped = Boolean(manifest.hide_unfinished && decl?.unfinished)
  const reads = decl && !stopped ? decl.reads_scenario || decl.reads_period : false
  // 새 리비전 · 조회기간의 상태를 받는 동안(앞 상태를 둔 자리 — keepPreviousData)은 앞 상태의 리비전 · 조회기간으로 화면 줄을 고른다 —
  // 지금 앱처럼 앞 회차 「✓ 적용 · …」 이 새 회차가 그 칸을 다시 적을 때까지 그 자리에 남는다(그 사이 앞 조회기간 「선택 · …」 이 비치지 않게).
  // 화면이 알린 줄이 그 사이 앞 조회기간과 어긋나 껍데기 줄로 떨어져도(생산 계획 — 두 앱 잼 earlyscene) 계산 앞 표지(period_early)는 앞 상태의
  // 것(앞 조회기간 · 앞 리비전과 한 벌)을 그대로 쓴다.
  const previous = status.isPlaceholderData ? status.data?.meta : undefined
  // 「Stop」 을 누른 때의 리비전 · 조회기간 그대로면 사이드바는 화면에 남은 앞 결과의 줄(개편 progress-stop ⑥).
  const stoppedAt = useApp((state) => state.stopped[active])
  const stoppedHere = Boolean(
    stoppedAt &&
      stoppedAt.revision === revision &&
      (stoppedAt.period === null || period === null
        ? stoppedAt.period === period
        : stoppedAt.period[0] === period[0] && stoppedAt.period[1] === period[1]),
  )
  const shown = shownConditions(
    screenConditions[active],
    status.data?.conditions,
    decl,
    previous ? previous.revision : revision,
    previous?.period ?? period,
    status.data?.equipment_row,
    screenCommon[active],
    reading,
    status.data?.period_early?.[active],
    stoppedHere,
  )
  // 설비 편집 미저장 표지 — 설비 시나리오 줄 배지 「미저장 변경」 · 머리 띠 꼬리(지금 render_equipment_scenario_row).
  const equipmentPair = useApp((state) => state.equipment)
  const unsaved = useEquipmentUnsaved(equipmentPair, Boolean(decl?.equipment_scenario))
  const {
    conditions: rawConditions,
    suffix: equipmentSuffix,
    locked: equipmentLocked,
  } = withEquipmentUnsaved(shown, status.data?.equipment ?? null, unsaved.data)
  const fromText = manifest.texts.process_tab?.from ?? '{origin} 에서'
  const conditions = decorateProcessRow(rawConditions, active, shared, fromText)
  // 머리 칩 · 판 · 탭 풍선의 공정 글자 — 그 화면 글자(공용 표시명 프로필 · Space 는 원본 — state/processLabels).
  const profile = status.data?.process_labels
  const tabProc = (key: string) => tabProcOf(markOf(shared, key), shared, manifest.texts.process_tab, screenLabelOf(key, shared, profile))
  const views = tabs.map((key) => ({
    key,
    // 탭 이름은 「 (구현중)」 을 뗀 글 — 구현 중이라는 것은 곁 표지가 말한다(지금 탭 줄).
    label: byId.get(key)?.tab_label ?? moduleLabels.get(key) ?? shellOnly(key)?.label ?? key,
    // HOME 은 사이드바에는 아이콘이 없고 탭에는 집 아이콘이 선다(지금 탭 줄). 모듈 화면은 그 선언 아이콘(지금 tab_icon).
    icon: byId.get(key)?.icon ?? moduleIcons.get(key) ?? shellOnly(key)?.icon ?? (key === manifest.home ? 'home' : null),
    pinned: pinned.includes(key),
    // 모듈 화면 탭도 성숙도 L0 · L1 이면 「구현중」 표지(지금 page_tabs — 모듈 상자 답의 implementing · wip_title).
    implementing: byId.get(key)?.implementing ?? moduleWip.has(key),
    wipTitle: byId.get(key)?.wip_title ?? moduleWip.get(key),
    title: byId.get(key)?.title ?? moduleTitles.get(key) ?? shellOnly(key)?.label,
    dirty: changes?.marks[key],
    proc: tabProc(key),
  }))
  const alarmTexts = manifest.texts.alarm
  const here = decl?.href ?? active
  // 머리 공정 칩 — 이 화면에 대한 값은 그 화면이 적어 둔 그린 선택지로 정한다(지금 header_chip · processChipOf).
  const activeMark = markOf(shared, active)
  const processChip = processChipOf({
    ordered: screenOrder(shared.values, activeMark),
    labelOf: screenLabelOf(active, shared, profile),
    origin: shared.origin,
    on: activeMark?.on ?? false,
    follows: activeMark?.follows ?? false,
    missing: activeMark?.missing ?? [],
    rest: alarmTexts.process_rest ?? '{first} 외 {n}개',
  })

  return (
    <div className="capa-shell" data-testid="capa-shell" data-sidebar={sidebar === 'auto' ? undefined : sidebar}>
      <CardSlotContext.Provider value={cardSlot}>
        <PageBoxSlotContext.Provider value={pageBoxSlot}>
          <PageConditionSlotContext.Provider value={pageConditionSlot}>
          <Sidebar
            manifest={manifest}
            active={active}
            conditions={conditions}
            showConditions={reads || (!stopped && (decl?.has_condition_cards ?? false))}
            credits={status.data?.credits}
            creditsSso={status.data?.credits_sso}
            onGo={go}
            setCardSlot={setCardSlot}
            setPageBoxSlot={setPageBoxSlot}
            setPageConditionSlot={setPageConditionSlot}
            onCollapse={sidebarFold.collapse}
            // 공정 칸 누름은 화면이 듣는다(공용 공정 판 — 산출 결과 · 기준 정보 · 공정 Capa 상세). 껍데기 팝업은 시나리오 · 조회기간
            // — 보이는 화면이 그 칸을 맡았으면(생산 계획의 신규 리비전 저장) 열지 않는다.
            onOpenCondition={(slug) => {
              // 설비 시나리오 칸 — 사이드바 설비 시나리오 팝업(불러오기 · 저장). 잠근 꼴(값 칸 끝 「(고정)」)은 열지 않는다.
              if (slug === 'equipment' || slug === 'equipment_scenario') {
                if (!equipmentLocked(conditions)) setCondition('equipment')
                return
              }
              // 공정 칸 · Space 목표 확보율 칸은 화면이 듣는다(그 화면 판 · 팝업).
              if (slug === 'process' || slug === 'space_target') return
              if (!conditionClaimed(slug)) setCondition(slug)
            }}
          />
          <div className="capa-shell-main">
            <HeaderBand
              lines={headerLines(status.data?.header, decl?.equipment_scenario ? equipmentSuffix : null)}
              alarm={{
                label: alarmTexts.alarm ?? 'Alarm',
                aria: fill(alarmTexts.alarm_aria ?? '', { n: unread }),
                // 지금 Alarm 단추 브라우저 풍선(alert_center.js button.title — alarm_title).
                title: alarmTexts.alarm_title,
                unread,
                level: badgeLevel,
              }}
              runStatus={
                <>
                  {/* 무거운 계산 줄 차례(보드 7 (가)) — 받기가 길어지는 동안 줄에 섰으면 「줄 n번째」. */}
                  <QueueMark active={active} />
                  {/* HOME 계산 단계 막대(개편 progress-stop) — 선 동안 회차 표지는 서지 않는다. */}
                  <HomeProgress active={active} />
                  <RunStatus active={active} />
                </>
              }
              processChip={<ProcessChip chip={processChip} texts={alarmTexts} onClear={() => sharedProcessStore.getState().clear()} />}
              changesChip={
                <ChangesChip
                  items={changes?.items ?? []}
                  groups={manifest.texts.change_groups ?? []}
                  texts={alarmTexts}
                  here={here}
                  onGo={(href, tab) => goWithTab(href, tab, null)}
                />
              }
              noticeChip={<NoticeChip notice={notice} texts={{ ...SESSION.notice, close: alarmTexts.close }} />}
              changes={(changes?.items.length ?? 0) > 0}
              canon={status.data?.canon ? { label: alarmTexts.canon ?? '', title: alarmTexts.canon_title ?? '' } : null}
              onCanon={() => {
                // 지금 openAlarmAt — 거르기 없이 판을 열고(열려 있으면 그대로) 그 코드의 가장 새 줄로 굴려 잠깐 빛낸다.
                const code = status.data?.canon
                if (!code) return
                setAlarmFocus((held) => ({ code, serial: (held?.serial ?? 0) + 1 }))
                setAlarmOpen(true)
              }}
              theme={theme}
              // VOC 화면이 있는 앱이면(숨긴 구현 중 화면은 아님) 어느 화면에서나 「VOC」 — 누르면 새 글 팝업(보드 MB-VOC 나).
              voc={vocShown}
              onVoc={() => {
                setVocAsked(true)
                setVocOpen(true)
              }}
              // 가이드가 없는 화면(생산 진도 · 샘플 · 잠긴 Admin Area · 모듈)은 Guide 를 세우지 않는다(지금 page_guide).
              guide={decl?.has_guide ?? false}
              // 따라하기 가이드가 있는 화면이면 옆 창을 연다 — 열지 못하면(가이드 없음 · 팝업 막힘) 대화상자(지금 page_guide).
              onGuide={() => {
                if (!openGuideWindow(decl?.howto_href, manifest.howto)) setGuide(active)
              }}
              onAlarm={() => setAlarmOpen((open) => !open)}
              onTheme={() => {
                // 지금 테마 단추는 떠나는 누름이다(떠나기 신호 — 지금 leave.js).
                announceLeaving()
                // 지금 앱 테마 단추는 새로고침이라 「이 등급으로 보기」 가 함께 끝난다(C20 (가)).
                endPreviewOnTheme(queryClient)
                appStore.getState().setTheme(theme === 'dark' ? 'light' : 'dark')
              }}
              onSidebar={sidebarFold.expand}
            />
            <PageTabs
              tabs={views}
              active={active}
              texts={manifest.texts.tabs}
              onGo={go}
              onClose={close}
              onCloseMany={closeMany}
              onPin={(key) => store.getState().togglePin(key)}
              onMove={(key, index) => store.getState().move(key, index)}
            />
            <main className="capa-shell-body">
              {status.isError ? (
                <div className="capa-data-error" role="alert">
                  {SHELL_TEXT.failed}
                </div>
              ) : null}
              {views.map((view) => (
                <ScreenHost key={view.key} tabKey={view.key} label={view.label} active={view.key === active}>
                  <Body manifest={manifest} tabKey={view.key} />
                </ScreenHost>
              ))}
              {/* 모듈 화면 창(R1) — 탭 칸 위에 겹쳐 모듈마다 하나. 창 안에서 옮겨 간 모듈 화면은 그 탭을 연다. */}
              <ModuleWindows tabs={tabs} active={active} theme={theme} onFollow={go} />
            </main>
          </div>
          <AlarmPanel
            open={alarmOpen}
            onClose={(refocus, escape) => {
              setAlarmOpen(false)
              // 「×」 · Esc · 판 끝 Tab 은 Alarm 단추로 초점을 돌린다(지금 closePanel(C, true)) — F8 로 연 판의 Esc 만 F8 앞 자리로.
              alarmClosed(refocus, escape ?? false)
            }}
            // 「그 화면으로」 — 줄의 화면 주소(href)를 지금 앱 주소 그대로 탭 길로 열고, 줄이 든 안쪽 탭 · 대상까지 잇는다(대상은
            // 길 끝에서 그 화면 값 칸 goto_target 에 — 받는 화면이 한 번 쓰고 비운다, 지금 alert_center `_on_goto`).
            onGo={(href, row) => {
              goWithTab(href, row?.tab ?? '', row?.target ?? null)
              setAlarmOpen(false)
            }}
            levels={manifest.texts.levels}
            texts={alarmTexts}
            // 지금 보는 화면 주소(지금 alerts.note_page 의 href — HOME 은 빈 글).
            here={decl?.default ? '' : here}
            focus={alarmFocus}
            rowFocus={alarmRow}
          />
          <AlertToasts levels={manifest.texts.levels} popups={manifest.popups} />
          <GuideDialog screen={guide} onClose={() => setGuide(null)} />
          {vocAsked && vocShown ? (
            <Suspense fallback={null}>
              <VocPostDialog open={vocOpen} onClose={() => setVocOpen(false)} />
            </Suspense>
          ) : null}
          {/* 따라하기 창의 「설정 사전」 이 앱 창에서 누르는 숨은 단추(지금 page_guide.TRIGGER_SELECTOR) — md 대화상자를 연다. */}
          {decl?.has_guide ? <GuideSettingsTrigger onOpen={() => setGuide(active)} /> : null}
          </PageConditionSlotContext.Provider>
          <ConditionPopups open={condition} activeScreen={active} onClose={() => setCondition(null)} onGo={go} />
        </PageBoxSlotContext.Provider>
      </CardSlotContext.Provider>
    </div>
  )
}

/** 바깥 틀 + 세션 · 연결 띠(shell/SessionBand — 개발 로그인 · 처음 받기 · 껍데기 어느 장면에서나 맨 위에 선다). 계정이 바뀌면(서버 409
 *  account_changed) 바깥 틀 대신 계정 바뀜 멈춤 판 하나만 선다 — 지금 앱 sso_identity 계정 바뀜 멈춤(그 세션의 화면을 모두 멈춤). */
export function AppShell(props: { store?: ShellStore }) {
  const band = useBand()
  if (band.kind === 'account') return <AccountStop stop={band.stop} />
  return (
    <>
      <ShellGate store={props.store} />
      <SessionBand />
    </>
  )
}

function ShellGate(props: { store?: ShellStore | undefined }) {
  const [store] = useState(() => props.store ?? createShellStore(firstTab()))
  const me = useMe()
  const entered = useApp((state) => state.entered)
  const manifest = useManifest()
  // 「이 등급으로 보기」 를 켜고 끄면 바깥 틀을 새로 세운다 — 화면마다 쥔 등급 재료(편집본 여닫이 · 잠금)를 보는 등급으로 다시
  // 받는다(지금 앱의 앱 전체 회차). 탭 · 화면 값 · 서버 편집본은 그대로다.
  const preview = useGradePreview()
  // 개발 로그인은 통합인증이 꺼진 시험 빌드의 들어가는 자리다 — 켜진 서버는 문지기가 이미 신원을 봤으므로 곧바로 들어간다(장부 D1).
  // 「나」 를 받기 전에는 어느 쪽인지 몰라 처음 받기 글만 둔다(켜진 서버에서 개발 로그인 카드가 비치지 않게). 「나」 를 받지 못하면
  // (세션 끝 401 등) 같은 자리에 실패 글 — 까닭은 세션 띠가 말한다.
  if (!entered && me.data?.sso !== 'on') {
    if (!me.data) {
      return (
        <output className="capa-boot" data-testid="capa-boot">
          {me.isError ? SHELL_TEXT.failed : SHELL_TEXT.loading}
        </output>
      )
    }
    return <LoginGate me={me.data} onEnter={() => appStore.getState().enter()} />
  }
  // 입장 화면 섬 — 들어간 첫 그림부터 덮개를 걸고, 첫 화면 창구 받기가 끝나면(앱 뿌리 표지) 단추를 켠다.
  const intro = (
    <>
      <AppSignal ready={Boolean(manifest.data)} />
      <IntroIsland />
    </>
  )
  if (!manifest.data) {
    return (
      <>
        {intro}
        <output className="capa-boot" data-grade={me.data?.grade}>
          {manifest.isError ? SHELL_TEXT.failed : SHELL_TEXT.loading}
        </output>
      </>
    )
  }
  return (
    <>
      {intro}
      <Shell key={preview ?? 'real'} manifest={manifest.data} store={store} />
    </>
  )
}
