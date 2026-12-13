// Purpose: 개발용 시연 경로(/_dev/…) — 화면 목록 밖.
// 바닥 부품을 바깥 틀 없이 그 자리에서 세워 머리 없는 브라우저 확인 · 시연에 쓴다.
// 진입(main.tsx)이 주소가 /_dev/ 로 시작하면 바깥 틀 대신 이것을 그린다(라우터가 「없는 화면」 으로 읽어 HOME 으로 돌리지 않게).
// 조각은 늦게 받는다 — 앱 첫 묶음에는 들지 않는다.
import { lazy, Suspense, type ComponentType, type LazyExoticComponent } from 'react'

export const DEV_PREFIX = '/_dev/'

type DevPage = { title: string; about: string; page: LazyExoticComponent<ComponentType> }

// 편집 표: ?mode=server&table=RQ_UPEH|RQ_RUN_RATE · ?mode=local&rows=N · &readonly=1(GridDemo 머리말).
// 그림: ?theme · width · hidden · activity · source · from · to(PreviewApp 머리말 — 창구 히트맵만, /fixtures 는 따로 서는 견본 몫).
export const DEV_PAGES: Readonly<Record<string, DevPage>> = {
  grid: {
    title: '편집 표 시제품',
    about: '서버 편집본(/api/v1/grid-drafts) 위 기준 정보 표 한 장',
    page: lazy(() => import('./GridDevPage.tsx')),
  },
  chart: {
    title: '그림 견본',
    about: '확보율 히트맵 창구(/api/v1/figures/…)를 감싸개로 그림',
    page: lazy(() => import('./ChartDevPage.tsx')),
  },
  home_settings: { title: 'HOME 설정', about: '「HOME 설정」 상자 · 팝업(공용 설정 다섯 탭)', page: lazy(() => import('./HomeSettingsDevPage.tsx')) },
  kit: { title: '공통 부품 견본', about: '공통 부품 규격 열세 갈래를 고른 방향 겉으로(?theme=dark · ?density=view)', page: lazy(() => import('./KitDevPage.tsx')) },
}

export function isDevPath(pathname: string): boolean {
  return pathname.startsWith(DEV_PREFIX)
}

export function devPageName(pathname: string): string {
  return pathname.slice(DEV_PREFIX.length).replace(/\/+$/, '')
}

export function DevRoutes(props: { pathname: string }) {
  const entry = DEV_PAGES[devPageName(props.pathname)]
  if (!entry) {
    return (
      <main className="capa-dev-index" data-testid="capa-dev-index">
        <h1>개발용 경로</h1>
        <ul>
          {Object.entries(DEV_PAGES).map(([name, item]) => (
            <li key={name}>
              <a href={`${DEV_PREFIX}${name}`}>{item.title}</a> — {item.about}
            </li>
          ))}
        </ul>
      </main>
    )
  }
  const Page = entry.page
  return (
    <Suspense fallback={null}>
      <Page />
    </Suspense>
  )
}
