// 생산 계획 — 지금 앱 app_pages/load_conversion.py 와 같은 탭 셋(환산 · PKG PLAN · 수율)과 사이드바 「환산 조건」 카드 · 작업 줄 ·
// 편집 표 · 붙여넣기 · 가상 제품 등록 · (사이드바 시나리오 칸 →) 신규 리비전 저장. 저장 안 한 편집본은 서버가 번호(ws) 뒤에 든다(결정 7).
// 연 적 없는 탭은 세우지 않고, 연 탭은 닫혀도 같은 자리에 남긴다(지금 plan_grid.mounted). 글은 서버 글 표(texts) 그대로다(결정 4).
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useState } from 'react'
import { useScreenValue } from '../../state/screenValues.ts'
import { useApp } from '../../state/app.ts'
import { Icon } from '../../ui/Icon.tsx'
import { SHELL_TEXT } from '../../text/shell.ts'
import { PLAN, SCREEN, YIELD, useWorkspace, type ScreenTexts, type WsSummary } from './api.ts'
import { ConversionTab } from './ConversionTab.tsx'
import { GridTab } from './GridTab.tsx'
import { useForgetOnHide } from './dialogs.tsx'
import { RevisionSaveDialog, useScenarioFieldPress } from './RevisionSave.tsx'
import './load_conversion.css'

const TAB_IDS = ['conversion', 'plan', 'yield'] as const
type TabId = (typeof TAB_IDS)[number]

export default function LoadConversion() {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  const queryClient = useQueryClient()
  const opened = useWorkspace(revision, resolved)
  const [tab, setTab] = useScreenValue<TabId>(SCREEN, 'tab', 'conversion')
  const [mounted, setMounted] = useScreenValue<readonly TabId[]>(SCREEN, 'mounted', ['conversion'])
  const [saveOpen, setSaveOpen] = useState(false)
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

  const pick = (next: TabId) => {
    setTab(next)
    if (!mounted.includes(next)) setMounted([...mounted, next])
  }

  // 사이드바 시나리오 칸 누름 → 신규 리비전 저장 팝업(이 화면이 보일 때만 — 숨으면 effect 가 걷힌다).
  const openSave = useCallback(() => setSaveOpen(true), [])
  useScenarioFieldPress(openSave)
  useForgetOnHide(() => setSaveOpen(false))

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

  const title = texts?.title ?? ''
  return (
    <div className="capa-plan" data-testid="load-conversion">
      <h1 className="capa-sr-only">{title}</h1>
      {opened.isError ? (
        <div className="capa-data-error" role="alert">
          {opened.error instanceof Error ? opened.error.message : SHELL_TEXT.failed}
        </div>
      ) : null}
      {texts ? (
        <div className="capa-st-tabs" role="tablist" aria-label={title} data-key="load_conversion_active_tab">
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
      {texts && ws ? (
        <RevisionSaveDialog open={saveOpen} ws={ws} period={period} texts={texts} onClose={() => setSaveOpen(false)} onWs={onWs} />
      ) : null}
    </div>
  )
}
