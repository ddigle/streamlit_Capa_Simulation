// Purpose: 가용설비 현황 — 지금 app_pages/available_equipment_status.py 의 바깥 탭 셋(설비 마스터 · Summary · Preference)과 Summary 안쪽 탭 둘(Main · Static 대비 일정).
// 사이드바에는 「가용설비 설정」 상자(Cut-off 팝업)와 Summary 를 볼 때 「설비 조회 조건」 카드를 꽂는다.
// 그리는 값은 모두 서버 덩이이고 화면 값 묶음은 보는 탭 몫만 묻는다(/views/available-equipment?tab= — 지금 화면처럼 설비 마스터
// 회차에 Summary 셈 없음, AE15 (가)). 고른 탭 · 조건은 화면 값 칸이라 탭을 다녀와도 남는다. 한 번 연 탭은 숨겨도 살려 둔다
// (<Activity hidden> — 편집 표 · 그림 상태가 남고, 탭 몫 질의는 마지막 답을 들고 있다가 다시 보일 때 낡았으면 다시 묻는다). 상태
// 알림은 지금 화면처럼 그 탭이 낸 차례를 껍데기 알림창 · Alarm 에 넘긴다. 저장 안 한 편집이 있는 탭은 이름 옆에 점.
import { useQueryClient } from '@tanstack/react-query'
import { Activity, useCallback, useEffect, useMemo, useState } from 'react'
import { ApiError } from '../../api/client.ts'
import { noteEquipmentEdits } from '../../api/equipmentScenario.ts'
import type { Source } from '../../api/queries.ts'
import type { ConditionRow } from '../../api/types.ts'
import { useDocumentTheme } from '../../charts/theme.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore, useApp } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { sharedProcessStore, useSharedProcess } from '../../state/sharedProcess.ts'
import '../calculation_result/calc.css'
import { ProcessPicker, type PickerTexts } from '../calculation_result/ProcessPicker.tsx'
import {
  block,
  bundleTab,
  GAP_EMPTY,
  gapSearch,
  SCREEN,
  useEquipmentView,
  useGapView,
  type CutoffPayload,
  type ExploreQuery,
  type GapPicks,
  type ViewData,
} from './api.ts'
import { ScreenTabs, SettingsBox } from './controls.tsx'
import { CutoffDialog } from './CutoffDialog.tsx'
import { FirstData, IMPORT_ASK, type FirstDataBlock } from './FirstData.tsx'
import { GapConditions, GapMain } from './Gap.tsx'
import { GapProcessPicker, useFollowGap, useGapProcessRow, type GapProcessRow } from './GapProcess.tsx'
import { useMainAsk, useMainView } from './MainUnits.tsx'
import { Master } from './Master.tsx'
import { Preference } from './Preference.tsx'
import { screenNotes } from './screenNotes.ts'
import { noUnitsOf, SummaryConditions, SummaryMain } from './Summary.tsx'
import { Unreadable, type UnreadableBlock } from './Unreadable.tsx'
import { SUMMARY_TABS, TABS, TEXT, TITLE, type SummaryTabId, type TabId } from './text.ts'
import './equipment.css'

const EMPTY_EXPLORE: ExploreQuery = { start: null, end: null, processes: [], filters: {} }

/** 몫 답 가운데 가장 늦게 받은 것(답이 없으면 undefined). */
function latestAnswer(views: readonly { data?: ViewData | undefined; dataUpdatedAt: number }[]): ViewData | undefined {
  let latest: { data?: ViewData | undefined; dataUpdatedAt: number } | undefined
  for (const item of views) {
    if (item.data !== undefined && (latest === undefined || item.dataUpdatedAt > latest.dataUpdatedAt)) latest = item
  }
  return latest?.data
}

export default function AvailableEquipmentStatus() {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  // 고른 설비 시나리오 쌍이 바뀌면 설비 마스터 편집본을 그 쌍으로 새로 연다(쌍은 요청 머리에 실린다 — api/client.ts).
  const pairKey = useApp((state) => (state.equipment ? `${state.equipment.scenario}:${state.equipment.revision ?? ''}` : ''))
  // 같은 쌍을 「변경을 버리고 불러오기」 로 다시 불러와도(서버가 편집본을 버림) 새 편집본으로 다시 연다.
  const editsGen = useApp((state) => state.editsGen)
  const theme = useDocumentTheme()
  const source: Source = useMemo(() => ({ revision, period }), [revision, period])
  const [tab, setTabValue] = useScreenValue<TabId>(SCREEN, 'tab', 'master')
  const [summaryTab, setSummaryTab] = useScreenValue<SummaryTabId>(SCREEN, 'summaryTab', 'main')
  // 공통 줄은 「Static 대비 일정」 에서 시나리오 · 조회기간, 「Preference」 에서 조회기간만 선다(지금 navigation
  // AVAILABLE_EQUIPMENT_STATUS ConditionTabs) — 설비 마스터 · Main 은 설비 시나리오 줄만.
  const gap = tab === 'summary' && summaryTab === 'gap'
  const preference = tab === 'preference'
  useEffect(() => {
    appStore.getState().noteCommonRows(SCREEN, { scenario: gap, period: gap || preference })
  }, [gap, preference])
  const [explore, setExplore] = useScreenValue<ExploreQuery>(SCREEN, 'explore', EMPTY_EXPLORE)
  // Main 의 공정소분류는 조회 조건 패널의 공용 공정 값이다(지금 shared_screen 「가용설비」 — 2026-11-08 사용자 답 P1). 서버가
  // 그 값 가운데 이 화면 선택지에 있는 것만 건다(shared_process.applied). 출처 이름은 줄 표지(「HOME 에서」) 몫.
  const shared = useSharedProcess((state) => state.values)
  const sharedOrigin = useSharedProcess((state) => state.origin)
  const asked = useMemo<ExploreQuery>(() => ({ ...explore, processes: shared, origin: sharedOrigin }), [explore, shared, sharedOrigin])
  const [picking, setPicking] = useState(false)
  // 첫 데이터 안내 단추 — 설비 마스터 탭으로 가 「엑셀·CSV로 한꺼번에」 팝업을 연다(지금 _open_master_import).
  const [, setImportAsk] = useScreenValue(SCREEN, IMPORT_ASK, false)
  const [seen, setSeen] = useState<ReadonlySet<TabId>>(() => new Set([tab]))
  const [dialog, setDialog] = useState(false)
  const [dirty, setDirty] = useState<Record<TabId, boolean>>({ master: false, summary: false, preference: false })
  // 화면 값 묶음 — 보는 탭 몫 하나만 묻는다(숨은 몫은 마지막 답을 그대로 든다 — 살려 둔 탭이 그 값으로 남음).
  const showing = bundleTab(tab, summaryTab)
  const views = {
    master: useEquipmentView('master', source, asked, theme, resolved && showing === 'master'),
    summary: useEquipmentView('summary', source, asked, theme, resolved && showing === 'summary'),
    gap: useEquipmentView('gap', source, asked, theme, resolved && showing === 'gap'),
    preference: useEquipmentView('preference', source, asked, theme, resolved && showing === 'preference'),
  }
  const view = views[showing]
  // 머리 덩이(제목 · 「가용설비 설정」 재료 · 오류 자리)는 보는 몫의 답 — 처음 여는 탭이 답을 받는 동안은 마지막으로 받은 다른
  // 몫의 답(사이드바 상자가 잠기지 않게).
  const head = view.data ?? latestAnswer(Object.values(views))
  const summaryData = views.summary.data
  // 「Static 대비 일정」 은 따로 부른다 — 이 탭만 시뮬레이션 DB(Static · 소요대수)를 읽고 그 실패도 이 탭 안에서만 알린다.
  const [gapPicks, setGapPicks] = useScreenValue<GapPicks>(SCREEN, 'gap', GAP_EMPTY)
  const gapQuery = gapSearch(source, asked, gapPicks, theme)
  const gapView = useGapView(gapQuery, resolved && gap)
  // 공정은 조회 조건 패널 「공정」 줄(하나 고름)이고, 다른 화면에서 고른 공정 하나를 받기만 한다(GapProcess.tsx).
  const gapRow = block<GapProcessRow>(gapView.data, `${SCREEN}@Summary/gap.process`)
  useFollowGap(gapRow, gap && !gapView.isPlaceholderData, gapPicks, setGapPicks)
  const gapProcess = useGapProcessRow(gapRow)
  // Main 의 가용대수 밖 볼 내용 넷(호기 현황 · 비가동 호기 · Qual 일정 · 단계 전환)은 따로 부른다 — Main 이 보이고 그 볼 내용을
  // 고른 동안만(지금 앱도 숨은 Main 은 셈하지 않는다).
  const mainAsk = useMainAsk(explore)
  const mainVisible = tab === 'summary' && summaryTab === 'main'
  // 호기 없는 회차는 볼 내용 줄이 서지 않는다 — 따로 창구도 부르지 않는다(12-06 물음 1 (가)).
  const mainOn = mainVisible && mainAsk !== null && !noUnitsOf(summaryData)
  // Main 탭이 숨었다 다시 보이면 볼 내용 결과를 한 번 다시 묻는다(avail-split (가)) — 볼 내용을 가용대수로 바꿔 창구가 쉬는 것은 숨음이 아니다.
  const mainView = useMainView(source, asked, mainAsk, theme, resolved && mainOn, resolved && mainVisible)

  // 한 번 연 탭은 살려 둔다 — 고를 때 「본 탭」 에 더한다.
  const setTab = useCallback(
    (next: TabId) => {
      setTabValue(next)
      setSeen((current) => (current.has(next) ? current : new Set([...current, next])))
    },
    [setTabValue],
  )

  // 그 탭이 그린 회차의 상태 알림(지금 화면 차례) — 같은 지문은 껍데기가 걸러 알림창이 다시 뜨지 않는다. 다 받은 답에서만 넘긴다(숨겨
  // 두었다 다시 보인 몫의 앞 답이 그 사이 해소된 알림을 되살리지 않게 — screenNotes).
  const viewData = view.data
  const viewFetching = view.isFetching
  useEffect(() => {
    const notes = screenNotes({
      tab,
      gap,
      mainOn,
      view: { data: viewData, isFetching: viewFetching },
      gapView: { data: gapView.data, isFetching: gapView.isFetching },
      mainView: { data: mainView.data, isFetching: mainView.isFetching },
    })
    if (notes) alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
  }, [viewData, viewFetching, gapView.data, gapView.isFetching, mainView.data, mainView.isFetching, mainOn, tab, gap])

  // 조회 조건 패널의 「공정」 줄 — Summary › Main 은 공용 공정(여러 개), 「Static 대비 일정」 은 하나 고름(공통 줄 시나리오 · 조회기간은
  // 껍데기가 앞에 세운다). 그 밖 탭은 껍데기 상태 줄(화면 표 선언 · 탭마다 공통 줄)로 돌아간다. 바깥 틀 표지(머리 공정 칩 · 탭 깔때기)가
  // 읽는 선택지는 Main 의 것만 적는다.
  const processRow = block<ConditionRow & { screen: string; options: string[]; texts: string[]; selected: string[] }>(
    summaryData,
    `${SCREEN}@Summary/process`,
  )
  const picker = block<PickerTexts>(summaryData, `${SCREEN}@Summary/picker`)
  const firstData = block<FirstDataBlock>(summaryData, `${SCREEN}@Summary/first_data`)
  const appRevision = revision
  const appPeriod = period
  const shownRow: ConditionRow | undefined = mainVisible ? processRow : gap ? gapProcess : undefined
  useEffect(() => {
    if (!shownRow) {
      appStore.getState().forgetConditions(SCREEN)
      return
    }
    const items = [shownRow.name, ...(shownRow.status ? [shownRow.status.text] : []), shownRow.value]
    appStore.getState().noteConditions(SCREEN, { items, rows: [shownRow], selected: appPeriod ? [appPeriod[0], appPeriod[1]] : [0, 0] })
    // oxlint-disable-next-line react/exhaustive-effect-dependencies -- 알린 줄은 그때 리비전 · 조회기간과 함께 든다(바뀌면 다시 알림).
  }, [shownRow, appRevision, appPeriod])
  useEffect(() => {
    if (mainVisible && processRow?.options.length) sharedProcessStore.getState().noteDrawn(processRow.screen, 'multi', processRow.options)
  }, [mainVisible, processRow])
  useEffect(() => () => appStore.getState().forgetConditions(SCREEN), [])
  // 조회 조건 패널의 「공정」 칸(껍데기가 그린 단추)을 누르면 이 화면이 판을 띄운다 — Main 을 볼 때만(숨은 화면은 <Activity> 가
  // effect 를 걷는다).
  useEffect(() => {
    if (!mainVisible) return
    const onClick = (event: MouseEvent) => {
      const target = (event.target as Element | null)?.closest?.('[data-key="sidebar_process_field"]')
      if (!target) return
      event.preventDefault()
      setPicking(true)
    }
    document.addEventListener('click', onClick)
    return () => document.removeEventListener('click', onClick)
  }, [mainVisible])

  const markDirty = useCallback(
    (which: TabId) => (value: boolean) => setDirty((current) => (current[which] === value ? current : { ...current, [which]: value })),
    [],
  )
  const onMasterDirty = useMemo(() => markDirty('master'), [markDirty])
  // 설비 마스터 편집본이 미저장 ↔ 저장됨으로 바뀌면 사이드바 설비 시나리오 줄 배지 · 머리 띠 꼬리를 다시 묻는다(3차 eq-scenario).
  const queryClient = useQueryClient()
  const masterDirty = dirty.master
  useEffect(() => {
    if (masterDirty !== undefined) noteEquipmentEdits(queryClient)
  }, [masterDirty, queryClient])
  const onPreferenceDirty = useMemo(() => markDirty('preference'), [markDirty])
  const dots = useMemo(() => new Set(TABS.map((item) => item.id).filter((id) => dirty[id])), [dirty])
  const cutoff = block<CutoffPayload>(head, `${SCREEN}/cutoff`)
  // 설비 DB 를 읽지 못한 회차 — 지금 화면 머리처럼 「데이터 Error」 자리만 서고(글은 알림 EQ-09) 탭은 그리지 않으며, 사이드바
  // 「가용설비 설정」 상자는 잠긴 채 같은 자리에 선다(풍선이 까닭).
  const unreadable = block<UnreadableBlock>(head, `${SCREEN}/error`)
  const settingsLock = block<{ title: string; help: string }>(head, `${SCREEN}/settings`)

  if (unreadable) {
    return <Unreadable title={block<{ items: string[] }>(head, `${SCREEN}/title`)?.items[0]} error={unreadable} settings={settingsLock} />
  }
  // 읽기 실패 — 그 탭 따로 창구(Static 대비 일정 · Main 의 가용대수 밖 볼 내용)가 먼저, 다음 화면 값 묶음.
  const failed = gap && gapView.isError ? gapView.error : mainOn && mainView.isError ? mainView.error : view.isError ? view.error : null

  return (
    <div className="eq-screen" data-testid="available-equipment-status">
      <h1 className="capa-sr-only">{block<{ items: string[] }>(head, `${SCREEN}/title`)?.items[0] ?? TITLE}</h1>
      <SettingsBox label={cutoff?.title ?? TEXT.settings} help={cutoff?.help ?? ''} onOpen={() => setDialog(true)} disabled={!cutoff} />
      {tab === 'summary' && summaryTab === 'main' ? <SummaryConditions data={summaryData} explore={explore} setExplore={setExplore} /> : null}
      {gap ? <GapConditions data={gapView.data} explore={explore} setExplore={setExplore} picks={gapPicks} setPicks={setGapPicks} /> : null}
      {gap ? <GapProcessPicker row={gapRow} picks={gapPicks} setPicks={setGapPicks} /> : null}
      <CutoffDialog open={dialog} onClose={() => setDialog(false)} />
      {picking && mainVisible && picker && processRow && !processRow.disabled ? (
        <ProcessPicker
          texts={picker}
          options={processRow.options}
          labels={processRow.texts}
          selected={processRow.selected}
          onApply={(chosen) =>
            sharedProcessStore
              .getState()
              .applyFromScreen(
                chosen,
                processRow.options,
                processRow.screen,
                Object.fromEntries(processRow.options.map((option, index) => [option, processRow.texts[index] ?? option])),
              )
          }
          onClose={() => setPicking(false)}
        />
      ) : null}
      {failed ? (
        <div className="capa-data-error" role="alert">
          {(failed instanceof ApiError ? failed.detail : null) ?? TEXT.failed}
        </div>
      ) : null}
      {mainVisible && firstData ? (
        <FirstData
          block={firstData}
          onImport={() => {
            setTab('master')
            setImportAsk(true)
          }}
        />
      ) : null}
      <ScreenTabs items={TABS} value={tab} onChange={setTab} label={TITLE} dots={dots} testId="equipment_active_tab" />
      <div className="eq-tab-body">
        {seen.has('master') ? (
          <Activity mode={tab === 'master' ? 'visible' : 'hidden'}>
            <Master key={`${pairKey}#${editsGen}`} data={views.master.data} onDirty={onMasterDirty} />
          </Activity>
        ) : null}
        {seen.has('summary') ? (
          <Activity mode={tab === 'summary' ? 'visible' : 'hidden'}>
            <ScreenTabs
              items={SUMMARY_TABS}
              value={summaryTab}
              onChange={setSummaryTab}
              label="Summary"
              testId="equipment_summary_tab"
            />
            {summaryTab === 'main' ? (
              <SummaryMain
                data={summaryData}
                loading={views.summary.isFetching}
                theme={theme}
                main={mainView.data}
                mainLoading={mainView.isFetching}
              />
            ) : (
              <GapMain data={gapView.data} loading={gapView.isFetching} picks={gapPicks} setPicks={setGapPicks} search={gapQuery} />
            )}
          </Activity>
        ) : null}
        {seen.has('preference') ? (
          <Activity mode={tab === 'preference' ? 'visible' : 'hidden'}>
            <Preference data={views.preference.data} source={source} onDirty={onPreferenceDirty} />
          </Activity>
        ) : null}
      </div>
    </div>
  )
}
