// Purpose: 생산 계획 — 지금 앱 app_pages/load_conversion.py 와 같은 탭 셋(환산 · PKG PLAN · 수율)과 사이드바 「환산 조건」 카드 · 작업 줄 · 편집 표 · 붙여넣기 · 가상 제품 등록.
// 저장 안 한 편집본은 서버가 번호(ws) 뒤에 든다(결정 7). 신규 리비전 저장은 사이드바 시나리오
// 팝업(껍데기 — 이 탭의 두 화면 편집본을 함께 싣는다, api/scenario_save.py)이 맡는다.
// 연 적 없는 탭은 세우지 않고, 연 탭은 닫혀도 같은 자리에 남긴다(지금 plan_grid.mounted). 글은 서버 글 표(texts) 그대로다(결정 4).
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useState } from 'react'
import type { AlertNote, Blocks, Conditions } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { draftStore, type DraftMark } from '../../state/draftSource.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { appStore, useApp } from '../../state/app.ts'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { useScreenReading } from '../../ui/stale.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { PLAN, SCREEN, YIELD, isNoOfficial, useNoRevisionView, useWorkspace, type ScreenTexts, type WsSummary } from './api.ts'
import { ConversionTab } from './ConversionTab.tsx'
import { GridTab } from './GridTab.tsx'
import './load_conversion.css'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'

const TAB_IDS = ['conversion', 'plan', 'yield'] as const
type TabId = (typeof TAB_IDS)[number]

type ErrorPlace = { code: string; mark: string | null; next: string | null; line: string | null }

/** 공식버전이 없어 편집본을 못 연 회차 — 지금 화면은 머리 문맥(load_page_context)이 멈춰 탭 · 카드 없이 자리에 빈 상태 회색 한 줄
 *  (「공식버전 없음」 — render_data_error · place_html)만 세운다. 조회 조건 줄 · 상태 알림 SC-01 은 껍데기로 알린다. */
function NoRevisionPlace(props: { blocks: Blocks; title: string }) {
  const { blocks, title } = props
  useEffect(() => {
    const conditions = blocks[`${SCREEN}/conditions`] as Conditions | undefined
    if (conditions) appStore.getState().noteConditions(SCREEN, conditions)
    const notes = (blocks[`${SCREEN}/alerts`] as { items: AlertNote[] } | undefined)?.items ?? []
    alertsStore.getState().ingest(notes, { title, href: SCREEN })
  }, [blocks, title])
  const error = blocks[`${SCREEN}/error`] as ErrorPlace | undefined
  if (!error) return null
  return error.mark ? (
    <DataErrorMark code={error.code} text={error.mark} next={error.next} dataKey={null} />
  ) : error.line ? (
    <EmptyLine look="line">{error.line}</EmptyLine>
  ) : null
}

export default function LoadConversion() {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  const queryClient = useQueryClient()
  // 껍데기 상태가 리비전 없이 섰으면(공식버전 없음) 편집본을 열지 않고 그 장면 덩이를 받아 지금처럼 그린다(결정 9 — 열기 404 가
  // 콘솔 리소스 오류로 남지 않게). 그 사이 공식버전이 지워져 편집본 열기가 no_official 로 거절돼도 같은 장면이다.
  const noRevision = resolved && revision === null
  const opened = useWorkspace(revision, resolved && !noRevision)
  const noOfficial = noRevision || (opened.isError && isNoOfficial(opened.error))
  const stopped = useNoRevisionView(period, noOfficial)
  const stoppedBlocks = noOfficial ? stopped.data?.blocks : undefined
  const [tab, setTab] = useScreenValue<TabId>(SCREEN, 'tab', 'conversion')
  const [mounted, setMounted] = useScreenValue<readonly TabId[]>(SCREEN, 'mounted', ['conversion'])
  const ws = opened.data ?? null
  // 글 표는 편집본을 처음 열 때 한 번 오고, 쓰기 응답으로 편집본 칸을 고칠 때도 그대로 남긴다(onWs).
  const texts: ScreenTexts | null = opened.data?.texts ?? null

  // 쓰기 응답의 편집본 꼬리로 열린 편집본 칸을 고친다(글 표는 처음 받은 것을 그대로 둔다).
  const onWs = useCallback(
    (next: WsSummary) => {
      queryClient.setQueryData<WsSummary>([SCREEN, 'ws', revision], (before) => ({ ...next, texts: before?.texts ?? next.texts }))
    },
    [queryClient, revision],
  )

  // 다른 화면(기준 정보)의 적용은 이 탭 편집본(두 화면이 함께 쓰는 한 벌)의 판을 올린다 — 쥔 판으로 쓰면 서버가 「다른 곳에서 바뀜」 으로
  // 거절한다. 화면이 다시 보일 때(살려 둔 화면은 effect 가 다시 돈다) 응답 머리 표지가 같은 편집본의 더 새 판이면 편집본 칸을 다시 받는다 —
  // 열린 편집 표는 판이 바뀐 것을 보고 다시 연다. 다른 편집본 번호의 표지(그 사이 서버가 다시 섬)는 건드리지 않는다. 표지가 「-」(적용한
  // 편집 없음)면 그 사이 다른 화면이 적용을 되돌려 편집본이 리비전과 같아졌을 수 있다(판은 올랐다) — 쥔 편집본 칸이 미저장이거나 「-」 앞에
  // 마지막으로 받은 표지(held)가 더 새 판이면 다시 받는다.
  const { refetch } = opened
  const wsId = ws?.ws ?? null
  const wsEpoch = ws?.epoch ?? null
  const wsUnsaved = ws?.unsaved ?? false
  useEffect(() => {
    if (wsId === null || wsEpoch === null) return
    const { mark, held } = draftStore.getState()
    const newer = (seen: DraftMark | null) => seen !== null && seen.id === wsId && seen.epoch > wsEpoch
    if (mark === null ? wsUnsaved || newer(held) : newer(mark)) void refetch()
  }, [wsId, wsEpoch, wsUnsaved, refetch])

  const pick = (next: TabId) => {
    setTab(next)
    if (!mounted.includes(next)) setMounted([...mounted, next])
  }

  // 적용 전 편집이 남은 탭에 점(지금 mark_pending_tabs) — 칸 수는 편집 표 보내기 장치가 서버 답으로 센 값.
  const [cells, setCells] = useState<Readonly<Record<string, number>>>({})
  const onCells = useCallback((table: string, count: number) => {
    setCells((before) => (before[table] === count ? before : { ...before, [table]: count }))
  }, [])
  const pendingTab = (id: TabId): boolean => {
    if (!ws) return false
    if (id === 'plan') return (cells[PLAN] ?? ws.pending_cells[PLAN] ?? 0) > 0 || ws.staged
    if (id === 'yield') return (cells[YIELD] ?? ws.pending_cells[YIELD] ?? 0) > 0
    return false
  }

  const title = texts?.title ?? (stoppedBlocks?.[`${SCREEN}/title`] as { items: string[] } | undefined)?.items[0] ?? ''
  // 「환산」 을 다시 읽는 동안 탭 줄을 천천히 흐린다(지금 앱 st.tabs 기본 낡음 흐림 — PKG PLAN · 수율 편집 표를 다시 여는 동안은 진함).
  const reading = useScreenReading(SCREEN)
  return (
    <div className="capa-plan" data-testid="load-conversion">
      <h1 className="capa-sr-only">{title}</h1>
      {opened.isError && !noOfficial ? (
        <div className="capa-data-error" role="alert">
          {opened.error instanceof Error ? opened.error.message : SHELL_TEXT.failed}
        </div>
      ) : null}
      {stoppedBlocks ? <NoRevisionPlace blocks={stoppedBlocks} title={title} /> : null}
      {noOfficial && stopped.isError ? (
        <div className="capa-data-error" role="alert">
          {stopped.error instanceof Error ? stopped.error.message : SHELL_TEXT.failed}
        </div>
      ) : null}
      {texts ? (
        <div
          className="capa-st-tabs"
          role="tablist"
          aria-label={title}
          data-key="load_conversion_active_tab"
          data-stale-slow={reading ? 'true' : undefined}
        >
          {TAB_IDS.map((id, index) => {
            const [icon, name] = texts.tabs[index] ?? ['', id]
            return (
              <button
                key={id}
                type="button"
                role="tab"
                id={`load_conversion_tab_${id}`}
                aria-selected={tab === id}
                aria-controls={`load_conversion_panel_${id}`}
                className="capa-st-tab"
                data-pending={pendingTab(id) || undefined}
                onClick={() => pick(id)}
              >
                <Icon name={icon} />
                <span>{name}</span>
              </button>
            )
          })}
        </div>
      ) : null}
      {texts && ws
        ? TAB_IDS.filter((id) => mounted.includes(id) || id === tab).map((id) => (
            <section
              key={id}
              role="tabpanel"
              id={`load_conversion_panel_${id}`}
              aria-labelledby={`load_conversion_tab_${id}`}
              className="capa-st-tabpanel"
              hidden={tab !== id}
            >
              {id === 'conversion' ? (
                <ConversionTab ws={ws} period={period} texts={texts} visible={tab === id} />
              ) : (
                <GridTab
                  table={id === 'plan' ? PLAN : YIELD}
                  ws={ws}
                  period={period}
                  texts={texts}
                  visible={tab === id}
                  onWs={onWs}
                  onCells={onCells}
                />
              )}
            </section>
          ))
        : null}
    </div>
  )
}
