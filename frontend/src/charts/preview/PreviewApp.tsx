// Purpose: 그림 바닥 견본 화면 몸통(개발용) — 따로 서는 견본(main.tsx)과 앱 안 개발용 경로(/_dev/chart)가 함께 그린다.
// 창구 그림과
// 저장해 둔 그림(/fixtures — 따로 서는 견본에서만)을 감싸개로 그려 머리 없는 브라우저 견줌 · 그리기 시간 · 묶음 크기 재기에
// 쓴다. 주소 인자: theme · width(상자 폭 px) · hidden(1 이면 숨긴 채 시작) · activity(1 이면 숨김을 바깥 틀 ScreenHost 처럼
// <Activity hidden> 으로 — 아니면 display:none) · lang · fixtures(쉼표, 「이름@폭」 이면 그 그림만 그 폭 상자) · source · from ·
// to · today.
import { Activity, useEffect, useState } from 'react'
import '../../tokens/gen/tokens.css'
import {
  FIGURE_ROUTES,
  PlotlyFigure,
  figureBlock,
  useDocumentTheme,
  useFigureBundle,
  type ChartDrawn,
  type ChartPress,
  type FigurePayload,
} from '../index.ts'

type Log = { presses: (ChartPress & { label: string })[]; drawn: (ChartDrawn & { label: string })[] }
declare global {
  interface Window {
    capaCharts: Log
  }
}
window.capaCharts = { presses: [], drawn: [] }

const params = new URLSearchParams(window.location.search)
const boxWidth = Number(params.get('width') ?? '0')
const fixtureNames = (params.get('fixtures') ?? '').split(',').filter(Boolean)
const startHidden = params.get('hidden') === '1'
const hideWithActivity = params.get('activity') === '1'
document.documentElement.setAttribute('data-theme', params.get('theme') === 'dark' ? 'dark' : 'light')
// 견줌용: 지금 앱(Streamlit)의 <html lang="en"> 과 맞춘다 — 그림 글꼴 목록이 다 없으면 generic sans-serif 가 언어마다 다르다.
if (params.get('lang')) document.documentElement.lang = params.get('lang') ?? 'ko'

function record(label: string) {
  return {
    onPress: (press: ChartPress) => window.capaCharts.presses.push({ ...press, label }),
    onDrawn: (drawn: ChartDrawn) => window.capaCharts.drawn.push({ ...drawn, label }),
  }
}

function ApiHeatmap() {
  const route = FIGURE_ROUTES.securementHeatmap
  const query = {
    source: params.get('source') ?? undefined,
    from: params.get('from') ?? undefined,
    to: params.get('to') ?? undefined,
    today: params.get('today') ?? undefined,
  }
  const bundle = useFigureBundle(route.path, query)
  const figure = figureBlock(bundle.data, route.block)
  if (bundle.error) return <p role="alert">{String(bundle.error)}</p>
  return <PlotlyFigure figure={figure} label="확보율 히트맵" {...record('heatmap')} />
}

function FixtureFigure(props: { name: string }) {
  const theme = useDocumentTheme()
  const [file, width] = props.name.split('@')
  const name = (file ?? '').replace(/-(light|dark)-/, `-${theme}-`)
  const [figure, setFigure] = useState<FigurePayload | null>(null)
  useEffect(() => {
    let alive = true
    void fetch(`/fixtures/${name}`)
      .then((response) => response.json() as Promise<FigurePayload>)
      .then((payload) => {
        if (alive) setFigure(payload)
      })
    return () => {
      alive = false
    }
  }, [name])
  return (
    <div className="preview-scroll" data-fixture={file} style={{ width: width ? Number(width) : undefined, overflowX: 'auto' }}>
      <PlotlyFigure figure={figure} label={file ?? ''} {...record(file ?? '')} />
    </div>
  )
}

export function PreviewApp() {
  const theme = useDocumentTheme()
  const [hidden, setHidden] = useState(startHidden)
  return (
    <main style={{ padding: 16, background: 'var(--capa-surface)', color: 'var(--capa-text)' }}>
      <button
        type="button"
        data-testid="theme-toggle"
        onClick={() => document.documentElement.setAttribute('data-theme', theme === 'dark' ? 'light' : 'dark')}
      >
        {theme}
      </button>
      <button type="button" data-testid="hide-toggle" onClick={() => setHidden((value) => !value)}>
        {hidden ? 'show' : 'hide'}
      </button>
      {hideWithActivity ? <Activity mode={hidden ? 'hidden' : 'visible'}>{panel(false)}</Activity> : panel(hidden)}
    </main>
  )
}

function panel(hidden: boolean) {
  return (
    <section data-testid="panel" style={{ display: hidden ? 'none' : 'block', width: boxWidth > 0 ? boxWidth : '100%' }}>
      {fixtureNames.length === 0 ? <ApiHeatmap /> : fixtureNames.map((name) => <FixtureFigure key={name} name={name} />)}
    </section>
  )
}
