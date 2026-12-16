// Purpose: Static Capa — 지금 앱 app_pages/static_capa.py 와 같은 두 결과 상자(경고 기준 미달 · 확보 기준 추가 확보).
// 머리(아이콘 · 글 · 배지) · 지표 · 부족 표(공용 읽기 표 — 정렬 · 찾기 · 화면 정렬 차례를 따르는 CSV) · 빈 상자 평문 한 줄. 사이드바에
// 「판정 기준」 카드를 꽂고, 조회기간 「✓ 적용」 표지와 ST-01 상태 알림을 껍데기에 알린다. 그리는 값은 모두
// 서버 덩이(지문 등록표 id) 그대로다(결정 4) — 화면은 수 · 글을 짓지 않는다.
import { useEffect, useMemo } from 'react'
import { ApiError } from '../../api/client.ts'
import { useStaticCapa, type Source, type ViewData } from '../../api/queries.ts'
import type { AlertNote, Conditions, Metric, TableBlock } from '../../api/types.ts'
import { hrefFor } from '../../router/router.ts'
import { mayOpen } from '../../shell/navigate.ts'
import { SidebarCard } from '../../shell/slots.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { appStore, useApp } from '../../state/app.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Badge } from '../../ui/kit/Badge.tsx'
import { KpiCard } from '../../ui/kit/KpiCard.tsx'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { RailFrame } from '../../ui/SectionRail.tsx'
import { SECTIONS, staticRail } from './rail.ts'
import { staleMark, useReadingNote } from '../../ui/stale.ts'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'

const SCREEN = 'static_capa'
const TITLE = 'Static Capa'
// 넘칠 때 줄이는 칸 — 서버 칸 이름(api/static_capa_view BASE_COLUMNS 「공정」)과 바닥 폭 갈래.
const PROCESS_FIT = { name: '공정', floor: 'medium' } as const

type Heading = { icon: string; text: string; badge: { text: string; color: string } }

function block<T>(data: ViewData, name: string): T | undefined {
  return data.blocks[`${SCREEN}/${name}`] as T | undefined
}

/** 공정 Capa 상세를 그 공정 · 그 달로 연다(개편 views-23 — 갈 곳 하나라 메뉴 없이 곧바로, 주소 `from=static` 이 출처 띠 ·
 *  「← Static Capa」 를 세운다). 탭 상한이면 TAB-01 만(주소를 쌓지 않음) — 이 화면은 살아 있어 돌아오면 표 정렬 · 스크롤 그대로. */
function openDetail(link: { process: string; month: number }): void {
  if (!mayOpen('process_capa_detail')) return
  window.history.pushState(null, '', hrefFor('process_capa_detail', { process: link.process, month: String(link.month), from: 'static' }))
  window.dispatchEvent(new PopStateEvent('popstate'))
}

function ResultBox(props: { data: ViewData; section: (typeof SECTIONS)[number] }) {
  const { data, section } = props
  const heading = block<Heading>(data, `${section}.heading`)
  const metrics = block<{ items: Metric[] }>(data, `${section}.metrics`)?.items ?? []
  const table = block<TableBlock>(data, `${section}.table`)
  const empty = block<{ items: string[] }>(data, `${section}.empty`)?.items[0]
  return (
    <section className="capa-result-box" data-key={`static_capa_${section}`} aria-labelledby={`static_capa_${section}_heading`}>
      {heading ? (
        <h4 className="capa-result-heading" id={`static_capa_${section}_heading`}>
          <Icon name={heading.icon} />
          <span>{heading.text}</span>
          <Badge look="capa" mark={heading.badge.color}>
            {heading.badge.text}
          </Badge>
        </h4>
      ) : null}
      <div className="capa-metric-row" data-key={`static_capa_${section}_metrics`}>
        {metrics.map((metric) => (
          // 건수 칸 — 이름이 판정을 말해 값 + 색 띠만(공용 KPI 칸 — 건수 규칙 그대로, 개편 views-19 ③).
          <KpiCard look="card" key={metric.label} item={metric} dataKey={`static_capa_${section}_${metric.label}`} />
        ))}
      </div>
      {table ? (
        // 내려받기는 표 덩이가 실은 CSV 자리다 — 서버가 칸 고른 프레임을 표 CSV 창구에 건네 지금 막대 내려받기처럼 화면 정렬 차례를 따른다.
        <DataTable
          screen={SCREEN}
          name={`${section}_shortfalls`}
          table={table}
          label={heading?.text ?? section}
          rowLink={(row) => {
            const link = table.links?.[row]
            return link ? () => openDetail(link) : null
          }}
          rowLinkLabel={(row) => table.rows[row]?.slice(0, 2).map((cell) => cell.text).join(' · ') ?? ''}
          // 보는 화면 — 페이지째 굴려도 표 머리 줄은 탭 줄 밑에 붙는다(D3-FIT 줄 3 · UI-DAT-13 가칭).
          pageHead
          // 칸보다 넓으면 「공정」 칸만 medium(200)까지 줄여 숫자 칸을 다 보인다 — 1280 은 차례를 펴도 굴림 없음, 더 좁으면 다시 옆으로
          // 민다(보드 답 NB-FIT-STATIC 다).
          fitColumn={PROCESS_FIT}
        />
      ) : null}
      {empty ? <EmptyLine look="line">{empty}</EmptyLine> : null}
    </section>
  )
}

export default function StaticCapa() {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  const source: Source = { revision, period }
  const view = useStaticCapa(source, resolved)
  const data = view.data

  // 화면이 계산에 쓴 조회 조건 줄(「✓ 적용 · …」)과 상태 알림을 껍데기에 알린다. 숨었다 다시 보이면
  // 같은 값을 다시 알리지만 껍데기가 같은 값 · 같은 지문은 걸러 알림창이 다시 뜨지 않는다.
  useEffect(() => {
    if (!data) return
    const conditions = block<Conditions>(data, 'conditions')
    if (conditions) appStore.getState().noteConditions(SCREEN, conditions)
    const notes = block<{ items: AlertNote[] }>(data, 'alerts')?.items ?? []
    alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
  }, [data])

  const card = data ? block<{ items: string[]; icon: string }>(data, 'card.threshold') : undefined
  const error = data ? block<{ code: string; mark: string | null; next: string | null; line: string | null }>(data, 'error') : undefined
  // 다시 읽는 동안 사이드바 화면 줄 — 사이드바 화면 줄이 있으면 다시 읽는 동안 앞 줄을 남긴다(ui/stale.ts 「다시 읽는 중」).
  useReadingNote(SCREEN, staleMark(view), 'keep')
  // 오른쪽 차례(D3-Q4 가 static same) — 두 결과 상자마다 한 줄. 오류 · 빈 회차는 줄이 없어 레일이 서지 않는다.
  const rail = useMemo(() => (error ? [] : staticRail(data)), [data, error])
  return (
    <RailFrame name={SCREEN} title={`구획 ${rail.length}`} label={`${TITLE} 차례`} items={rail}>
    {/* 다시 읽는 동안 앞 결과를 0.3초 뒤 흐린다 — 지금 앱 낡음 흐림(ui/stale.ts). */}
    <div className="capa-static-capa" data-testid="static-capa" aria-busy={view.isFetching || undefined} data-stale={staleMark(view)}>
      <h1 className="capa-sr-only">{block<{ items: string[] }>(data ?? { blocks: {}, meta: {} as ViewData['meta'] }, 'title')?.items[0] ?? TITLE}</h1>
      {card ? (
        <SidebarCard screen={SCREEN} name="threshold" label={card.items[0] ?? ''} icon={card.icon}>
          <p className="capa-caption">{card.items[1]}</p>
        </SidebarCard>
      ) : null}
      {view.isError ? (
        <div className="capa-data-error" role="alert">
          {(view.error instanceof ApiError ? view.error.detail : null) ?? SHELL_TEXT.failed}
        </div>
      ) : null}
      {error?.mark ? (
        // 자리에는 마크만 — 글은 ST-20 알림(알림창 · Alarm)으로만 간다(지금 data_error_mark).
        <DataErrorMark code={error.code} text={error.mark} next={error.next} />
      ) : null}
      {error?.line ? <EmptyLine look="line">{error.line}</EmptyLine> : null}
      {data && !error ? SECTIONS.map((section) => <ResultBox key={section} data={data} section={section} />) : null}
    </div>
    </RailFrame>
  )
}
