// Purpose: 모듈 창구 — 색인 화면 값 · 사이드바 「모듈」 상자 · Admin 「모듈 상태」(J21).
// 모듈 찾기는 서버를 다시 띄울 때만 바뀌므로
// 오래 둔다(지금 「module.json · 환경변수를 바꾼 것은 앱을 다시 띄운 뒤 보입니다」).
import { useQuery } from '@tanstack/react-query'
import { getJson } from '../../api/client.ts'
import type { AlertNote, Blocks, Meta, TableBlock } from '../../api/types.ts'

export type ModulePage = {
  module: string
  href: string
  title: string
  /** 탭 이름 — 사이드바 이름에서 「 (구현중)」 만 뗀 글(지금 page_tabs_state.tab_label — 구현 중은 탭 곁 표지가 말한다). */
  tab_label?: string
  icon: string | null
  implementing: boolean
  /** 탭 「구현중」 표지 풍선(지금 page_tabs.wip_title — 구현 중이 아니면 빈 글). */
  wip_title?: string
}

export type ModulesView = {
  title: string
  modules: {
    id: string
    line: string
    tail: string
    name: string
    maturity: string
    owner: string
    description: string | null
    pages: ModulePage[]
  }[]
  empty: string | null
  counts: { text: string; help: string } | null
  blocks: Blocks
  meta: Meta
}

export type ModuleBoxData = {
  /** 모듈 창 — 새 서버가 모듈 화면 손님(Streamlit)을 붙인 뿌리(/m). */
  window: { base: string }
  /** 꺼지거나 실패한 모듈 id → 그 모듈 화면 주소로 들어왔을 때의 알림 글(지금 missing_page.missing_text — 전문의 {path}
   *  는 연 주소로 채운다). 모르는 모듈 · 화면은 바깥 틀 manifest.texts.missing 그대로. */
  off: Record<string, { short: string; full: string }>
  box: { slug: string; main: string; title: string; icon: string | null; label: string; pages: ModulePage[] } | null
}

/** 캡션 · 풍선 글 조각 — 코드(`…`)만 따로 그린다(서버가 마크다운을 풀어 준다). */
export type InlinePart = { kind: 'text' | 'code'; text: string }

export type AdminModules = {
  shown: boolean
  title: string | null
  root_error: string | null
  columns: string[]
  rows: (string | number | boolean | null)[][]
  /** 팝오버 표 — 칸 폭 · 숫자 칸 맞춤 · 회차 시간 천 단위 쉼표(지금 status_column_config). */
  table: TableBlock | null
  environment: string
  environment_parts: InlinePart[]
  restart_notice: string
  restart_notice_parts: InlinePart[]
  copy: string | null
  alerts: AlertNote[]
}

export function useModulesView() {
  return useQuery({
    queryKey: ['modules', 'view'],
    queryFn: () => getJson<ModulesView>('/views/internal-modules'),
    staleTime: Infinity,
  })
}

export function useModuleBox() {
  return useQuery({
    queryKey: ['modules', 'box'],
    queryFn: () => getJson<ModuleBoxData>('/shell/modules'),
    staleTime: Infinity,
  })
}

/** Admin Area 「모듈 상태」 팝오버 몸 — 팝오버가 열릴 때 읽는다(닫힌 단추 글은 /admin/diag 의 수). 개발자가 아니면 403.
 * 상태 알림(MO-01)은 Admin 화면 값 알림 덩이가 늘 싣으므로 여기 alerts 는 껍데기에 다시 넣지 않는다. */
export function useAdminModules(enabled: boolean) {
  return useQuery({
    queryKey: ['modules', 'admin'],
    queryFn: () => getJson<AdminModules>('/admin/modules'),
    staleTime: Infinity,
    enabled,
  })
}
