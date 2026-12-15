// Purpose: Admin 「운영 탐침」 몸(보드 답 MB-ADMIN ①) — 지금 ops_probe_panel 펼침과 같은 차례(관측 줄 · 이미지 줄 · 상태 검사 표 · 서버가 본
// 기다림 표 · 브라우저 재기)를 창구 /admin/ops-probe 값으로 그린다. 「복사」 는 면 제목 줄 오른쪽(index.tsx 의 면 머리)에 선다.
// 브라우저 재기(끊김 재기 · 머리 보기 · CI/CD 지켜보기 · 멈춤 · 한 줄 복사)는 다시 짓지 않고 지금 펼침의 등록 js 를 같은 출처 모듈로 받아
// 그 펼침 HTML 에 얹는다(입장 화면 섬과 같은 길 — 판정 · 재기 글이 두 앱에서 하나). 바꾸는 것은 맨 아래 「한 줄」 칸 하나 — 한 줄 입력
// 칸을 여러 줄 칸으로 바꿔 「배포 확인」 한 줄 칸처럼 꺾어 끝까지 보인다(보드 NB-ADM-1 가 — 지금 앱 펼침은 한 줄 그대로). 한 번이 끝나면
// 면 값을 다시 읽는다(지금 트리거 회차). 재기 결과는 이 탭에만(지금처럼 세션 저장소) 있고, 전달 묶음은 모듈의 낱말 내보내기(handoffTokens)로
// 그 낱말 넷만 보낸다.
import { useEffect, useRef } from 'react'
import { queryOptions, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { API_PREFIX, getJson } from '../../api/client.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { SCREEN, type RawTable } from './api.ts'
import { Parts, type Part } from './StartCheck.tsx'
import { toTable } from './tabs.tsx'

/** 목록 줄 이름 — 지금 펼침 제목 그대로(배포 · 업데이트 무리, 배포 확인과 전달 묶음 사이). */
export const OPS_PROBE = '운영 탐침'
/** 창구 값 칸 이름 — 서버 ops_probe_view.BLOCK. */
export const OPS_PROBE_BLOCK = `${SCREEN}/ops_probe`
export const OPS_PROBE_KEY = [SCREEN, 'ops_probe'] as const
/** 면 열쇠 · 「복사」 열쇠 — 지금 EXPANDER_KEY · COPY_KEY 와 같은 이름. */
export const OPS_PROBE_NAME = 'admin_area_ops_probe'
export const OPS_PROBE_COPY = 'ops_probe'

export type ProbeRunner = { module: string; html: string; data: { prefix: string; check: string; host: string } }
export type OpsProbe =
  | { visible: false }
  | {
      visible: true
      title: string
      copy: string
      observed: Part[]
      host: Part[]
      hits: RawTable | null
      no_check: Part[] | null
      waits: RawTable | null
      runner: ProbeRunner
    }
type OpsProbeAnswer = { blocks: Record<string, OpsProbe> }

/** 면 값 읽기 — 면(useOpsProbe)과 전달 묶음(readProbe)이 같은 열쇠 · 읽기 · 신선 시간을 쓴다. */
const probeQuery = queryOptions({
  queryKey: OPS_PROBE_KEY,
  queryFn: () => getJson<OpsProbeAnswer>('/admin/ops-probe'),
  staleTime: 30_000,
  retry: false,
})

export function useOpsProbe(enabled: boolean) {
  return useQuery({ ...probeQuery, enabled })
}

/** 지금 면 값 — 캐시에 있으면 그것, 없으면(걷혔거나 아직 읽는 중) 같은 읽기를 기다린다. 읽지 못하면 없음. */
export async function readProbe(client: QueryClient): Promise<OpsProbe | undefined> {
  try {
    const answer = client.getQueryData(probeQuery.queryKey) ?? (await client.fetchQuery(probeQuery))
    return answer.blocks[OPS_PROBE_BLOCK]
  } catch {
    return undefined
  }
}

/** 지금 등록 js 가 받는 부품 꼴(Streamlit Components v2 — parentElement · data · setTriggerValue). */
type ProbeComponent = { parentElement: HTMLElement; data: ProbeRunner['data']; setTriggerValue: (name: string, value: unknown) => void }
export type ProbeTokens = { cut: string; head: string; grace: string; overlap: string }
type ProbeModule = { default?: (component: ProbeComponent) => (() => void) | undefined; handoffTokens?: () => ProbeTokens }
export type ModuleImporter = (url: string) => Promise<unknown>

const browserImport: ModuleImporter = (url) => import(/* @vite-ignore */ url)
let importer: ModuleImporter = browserImport

/** 시험 자리 — 모듈 부름을 바꾼다(없으면 브라우저 import). */
export function setProbeImporter(next: ModuleImporter | null): void {
  importer = next ?? browserImport
}

function loadModule(path: string): Promise<ProbeModule> {
  return importer(`${API_PREFIX}${path}`) as Promise<ProbeModule>
}

/** 전달 묶음 낱말 넷 — 이 탭이 잰 것(끊김 · 머리 · 유예 · 겹침). 면이 서지 않거나 모듈을 못 받으면 없음(서버가 「재지 않음」 으로 짓는다). */
export async function probeTokens(section: OpsProbe | undefined): Promise<ProbeTokens | undefined> {
  if (!section?.visible) return undefined
  try {
    const loaded = await loadModule(section.runner.module)
    return typeof loaded.handoffTokens === 'function' ? loaded.handoffTokens() : undefined
  } catch {
    return undefined
  }
}

/** 「한 줄」 칸 — 지금 펼침의 한 줄 입력 칸(class 이름이 모듈이 찾는 이름). */
const PROBE_LINE_SELECTOR = 'input.capa-ops-probe-text'

/** 펼침의 한 줄 입력 칸을 같은 이름 · 같은 읽기 이름의 읽기 전용 여러 줄 칸(두 줄 — 「배포 확인」 한 줄 칸과 같은 rows)으로 바꾼다.
 *  모듈은 그 칸의 value 를 쓰고 · 고르고 · 복사하므로 「한 줄 복사」 로 가져가는 글은 지금과 같은 한 줄이다(칸은 보이기만 꺾는다). */
function wrapProbeLine(root: ParentNode): void {
  const field = root.querySelector<HTMLInputElement>(PROBE_LINE_SELECTOR)
  if (!field) return
  const area = field.ownerDocument.createElement('textarea')
  area.className = field.className
  area.setAttribute('rows', '2')
  area.readOnly = true
  const label = field.getAttribute('aria-label')
  if (label !== null) area.setAttribute('aria-label', label)
  field.replaceWith(area)
}

/** 브라우저 재기 — 펼침 HTML 을 한 번 얹고 모듈 기본 내보내기를 부른다(data 가 바뀌면 다시 불러 한 줄 「검사」 칸을 고친다). */
function Runner(props: { runner: ProbeRunner }) {
  const host = useRef<HTMLDivElement>(null)
  const client = useQueryClient()
  const { module, html, data } = props.runner
  const key = JSON.stringify(data)
  useEffect(() => {
    const node = host.current
    if (node && node.dataset['html'] !== html) {
      // 앱이 지은 고정 펼침 HTML(사람 값 없음) — React 는 이 칸 안을 그리지 않는다(모듈이 단추 · 줄을 고친다). 「한 줄」 칸만 모듈을
      // 부르기 전에 여러 줄 칸으로 바꾼다(다음 효과가 이 칸에 모듈을 부른다).
      node.innerHTML = html
      wrapProbeLine(node)
      node.dataset['html'] = html
    }
  }, [html])
  useEffect(() => {
    const node = host.current
    // 펼침 HTML 을 얹은 칸에서만 부른다(앞 효과가 얹는다 — HTML 이 바뀌면 새 칸에 다시 부른다).
    if (!node || node.dataset['html'] !== html) return undefined
    let alive = true
    let release: (() => void) | undefined
    const done = () => void client.invalidateQueries({ queryKey: OPS_PROBE_KEY })
    loadModule(module)
      .then((loaded) => {
        if (!alive || typeof loaded.default !== 'function') return
        release = loaded.default({ parentElement: node, data: JSON.parse(key) as ProbeRunner['data'], setTriggerValue: done }) ?? undefined
      })
      .catch(() => undefined)
    return () => {
      alive = false
      release?.()
    }
  }, [module, key, html, client])
  return <div ref={host} className="adm-ops-probe-runner" data-key="capa_ops_probe_runner" />
}

export function OpsProbeBody(props: { section: Extract<OpsProbe, { visible: true }> }) {
  const { section } = props
  return (
    <div className="adm-ops-probe" data-key="admin_area_ops_probe_content">
      <p className="adm-caption">
        <Parts parts={section.observed} />
      </p>
      <p className="adm-caption">
        <Parts parts={section.host} />
      </p>
      {section.hits ? (
        <DataTable screen={SCREEN} name="ops_probe_hits" table={toTable(section.hits)} label={OPS_PROBE} fullscreen={false} />
      ) : section.no_check ? (
        <p className="adm-caption">
          <Parts parts={section.no_check} />
        </p>
      ) : null}
      {section.waits ? <DataTable screen={SCREEN} name="ops_probe_waits" table={toTable(section.waits)} label={OPS_PROBE} fullscreen={false} /> : null}
      <Runner runner={section.runner} />
    </div>
  )
}
