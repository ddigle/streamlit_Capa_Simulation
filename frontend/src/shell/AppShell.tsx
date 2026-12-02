// 바깥 틀 — 개발 로그인을 지나면 머리 띠 · 사이드바 · 탭 줄이 한 번 서고, 본문에는 열린 탭마다 ScreenHost
// 하나를 둔다(지금 탭만 보임 — 떠난 탭은 살려 둠). 주소는 지금 앱 주소 그대로: 탭을 고르면 pushState,
// 뒤로 · 앞으로는 그 주소의 탭을 다시 고른다(상한 거름 뒤). 껍데기 목록 · 상태 · 화면 값은 서버 창구에서 받는다.
import { useQueryClient } from '@tanstack/react-query'
import { lazy, useCallback, useEffect, useState, type ReactNode } from 'react'
import { useMe } from '../api/client.ts'
import { useManifest, useShellStatus } from '../api/queries.ts'
import type { AlertNote, Manifest } from '../api/types.ts'
import type { ScreenId } from '../router/links.gen.ts'
import { cleanSearch, HOME_SCREEN, parseLocation, screenOf, type Route } from '../router/router.ts'
import { alertsStore, useAlerts } from '../state/alerts.ts'
import { appStore, useApp } from '../state/app.ts'
import { conditionClaimed } from '../state/conditionClaims.ts'
import { writeScreenValue } from '../state/screenValues.ts'
import { headerLines } from './headerLines.ts'
import { shownConditions } from './shownConditions.ts'
import { createShellStore, useShell, type ShellStore, type TabKey } from '../state/shell.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import { AlarmPanel, AlertToasts } from './AlertCenter.tsx'
import { ConditionPopups, type ConditionSlug } from './ConditionPopups.tsx'
import { GuideDialog } from './GuideDialog.tsx'
import { HeaderBand } from './HeaderBand.tsx'
import { LoginGate } from './LoginGate.tsx'
import { fill, PageTabs, shortText } from './PageTabs.tsx'
import { Placeholder } from './Placeholder.tsx'
import { ScreenHost } from './ScreenHost.tsx'
import { Sidebar } from './Sidebar.tsx'
import { ModuleWindow, useModuleLabels } from '../screens/internal_modules/ModuleBox.tsx'
import { PENDING_SCREENS } from '../screens/pending/screens.ts'
import { CardSlotContext, PageBoxSlotContext, PageConditionSlotContext, useCardSlot } from './slots.tsx'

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
}
const NARROW = '(max-width: 767.98px)'

// 시나리오 관리 「설비 시나리오」 탭 값(지금 scenario_management_tabs.EQUIPMENT_SCENARIO_TAB — 서버 탭 목록 글 그대로).
const EQUIPMENT_TAB = ':material/account_tree: 설비 시나리오'

function tabOf(route: Route): TabKey {
  if (route.kind === 'screen') return route.screen
  if (route.kind === 'module') return route.address
  return HOME_SCREEN
}

function isScreen(key: TabKey): key is ScreenId {
  return !key.startsWith('mod-')
}

function pathOf(key: TabKey): string {
  return isScreen(key) ? screenOf(key).path : `/${key}`
}

function firstTab(): TabKey {
  return tabOf(parseLocation(window.location.pathname, window.location.search))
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
  const unread = useAlerts((state) => state.rows.filter((row) => !row.read).length)
  const [alarmOpen, setAlarmOpen] = useState(false)
  const [guide, setGuide] = useState<string | null>(null)
  const [condition, setCondition] = useState<ConditionSlug | null>(null)
  const [cardSlot, setCardSlot] = useCardSlot()
  const [pageBoxSlot, setPageBoxSlot] = useCardSlot()
  const [pageConditionSlot, setPageConditionSlot] = useCardSlot()
  // 사이드바 — auto 는 넓은 창 펼침 · 좁은 창 접힘(CSS 가 가른다). 좁은 창에서 화면을 고르면 서랍을 닫는다.
  const [sidebar, setSidebar] = useState<'auto' | 'open' | 'closed'>('auto')

  // 첫 상태 응답(최신 공식버전 + 리비전 프리셋)으로 이 탭의 리비전 · 조회기간을 세운다. 같은 답을 새 키에도
  // 심어 두어 다시 묻지 않는다. 공식버전이 없으면(「올라온 리비전 없음」) 리비전은 null 인 채 세운다 —
  // 화면은 그 장면(빈 상태 회색 줄 · SC-01)을 서버에서 받아 그린다.
  useEffect(() => {
    const data = status.data
    if (!data || resolved || !data.meta.period) return
    queryClient.setQueryData(['shell', 'status', data.meta.revision, data.meta.period], data)
    appStore.getState().resolve(data.meta.revision, data.meta.period)
  }, [status.data, resolved, queryClient])

  useEffect(() => {
    const notes = (status.data?.blocks['shell/alerts'] as { items: AlertNote[] } | undefined)?.items ?? []
    alertsStore.getState().ingest(notes, { title: '', href: '' })
  }, [status.data])

  // 탭 상한 — 열지 못한 화면을 알림 칸에 사건 알림 TAB-01(조치 필요)로 낸다. 화면 칸은 지금 탭(지금 탭 줄
  // flash('limit') — 알림창이 뜨고 Alarm 에 줄이 남는다, 2026-11-03 보드 D3).
  useEffect(() => {
    if (!refused) return
    const spec = manifest.texts.tab_limit
    const label = manifest.screens.find((screen) => screen.id === refused)?.tab_label ?? refused
    const full = fill(manifest.texts.tabs.limit, { label, max: manifest.max_tabs })
    const current = store.getState().active
    const here = manifest.screens.find((screen) => screen.id === current)
    alertsStore.getState().ingest(
      [{ code: spec.code, kind: 'event', level: spec.level, short: shortText(full, spec.short_limit), full }],
      { title: here?.tab_label ?? current, href: here ? here.href : current },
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
        { title: '', href: '' },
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

  const go = useCallback(
    (key: TabKey) => {
      const before = store.getState().active
      if (!store.getState().open(key)) return
      if (key !== before) window.history.pushState(null, '', pathOf(key))
      if (window.matchMedia(NARROW).matches) setSidebar('auto')
    },
    [store],
  )

  const close = useCallback(
    (key: TabKey) => {
      const before = store.getState().active
      store.getState().close(key)
      const after = store.getState().active
      if (after !== before) window.history.replaceState(null, '', pathOf(after))
    },
    [store],
  )

  const byId = new Map(manifest.screens.map((screen) => [screen.id, screen]))
  const moduleLabels = useModuleLabels()
  const decl = byId.get(active)
  const reads = decl ? decl.reads_scenario || decl.reads_period : false
  const conditions = shownConditions(
    screenConditions[active],
    status.data?.conditions,
    decl,
    revision,
    period,
    status.data?.equipment_row,
    screenCommon[active],
  )
  const views = tabs.map((key) => ({
    key,
    // 탭 이름은 「 (구현중)」 을 뗀 글 — 구현 중이라는 것은 곁 표지가 말한다(지금 탭 줄).
    label: byId.get(key)?.tab_label ?? moduleLabels.get(key) ?? key,
    // HOME 은 사이드바에는 아이콘이 없고 탭에는 집 아이콘이 선다(지금 탭 줄).
    icon: byId.get(key)?.icon ?? (key === manifest.home ? 'home' : null),
    pinned: pinned.includes(key),
    implementing: byId.get(key)?.implementing ?? false,
  }))
  const alarmTexts = manifest.texts.alarm

  return (
    <div className="capa-shell" data-testid="capa-shell" data-sidebar={sidebar === 'auto' ? undefined : sidebar}>
      <CardSlotContext.Provider value={cardSlot}>
        <PageBoxSlotContext.Provider value={pageBoxSlot}>
          <PageConditionSlotContext.Provider value={pageConditionSlot}>
          <Sidebar
            manifest={manifest}
            active={active}
            conditions={conditions}
            showConditions={reads || (decl?.has_condition_cards ?? false)}
            credits={status.data?.credits}
            onGo={go}
            setCardSlot={setCardSlot}
            setPageBoxSlot={setPageBoxSlot}
            setPageConditionSlot={setPageConditionSlot}
            onCollapse={() => setSidebar(window.matchMedia(NARROW).matches ? 'auto' : 'closed')}
            // 공정 칸 누름은 화면이 듣는다(공용 공정 판 — 산출 결과 · 기준 정보 · 공정 Capa 상세). 껍데기 팝업은 시나리오 · 조회기간
            // — 보이는 화면이 그 칸을 맡았으면(생산 계획의 신규 리비전 저장) 열지 않는다.
            onOpenCondition={(slug) => {
              // 설비 시나리오 칸 — 이 판의 설비 시나리오 불러오기 자리(시나리오 관리 「설비 시나리오」 탭)를 연다(가정 — 지금 앱의
              // 설비 시나리오 팝업 불러오기 · 저장 구획은 다음 판).
              if (slug === 'equipment' || slug === 'equipment_scenario') {
                writeScreenValue('scenario_management', 'tab', EQUIPMENT_TAB)
                go(tabOf(parseLocation('/scenario_management', '')))
                return
              }
              if (slug !== 'process' && !conditionClaimed(slug)) setCondition(slug)
            }}
          />
          <div className="capa-shell-main">
            <HeaderBand
              lines={headerLines(status.data?.header, decl?.equipment_scenario ? status.data?.equipment : null)}
              alarm={{
                label: alarmTexts.alarm ?? 'Alarm',
                aria: fill(alarmTexts.alarm_aria ?? '', { n: unread }),
                unread,
              }}
              theme={theme}
              // 가이드가 없는 화면(생산 진도 · 샘플 · 잠긴 Admin Area · 모듈)은 Guide 를 세우지 않는다(지금 page_guide).
              guide={decl?.has_guide ?? false}
              onGuide={() => setGuide(active)}
              onAlarm={() => setAlarmOpen((open) => !open)}
              onTheme={() => appStore.getState().setTheme(theme === 'dark' ? 'light' : 'dark')}
              onSidebar={() => setSidebar('open')}
            />
            <PageTabs
              tabs={views}
              active={active}
              texts={manifest.texts.tabs}
              onGo={go}
              onClose={close}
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
            </main>
          </div>
          <AlarmPanel
            open={alarmOpen}
            onClose={() => setAlarmOpen(false)}
            // 「그 화면으로」 — 줄의 화면 주소(href)를 지금 앱 주소 그대로 탭 길로 연다.
            onGo={(href) => {
              go(tabOf(parseLocation(`/${href}`, '')))
              setAlarmOpen(false)
            }}
            levels={manifest.texts.levels}
            texts={alarmTexts}
          />
          <AlertToasts levels={manifest.texts.levels} popups={manifest.popups} />
          <GuideDialog screen={guide} onClose={() => setGuide(null)} />
          </PageConditionSlotContext.Provider>
          <ConditionPopups open={condition} activeScreen={active} onClose={() => setCondition(null)} onGo={go} />
        </PageBoxSlotContext.Provider>
      </CardSlotContext.Provider>
    </div>
  )
}

export function AppShell(props: { store?: ShellStore }) {
  const [store] = useState(() => props.store ?? createShellStore(firstTab()))
  const me = useMe()
  const entered = useApp((state) => state.entered)
  const manifest = useManifest()
  if (!entered) return <LoginGate me={me.data} onEnter={() => appStore.getState().enter()} />
  if (!manifest.data) {
    return (
      <output className="capa-boot" data-grade={me.data?.grade}>
        {manifest.isError ? SHELL_TEXT.failed : SHELL_TEXT.loading}
      </output>
    )
  }
  return <Shell manifest={manifest.data} store={store} />
}
