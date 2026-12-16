// Purpose: 시험 — Admin 「운영 탐침」(MB-ADMIN ①): 면이 서는 사람만 배포 · 업데이트 무리(배포 확인과 전달 묶음 사이)에 줄이 서고, 면은 지금 펼침 차례
// (관측 · 이미지 · 상태 검사 표 · 기다림 표 · 브라우저 재기)로 서며 「복사」 는 면 머리. 브라우저 재기는 받은 모듈 기본 내보내기를 펼침 HTML 위에서
// 부르고(한 번이 끝나면 면 값을 다시 읽음 · 「한 줄」 칸은 여러 줄 칸으로 바꿔 얹음), 전달 묶음은 모듈의 낱말 넷을 함께 보낸다(면 값이 늦으면 기다려서).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { screenValues } from '../../state/screenValues.ts'
import { FOLD_STORE } from './AdminList.tsx'
import { DEPLOY_CHECK_BLOCK } from './DeployCheck.tsx'
import { HANDOFF_BLOCK } from './Handoff.tsx'
import { OPS_PROBE_BLOCK, setProbeImporter, type OpsProbe } from './OpsProbe.tsx'
import AdminArea from './index.tsx'

const HIDDEN = { visible: false } as const
const TABS = ['Proc Rename', '공지'].map((label) => ({ label, icon: 'label' }))
const HTML = '<div class="capa-ops-probe"><div class="capa-ops-probe-actions"><button type="button" data-act="cut">끊김 재기</button></div><input class="capa-ops-probe-text" type="text" readonly aria-label="탐침 한 줄"></div>'
const PROBE: OpsProbe = {
  visible: true,
  title: '운영 탐침',
  copy: '운영 탐침\n\n관측 · 서버가 뜬 뒤 60초',
  observed: [
    { kind: 'strong', text: '관측' },
    { kind: 'text', text: ' · 서버가 뜬 뒤 60초 · 상태 검사로 본 요청 2건(표는 최근 200)' },
  ],
  host: [
    { kind: 'strong', text: '이미지' },
    { kind: 'text', text: ' · glibc 2.36 · cgroup v2' },
  ],
  hits: {
    columns: ['경로', 'UA 꼴', '횟수', '간격(초)', '응답', '실패', '마지막', '보낸 곳'].map((name) => ({ name, label: name })),
    rows: [['/_stcore/health', 'kube-probe', 2, 10, '200', 0, '12-14 07:00:00', 'DEMO-합성-주소']],
  },
  no_check: null,
  waits: null,
  runner: { module: '/admin/ops-probe/module/0123456789abcdef.js', html: HTML, data: { prefix: '', check: '검사 /_stcore/health 10초 kube-probe 실패0', host: 'glibc 2.36; cgroup v2' } },
}
const BUNDLE = { text: '전달묶음 1\n끝 전달묶음; 칸 1/1; 줄 1; 글자 10', sections: [], present: 1, total: 1, lines: 1, chars: 10, hidden: 0, built: '07:00', file: 'x.txt' }

const posted: Record<string, unknown>[] = []

function serve(probe: OpsProbe | { visible: false } = PROBE, held?: Promise<void>): string[] {
  const reads: string[] = []
  posted.length = 0
  const headers = () => new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
  const reply = (data: unknown) => new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status: 200, headers: headers() })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      reads.push(url.replace('/api/v1', ''))
      if (url.endsWith('/admin/handoff')) {
        posted.push(JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>)
        return reply({ blocks: { [HANDOFF_BLOCK]: BUNDLE }, meta: {} })
      }
      if (url.endsWith('/me')) return reply({ signed_in: true, loginid: 'demo.dev', grade: 'developer', preview: null })
      if (url.endsWith('/views/admin-area')) return reply({ blocks: { 'admin_area/tabs': { items: TABS } }, meta: { today: null } })
      if (url.endsWith('/admin/diag')) return reply({ blocks: { 'admin_area/diag': { audit: HIDDEN, bdq: HIDDEN, sync: HIDDEN, modules: HIDDEN } } })
      if (url.endsWith('/admin/deploy-check')) return reply({ blocks: { [DEPLOY_CHECK_BLOCK]: { visible: true, icon: 'checklist', title: '배포 확인', line: '배포확인 판 1' } } })
      if (url.endsWith('/admin/ops-probe')) {
        if (held) await held
        return reply({ blocks: { [OPS_PROBE_BLOCK]: probe } })
      }
      return reply({ blocks: {} })
    }),
  )
  return reads
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <AdminArea />
    </QueryClientProvider>,
  )
}

function rows(view: ReturnType<typeof mount>): string[] {
  return [...view.container.querySelectorAll('.adm-list-item .adm-list-name')].map((node) => node.textContent ?? '')
}

type Component = { parentElement: HTMLElement; data: unknown; setTriggerValue: (name: string, value: unknown) => void }

function fakeModule() {
  const calls: Component[] = []
  const release = vi.fn<() => void>()
  const urls: string[] = []
  setProbeImporter(async (url) => {
    urls.push(url)
    return {
      default: (component: Component) => {
        calls.push(component)
        return release
      },
      handoffTokens: () => ({ cut: '안 잼', head: '안 잼', grace: '모름', overlap: '모름' }),
    }
  })
  return { calls, release, urls }
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  setProbeImporter(null)
  screenValues.setState({ values: {} })
  window.localStorage.removeItem(FOLD_STORE)
})

describe('Admin 「운영 탐침」', () => {
  it('면이 서는 사람만 배포 · 업데이트 무리의 배포 확인 뒤 · 전달 묶음 앞에 줄이 선다(판정 줄 없음)', async () => {
    serve()
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('운영 탐침'))
    expect(rows(view)).toEqual(['Proc Rename', '설정 판 이력', '배포 확인', '운영 탐침', '전달 묶음', '공지'])
    expect(view.container.querySelector('[data-key="admin_list_운영 탐침"] .adm-list-verdict')).toBeNull()
    cleanup()
    serve(HIDDEN)
    const hidden = mount()
    await waitFor(() => expect(rows(hidden)).toContain('전달 묶음'))
    expect(rows(hidden)).not.toContain('운영 탐침')
  })

  it('면 — 지금 펼침 차례 · 「복사」 는 면 머리 · 재기는 받은 모듈을 펼침 HTML 위에서 부르고, 한 번이 끝나면 면 값을 다시 읽는다', async () => {
    const reads = serve()
    const module = fakeModule()
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('운영 탐침'))
    fireEvent.click(view.container.querySelector('[data-key="admin_list_운영 탐침"]') as HTMLElement)
    const pane = view.container.querySelector('[data-item="운영 탐침"]') as HTMLElement
    await waitFor(() => expect(module.calls).toHaveLength(1))
    expect(pane.querySelector('.adm-pane-head h2')?.textContent).toBe('운영 탐침')
    expect(pane.querySelector('.adm-pane-head [data-key="capa_diagnostic_copy_ops_probe"]')).not.toBeNull()
    const captions = [...pane.querySelectorAll('.adm-ops-probe > p.adm-caption')].map((node) => node.textContent)
    expect(captions).toEqual(['관측 · 서버가 뜬 뒤 60초 · 상태 검사로 본 요청 2건(표는 최근 200)', '이미지 · glibc 2.36 · cgroup v2'])
    expect(pane.textContent).toContain('DEMO-합성-주소')
    expect(module.urls).toEqual(['/api/v1/admin/ops-probe/module/0123456789abcdef.js'])
    const [call] = module.calls
    expect(call?.parentElement.querySelector('.capa-ops-probe [data-act="cut"]')?.textContent).toBe('끊김 재기')
    expect(call?.data).toEqual(PROBE.visible ? PROBE.runner.data : null)
    const before = reads.filter((url) => url === '/admin/ops-probe').length
    call?.setTriggerValue('done', 1)
    await waitFor(() => expect(reads.filter((url) => url === '/admin/ops-probe').length).toBeGreaterThan(before))
    cleanup()
    expect(module.release).toHaveBeenCalled()
  })

  it('「한 줄」 칸은 같은 이름 · 읽기 이름의 읽기 전용 두 줄 칸으로 바뀌어 얹히고(NB-ADM-1 가), 모듈이 쓴 한 줄은 그대로 한 줄이다', async () => {
    serve()
    const module = fakeModule()
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('운영 탐침'))
    fireEvent.click(view.container.querySelector('[data-key="admin_list_운영 탐침"]') as HTMLElement)
    await waitFor(() => expect(module.calls).toHaveLength(1))
    const root = module.calls[0]?.parentElement as HTMLElement
    expect(root.querySelector('input.capa-ops-probe-text')).toBeNull()
    const field = root.querySelector('.capa-ops-probe-text') as HTMLTextAreaElement
    expect(field.tagName).toBe('TEXTAREA')
    expect(field.readOnly).toBe(true)
    expect(field.getAttribute('rows')).toBe('2')
    expect(field.getAttribute('aria-label')).toBe('탐침 한 줄')
    // 모듈이 하는 대로 value 를 쓰고 읽는다 — 보이기만 꺾이고 글은 줄바꿈 없는 한 줄.
    const line = '탐침 끊김 안 잼; 검사 /_stcore/health 10초 kube-probe 실패0; 머리 있음 SF·Stage·WS 없음 XFF·XFP·XFH; 유예 모름; 겹침 모름; glibc 2.36; cgroup v2'
    field.value = line
    expect(field.value).toBe(line)
    expect(field.value).not.toContain('\n')
  })

  it('전달 묶음은 면이 서는 사람이면 이 탭이 잰 낱말 넷을 함께 보낸다(서지 않으면 보내지 않음)', async () => {
    serve()
    fakeModule()
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('운영 탐침'))
    fireEvent.click(view.container.querySelector('[data-key="admin_list_전달 묶음"]') as HTMLElement)
    await waitFor(() => expect(posted.length).toBeGreaterThan(0))
    expect(posted.at(-1)?.['probe']).toEqual({ cut: '안 잼', head: '안 잼', grace: '모름', overlap: '모름' })
    cleanup()
    serve(HIDDEN)
    fakeModule()
    const hidden = mount()
    await waitFor(() => expect(rows(hidden)).toContain('전달 묶음'))
    fireEvent.click(hidden.container.querySelector('[data-key="admin_list_전달 묶음"]') as HTMLElement)
    await waitFor(() => expect(posted.length).toBeGreaterThan(0))
    expect(posted.at(-1)).not.toHaveProperty('probe')
  })

  it('전달 묶음은 탐침 면 값이 아직 오지 않았으면 그 값을 기다려 낱말 넷을 함께 보낸다', async () => {
    let release: () => void = () => undefined
    const held = new Promise<void>((resolve) => {
      release = resolve
    })
    serve(PROBE, held)
    fakeModule()
    const view = mount()
    await waitFor(() => expect(rows(view)).toContain('전달 묶음'))
    expect(rows(view)).not.toContain('운영 탐침')
    fireEvent.click(view.container.querySelector('[data-key="admin_list_전달 묶음"]') as HTMLElement)
    await new Promise((resolve) => window.setTimeout(resolve, 50))
    expect(posted).toEqual([])
    release()
    await waitFor(() => expect(posted.length).toBeGreaterThan(0))
    await waitFor(() => expect(rows(view)).toContain('운영 탐침'))
    expect(posted.map((body) => body['probe'])).toEqual(posted.map(() => ({ cut: '안 잼', head: '안 잼', grace: '모름', overlap: '모름' })))
  })
})
