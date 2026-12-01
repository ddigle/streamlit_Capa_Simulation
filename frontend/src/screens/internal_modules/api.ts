// 모듈 창구 — 색인 화면 값 · 사이드바 「모듈」 상자 · Admin 「모듈 상태」(J21). 모듈 찾기는 서버를 다시 띄울 때만 바뀌므로
// 오래 둔다(지금 「module.json · 환경변수를 바꾼 것은 앱을 다시 띄운 뒤 보입니다」).
import { useQuery } from '@tanstack/react-query'
import { getJson } from '../../api/client.ts'
import type { AlertNote, Blocks, Meta } from '../../api/types.ts'

export type ModulePage = { module: string; href: string; title: string; icon: string | null; implementing: boolean }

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
  window: { title: string; text: string; min_height: string }
  box: { slug: string; main: string; title: string; icon: string | null; label: string; pages: ModulePage[] } | null
}

export type AdminModules = {
  shown: boolean
  title: string | null
  root_error: string | null
  columns: string[]
  rows: (string | number | boolean | null)[][]
  environment: string
  restart_notice: string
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

/** Admin Area 「모듈 상태」 읽기 몫 — Admin 화면(다른 갈래)이 팝오버에 그린다. 개발자가 아니면 403. */
export function useAdminModules(enabled: boolean) {
  return useQuery({
    queryKey: ['modules', 'admin'],
    queryFn: () => getJson<AdminModules>('/admin/modules'),
    staleTime: Infinity,
    enabled,
  })
}
