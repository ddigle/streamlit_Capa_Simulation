// HOME(Capa LOB Summary) — 지금 앱 app_pages/home.py 의 보기 몫: 사이드바 조건 칸 둘(공정 필터 · 주요공정 히트맵) · 「LOB 표시 조건」
// 카드(주요 Case 칩 · 라인 그룹 · 토글 · 비중 단위) · 본문 맨 위 「Capa 요약」 접힌 상자 · 「Capa LOB 현황」 상자(그림 여덟 · 범례 ·
// 요약 엑셀) · 「시나리오 비교 · 차이 큰 분류」 접힌 상자(덤벨). 그리는 값은 모두 서버 덩이(지문 등록표 id) 그대로다(결정 4).
// 보는 조건은 브라우저 값(state/home.ts)이고 서버가 고친 값(새 공정 · 본 공정 · 풀린 프리셋 · 심은 비교 짝)을 받아 덮는다.
// 「HOME 설정」 상자 · 팝업(쓰기)은 설정 갈래 몫이다 — 이 화면은 homeStore.openDialog === 'settings' 를 열어 둘 뿐이다.
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { ApiError } from '../../api/client.ts'
import type { Source } from '../../api/queries.ts'
import type { AlertNote, Conditions } from '../../api/types.ts'
import { PlotlyFigure, type FigurePayload } from '../../charts/index.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore, useApp } from '../../state/app.ts'
import { homeStore, useHome } from '../../state/home.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { Icon } from '../../ui/Icon.tsx'
import { homeViewKey, summaryHref, useHomeView, type HomeData, type HomeView } from './api.ts'
import { HomeBoard } from './HomeBoard.tsx'
import { KeyProcessDialog, ProcessFilterDialog } from './HomeDialogs.tsx'
import { HomeConditionFields, HomeViewCard } from './HomeSidebar.tsx'
import { HomeSettingsBox } from '../home_settings/index.tsx'
import './home.css'
import {
  SCREEN,
  type BoardLayout,
  type ErrorBlock,
  type PageField,
  type Presets,
  type Sections,
  type ViewCard,
} from './types.ts'

const TITLE = 'HOME'

function block<T>(data: HomeData | undefined, name: string): T | undefined {
  return data?.blocks[`${SCREEN}/${name}`] as T | undefined
}

/** 「요약 엑셀 만들기」 → 지어 받은 뒤 같은 칸에 「요약 엑셀」(지금 앱 두 걸음 단추 — 조건이 바뀌면 다시 첫 걸음). */
function SummarySheet(props: { href: string; make: string; label: string }) {
  const [made, setMade] = useState<{ href: string; url: string; name: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState<string | null>(null)
  // 받은 통의 주소는 새 통으로 바꿀 때만 걷는다 — 떠난 탭은 <Activity hidden> 으로 effect 가 정리되지만 칸(상태)은 남아, 정리에서
  // 걷으면 돌아온 뒤 「요약 엑셀」 이 걷힌 주소를 가리킨다.
  const held = useRef<string | null>(null)
  if (made && made.href === props.href) {
    return (
      <a className="capa-button capa-home-sheet" data-key="home_summary_xlsx" href={made.url} download={made.name}>
        <Icon name="download" /> {props.label}
      </a>
    )
  }
  return (
    <button
      type="button"
      className="capa-button capa-home-sheet"
      data-key="home_summary_xlsx_make"
      disabled={busy}
      title={failed ?? undefined}
      onClick={async () => {
        setBusy(true)
        setFailed(null)
        try {
          const response = await fetch(props.href, { credentials: 'same-origin' })
          if (!response.ok) throw new Error(String(response.status))
          const disposition = response.headers.get('Content-Disposition') ?? ''
          const encoded = /filename\*=UTF-8''([^;]+)/.exec(disposition)?.[1]
          const name = encoded ? decodeURIComponent(encoded) : 'Home_Summary.xlsx'
          const url = URL.createObjectURL(await response.blob())
          if (held.current) URL.revokeObjectURL(held.current)
          held.current = url
          setMade({ href: props.href, url, name })
        } catch {
          setFailed(SHELL_TEXT.failed)
        } finally {
          setBusy(false)
        }
      }}
    >
      <Icon name="note_add" /> {props.make}
    </button>
  )
}

function Expander(props: { label: string; name: string; className?: string; children: ReactNode }) {
  return (
    <details className={`capa-home-expander${props.className ? ` ${props.className}` : ''}`} data-key={props.name}>
      <summary>
        <span className="capa-home-expander-label">{props.label}</span>
      </summary>
      <div className="capa-home-expander-body">{props.children}</div>
    </details>
  )
}

export default function Home() {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  const theme = useApp((state) => state.theme)
  const toggles = useHome((state) => state.toggles)
  const basis = useHome((state) => state.basis)
  const preset = useHome((state) => state.preset)
  const include = useHome((state) => state.include)
  const seen = useHome((state) => state.seen)
  const comparison = useHome((state) => state.comparison)
  const openDialog = useHome((state) => state.openDialog)
  const source: Source = { revision, period }
  const view: HomeView = { toggles, basis, preset, include, seen, comparison, theme }
  const query = useHomeView(source, view, resolved)
  const data = query.data

  // 서버가 고친 보는 조건을 브라우저 값에 덮고, 이번 계산의 조회 조건 줄 · 알림을 껍데기에 알린다(HOME 칸 둘은 이 화면이 패널 안
  // 화면 칸에 직접 그린다 — 껍데기 줄에서는 뺀다). 리비전을 칩으로 바꾼 뒤 첫 응답이면 그 프리셋 조회기간으로 세운다.
  const queryClient = useQueryClient()
  useEffect(() => {
    if (!data || query.isPlaceholderData) return
    const app = appStore.getState()
    const held = homeStore.getState()
    // 서버가 고친 보는 조건으로 바뀔 키에 같은 답을 먼저 심는다 — 고친 값을 되실어도 같은 화면이라(서버 시험) 첫 화면 · 칩
    // 누름마다 같은 묶음을 두 번 받지 않는다(껍데기 상태 응답과 같은 꼴).
    const settled = data.resolved
    const nextSource: Source = { revision: app.revision, period: app.period ?? data.meta.period }
    const nextView: HomeView = {
      toggles: held.toggles,
      basis: held.basis,
      preset: settled.preset ?? held.preset,
      include: settled.include ?? held.include,
      seen: settled.seen ?? held.seen,
      comparison: settled.comparison.length ? settled.comparison : null,
      theme: app.theme,
    }
    if (app.revision === data.meta.revision) queryClient.setQueryData(homeViewKey(nextSource, nextView), data)
    homeStore.getState().absorb(settled)
    if (data.meta.period && app.revision === data.meta.revision && app.period === null) {
      app.resolve(data.meta.revision, data.meta.period)
    }
    const conditions = block<Conditions>(data, 'conditions')
    if (conditions) {
      const rows = conditions.rows.filter((row) => !(row as unknown as { page?: boolean }).page)
      app.noteConditions(SCREEN, { ...conditions, rows })
    }
    const notes = block<{ items: AlertNote[] }>(data, 'alerts')?.items ?? []
    alertsStore.getState().ingest(notes, { title: TITLE, href: '' })
  }, [data, query.isPlaceholderData, queryClient])

  const conditions = block<Conditions>(data, 'conditions')
  const fields = (conditions?.rows ?? []).filter((row) => (row as unknown as { page?: boolean }).page) as unknown as PageField[]
  const card = block<ViewCard>(data, 'card.view')
  const error = block<ErrorBlock>(data, 'error')
  const layout = block<BoardLayout>(data, 'layout')
  const sections = block<Sections>(data, 'sections')
  const axis = block<{ month_labels: string[]; leading_past: number }>(data, 'axis')
  const note = block<{ items: string[]; label: string }>(data, 'summary_note')
  const presets = block<Presets>(data, 'key_process.presets')
  const sheet = block<{ make: string; label: string }>(data, 'summary_sheet')
  const dumbbell = block<FigurePayload>(data, 'dumbbell')
  const dumbbellEmpty = block<{ items: string[] }>(data, 'dumbbell.empty')
  const dumbbellLabel = block<{ items: string[]; caption: string }>(data, 'dumbbell.label')
  const figure = (name: string) => block<FigurePayload>(data, name)

  const switchCase = (target: [string, string]) => {
    // 칩 = 사이드바에서 그 리비전을 불러온 것과 같다 — 리비전을 바꾸고(조회기간은 그 리비전 프리셋 — 첫 응답이 세운다), 토글 일곱 ·
    // 판정 대상 · 기준값을 되돌린다(store 구독).
    appStore.setState({ revision: target[1], period: null })
  }

  return (
    <div className="capa-home" data-testid="home">
      <h1 className="capa-sr-only">{block<{ items: string[] }>(data, 'title')?.items[0] ?? 'Capa LOB Summary'}</h1>
      {fields.length ? <HomeConditionFields fields={fields} locked={Boolean(error)} /> : null}
      {card ? <HomeViewCard card={card} onCase={switchCase} /> : null}
      {query.isError ? (
        <div className="capa-data-error" role="alert">
          {(query.error instanceof ApiError ? query.error.detail : null) ?? SHELL_TEXT.failed}
        </div>
      ) : null}
      {error?.mark ? (
        <span className="capa-data-error-mark" data-code={error.code} data-key="capa-data-error-mark">
          <span className="capa-data-error-mark-icon" aria-hidden="true">
            !
          </span>
          {error.mark}
        </span>
      ) : null}
      {error?.line ? <p className="capa-empty-line">{error.line}</p> : null}
      {!error && note ? (
        <Expander label={note.label} name="home_summary_notice" className="capa-home-summary">
          <div className="capa-summary-note">{note.items[0]}</div>
        </Expander>
      ) : null}
      {!error && layout && sections && axis ? (
        <HomeBoard
          layout={layout}
          sections={sections}
          monthLabels={axis.month_labels}
          leadingPast={axis.leading_past}
          toggles={toggles}
          figures={{
            lobLabels: figure('lob.labels'),
            lobMonths: figure('lob.months'),
            planLabels: figure('plan_detail.labels'),
            planMonths: figure('plan_detail.months'),
            keyLabels: figure('key_process.labels'),
            keyMonths: figure('key_process.months'),
            bnLabels: figure('bottleneck.labels'),
            bnMonths: figure('bottleneck.months'),
          }}
          sheet={sheet ? <SummarySheet href={summaryHref(source, view)} make={sheet.make} label={sheet.label} /> : null}
        />
      ) : null}
      {!error && dumbbellLabel ? (
        <Expander label={dumbbellLabel.items[0] ?? ''} name="home_plan_comparison" className="capa-home-compare">
          {dumbbell ? (
            <>
              <PlotlyFigure figure={dumbbell} label={dumbbellLabel.items[0] ?? ''} />
              <p className="capa-caption">{dumbbellLabel.caption}</p>
            </>
          ) : (
            <p className="capa-caption">{dumbbellEmpty?.items[0]}</p>
          )}
        </Expander>
      ) : null}
      <ProcessFilterDialog open={openDialog === 'process_filter'} source={source} view={view} />
      <KeyProcessDialog open={openDialog === 'key_process'} presets={presets} />
      {/* 「HOME 설정」 상자 · 팝업(설정 갈래) — 상자는 바깥 틀 화면 조작 상자 칸(조회 조건 밑 · 카드 위)에 꽂힌다. */}
      <HomeSettingsBox
        source={source}
        toggles={{
          past: toggles.home_preference_include_past,
          edp: toggles.home_preference_include_edp,
          execution: toggles.home_show_execution,
        }}
        stopped={Boolean(error)}
      />
    </div>
  )
}
